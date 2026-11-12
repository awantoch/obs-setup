# OBS Setup

Portable macOS recording setup for two modes:

| Mode | Captures | Output | Dock app |
|---|---|---|---|
| Meeting Capture | Screen, microphone, system audio on separate tracks | H.264 Hybrid MP4, 30 fps, 6000 kbps video | OBS Meetings |
| Photo Booth | Camera and microphone | 1080p HEVC MKV, 30 fps, 2000 kbps video | OBS Camera |

This repository owns the capture settings, launchers, and capture setup instructions. [Meeting Review](https://github.com/awantoch/meeting-review) handles transcription and analysis independently.

For Linux Meeting Capture, camera-only Photo Booth, and their application-menu launchers, see [linux/README.md](linux/README.md). The Linux port preserves the meeting three-track audio contract and provides a single microphone track for camera recordings, using software H.264 by default.

## Set up another Mac

Install [OBS](https://obsproject.com/download) at `/Applications/OBS.app`. Launch it once to finish its first-run setup, then quit it. Clone and install:

```bash
git clone git@github.com:awantoch/obs-setup.git
cd obs-setup
./setup.sh
```

The installer uses macOS tools without Homebrew, Python, or a compiler. It installs only the two named profiles and scene collections, both Dock apps under `~/Applications/OBS Launchers/`, and the existing recording disk-space guard. It rewrites recording/script paths for the destination home folder and backs up replaced files under `~/Library/Application Support/obs-setup/backups/`. OBS must be closed. Existing streaming accounts, OBS global preferences, and local WebSocket credentials are preserved.

Then have your agent follow [docs/agent-setup.md](docs/agent-setup.md) to select devices, adjust canvas/output resolution, enable permissions and authenticated OBS control, add Dock icons, and test both modes. Suggested prompt:

```text
Set up this OBS repository on this Mac. Follow AGENTS.md and docs/agent-setup.md,
select this Mac's display, microphone, and camera, and verify both capture modes.
Preserve any existing recordings and unrelated OBS settings.
```

Screen/camera identifiers are intentionally omitted from the templates. Hardware choices and macOS permissions are completed on the destination Mac. The original settings were inspected on OBS 32.2.2; verify available encoders on different hardware or versions. Native screen/system-audio capture requires macOS 13 or later. The launcher targets macOS 13 but older OS releases and Intel hardware have not been runtime-tested.

## One-click recording

OBS Meetings and OBS Camera open OBS if needed, select the matching profile and scene collection, and start recording immediately. OBS can already be open and idle. Clicking the active recording's own launcher simply brings OBS forward. Another active recording is preserved; the app asks you to stop it before switching modes. Mode switches also respect active streams, replay buffers, and virtual cameras.

Stop recording in OBS. Meeting Capture also has Control-Option-Command-R/S for start/stop. Recordings go to `~/Movies/Meetings` and `~/Movies` respectively.

The launcher connects to `127.0.0.1` using the current authenticated WebSocket configuration in the destination Mac's OBS settings. Enable it through Tools → WebSocket Server Settings. Credentials are never shipped in this repository. The local client address does not determine which interfaces OBS's server listens on.

## Repository contents

- `config/profiles/`: sanitized native OBS profile templates (`basic.ini`, `recordEncoder.json`).
- `config/scenes/`: sanitized native scene collection JSON, including audio routing.
- `launchers/Launcher.swift`: one implementation shared by both Dock apps.
- `launchers/OBSModeLauncher`: one universal arm64/x86_64 executable shared during installation.
- `launchers/icons/` and `launchers/plists/`: each mode's icon and metadata.
- `scripts/recording-space-guard.lua`: retains the existing 2 GiB free-space reserve.
- [docs/capture-settings.md](docs/capture-settings.md): source/output settings and audio track contract.
- [docs/agent-setup.md](docs/agent-setup.md): destination-Mac setup and verification.

Profile templates use `@MOVIES_DIR@`; scene templates use `@OBS_CONFIG_DIR@`. Run `setup.sh` to resolve these tokens before using the files. OBS [profiles](https://obsproject.com/kb/profiles) store output/video settings; [scene collections](https://obsproject.com/kb/scene-collections) store scenes, sources, and global audio sources. Both are needed. You can use OBS's own export/import menus for later backups; review exported account details, device IDs, and absolute paths before committing them.

## Rebuild or test without changing live OBS

The universal binary is already included. To change the Swift implementation, install Xcode Command Line Tools if needed and run:

```bash
./scripts/build-launcher.sh
```

The build compiles both architectures with a macOS 13 deployment target and ad-hoc signs the shared binary. The installer builds and signs each app bundle locally; Apple notarization is not included. If macOS blocks a transferred app, review it and use Open Anyway in Privacy & Security.

To install into a disposable directory for inspection instead of your actual home:

```bash
./setup.sh --stage /tmp/obs-setup-check
```

No personal recordings, account tokens, WebSocket credentials, or full OBS configuration backups are committed. Device selections made after installation stay local; rerunning setup replaces the two capture templates, so back up destination customizations first.
