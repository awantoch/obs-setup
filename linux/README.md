# Meeting Capture on Linux

This Linux port sets up the Meeting Capture mode only; the macOS installer and Camera mode are unchanged. It uses OBS, PipeWire/its PulseAudio compatibility server, and a maintained Python WebSocket client. On Omarchy:

```bash
omarchy pkg add obs-studio python-websocket-client python-dbus
python linux/setup.py --stage /tmp/obs-meetings-check
# Inspect the staged files. Quit OBS while idle before the real installation.
python linux/setup.py
```

The installer preserves unrelated profiles and scenes, backs up replaced files under `~/.local/state/obs-meetings/backups`, and preserves existing WebSocket settings. A fresh installation enables authenticated WebSocket control with a locally generated password. For an existing installation enable it in OBS → Tools → WebSocket Server Settings; the launcher reads that local configuration. Never commit it. The client connects to 127.0.0.1; OBS controls the server's listening interfaces.

Open OBS and select both the **Meeting Capture** profile and collection. In the **Screen** source properties, click **Open Selector**, choose the intended output, and confirm the preview. Portal restore behavior depends on the compositor; a fresh permission prompt may require another selection after restart. Fit the screen to the canvas. Match the canvas to the chosen output, retain its aspect ratio, and use even output dimensions at most 2560 pixels wide without upscaling. Templates use 3456 × 2234 → 2560 × 1654 as an example, at 30 fps.

**Your Microphone** captures the default input, with tracks 1 and 2 enabled. **System Audio** captures the default output monitor, with tracks 1 and 3 enabled. Monitoring is off. Verify the real devices and meters; don't add another copy of either source. Audio is 48 kHz stereo, 192 kbps AAC per track, with the [same labels and stream contract](../docs/capture-settings.md) as macOS. Output is Hybrid MP4 under `~/Videos/Meetings`. The template uses software x264, CBR 6000 kbps, veryfast, High profile, and two-second keyframes; select hardware H.264 only when OBS actually offers a working encoder. The two-GiB disk-space guard is included.

The application menu entry **OBS Meetings** and `obs-meetings start` select the mode and start recording with OBS hidden in the system tray. Existing visible OBS windows are hidden through the native Qt tray action; enable OBS’s system tray. Automatic hiding currently recognizes English Show/Hide labels. A repeated start preserves a running meeting; another mode's recording or any active stream, replay buffer, or virtual camera blocks a switch. `obs-meetings stop` stops only a recording in the named profile/collection and prints its path after file finalization. It then asks OBS to quit normally, preserving the app when any other recording, stream, replay buffer, or virtual camera is active. `obs-meetings status` returns JSON. An OBS instance already open without its WebSocket server is preserved and reports a setup error.

On Omarchy, check existing bindings before adding these to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + SHIFT + R", "Start meeting recording", "obs-meetings start")
o.rebind("SUPER + SHIFT + S", "Stop meeting recording", "obs-meetings stop")
```

Then run `hyprctl reload` and `hyprctl configerrors`. Super+Shift+R is free in the tested defaults; Super+Shift+S replaces Google Maps only with the user’s permission. Use another free key if that replacement is unwanted. The `.desktop` entry also has a Stop action.

Before relying on a meeting: record identifiable microphone and system speech separately and overlapping, verify all three tracks with FFprobe and playback, inspect screen legibility and alignment, test a repeated launcher click, and test starting with OBS closed. Keep samples local. Transcribe after recording rather than saturating the same GPU while capturing. Long recording stability needs an hour-plus test on the destination; a short smoke test does not establish that. Meeting review and transcription remain in [meeting-review](https://github.com/awantoch/meeting-review).
