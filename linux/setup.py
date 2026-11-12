#!/usr/bin/env python3
"""Install the selected Meeting Capture and/or Photo Booth modes; --stage writes to a disposable home."""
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
    parser.add_argument('--mode', choices=['meetings','camera','all'], default='meetings', help='modes to install (default: meetings); camera preserves the meeting profile and screen grants')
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

    selected = ['meetings','camera'] if args.mode == 'all' else [args.mode]
    for selected_mode in selected:
        camera = selected_mode == 'camera'
        directory = 'PhotoBooth' if camera else 'MeetingCapture'
        command = 'obs-camera' if camera else 'obs-meetings'
        title = 'OBS Camera' if camera else 'OBS Meetings'
        for name in ['basic.ini', 'recordEncoder.json']:
            template = ('camera-' if camera else '') + name
            data = (source/'templates'/template).read_text().replace('@VIDEOS_DIR@',str(home/'Videos'))
            write('.config/obs-studio/basic/profiles/'+directory+'/'+name,data)
        scene = (source/'templates'/(directory+'.json')).read_text().replace('@OBS_CONFIG_DIR@',str(config))
        write('.config/obs-studio/basic/scenes/'+directory+'.json',scene)
        write('.local/bin/'+command,(source/'obs-meetings.py').read_text(),True)
        write('.local/share/applications/'+command+'.desktop','[Desktop Entry]\nType=Application\nName='+title+'\nComment=Start '+title+' recording\nExec='+str(home/'.local/bin'/command)+' start\nIcon=com.obsproject.Studio\nTerminal=false\nCategories=AudioVideo;Recorder;\nActions=Stop;\n\n[Desktop Action Stop]\nName=Stop recording\nExec='+str(home/'.local/bin'/command)+' stop\n')
    # Install the shared disk guard once, regardless of the selected mode.
    write('.config/obs-studio/scripts/recording-space-guard.lua',(source.parent/'scripts/recording-space-guard.lua').read_text())
    # Only enable/configure the local server on a fresh setup. Existing credentials stay untouched.
    websocket = config/'plugin_config/obs-websocket/config.json'
    if not websocket.exists():
        write('.config/obs-studio/plugin_config/obs-websocket/config.json',json.dumps({'server_enabled':True,'server_port':4455,'auth_required':True,'server_password':secrets.token_urlsafe(32),'alerts_enabled':False,'first_load':False}))
        websocket.chmod(0o600)
    # Do not change the selected mode in an existing installation.
    initial_name = 'Photo Booth' if selected[0] == 'camera' else 'Meeting Capture'
    initial_dir = 'PhotoBooth' if selected[0] == 'camera' else 'MeetingCapture'
    for name in ['global.ini','user.ini']:
        path=config/name
        if not path.exists():
            write('.config/obs-studio/'+name,f'[General]\nFirstRun=true\n\n[Basic]\nProfile={initial_name}\nProfileDir={initial_dir}\nSceneCollection={initial_name}\nSceneCollectionFile={initial_dir}\n\n[BasicWindow]\nFirstRun=true\n')
    (home/'Videos/Meetings').mkdir(parents=True,exist_ok=True)
    print(json.dumps({'files':written,'backup':str(backup) if backup.exists() else None,'staged':bool(args.stage)},indent=2))
    print('Select the screen/camera in OBS, verify audio devices and video dimensions, then test recording. See linux/README.md.')


if __name__=='__main__':
    main()
