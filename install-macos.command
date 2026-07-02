#!/bin/bash
# ============================================================
#  Banyo — macOS installer
#  Copies Banyo.dctl into DaVinci Resolve's LUT directory.
#  Checks the user-level folder first, then the system-level
#  folder (some Resolve installs only use /Library).
# ============================================================
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"

USER_LUT="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
SYSTEM_LUT="/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"

TARGET=""
if [ -d "$USER_LUT" ]; then
    TARGET="$USER_LUT"
elif [ -d "$SYSTEM_LUT" ]; then
    TARGET="$SYSTEM_LUT"
else
    echo "[!] Resolve LUT klasoru bulunamadi. Bakilan yerler:"
    echo "    $USER_LUT"
    echo "    $SYSTEM_LUT"
    echo "    DaVinci Resolve kurulu mu?"
    read -n 1 -s -r -p "Kapatmak icin bir tusa basin..."
    exit 1
fi

if cp -f "$DIR/Banyo.dctl" "$TARGET/Banyo.dctl" 2>/dev/null; then
    :
else
    echo "[i] $TARGET yazma izni istiyor; parola sorulabilir..."
    sudo cp -f "$DIR/Banyo.dctl" "$TARGET/Banyo.dctl"
fi

echo "[OK] Banyo.dctl yuklendi:"
echo "     $TARGET/Banyo.dctl"
echo ""
echo "Resolve acizsa: Color sayfasi > node'a sag tik > LUTs > Refresh"
read -n 1 -s -r -p "Kapatmak icin bir tusa basin..."
