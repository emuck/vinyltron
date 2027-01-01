#!/bin/bash
# The plugin zip must hold only what git tracks. Works on a throwaway copy of the tracked
# files, plants private-looking files in it, builds, and fails if any of them is in the zip.
# Nothing in the real working copy is touched.
set -e
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COPY="$(mktemp -d)"
trap 'rm -rf "$COPY"' EXIT

git -C "$ROOT_DIR" ls-files -z | while IFS= read -r -d '' f; do
  [ -e "$ROOT_DIR/$f" ] && printf '%s\0' "$f"
done | rsync -a --from0 --files-from=- "$ROOT_DIR"/ "$COPY"/
git -C "$COPY" init -q
git -C "$COPY" add -A

mkdir -p "$COPY/photos"
for f in places.json places.json.bak places.json.part leak-sentinel.txt photos/up-sentinel.png \
         plugin/places.json plugin/leak-sentinel.txt tools/matrix-build/leak-sentinel.txt; do
  : > "$COPY/$f"
done

"$COPY/tools/build-volumio-plugin.sh" >/dev/null 2>&1
LISTING="$(unzip -Z1 "$COPY/dist/vinyltron.zip")"
if echo "$LISTING" | grep -E 'places\.json|sentinel|\.github|\.nojekyll|^vinyltron/index\.html'; then
  echo "FAIL: untracked or non-runtime files are in the zip"; exit 1
fi
for needed in ambient.py photo_book.py places.py globe.py index.js settings.js settings-page.json UIConfig.json photo-manager.html assets/globe/towns.tsv \
              THIRD-PARTY-NOTICES.md vinyltron/LICENSE Spleen-BSD-2-Clause.txt Tiny5-OFL.txt GPL-2.0.txt \
              prebuilt/rgbmatrix/core.cpython-311; do
  echo "$LISTING" | grep -q "$needed" || { echo "FAIL: $needed is missing from the zip"; exit 1; }
done
# The daemon and the plugin must name the same version.
DAEMON="$(unzip -p "$COPY/dist/vinyltron.zip" vinyltron/VERSION | tr -d '[:space:]')"
PLUGIN="$(unzip -p "$COPY/dist/vinyltron.zip" package.json | sed -n 's/^ *"version": *"\([^"]*\)".*/\1/p' | head -1)"
[ -n "$DAEMON" ] && [ "$DAEMON" = "$PLUGIN" ] || { echo "FAIL: VERSION is '$DAEMON', package.json says '$PLUGIN'"; exit 1; }
# The store reads volumio-plugin.json: same version, and the right checksum for each bundled binary.
python3 - "$COPY/dist/vinyltron.zip" "$DAEMON" <<'PY' || exit 1
import hashlib, json, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
manifest = json.loads(z.read('volumio-plugin.json'))
if manifest['version'] != sys.argv[2]:
    sys.exit("FAIL: volumio-plugin.json says '%s'" % manifest['version'])
listed = {b['path']: b['sha256']['armhf'] for b in manifest['system']['binaries']}
shipped = {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.endswith('.so')}
if listed != shipped:
    sys.exit('FAIL: the binaries in volumio-plugin.json do not match the package')
PY
echo "package ok: $(echo "$LISTING" | wc -l | tr -d ' ') files, no untracked files"
