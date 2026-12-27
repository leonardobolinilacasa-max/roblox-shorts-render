#!/bin/bash
# Render on GitHub Actions (20 runners in parallel) and download the frames.
# Usage: ./gh_render.sh [project=snail] [shots=all] [samples=12] [pct=100] [chunk=30]
set -e
cd "$(dirname "$0")"
P=${1:-snail}; S=${2:-all}; SM=${3:-12}; PCT=${4:-100}; CH=${5:-30}
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
git push -q origin HEAD 2>/dev/null || true
gh workflow run render.yml -R "$REPO" -f project="$P" -f shots="$S" -f samples="$SM" -f pct="$PCT" -f chunk="$CH"
sleep 8
RUN=$(gh run list -R "$REPO" -w render.yml -L 1 --json databaseId -q '.[0].databaseId')
echo "run $RUN  https://github.com/$REPO/actions/runs/$RUN"
gh run watch "$RUN" -R "$REPO" --interval 60 > /dev/null || true
tmp=$(mktemp -d)
gh run download "$RUN" -R "$REPO" -D "$tmp"
mkdir -p "$P/shots"
for d in "$tmp"/shot-*; do cp -R "$d"/. "$P/shots/"; done
rm -rf "$tmp"
gh run view "$RUN" -R "$REPO" --json conclusion,jobs -q '"result: " + .conclusion + "  failed: " + ([.jobs[] | select(.conclusion=="failure") | .name] | join(", "))'
