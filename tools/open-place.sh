#!/usr/bin/env bash
set -eu
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
# The standard file portal grants Vinegar access to this single project file.
place=${1:-"$root/LastCrossing.rbxl"}
gpu=()
if [ -n "${ROCINEMA_GPU:-}" ]; then
    gpu=("--env=DXVK_FILTER_DEVICE_NAME=$ROCINEMA_GPU")
fi
if [ "$#" -eq 2 ]; then
    exec flatpak run "${gpu[@]}" --file-forwarding --command=sh org.vinegarhq.Vinegar -c '
        set -eu
        test -r "$1" && test -r "$2"
        wine_path() {
            win_path=$(printf "%s" "$1" | sed "s,/,\\\\,g")
            printf "Z:%s" "$win_path"
        }
        exec vinegar --task RunScript --localPlaceFile "$(wine_path "$1")" \
            --runScriptFile "$(wine_path "$2")" --quitAfterExecution
    ' sh @@ "$place" @@ @@ "$2" @@
fi
exec flatpak run "${gpu[@]}" --file-forwarding --command=sh org.vinegarhq.Vinegar -c '
    set -eu
    test -r "$1"
    win_path=$(printf "%s" "$1" | sed "s,/,\\\\,g")
    exec vinegar --task EditFile --localPlaceFile "Z:$win_path"
' sh @@ "$place" @@
