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
rm -rf "$STAGE_DIR" "$ZIP_PATH" "$DIST_DIR"/*.list
mkdir -p "$STAGE_DIR/vinyltron" "$DIST_DIR"

# Only files git tracks are packaged, so an untracked places.json, photo folder, backup or
# export in the working copy can never end up in the zip. Without git, everything is copied.
IN_GIT=false
git -C "$ROOT_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1 && IN_GIT=true

# tracked_list DIR OUT: the tracked files below DIR (relative to it) that still exist.
tracked_list() {
  : > "$2"
  while IFS= read -r -d '' tracked; do
    [ -e "$1/$tracked" ] && printf '%s\0' "$tracked" >> "$2"
  done < <(git -C "$1" ls-files -z)
}

echo "Copying plugin files..."
PLUGIN_FILTER=()
if [ "$IN_GIT" = true ]; then
  tracked_list "$PLUGIN_DIR" "$DIST_DIR/plugin-files.list"
  PLUGIN_FILTER=(--files-from="$DIST_DIR/plugin-files.list" --from0)
fi
rsync -av "${PLUGIN_FILTER[@]}" \
  --exclude='node_modules' \
  "$PLUGIN_DIR"/ "$STAGE_DIR"/

echo "Copying daemon runtime..."
FILE_LIST="$DIST_DIR/tracked-files.list"
SOURCE_FILTER=()
if [ "$IN_GIT" = true ]; then
  : > "$FILE_LIST"
  while IFS= read -r -d '' tracked; do
    # The same exclusions as below: rsync does not apply directory excludes to a file list.
    case "$tracked" in
      .git/*|.claude/*|docs/*|rpi-rgb-led-matrix/*|plugin/*|tools/*|dist/*) continue ;;
      .env|.env.*|.gitignore|.DS_Store|*/.DS_Store|*.pyc|*/__pycache__/*|*.md) continue ;;
      deploy.sh|dev-install-plugin.sh|install.sh|test_matrix.py|vinyltron.service) continue ;;
    esac
    [ -e "$ROOT_DIR/$tracked" ] && printf '%s\0' "$tracked" >> "$FILE_LIST"
  done < <(git -C "$ROOT_DIR" ls-files -z)
  SOURCE_FILTER=(--files-from="$FILE_LIST" --from0)
fi
rsync -av "${SOURCE_FILTER[@]}" \
  --exclude='.git/' \
  --exclude='.claude/' \
  --exclude='.env' \
  --exclude='.env.*' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.DS_Store' \
  --exclude='.gitignore' \
  --exclude='docs/' \
  --exclude='rpi-rgb-led-matrix/' \
  --exclude='deploy.sh' \
  --exclude='dev-install-plugin.sh' \
  --exclude='install.sh' \
  --exclude='plugin/' \
  --exclude='tools/' \
  --exclude='dist/' \
  --exclude='*.md' \
  --exclude='test_matrix.py' \
  --exclude='vinyltron.service' \
  "$ROOT_DIR"/ "$STAGE_DIR/vinyltron"/

echo "Copying matrix build helpers..."
MATRIX_FILTER=()
if [ "$IN_GIT" = true ]; then
  tracked_list "$ROOT_DIR/tools/matrix-build" "$DIST_DIR/matrix-files.list"
  MATRIX_FILTER=(--files-from="$DIST_DIR/matrix-files.list" --from0)
fi
rsync -av "${MATRIX_FILTER[@]}" "$ROOT_DIR/tools/matrix-build/" "$STAGE_DIR/vinyltron/matrix-build/"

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
