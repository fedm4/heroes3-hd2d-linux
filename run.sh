#!/bin/bash
# Starts Heroes III HotA + HD Mod + HD-2D with Proton through umu-run.
# WINEDLLOVERRIDES=ddraw=n,b is required: without it Wine uses its own ddraw.dll and the mod never loads.
#
# Set these to match your install:
export WINEPREFIX="${WINEPREFIX:-$HOME/Games/heroes3/pfx}"
export PROTONPATH="${PROTONPATH:-$HOME/.steam/steam/steamapps/common/Proton 11.0}"
GAME_DIR="${GAME_DIR:-$WINEPREFIX/drive_c/Games/HoMM3}"

export GAMEID=umu-heroes3 STORE=none
export WINEDLLOVERRIDES="ddraw=n,b"
cd "$GAME_DIR" || exit 1
exec umu-run "h3hota HD.exe" "$@"
