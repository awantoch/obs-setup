#!/bin/bash
set -euo pipefail
repo_dir="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$repo_dir/.build"
for arch in arm64 x86_64; do
  xcrun swiftc -parse-as-library -O -target "$arch-apple-macosx13.0" \
    "$repo_dir/launchers/Launcher.swift" -o "$repo_dir/.build/OBSModeLauncher-$arch"
done
lipo -create "$repo_dir/.build/OBSModeLauncher-arm64" \
  "$repo_dir/.build/OBSModeLauncher-x86_64" -output "$repo_dir/launchers/OBSModeLauncher"
codesign --force --sign - "$repo_dir/launchers/OBSModeLauncher"
lipo -archs "$repo_dir/launchers/OBSModeLauncher"
xcrun vtool -show-build "$repo_dir/launchers/OBSModeLauncher"
