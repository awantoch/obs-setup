# Set up capture on the destination Mac

Use this guide when the user requests setup or migration. Apply their stated device preferences; otherwise use the main display, the system's default microphone, and the built-in camera (or the only available camera). Ask only when multiple plausible choices remain or the intended hardware is unavailable. Do not guess a device identifier from the source Mac.

## 1. Inspect and install

Check macOS version, OBS version, camera/microphone/display availability, and whether OBS has active outputs. Inspect existing profiles and scene collections if present. Preserve an active recording, stream, replay buffer, or virtual camera; finish independent preparation and wait for it to end before quitting OBS. Do not replace unrelated settings.

Install OBS at `/Applications/OBS.app` if needed. Complete its first-run dialog, then quit OBS while idle. Run `./setup.sh` from this repository. Review its backup location. It installs the Meeting Capture and Photo Booth profiles and collections, recording-space guard, and the two launchers. It does not launch OBS or start recording. Native config files can also be inspected under `~/Library/Application Support/obs-studio/basic/`.

Open OBS normally for initial configuration. Use available UI or supported OBS control tools to inspect and select devices; do not rely on old UUIDs. Make changes through OBS while it is running so later saves do not overwrite external edits.

## 2. Permissions and local control

Grant OBS the screen/system-audio recording, microphone, and camera permissions needed in macOS Privacy & Security. Names vary by macOS version. Follow any required app restart prompt while OBS is idle. If a permission prompt requires a physical user action, explain that specific action and resume afterward.

In OBS Tools → WebSocket Server Settings, enable the server and authentication. Retain existing valid local credentials or let OBS generate them; port 4455 is the convention, and the launchers read the configured port. Do not copy credentials from the other Mac, embed them in the app, or print them in the setup report. The launcher's local connection does not configure the server's bind interfaces.

## 3. Meeting Capture

Select **both** the Meeting Capture profile and Meeting Capture scene collection. Confirm the active scene is Meeting Capture.

1. In **Screen + Meeting Audio** properties, select the intended display using native macOS Screen Capture, with system audio enabled. Enable the cursor and hide OBS from capture when supported. Confirm an actual screen preview appears.
2. Select the intended microphone in Settings → Audio or the **Your Microphone** source properties. Confirm its meter responds to speech. Avoid creating a second copy of the microphone capture. Keep monitoring off unless the user needs it.
3. In Settings → Video, match the canvas to the chosen display capture's pixel dimensions/aspect ratio. Set output to at most 2560 pixels wide, never upscale, preserve aspect ratio, and use even dimensions. Retain 30 fps and Lanczos. Fit the screen source to the canvas through Transform → Fit to Screen. Inspect preview edges and text for cropping/stretching. The original 3456 × 2234 / 2560 × 1654 dimensions are examples, not destination requirements.
4. In Advanced Audio Properties, microphone routes to tracks **1 and 2** only; Screen + Meeting Audio routes to tracks **1 and 3** only. Enable recording tracks **1, 2, 3**. Verify their descriptive names against [capture-settings.md](capture-settings.md).
5. Verify Advanced output mode, hardware H.264, 6000 kbps CBR, 2-second keyframes, High profile/B-frames where supported, Hybrid MP4, 48 kHz stereo, and 192 kbps AAC for all three tracks. Use `~/Movies/Meetings` expanded to the actual destination home path. Check the Meeting filename prefix and start/stop hotkeys. If an encoder ID is unavailable, choose an available equivalent through OBS and report the fallback.
6. Play a recognizable computer sound and speak separately, then together. Confirm the expected source meters respond, with no duplicate input. Do not infer correct routing from source names alone.

## 4. Photo Booth

Select **both** the Photo Booth profile and Photo Booth scene collection. Select the **Camera** scene.

1. Open **Video Capture Device** properties and choose the destination camera. Start with its 1920 × 1080 preset if supported. Select the intended microphone; verify camera preview and voice meter.
2. Keep the disabled legacy Display Capture source hidden. Camera capture should show only the intended camera composition.
3. Keep the 1920 × 1080 canvas/output at 30 fps when supported; fit the camera without stretching its aspect ratio. Inspect framing rather than assuming its old transform is correct.
4. Verify hardware HEVC, 2000 kbps CBR, 2-second keyframes, Main profile/B-frames where supported, MKV, one 128 kbps AAC track, and output under the destination `~/Movies`. If HEVC hardware encoding is unavailable, use an available H.264 encoder and report the compatibility/size tradeoff. Confirm the resulting sample quality.

## 5. Guard and Dock apps

Check Tools → Scripts contains the installed `recording-space-guard.lua`, with reserve set to 2 GiB. Confirm the script log reports it loaded without errors. Do not fill the disk to test it.

Drag the installed `~/Applications/OBS Launchers/OBS Meetings.app` and `OBS Camera.app` into the Dock. Replace stale Dock references when migrating, and keep installed apps at those stable paths. Open Anyway in Privacy & Security may be needed for locally signed apps. The repository includes a universal arm64/x86_64 binary targeting macOS 13; the installer signs the apps on the destination Mac.

## 6. Verify with short local samples

A setup request includes creating short test recordings. Preserve any preexisting recording; stop only the samples started for this setup. Keep the samples local and clearly identified as tests.

- Start Meetings using its launcher with OBS initially closed, and confirm the correct profile/collection and recording indicator. Stop that sample normally in OBS or with Control-Option-Command-S.
- With OBS already open and idle, use Camera and Meetings to verify mode switching and starting. Click a mode's own launcher while its sample is recording and confirm it continues; click the other mode and confirm it preserves that sample and asks for it to be stopped. Dismiss the notice and stop the test normally. Do not interrupt another user's active session to test this behavior.
- For the meeting sample, include voice, recognizable system audio, readable screen text, and a brief overlap. Play back the isolated audio tracks as well as the mix. Inspect metadata and duration with FFprobe if available; this capture repository does not require transcription tools. Use OBS audio-track selection, a suitable player, or FFmpeg when already installed to confirm each track's actual contents.
- Confirm track 1 contains the mix, track 2 the microphone, track 3 system audio; OBS labels can appear in `stream.tags.name` even when `title` is absent. Check recording/video timestamps and audio/video alignment, resolution/aspect ratio, and legibility.
- For the camera sample, confirm the expected camera, microphone, framing, codec, and usable audio/video playback.

Report selected devices, actual canvas/output dimensions, encoders, recording folders, installed app paths, backup location, test outcomes, and any remaining user-required permission action. Do not declare setup complete if required capture is blank, silent, unreadable, or untested. Do not upload recordings or perform transcription unless asked.
