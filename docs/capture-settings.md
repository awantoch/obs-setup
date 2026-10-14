# Capture settings

These templates come from the working setup inspected on 2026-10-14, using OBS 32.2.2 on an Apple Silicon Mac. Apply them when the user explicitly requests recorder setup or migration. Install OBS at `/Applications/OBS.app` from [OBS](https://obsproject.com/download) if needed. The native macOS Screen Capture source supports system audio on macOS 13 and later; no additional audio-routing driver is required for this setup.

### Profiles and scene collections

Use both a profile and a scene collection named **Meeting Capture**. Profiles hold output settings; scene collections hold sources and audio routing. The meeting launcher selects both, so matching names matter.

When migrating, use OBS's Profile export/import and Scene Collection export/import for Meeting Capture, rather than copying the entire OBS configuration directory. After import, select the destination Mac's display and microphone; set the output folder under that Mac's home directory. Display/device identifiers and absolute paths from the original Mac are not portable. The repository includes sanitized native profile files and scene collection JSON. `setup.sh` installs them with destination-specific recording and script paths; the files are templates until installed. Grant OBS screen/system-audio and microphone permissions in macOS Privacy & Security.

### Meeting sources and audio routing

In the Meeting Capture scene collection:

- Add a **macOS Screen Capture** source named **Screen + Meeting Audio**, capturing the chosen display and its audio. Fit it to the canvas, enable the cursor, and hide OBS from capture when that option is available.
- Select the intended microphone in Settings → Audio; the existing setup uses the built-in microphone and the mixer source name **Your Microphone**. An explicit microphone source is also acceptable if it replaces, rather than duplicates, the global microphone capture.
- Disable redundant desktop/microphone capture sources so the same signal is not recorded twice. Keep audio monitoring off unless intentionally needed. Confirm that playing meeting audio moves the system-source meter and speaking moves the microphone meter.
- In Advanced Audio Properties, route the microphone to tracks **1 and 2 only**, and Screen + Meeting Audio to tracks **1 and 3 only**. Enable recording tracks **1, 2, and 3** in Settings → Output → Recording.

Set these names in Settings → Output → Audio, with each enabled track at AAC 192 kbps:

| OBS track | Configured name | Content | Expected FFmpeg audio selector |
|---|---|---|---|
| 1 | Full meeting - microphone and system audio | Both sources | `0:a:0` |
| 2 | Your microphone | Microphone only | `0:a:1` |
| 3 | System audio - other participants | System sound, potentially several participants | `0:a:2` |

**File metadata:** tested Hybrid MP4 recordings preserve these descriptive names under `stream.tags.name`, while `handler_name` remains `OBS Audio Handler` and `title` can be absent. Include `name` in FFprobe queries; a query limited to `title` and `handler_name` misses the labels. The table is a known configuration convention, not a guarantee about every input. Inspect names, stream count, order, offsets, and short audio samples before extraction; fall back to verified indices if names are absent. Global stream indices count video too, whereas `0:a:N` selects only audio streams.

### Recording settings

Use Settings → Output in **Advanced** mode. The working meeting profile has:

| Setting | Meeting Capture |
|---|---|
| Recording format | Hybrid MP4 |
| Video encoder | Apple hardware H.264 / VideoToolbox |
| Rate control and bitrate | CBR, 6000 kbps |
| Keyframe interval / profile / B-frames | 2 seconds / High / enabled |
| Frame rate / downscale filter | 30 fps / Lanczos |
| Audio | 48 kHz stereo; three AAC tracks at 192 kbps each |
| Output folder | `~/Movies/Meetings` (choose the actual home-relative folder in OBS) |
| Filename formatting | `Meeting %CCYY-%MM-%DD %hh-%mm-%ss` |
| Start / stop recording hotkeys | Control-Option-Command-R / Control-Option-Command-S |

The original display uses a **3456 × 2234** canvas and **2560 × 1654** output. On another display, match its aspect ratio and choose an output resolution that retains readable slide/UI text; do not copy these dimensions blindly. These settings use roughly 3 GB per hour, with variation from container overhead and actual encoding.

## Photo Booth camera capture

The Photo Booth profile records 1920 × 1080 at 30 fps with Apple hardware HEVC, CBR 2000 kbps, a two-second keyframe interval, Main profile, B-frames, and one 128 kbps AAC track at 48 kHz. It saves MKV files under the destination user's Movies folder. The scene collection is also named Photo Booth; its active scene is Camera. Select the destination camera and microphone before use. A disabled legacy Display Capture source is retained from the original collection.

## Portability and disk-space guard

The templates remove panel cookies and original recording paths, display UUID, and camera device ID/name. The microphone defaults to the destination's default input. Source UUIDs remain because scene items use them as internal references. Profile names, audio routing, encoder settings, and useful hotkeys are retained. No streaming accounts, service credentials, or WebSocket server configuration are included.

Both collections load `recording-space-guard.lua` from the destination's OBS scripts folder, retaining the existing two-GiB free-space reserve. It checks approximately every two seconds and requests a clean stop below the reserve; this is a best-effort guard, not a guarantee against abrupt disk exhaustion. Check Tools → Scripts on the destination Mac to confirm it loaded.
