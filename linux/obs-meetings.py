#!/usr/bin/env python3
"""Control the named OBS meeting and camera modes through its authenticated local WebSocket."""
import argparse
import base64
import hashlib
import fcntl
import os
import shutil
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

import websocket

MODE = 'Meeting Capture'
MODES = {
    'meetings': {'profile': MODE, 'scene': MODE, 'source': 'Screen', 'label': 'Meeting'},
    'camera': {'profile': 'Photo Booth', 'scene': 'Camera', 'source': 'Video Capture Device', 'label': 'Camera'},
}
CONFIG = Path.home() / '.config/obs-studio/plugin_config/obs-websocket/config.json'


class Obs:
    def __init__(self):
        config = json.loads(CONFIG.read_text())
        if not config.get('server_enabled'):
            raise RuntimeError('Enable OBS WebSocket Server in Tools → WebSocket Server Settings.')
        self.ws = websocket.create_connection(f'ws://127.0.0.1:{config.get("server_port", 4455)}', timeout=5)
        hello = json.loads(self.ws.recv())['d']
        self.events = []
        identify = {'rpcVersion': 1, 'eventSubscriptions': 64}
        if auth := hello.get('authentication'):
            secret = base64.b64encode(hashlib.sha256((config['server_password'] + auth['salt']).encode()).digest()).decode()
            identify['authentication'] = base64.b64encode(hashlib.sha256((secret + auth['challenge']).encode()).digest()).decode()
        self.ws.send(json.dumps({'op': 1, 'd': identify}))
        if json.loads(self.ws.recv())['op'] != 2:
            raise RuntimeError('OBS WebSocket authentication failed.')
        self.ws.settimeout(30)

    def call(self, name, **data):
        request_id = str(uuid.uuid4())
        self.ws.send(json.dumps({'op': 6, 'd': {'requestType': name, 'requestId': request_id, 'requestData': data}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg['op'] == 5:
                self.events.append(msg['d'])
            if msg['op'] == 7 and msg['d']['requestId'] == request_id:
                result = msg['d']
                if not result['requestStatus']['result']:
                    raise RuntimeError(f'{name}: {result["requestStatus"].get("comment", "request failed")}')
                return result.get('responseData', {})

    def stop_record(self):
        path = self.call('StopRecord')['outputPath']
        # StopRecord may reply before Hybrid MP4 has finished flushing.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if any(event.get('eventType') == 'RecordStateChanged' and event.get('eventData', {}).get('outputState') == 'OBS_WEBSOCKET_OUTPUT_STOPPED' for event in self.events):
                return path
            msg = json.loads(self.ws.recv())
            if msg['op'] == 5:
                self.events.append(msg['d'])
        raise RuntimeError('OBS has not confirmed recording finalization; check its window before opening the file.')

    def close(self):
        self.ws.close()


def connect(start=False, profile=MODE, scene=MODE):
    try:
        return Obs()
    except (OSError, websocket.WebSocketException):
        if not start:
            raise
    # Never spawn a second OBS process if an existing instance has its server disabled.
    if subprocess.run(['pgrep', '-x', 'obs'], stdout=subprocess.DEVNULL).returncode == 0:
        raise RuntimeError('OBS is open but its WebSocket server is unavailable. Enable it in Tools.')
    log = Path.home() / '.local/state/obs-meetings/launcher.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('ab') as output:
        subprocess.Popen(['obs', '--minimize-to-tray', '--profile', profile, '--collection', profile, '--scene', scene], stdout=output, stderr=output, start_new_session=True)
    for _ in range(120):
        time.sleep(0.5)
        try:
            return Obs()
        except (OSError, websocket.WebSocketException):
            pass
    raise RuntimeError('OBS did not become ready within 60 seconds. Check its window and launcher log.')


def mode(obs):
    return (obs.call('GetProfileList')['currentProfileName'], obs.call('GetSceneCollectionList')['currentSceneCollectionName'])



def active_outputs(obs, include_record=False):
    requests = ['GetStreamStatus', 'GetReplayBufferStatus', 'GetVirtualCamStatus']
    if include_record:
        requests.append('GetRecordStatus')
    for request in requests:
        try:
            if obs.call(request).get('outputActive', False):
                return True
        except RuntimeError as error:
            if 'not available' not in str(error):
                raise
    return False


def obs_pid():
    result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', 'obs'], capture_output=True, text=True)
    pids = result.stdout.split()
    if len(pids) != 1:
        raise RuntimeError('Expected one OBS process; leaving processes untouched.')
    pid = int(pids[0])
    if Path(f'/proc/{pid}/exe').resolve() != Path(shutil.which('obs')).resolve():
        raise RuntimeError('OBS process identity changed; leaving it untouched.')
    return pid


def minimize(obs):
    # Qt exports its native Show/Hide tray action through DBusMenu, also on Wayland.
    import dbus
    pid = obs_pid()
    bus = dbus.SessionBus()
    daemon = dbus.Interface(bus.get_object('org.freedesktop.DBus', '/org/freedesktop/DBus'), 'org.freedesktop.DBus')
    watcher = dbus.Interface(bus.get_object('org.kde.StatusNotifierWatcher', '/StatusNotifierWatcher'), 'org.freedesktop.DBus.Properties')
    for item in watcher.Get('org.kde.StatusNotifierWatcher', 'RegisteredStatusNotifierItems'):
        service, _, tail = str(item).partition('/')
        if int(daemon.GetConnectionUnixProcessID(service)) != pid:
            continue
        props = dbus.Interface(bus.get_object(service, '/' + tail), 'org.freedesktop.DBus.Properties')
        path = props.Get('org.kde.StatusNotifierItem', 'Menu')
        menu = dbus.Interface(bus.get_object(service, str(path)), 'com.canonical.dbusmenu')
        _, root = menu.GetLayout(0, 1, dbus.Array(['label', 'enabled'], signature='s'))
        for item_id, values, children in root[2]:
            label = str(values.get('label', '')).replace('&', '').strip().casefold()
            if label == 'show':
                return
            if label == 'hide':
                menu.Event(item_id, 'clicked', dbus.Int32(0, variant_level=1), dbus.UInt32(0))
                return
    raise RuntimeError('Could not find OBS’s Show/Hide tray action. Enable its system tray; use English OBS labels for automatic hiding.')




def release_camera(obs):
    # V4L2 keeps the webcam open while its collection is loaded, even in the tray.
    # Return to the already configured screen mode after saving, unless another output needs it.
    for _ in range(20):
        if not obs.call('GetRecordStatus')['outputActive']:
            break
        time.sleep(0.1)
    if active_outputs(obs, include_record=True):
        return
    profiles = obs.call('GetProfileList')['profiles']
    collections = obs.call('GetSceneCollectionList')['sceneCollections']
    if MODE in profiles and MODE in collections:
        obs.call('SetCurrentProfile', profileName=MODE)
        obs.call('SetCurrentSceneCollection', sceneCollectionName=MODE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=['start', 'stop', 'status'], default='start')
    parser.add_argument('--mode', choices=MODES, default='camera' if Path(sys.argv[0]).name == 'obs-camera' else 'meetings')
    parser.add_argument('--any-mode', action='store_true', help='stop either configured mode; never unrelated OBS modes')
    args = parser.parse_args()
    if args.any_mode and args.action != 'stop':
        parser.error('--any-mode applies only to stop')
    target = MODES[args.mode]
    profile, scene, source, label = (target[k] for k in ['profile','scene','source','label'])
    obs = connect(start=args.action == 'start', profile=profile, scene=scene)
    try:
        record = obs.call('GetRecordStatus')
        current = mode(obs)
        if args.action == 'status':
            print(json.dumps({'profile': current[0], 'collection': current[1], **record}))
            return
        if args.action == 'stop':
            if not record['outputActive']:
                print('No recording is running.')
                return
            allowed = {(profile, profile)}
            if args.any_mode:
                allowed = {(m['profile'],m['profile']) for m in MODES.values()}
            if current not in allowed:
                raise RuntimeError('Another OBS mode is recording; stop it in OBS.')
            print(obs.stop_record(), flush=True)
            if current == ('Photo Booth', 'Photo Booth'):
                release_camera(obs)
            return
        if record['outputActive']:
            if current != (profile, profile):
                raise RuntimeError(f'Another OBS mode is recording; stop it before starting {label}.')
            minimize(obs)
            print(f'{label} recording already running; preserved.')
            return
        if active_outputs(obs):
            raise RuntimeError('OBS has an active stream, replay buffer, or virtual camera; stop it before changing modes.')
        if current[0] != profile:
            obs.call('SetCurrentProfile', profileName=profile)
        if current[1] != profile:
            obs.call('SetCurrentSceneCollection', sceneCollectionName=profile)
        obs.call('SetCurrentProgramScene', sceneName=scene)
        sources = obs.call('GetInputList')['inputs']
        if not any(s['inputName'] == source for s in sources):
            raise RuntimeError(f'{profile} has no {source} source. Finish its device setup in OBS first.')
        item_id = obs.call('GetSceneItemId', sceneName=scene, sourceName=source)['sceneItemId']
        for _ in range(40):
            transform = obs.call('GetSceneItemTransform', sceneName=scene, sceneItemId=item_id)['sceneItemTransform']
            if transform['sourceWidth'] > 0 and transform['sourceHeight'] > 0:
                break
            time.sleep(0.25)
        else:
            obs.call('OpenInputPropertiesDialog', inputName=source)
            raise RuntimeError(f'{source} capture is not ready. Select the device in OBS, then start again.')
        minimize(obs)
        obs.call('StartRecord')
        print(f'{label} recording started.')
    finally:
        obs.close()


if __name__ == '__main__':
    try:
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", str(Path.home() / ".local/state")))
        runtime.mkdir(parents=True, exist_ok=True)
        with (runtime / "obs-meetings.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            main()
    except Exception as error:
        message = str(error)
        print(message, file=sys.stderr)
        if shutil.which('notify-send'):
            subprocess.run(['notify-send', 'OBS Meetings', message], check=False)
        sys.exit(1)
