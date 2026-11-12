# OBS Setup agent instructions

This repository owns OBS capture settings and both Dock launchers. Meeting transcription belongs to the separate [meeting-review](https://github.com/awantoch/meeting-review) repository; do not copy capture assets into that skill.

For setup or migration on another Mac, follow [docs/agent-setup.md](docs/agent-setup.md). Setup is incomplete until the destination's devices, permissions, output paths, and sample recordings are checked. The installer prepares settings and apps; it cannot choose physical devices or grant macOS permissions.

For Linux Meeting Capture or Photo Booth setup, follow `linux/README.md`; use `python linux/setup.py --stage <unused-directory>` to inspect the install before applying it. Linux changes stay under `linux/` and must preserve the macOS installer and templates. Use `--mode camera` to add camera capture without replacing an existing meeting setup; stage and test the requested modes.

Preserve active recordings and unrelated OBS modes. Do not quit a running OBS session with active outputs to perform installation. If it is active, complete independent preparation and wait for the user to finish it. Never commit OBS credentials, account/service configuration, recordings, or unsanitized exports.

The binary in `launchers/OBSModeLauncher` is shared by both apps. Rebuild it with `scripts/build-launcher.sh` after changing Swift source; verify architecture/deployment targets and signatures. Validate installer changes with `setup.sh --stage` in an unused directory and inspect the resulting paths, profiles, scene JSON, backup behavior, and app signatures before installing live.
