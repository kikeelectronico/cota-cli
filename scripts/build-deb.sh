#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$PROJECT_DIR/build"
DIST_DIR="$PROJECT_DIR/dist"
PACKAGE_ROOT="$BUILD_DIR/debroot"
PYINSTALLER_DIR="$BUILD_DIR/pyinstaller"
PYTHON="${PYTHON:-python3}"
PACKAGE_NAME="cota-cli"
VERSION="${VERSION:-0.1.0}"

if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "Error: dpkg-deb is not installed." >&2
    exit 1
fi

if ! "$PYTHON" -c 'import PyInstaller' >/dev/null 2>&1; then
    echo "Error: PyInstaller is not installed for $PYTHON." >&2
    echo "Install it with: $PYTHON -m pip install -r requirements.txt pyinstaller" >&2
    exit 1
fi

ARCH="$(dpkg --print-architecture 2>/dev/null || true)"
if [[ -z "$ARCH" ]]; then
    echo "Error: could not determine the Debian architecture." >&2
    exit 1
fi

DEB_PATH="$DIST_DIR/${PACKAGE_NAME}_${VERSION}_${ARCH}.deb"

cd "$PROJECT_DIR"
mkdir -p "$BUILD_DIR" "$DIST_DIR"
rm -rf "$PYINSTALLER_DIR" "$PACKAGE_ROOT" "$DIST_DIR/cota" "$DEB_PATH"

echo "Building executable..."
"$PYTHON" -m PyInstaller \
    --clean \
    --noconfirm \
    --onefile \
    --name cota \
    --distpath "$DIST_DIR" \
    --workpath "$PYINSTALLER_DIR" \
    --specpath "$PYINSTALLER_DIR" \
    --paths "$PROJECT_DIR" \
    --collect-submodules keyring.backends \
    --collect-submodules shellingham \
    main.py

echo "Building Debian package..."
install -Dm755 "$DIST_DIR/cota" "$PACKAGE_ROOT/usr/bin/cota"
install -d "$PACKAGE_ROOT/DEBIAN"
printf '%s\n' \
    "Package: $PACKAGE_NAME" \
    "Version: $VERSION" \
    "Section: utils" \
    "Priority: optional" \
    "Architecture: $ARCH" \
    "Maintainer: Cota Team" \
    "Description: Command-line interface for Cota" \
    > "$PACKAGE_ROOT/DEBIAN/control"

dpkg-deb --build --root-owner-group "$PACKAGE_ROOT" "$DEB_PATH" >/dev/null

echo "Package created: $DEB_PATH"
