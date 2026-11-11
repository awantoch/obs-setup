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
        if name=='GetProfileList':return {'currentProfileName':self.profile}
        if name=='GetSceneCollectionList':return {'currentSceneCollectionName':self.profile}
        if name=='GetReplayBufferStatus' and self.extra=='unavailable':raise RuntimeError('Replay buffer is not available.')
        if name in ['GetStreamStatus','GetReplayBufferStatus','GetVirtualCamStatus']:return {'outputActive':name==self.extra}
        if name=='GetInputList':return {'inputs':[{'inputName':'Screen'}]}
        if name=='GetSceneItemId':return {'sceneItemId':1}
        if name=='GetSceneItemTransform':return {'sceneItemTransform':{'sourceWidth':1920,'sourceHeight':1080}}
        return {}

    def stop_record(self):
        self.calls.append(('StopRecord',{}))
        self.active=False
        return '/tmp/test-recording.mp4'

    def close(self):pass


class SafetyChecks(unittest.TestCase):
    def run_action(self, obs, action):
        with patch.object(launcher,'connect',return_value=obs), patch('sys.argv',['obs-meetings',action]), patch.object(launcher.subprocess,'run'), patch.object(launcher,'minimize'):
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


    def test_stop_saves_before_quit(self):
        obs=FakeObs(active=True)
        def quit_after_save(client):
            self.assertFalse(client.active)
            self.assertTrue(any(n=='StopRecord' for n,d in client.calls))
        with patch.object(launcher,'quit_if_idle',side_effect=quit_after_save) as quit_call:
            self.run_action(obs,'stop')
        quit_call.assert_called_once_with(obs)

    def test_quit_preserves_active_outputs(self):
        for output in ['GetStreamStatus','GetReplayBufferStatus','GetVirtualCamStatus']:
            obs=FakeObs(extra=output)
            with patch.object(launcher.os,'kill') as kill:
                launcher.quit_if_idle(obs)
            kill.assert_not_called()

    def test_quit_preserves_new_recording(self):
        with patch.object(launcher.os,'kill') as kill:
            launcher.quit_if_idle(FakeObs(active=True))
        kill.assert_not_called()



    def test_quit_waits_for_recording_state_reset(self):
        obs=FakeObs()
        original=obs.call
        statuses=iter([{'outputActive':True},{'outputActive':False},{'outputActive':False}])
        def delayed_status(name, **data):
            if name=='GetRecordStatus':return next(statuses)
            return original(name, **data)
        obs.call=delayed_status
        with patch.object(launcher,'obs_pid',return_value=2147483647), patch.object(launcher.os,'kill') as kill, patch.object(launcher.time,'sleep') as sleep:
            launcher.quit_if_idle(obs)
        sleep.assert_called_once_with(0.1)
        kill.assert_called_once_with(2147483647,launcher.signal.SIGINT)


if __name__=='__main__':unittest.main()
