#!/usr/bin/env python3
"""Install only the Meeting Capture mode and launcher; --stage writes to a disposable home."""
import argparse
import configparser
from datetime import datetime
import json
from pathlib import Path
import secrets
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, help='prepare files beneath this disposable home without starting OBS')
    args = parser.parse_args()
    home = args.stage.resolve() if args.stage else Path.home()
    if not args.stage and subprocess.run(['pgrep', '-x', 'obs'], stdout=subprocess.DEVNULL).returncode == 0:
        parser.error('Quit OBS while idle before installing; never interrupt active outputs.')
    source = Path(__file__).resolve().parent
    config = home / '.config/obs-studio'
    backup = home / '.local/state/obs-meetings/backups' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    written = []

    def write(relative, data, executable=False):
        path = home / relative
        if path.exists():
            saved = backup / relative
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, saved)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
        if executable:
            path.chmod(0o755)
        written.append(str(path))

    for name in ['basic.ini', 'recordEncoder.json']:
        data = (source/'templates'/name).read_text().replace('@VIDEOS_DIR@',str(home/'Videos'))
        write('.config/obs-studio/basic/profiles/MeetingCapture/'+name,data)
    scene = (source/'templates/MeetingCapture.json').read_text().replace('@OBS_CONFIG_DIR@',str(config))
    write('.config/obs-studio/basic/scenes/MeetingCapture.json',scene)
    write('.config/obs-studio/scripts/recording-space-guard.lua',(source.parent/'scripts/recording-space-guard.lua').read_text())
    write('.local/bin/obs-meetings',(source/'obs-meetings.py').read_text(),True)
    write('.local/share/applications/obs-meetings.desktop','[Desktop Entry]\nType=Application\nName=OBS Meetings\nComment=Start Meeting Capture with separate microphone and system tracks\nExec='+str(home/'.local/bin/obs-meetings')+' start\nIcon=com.obsproject.Studio\nTerminal=false\nCategories=AudioVideo;Recorder;\nActions=Stop;\n\n[Desktop Action Stop]\nName=Stop meeting recording\nExec='+str(home/'.local/bin/obs-meetings')+' stop\n')
    # Only enable/configure the local server on a fresh setup. Existing credentials stay untouched.
    websocket = config/'plugin_config/obs-websocket/config.json'
    if not websocket.exists():
        write('.config/obs-studio/plugin_config/obs-websocket/config.json',json.dumps({'server_enabled':True,'server_port':4455,'auth_required':True,'server_password':secrets.token_urlsafe(32),'alerts_enabled':False,'first_load':False}))
        websocket.chmod(0o600)
    # Do not change the selected mode in an existing installation.
    for name in ['global.ini','user.ini']:
        path=config/name
        if not path.exists():
            write('.config/obs-studio/'+name,'[General]\nFirstRun=true\n\n[Basic]\nProfile=Meeting Capture\nProfileDir=MeetingCapture\nSceneCollection=Meeting Capture\nSceneCollectionFile=MeetingCapture\n\n[BasicWindow]\nFirstRun=true\n')
    (home/'Videos/Meetings').mkdir(parents=True,exist_ok=True)
    print(json.dumps({'files':written,'backup':str(backup) if backup.exists() else None,'staged':bool(args.stage)},indent=2))
    print('Select your screen through the PipeWire picker in OBS, verify audio devices and video dimensions, then test recording. See linux/README.md.')


if __name__=='__main__':
    main()
