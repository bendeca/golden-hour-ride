#!/usr/bin/env bash
# Builds the release archive that is copied to the server: the page, its .htaccess and assets/.
# Left out: tools/ (course builders), assets/textures.js (21 MB, only for opening the page straight from disk).
#
# Usage: deploy/package.sh <output.tar.gz>
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
out="$(realpath -m "${1:?usage: package.sh <output.tar.gz>}")"

stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT

cp "$root/index.html" "$root/.htaccess" "$stage/"
tar -C "$root" --exclude=./assets/textures.js -cf - ./assets | tar -C "$stage" -xf -
git -C "$root" rev-parse HEAD > "$stage/REVISION" 2>/dev/null || true

tar -C "$stage" -czf "$out" .
echo "Packaged $(du -h "$out" | cut -f1) → $out"
