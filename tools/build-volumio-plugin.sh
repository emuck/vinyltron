#!/bin/bash
# Build a Volumio-compatible Vinyltron plugin zip.
# The zip root contains plugin files; the Python daemon is bundled in ./vinyltron/.
# Usage: ./tools/build-volumio-plugin.sh [--with-node-modules]

set -e

WITH_NODE_MODULES=false
if [ "${1:-}" = "--with-node-modules" ]; then
  WITH_NODE_MODULES=true
fi

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLUGIN_DIR="$ROOT_DIR/plugin"
DIST_DIR="$ROOT_DIR/dist"
STAGE_DIR="$DIST_DIR/vinyltron-plugin"
ZIP_PATH="$DIST_DIR/vinyltron.zip"

echo "Building Vinyltron plugin package..."

# Only files git tracks are packaged, so an untracked places.json, photo folder, backup or
# export in the working copy can never end up in the zip. A copy without git cannot say what
# is private, so the build refuses to run there.
if ! git -C "$ROOT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "ERROR: build from a git checkout; the package holds only files git tracks." >&2
  exit 1
fi

rm -rf "$STAGE_DIR" "$ZIP_PATH" "$DIST_DIR"/*.list
mkdir -p "$STAGE_DIR/vinyltron" "$DIST_DIR"

# tracked_list DIR OUT: the tracked files below DIR (relative to it) that still exist.
tracked_list() {
  : > "$2"
  while IFS= read -r -d '' tracked; do
    [ -e "$1/$tracked" ] && printf '%s\0' "$tracked" >> "$2"
  done < <(git -C "$1" ls-files -z)
}

echo "Copying plugin files..."
tracked_list "$PLUGIN_DIR" "$DIST_DIR/plugin-files.list"
rsync -av --files-from="$DIST_DIR/plugin-files.list" --from0 \
  "$PLUGIN_DIR"/ "$STAGE_DIR"/

echo "Copying daemon runtime..."
# The daemon's own files: everything tracked at the top level except docs, tools, the plugin
# itself, the project web page, CI configuration and development scripts.
FILE_LIST="$DIST_DIR/tracked-files.list"
: > "$FILE_LIST"
while IFS= read -r -d '' tracked; do
  case "$tracked" in
    .github/*|.claude/*|docs/*|rpi-rgb-led-matrix/*|plugin/*|tools/*|dist/*) continue ;;
    THIRD-PARTY-NOTICES.md) ;;  # ships with the package, with the license texts
    .env|.env.*|.gitignore|.nojekyll|.DS_Store|*/.DS_Store|*.pyc|*/__pycache__/*|*.md) continue ;;
    index.html|deploy.sh|dev-install-plugin.sh|install.sh|test_matrix.py|vinyltron.service) continue ;;
  esac
  [ -e "$ROOT_DIR/$tracked" ] && printf '%s\0' "$tracked" >> "$FILE_LIST"
done < <(git -C "$ROOT_DIR" ls-files -z)
rsync -av --files-from="$FILE_LIST" --from0 "$ROOT_DIR"/ "$STAGE_DIR/vinyltron"/

echo "Copying matrix build helpers..."
tracked_list "$ROOT_DIR/tools/matrix-build" "$DIST_DIR/matrix-files.list"
rsync -av --files-from="$DIST_DIR/matrix-files.list" --from0 \
  "$ROOT_DIR/tools/matrix-build/" "$STAGE_DIR/vinyltron/matrix-build/"

cd "$STAGE_DIR"
if [ "$WITH_NODE_MODULES" = true ]; then
  echo "Installing Node dependencies into package..."
  npm install --production --silent
else
  echo "Skipping node_modules. Use --with-node-modules for a release-style package."
fi

echo "Creating $ZIP_PATH..."
zip -qr "$ZIP_PATH" .

echo "Done: $ZIP_PATH"
