#!/usr/bin/env bash
set -euo pipefail
# Arguments: unmodified Karukan checkout, empty output directory.
scripts=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$2"
out=$(cd "$2" && pwd)
cd "$1"
test "$(uname -sm)" = 'Darwin arm64'
git diff --quiet HEAD
sha=$(git rev-parse HEAD)
target=aarch64-apple-darwin
name=karukan-server-macos-arm64
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
pkg="$stage/$name"
mkdir -p "$pkg/bin"
export MACOSX_DEPLOYMENT_TARGET=14.0
version=$(python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml","rb"))["workspace"]["package"]["version"])')
export KARUKAN_VERSION="$version+g${sha:0:7}"
# ggml's Metal objects use availability checks from Apple's compiler runtime.
compiler_rt="$(xcrun clang -print-resource-dir)/lib/darwin/libclang_rt.osx.a"
cargo rustc --locked --release --target "$target" -p karukan-im --bin karukan-imserver \
  --message-format=json-render-diagnostics -- -C "link-arg=$compiler_rt" > "$stage/build.jsonl"
cp "target/$target/release/karukan-imserver" "$pkg/bin/"
test "$("$pkg/bin/karukan-imserver" --version)" = "karukan-imserver $KARUKAN_VERSION"
python3 "$scripts/licenses.py" "$PWD" "$stage/build.jsonl" "$pkg/licenses"
cp "$scripts/../licenses/compiler-rt.txt" "$pkg/licenses/"
rust_sha=$(rustc -vV | sed -n 's/^commit-hash: //p')
mkdir -p "$pkg/licenses/rust"
for file in COPYRIGHT LICENSE-APACHE LICENSE-MIT; do
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/rust-lang/rust/contents/$file?ref=$rust_sha" > "$pkg/licenses/rust/$file"
done
cp "$scripts/smoke.py" "$pkg/"
{
  echo "upstream_sha=$sha"
  echo "karukan_version=$version"
  echo "binary_version=$KARUKAN_VERSION"
  echo "architecture=arm64"
  echo "target=$target"
  echo "deployment_target=$MACOSX_DEPLOYMENT_TARGET"
  echo "macos=$(sw_vers -productVersion)"
  echo "sdk=$(xcrun --show-sdk-version)"
  echo "rustc=$(rustc -V)"
  echo "cargo=$(cargo -V)"
  echo "cmake=$(cmake --version | head -1)"
  echo "clang=$(clang --version | head -1)"
  echo "built_at=$(date -u +%FT%TZ)"
} > "$pkg/build-info.txt"
cp "$pkg/build-info.txt" "$out/"
COPYFILE_DISABLE=1 tar -czf "$out/$name.tar.gz" -C "$stage" "$name"
cd "$out"
shasum -a 256 "$name.tar.gz" > SHA256SUMS
