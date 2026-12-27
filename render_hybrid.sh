#!/bin/bash
# Render one short with this Mac and GitHub Actions at the same time, then gather all frames in <project>/shots/.
# The Mac takes the first shots (~1/3 of the frames), GitHub's 20 runners take the rest.
# Usage: ./render_hybrid.sh [project=snail] [samples=12] [mac_share=0.33]
set -e
cd "$(dirname "$0")"
P=${1:-snail}; SM=${2:-12}; SHARE=${3:-0.33}
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
read LOCAL REMOTE < <(python3 - "$P" "$SHARE" <<'PY'
import json, sys
tl = json.load(open(sys.argv[1] + '/timeline.json')); share = float(sys.argv[2])
ns = []
for i in range(1, len(tl) + 1):
    s = tl[i - 1]; gap = (tl[i]['start'] - s['end']) if i < len(tl) else 0.5
    ns.append(max(2, int(round((s['end'] - s['start'] + gap) * 30))))
tot, acc, k = sum(ns), 0, 0
while k < len(ns) - 1 and acc + ns[k] <= tot * share: acc += ns[k]; k += 1
print(f"1-{k}", f"{k + 1}-{len(ns)}")
PY
)
echo "Mac: shots $LOCAL   GitHub: shots $REMOTE"
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
git push -q origin HEAD 2>/dev/null || true
gh workflow run render.yml -R "$REPO" -f project="$P" -f shots="$REMOTE" -f samples="$SM" -f chunk=30
sleep 8
RUN=$(gh run list -R "$REPO" -w render.yml -L 1 --json databaseId -q '.[0].databaseId')
echo "GitHub run: https://github.com/$REPO/actions/runs/$RUN"
# Mac part; caffeinate keeps the Mac from idle-sleeping while Blender runs
SN_SAMPLES=$SM caffeinate -i "$BLENDER" -b -P "$P/engine.py" -- "$LOCAL" force > "$P/render_mac.log" 2>&1
echo "Mac part done: $(grep -c 'done shot' "$P/render_mac.log") shots"
gh run watch "$RUN" -R "$REPO" --interval 60 > /dev/null || true
tmp=$(mktemp -d); gh run download "$RUN" -R "$REPO" -D "$tmp"
mkdir -p "$P/shots"; for d in "$tmp"/shot-*; do cp -R "$d"/. "$P/shots/"; done; rm -rf "$tmp"
gh run view "$RUN" -R "$REPO" --json conclusion,jobs -q '"GitHub: " + .conclusion + "  failed: " + ([.jobs[] | select(.conclusion=="failure") | .name] | join(", "))'
