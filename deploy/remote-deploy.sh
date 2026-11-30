#!/usr/bin/env bash
# Runs on the server: replaces the site with a new version. The new version is unpacked next to the live one;
# the live site is only touched in the final folder swap, so nobody sees a half-copied site.
#
# Layout under DEPLOY_PATH (the web server's document root for the ride is app/):
#   app/   the live site, replaced on every deployment
#
# Usage: remote-deploy.sh <deploy_path> <release_name> <archive>
# A relative deploy_path is taken from the SSH user's home directory.
set -euo pipefail

deploy_path="${1:?deploy path}"
release="${2:?release name}"
archive="${3:?release archive}"

mkdir -p "$deploy_path"
deploy_path="$(cd "$deploy_path" && pwd -P)"
live="$deploy_path/app"
next="$deploy_path/app.new"
old="$deploy_path/app.old"

echo "→ Unpacking $release"
rm -rf "$next" "$old"
mkdir "$next"
tar -xzf "$archive" -C "$next"
rm -f "$archive"
[ -f "$next/index.html" ] || { echo "::error::the release has no index.html" >&2; exit 1; }

echo "→ Switching to $release"
if [ -d "$live" ]; then mv "$live" "$old"; fi
mv "$next" "$live"
rm -rf "$old"

echo "✓ Deployed $release"
