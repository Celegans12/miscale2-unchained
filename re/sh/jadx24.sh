#!/bin/bash
cd ~/mi-scale-re/apk
[ -d out24 ] || ~/ota-tools/jadx/bin/jadx -q -j 4 --no-res --show-bad-code -d out24 dex/classes24.dex > jadx24.log 2>&1
files=$(grep -rlE "import com\.xiaomi\.hm\.health\.bt\.profile\.weight\.(OooOOO0|Oooo000|OooOOOO);" out23 out24 out25)
echo "$files"
echo ===
for f in $files; do grep -nE "\.(o000ooO|o000oo0O|o000oo0o|o000ooOO|o000ooo0|o000o00|o000O)\(|OooOOO0\b.*\(" $f | head -12 | sed "s|^|$f: |"; done
