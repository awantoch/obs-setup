#!/usr/bin/env python3
"""Control the named OBS meeting mode through its authenticated local WebSocket."""
import argparse
import base64
import hashlib
import fcntl
import os
import shutil
import signal
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

import websocket

MODE = 'Meeting Capture'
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


def connect(start=False):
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
        subprocess.Popen(['obs', '--minimize-to-tray', '--profile', MODE, '--collection', MODE, '--scene', MODE], stdout=output, stderr=output, start_new_session=True)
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


def quit_if_idle(obs):
    # The output-stopped event can precede the UI's active-state reset.
    for _ in range(10):
        if not obs.call('GetRecordStatus')['outputActive']:
            break
        time.sleep(0.1)
    if active_outputs(obs, include_record=True):
        print('Recording saved; OBS kept open because another output is active.')
        return
    pid = obs_pid()
    # OBS handles SIGINT by saving settings and closing its main window normally.
    os.kill(pid, signal.SIGINT)
    for _ in range(100):
        if not Path(f'/proc/{pid}').exists():
            return
        time.sleep(0.1)
    raise RuntimeError('Recording saved, but OBS has not quit. Check it for a confirmation dialog.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=['start', 'stop', 'status'], default='start')
    args = parser.parse_args()
    obs = connect(start=args.action == 'start')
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
            if current != (MODE, MODE):
                raise RuntimeError('Another OBS mode is recording; stop it in OBS.')
            print(obs.stop_record(), flush=True)
            quit_if_idle(obs)
            return
        if record['outputActive']:
            if current != (MODE, MODE):
                raise RuntimeError('Another OBS mode is recording; stop it before starting Meetings.')
            minimize(obs)
            print('Meeting recording already running; preserved.')
            return
        if active_outputs(obs):
            raise RuntimeError('OBS has an active stream, replay buffer, or virtual camera; stop it before changing modes.')
        if current[0] != MODE:
            obs.call('SetCurrentProfile', profileName=MODE)
        if current[1] != MODE:
            obs.call('SetCurrentSceneCollection', sceneCollectionName=MODE)
        obs.call('SetCurrentProgramScene', sceneName=MODE)
        # A new portal capture can need a user selection before the first recording.
        sources = obs.call('GetInputList')['inputs']
        if not any(s['inputName'] == 'Screen' for s in sources):
            raise RuntimeError('Meeting Capture has no Screen source. Finish the PipeWire screen setup first.')
        item_id = obs.call('GetSceneItemId', sceneName=MODE, sourceName='Screen')['sceneItemId']
        for _ in range(40):
            transform = obs.call('GetSceneItemTransform', sceneName=MODE, sceneItemId=item_id)['sceneItemTransform']
            if transform['sourceWidth'] > 0 and transform['sourceHeight'] > 0:
                break
            time.sleep(0.25)
        else:
            obs.call('OpenInputPropertiesDialog', inputName='Screen')
            raise RuntimeError('Screen capture is not ready. Select the screen in OBS, then start again.')
        minimize(obs)
        obs.call('StartRecord')
        print('Meeting recording started.')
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
