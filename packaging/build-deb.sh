#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')}"
OUT_DIR="${2:-$ROOT_DIR/dist}"

WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

PKG_ROOT="$WORK_DIR/nowtor_${VERSION}_all"
mkdir -p "$PKG_ROOT/DEBIAN" \
         "$PKG_ROOT/usr/lib/python3/dist-packages" \
         "$PKG_ROOT/usr/bin" \
         "$PKG_ROOT/usr/share/applications"

python3 -m pip download --no-deps --dest "$WORK_DIR/wheels" "transparent-tor-proxy>=0.5.2"
python3 -m pip wheel --no-deps --no-build-isolation --wheel-dir "$WORK_DIR/wheels" "$ROOT_DIR"

for whl in "$WORK_DIR/wheels"/*.whl; do
  python3 -m installer --destdir "$PKG_ROOT" --prefix /usr "$whl"
done

# Move installed site-packages to Debian's dist-packages if installer placed them in site-packages
for sp in "$PKG_ROOT"/usr/lib/python*/site-packages; do
  if [ -d "$sp" ]; then
    cp -a "$sp"/. "$PKG_ROOT/usr/lib/python3/dist-packages/"
    rm -rf "$(dirname "$sp")"
  fi
done

install -Dm644 "$ROOT_DIR/packaging/nowtor.desktop" "$PKG_ROOT/usr/share/applications/io.github.nowtor.App.desktop"
install -Dm644 "$ROOT_DIR/src/nowtor/assets/nowtor.png" "$PKG_ROOT/usr/share/icons/hicolor/256x256/apps/nowtor.png"

cat > "$PKG_ROOT/DEBIAN/control" <<EOF
Package: nowtor
Version: ${VERSION}
Section: net
Priority: optional
Architecture: all
Maintainer: InledGroup <https://github.com/InledGroup>
Depends: python3 (>= 3.12), python3-gi, gir1.2-gtk-4.0, python3-typer, python3-rich, python3-stem, tor, nftables, pkexec
Description: Simple GTK4 toggle app for Transparent Tor Proxy (TTP)
 NowTor provides a single large button in GTK4 to start and stop
 Transparent Tor Proxy (TTP) and view its current status.
EOF

mkdir -p "$OUT_DIR"
dpkg-deb --build --root-owner-group "$PKG_ROOT" "$OUT_DIR/nowtor_${VERSION}_all.deb"
