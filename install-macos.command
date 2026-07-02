#!/bin/bash
# ============================================================
#  Banyo — macOS installer
#  Copies Banyo.dctl into DaVinci Resolve's LUT directory.
# ============================================================
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"

if [ ! -d "$TARGET" ]; then
    echo "[!] Resolve LUT klasoru bulunamadi:"
    echo "    $TARGET"
    echo "    DaVinci Resolve kurulu mu?"
    read -n 1 -s -r -p "Kapatmak icin bir tusa basin..."
    exit 1
fi

cp -f "$DIR/Banyo.dctl" "$TARGET/Banyo.dctl"

echo "[OK] Banyo.dctl yuklendi:"
echo "     $TARGET/Banyo.dctl"
echo ""
echo "Resolve acizsa: Color sayfasi > node'a sag tik > LUTs > Refresh"
read -n 1 -s -r -p "Kapatmak icin bir tusa basin..."
