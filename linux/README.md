# OBS Meetings and Camera on Linux

This Linux port provides Meeting Capture and camera-only Photo Booth modes. The macOS installer and templates are unchanged. It uses OBS, PipeWire/its PulseAudio compatibility server, and a maintained Python WebSocket client. On Omarchy:

```bash
omarchy pkg add obs-studio python-websocket-client python-dbus
python linux/setup.py --mode all --stage /tmp/obs-capture-check
# Inspect the staged files. Quit OBS while idle before the real installation.
python linux/setup.py --mode all
```

`--mode meetings` (the default) installs only Meetings; `--mode camera` adds only Camera without replacing the existing Meeting Capture scene or its screen-sharing grants. `--mode all` installs both. The installer preserves unrelated profiles and scenes, backs up replaced files under `~/.local/state/obs-meetings/backups`, and preserves existing WebSocket settings. A fresh installation enables authenticated WebSocket control with a locally generated password. For an existing installation enable it in OBS → Tools → WebSocket Server Settings; the launcher reads that local configuration. Never commit it. The client connects to 127.0.0.1; OBS controls the server's listening interfaces.

Open OBS and select both the **Meeting Capture** profile and collection. In the **Screen** source properties, click **Open Selector**, choose the intended output, and confirm the preview. Portal restore behavior depends on the compositor; a fresh permission prompt may require another selection after restart. Fit the screen to the canvas. Match the canvas to the chosen output, retain its aspect ratio, and use even output dimensions at most 2560 pixels wide without upscaling. Templates use 3456 × 2234 → 2560 × 1654 as an example, at 30 fps.

**Your Microphone** captures the default input, with tracks 1 and 2 enabled. **System Audio** captures the default output monitor, with tracks 1 and 3 enabled. Monitoring is off. Verify the real devices and meters; don't add another copy of either source. Audio is 48 kHz stereo, 192 kbps AAC per track, with the [same labels and stream contract](../docs/capture-settings.md) as macOS. Output is Hybrid MP4 under `~/Videos/Meetings`. The template uses software x264, CBR 6000 kbps, veryfast, High profile, and two-second keyframes; select hardware H.264 only when OBS actually offers a working encoder. The two-GiB disk-space guard is included.

The application menu entry **OBS Meetings** and `obs-meetings start` select the mode and start recording with OBS hidden in the system tray. Existing visible OBS windows are hidden through the native Qt tray action; enable OBS’s system tray. Automatic hiding currently recognizes English Show/Hide labels. A repeated start preserves a running meeting; another mode's recording or any active stream, replay buffer, or virtual camera blocks a switch. `obs-meetings stop` stops only a recording in the named profile/collection and prints its path after file finalization. OBS stays running in the tray, ready for the next recording. `obs-meetings status` returns JSON. An OBS instance already open without its WebSocket server is preserved and reports a setup error.

On Omarchy, check existing bindings before adding these to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + SHIFT + R", "Start meeting recording", "obs-meetings start")
o.bind("SUPER + SHIFT + V", "Start camera recording", "obs-camera start")
o.rebind("SUPER + SHIFT + S", "Stop OBS recording", "obs-meetings stop --any-mode")
```

Then run `hyprctl reload` and `hyprctl configerrors`. Super+Shift+R is free in the tested defaults; Super+Shift+S replaces Google Maps only with the user’s permission. Use another free key if that replacement is unwanted. Each `.desktop` entry also has a mode-specific Stop action. The shared stop shortcut accepts only the two configured profile/collection pairs and refuses unrelated OBS recordings.

Before relying on a meeting: record identifiable microphone and system speech separately and overlapping, verify all three tracks with FFprobe and playback, inspect screen legibility and alignment, test a repeated launcher click, and test starting with OBS closed. Keep samples local. Transcribe after recording rather than saturating the same GPU while capturing. Long recording stability needs an hour-plus test on the destination; a short smoke test does not establish that. Meeting review and transcription remain in [meeting-review](https://github.com/awantoch/meeting-review).

## Camera-only Photo Booth

Select both the **Photo Booth** profile and scene collection; its scene is **Camera**. In **Video Capture Device** properties, choose the actual camera, 1920 × 1080 and 30 fps when supported, and a supported pixel format. Device IDs are intentionally blank in the template. On the tested M1 Pro the camera is `/dev/video1` (FaceTime HD Camera); `/dev/video0` is a decoder, not a webcam. OBS's V4L2 source needed the emulated **BGR3** format on that camera. Do not copy those device choices to another machine without checking it.

The camera source fills a 1920 × 1080 canvas without cropping or stretching. **Camera Microphone** uses the default input, monitoring off, routed only to track 1. Verify its actual meter and speech. No desktop audio or screen source is included. Output is **MKV**, software H.264/x264 veryfast at 2000 kbps CBR, High profile, two-second keyframes, and a single 48 kHz stereo AAC track at 128 kbps labeled **Camera microphone**. Files are named `Camera <date> <time>.mkv` under `~/Videos`. This is the Linux H.264 fallback for the Mac's hardware HEVC; don't promise identical quality or file sizes. Select a supported hardware encoder only after testing it.

**OBS Camera**, `obs-camera start`, or **Super+Shift+V** selects the camera mode and records in the tray. `obs-camera stop` stops only that mode. **Super+Shift+S** / `obs-meetings stop --any-mode` stops either configured mode. A repeated start preserves its own recording, and starting the other mode while recording refuses to switch. Stopping leaves OBS running. When Meeting Capture is installed and no other output is active, Camera stop switches back to it so V4L2 releases the webcam; this was verified with the device no longer open. Without Meeting Capture, the Photo Booth collection stays loaded and OBS can keep the camera active while idle.

Verification on 2026-11-11: actual FaceTime HD preview at 1080p30, camera-only recording with one microphone track, complete FFmpeg decode, cold-start Camera launcher, repeat-click preservation, cross-mode recording protection, shared stop, and webcam release after stopping. Test recording and frames stayed local. A short sample verifies setup, not long recording endurance.
