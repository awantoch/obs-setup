"""Regression checks for preserving unrelated OBS activity."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('launcher', Path(__file__).with_name('obs-meetings.py'))
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class FakeObs:
    def __init__(self, active=False, profile='Meeting Capture', extra=None):
        self.active, self.profile, self.extra = active, profile, extra
        self.calls=[]

    def call(self, name, **data):
        self.calls.append((name,data))
        if name=='GetRecordStatus':return {'outputActive':self.active}
        if name=='GetProfileList':return {'currentProfileName':self.profile,'profiles':['Meeting Capture','Photo Booth']}
        if name=='GetSceneCollectionList':return {'currentSceneCollectionName':self.profile,'sceneCollections':['Meeting Capture','Photo Booth']}
        if name=='GetReplayBufferStatus' and self.extra=='unavailable':raise RuntimeError('Replay buffer is not available.')
        if name in ['GetStreamStatus','GetReplayBufferStatus','GetVirtualCamStatus']:return {'outputActive':name==self.extra}
        if name=='GetInputList':return {'inputs':[{'inputName':'Screen'},{'inputName':'Video Capture Device'}]}
        if name=='GetSceneItemId':return {'sceneItemId':1}
        if name=='GetSceneItemTransform':return {'sceneItemTransform':{'sourceWidth':1920,'sourceHeight':1080}}
        return {}

    def stop_record(self):
        self.calls.append(('StopRecord',{}))
        self.active=False
        return '/tmp/test-recording.mp4'

    def close(self):pass


class SafetyChecks(unittest.TestCase):
    def run_action(self, obs, action, *options):
        with patch.object(launcher,'connect',return_value=obs), patch('sys.argv',['obs-meetings',action,*options]), patch.object(launcher.subprocess,'run'), patch.object(launcher,'minimize'):
            launcher.main()

    def test_start_preserves_other_recording(self):
        obs=FakeObs(active=True,profile='Other')
        with self.assertRaisesRegex(RuntimeError,'Another OBS mode'):
            self.run_action(obs,'start')
        self.assertFalse(any(n.startswith('Set') or n in ['StopRecord','StartRecord'] for n,d in obs.calls))

    def test_stop_preserves_other_recording(self):
        obs=FakeObs(active=True,profile='Other')
        with self.assertRaisesRegex(RuntimeError,'Another OBS mode'):
            self.run_action(obs,'stop')
        self.assertFalse(any(n=='StopRecord' for n,d in obs.calls))

    def test_repeated_start_preserves_meeting(self):
        obs=FakeObs(active=True)
        self.run_action(obs,'start')
        self.assertFalse(any(n in ['StartRecord','StopRecord','SetCurrentProfile','SetCurrentSceneCollection'] for n,d in obs.calls))

    def test_active_outputs_block_start(self):
        for output in ['GetStreamStatus','GetReplayBufferStatus','GetVirtualCamStatus']:
            obs=FakeObs(extra=output)
            with self.assertRaisesRegex(RuntimeError,'active stream'):
                self.run_action(obs,'start')
            self.assertFalse(any(n=='StartRecord' for n,d in obs.calls))

    def test_disabled_replay_buffer_does_not_block(self):
        obs=FakeObs(extra='unavailable')
        self.run_action(obs,'start')
        self.assertTrue(any(n=='StartRecord' for n,d in obs.calls))


    def test_stop_saves_without_quitting(self):
        obs=FakeObs(active=True)
        with patch.object(launcher.os,'kill') as kill:
            self.run_action(obs,'stop')
        self.assertFalse(obs.active)
        self.assertTrue(any(n=='StopRecord' for n,d in obs.calls))
        kill.assert_not_called()



    def test_camera_preserves_meeting_recording(self):
        obs=FakeObs(active=True)
        with self.assertRaisesRegex(RuntimeError,'Another OBS mode'):
            self.run_action(obs,'start','--mode','camera')
        self.assertFalse(any(n in ['StartRecord','StopRecord','SetCurrentProfile','SetCurrentSceneCollection'] for n,d in obs.calls))

    def test_meetings_preserve_camera_recording(self):
        obs=FakeObs(active=True,profile='Photo Booth')
        with self.assertRaisesRegex(RuntimeError,'Another OBS mode'):
            self.run_action(obs,'start')
        self.assertFalse(any(n in ['StartRecord','StopRecord'] for n,d in obs.calls))

    def test_camera_repeated_start_preserves_recording(self):
        obs=FakeObs(active=True,profile='Photo Booth')
        self.run_action(obs,'start','--mode','camera')
        self.assertFalse(any(n in ['StartRecord','StopRecord'] for n,d in obs.calls))

    def test_shared_stop_handles_camera_and_releases_it(self):
        obs=FakeObs(active=True,profile='Photo Booth')
        self.run_action(obs,'stop','--any-mode')
        self.assertFalse(obs.active)
        self.assertIn(('SetCurrentSceneCollection',{'sceneCollectionName':'Meeting Capture'}),obs.calls)

    def test_shared_stop_preserves_unrelated_recording(self):
        obs=FakeObs(active=True,profile='Other')
        with self.assertRaisesRegex(RuntimeError,'Another OBS mode'):
            self.run_action(obs,'stop','--any-mode')
        self.assertTrue(obs.active)

    def test_camera_not_released_during_other_output(self):
        obs=FakeObs(profile='Photo Booth',extra='GetStreamStatus')
        launcher.release_camera(obs)
        self.assertFalse(any(n.startswith('Set') for n,d in obs.calls))


if __name__=='__main__':unittest.main()
