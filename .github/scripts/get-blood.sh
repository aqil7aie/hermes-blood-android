#!/bin/sh
set -eu
curl -fsSL -o blood.tar.gz https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-linux-x86_64.tar.gz
curl -fsSL -o SHA256SUMS.txt https://github.com/anomalyco/blood/releases/download/v0.0.28/SHA256SUMS.txt
grep blood-0.0.28-linux-x86_64.tar.gz SHA256SUMS.txt | sed 's| .*|  blood.tar.gz|' | sha256sum -c -
mkdir -p bloodc
tar -xzf blood.tar.gz -C bloodc
BLOOD=$(find "$PWD/bloodc" -type f -name blood | head -1)
test -n "$BLOOD"
chmod +x "$BLOOD"
echo "BLOOD=$BLOOD" >> "$GITHUB_ENV"
"$BLOOD" --version
free -h || true
nproc || true
