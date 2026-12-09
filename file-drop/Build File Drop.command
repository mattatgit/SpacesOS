#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/app"
if [[ "$(uname -s)" != Darwin ]]; then
  echo "Run this file on the Mac."
  exit 1
fi
if ! xcodebuild -version >/dev/null 2>&1; then
  echo "Install and open Xcode, then run this file again."
  exit 1
fi
if ! command -v pod >/dev/null; then
  echo "Install CocoaPods (brew install cocoapods), then run this file again."
  exit 1
fi
if ! command -v rustup >/dev/null; then
  echo "Install rustup for the LocalSend native dependencies, then run this file again."
  exit 1
fi
# The universal app builds rhttp for both Mac architectures with the project's
# pinned compiler, independently of the user's default Rust toolchain.
rustup toolchain install 1.84.1 --profile minimal --target aarch64-apple-darwin,x86_64-apple-darwin
flutter_dir="${RUNNER_TEMP:-$HOME/Library/Caches/FileDrop}/flutter-3.29.3"
if [[ ! -x "$flutter_dir/bin/flutter" ]]; then
  mkdir -p "$(dirname "$flutter_dir")"
  git clone --depth 1 --branch 3.29.3 https://github.com/flutter/flutter.git "$flutter_dir"
fi
"$flutter_dir/bin/flutter" config --no-analytics
"$flutter_dir/bin/flutter" pub get
"$flutter_dir/bin/flutter" build macos --release
app='build/macos/Build/Products/Release/File Drop.app'
codesign --verify --deep --strict "$app"
if [[ "${CI:-}" != true ]]; then open "$app"; fi
