#!/bin/bash
# Install the two capture modes; leave OBS accounts and WebSocket credentials local.
set -euo pipefail
repo_dir="$(cd "$(dirname "$0")" && pwd)"
installation_home="$HOME"
staging=false
if [[ $# -gt 0 ]]; then
  case "$1" in
    --stage)
      [[ $# -eq 2 && -n "$2" ]] || { echo "Usage: $0 [--stage DIRECTORY]" >&2; exit 2; }
      mkdir -p "$2"
      installation_home="$(cd "$2" && pwd)"
      [[ "$installation_home" != / && "$installation_home" != "$HOME" ]] || { echo "Choose a separate staging directory." >&2; exit 2; }
      staging=true
      ;;
    --help|-h) echo "Usage: $0 [--stage DIRECTORY]"; exit 0 ;;
    *) echo "Usage: $0 [--stage DIRECTORY]" >&2; exit 2 ;;
  esac
fi
if [[ "$staging" == false ]]; then
  if pgrep -x OBS >/dev/null || pgrep -x obs >/dev/null; then
    echo "Quit OBS before installing. Preserve any active recording first." >&2
    exit 1
  fi
  [[ -d /Applications/OBS.app ]] || { echo "Install OBS at /Applications/OBS.app first." >&2; exit 1; }
fi
launcher_binary="$repo_dir/launchers/OBSModeLauncher"
[[ -x "$launcher_binary" ]] || { echo "Launcher binary missing. Run scripts/build-launcher.sh first." >&2; exit 1; }
codesign --verify --strict "$launcher_binary"
obs_dir="$installation_home/Library/Application Support/obs-studio"
apps_dir="$installation_home/Applications/OBS Launchers"
backup_base="$installation_home/Library/Application Support/obs-setup/backups"
mkdir -p "$backup_base" "$apps_dir" "$obs_dir/basic/profiles" "$obs_dir/basic/scenes" "$obs_dir/scripts" "$installation_home/Movies/Meetings"
backup_dir="$(mktemp -d "$backup_base/install-XXXXXXXX")"
backup_existing() {
  local target="$1" relative="$2"
  if [[ -e "$target" ]]; then
    mkdir -p "$(dirname "$backup_dir/$relative")"
    ditto "$target" "$backup_dir/$relative"
  fi
}
# Validate/render everything before replacing existing settings.
build_dir="$(mktemp -d "${TMPDIR:-/tmp}/obs-setup-XXXXXXXX")"
trap 'rm -rf "$build_dir"' EXIT
for profile in 'Meeting Capture' 'Photo Booth'; do
  mkdir -p "$build_dir/profiles/$profile"
  OBS_SETUP_MOVIES="$installation_home/Movies" /usr/bin/perl -pe \
    's/\@MOVIES_DIR\@/$ENV{OBS_SETUP_MOVIES}/g' \
    "$repo_dir/config/profiles/$profile/basic.ini" > "$build_dir/profiles/$profile/basic.ini"
  cp "$repo_dir/config/profiles/$profile/recordEncoder.json" "$build_dir/profiles/$profile/recordEncoder.json"
  OBS_SETUP_CONFIG="$obs_dir" /usr/bin/perl -pe \
    'BEGIN { $p=$ENV{OBS_SETUP_CONFIG}; $p =~ s/\\/\\\\/g; $p =~ s/"/\\"/g; } s/\@OBS_CONFIG_DIR\@/$p/g' \
    "$repo_dir/config/scenes/$profile.json" > "$build_dir/$profile.json"
  plutil -convert xml1 -o /dev/null "$build_dir/$profile.json"
done
for slug in meetings camera; do
  if [[ "$slug" == meetings ]]; then title='OBS Meetings'; else title='OBS Camera'; fi
  app="$build_dir/$title.app"
  mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
  cp "$launcher_binary" "$app/Contents/MacOS/OBSModeLauncher"
  chmod +x "$app/Contents/MacOS/OBSModeLauncher"
  cp "$repo_dir/launchers/icons/$slug.icns" "$app/Contents/Resources/AppIcon.icns"
  cp "$repo_dir/launchers/plists/$slug.plist" "$app/Contents/Info.plist"
  codesign --force --sign - "$app"
  codesign --verify --deep --strict "$app"
done
for profile in 'Meeting Capture' 'Photo Booth'; do
  backup_existing "$obs_dir/basic/profiles/$profile" "profiles/$profile"
  backup_existing "$obs_dir/basic/scenes/$profile.json" "scenes/$profile.json"
  mkdir -p "$obs_dir/basic/profiles/$profile"
  cp "$build_dir/profiles/$profile/basic.ini" "$obs_dir/basic/profiles/$profile/basic.ini"
  cp "$build_dir/profiles/$profile/recordEncoder.json" "$obs_dir/basic/profiles/$profile/recordEncoder.json"
  cp "$build_dir/$profile.json" "$obs_dir/basic/scenes/$profile.json"
done
backup_existing "$obs_dir/scripts/recording-space-guard.lua" 'scripts/recording-space-guard.lua'
cp "$repo_dir/scripts/recording-space-guard.lua" "$obs_dir/scripts/recording-space-guard.lua"
for title in 'OBS Meetings' 'OBS Camera'; do
  backup_existing "$apps_dir/$title.app" "apps/$title.app"
  if [[ -e "$apps_dir/$title.app" ]]; then
    mv "$apps_dir/$title.app" "$build_dir/old-$title.app"
  fi
  ditto "$build_dir/$title.app" "$apps_dir/$title.app"
done
printf 'Installed OBS profiles, scene collections, disk-space guard, and Dock apps.\nApps: %s\nBackups: %s\n' "$apps_dir" "$backup_dir"
if [[ "$staging" == true ]]; then
  echo 'Staging only: live OBS configuration and installed apps were not changed.'
else
  echo 'Next: follow docs/agent-setup.md to select devices, enable OBS authentication, and verify capture.'
fi
