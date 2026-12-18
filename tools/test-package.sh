#!/bin/bash
# The plugin zip must hold only what git tracks. Plants private-looking files in the
# working copy, builds, and fails if any of them is in the zip.
set -e
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
PLANTED=(places.json places.json.bak places.json.part leak-sentinel.txt photos/up-sentinel.png
         plugin/places.json plugin/leak-sentinel.txt tools/matrix-build/leak-sentinel.txt)
cleanup() { for f in "${PLANTED[@]}"; do rm -f "$f"; done; rmdir photos 2>/dev/null || true; }
trap cleanup EXIT
mkdir -p photos
for f in "${PLANTED[@]}"; do : > "$f"; done
./tools/build-volumio-plugin.sh >/dev/null 2>&1
LISTING="$(unzip -Z1 dist/vinyltron.zip)"
if echo "$LISTING" | grep -E 'places\.json|sentinel'; then
  echo "FAIL: untracked files are in the zip"; exit 1
fi
for needed in photo_book.py places.py globe.py index.js photo-manager.html assets/globe/gazetteer.json; do
  echo "$LISTING" | grep -q "$needed" || { echo "FAIL: $needed is missing from the zip"; exit 1; }
done
echo "package ok: $(echo "$LISTING" | wc -l | tr -d ' ') files, no untracked files"
