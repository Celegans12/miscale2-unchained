#!/bin/bash
set -e
W=~/mi-scale-re/apk; mkdir -p $W && cd $W
cp <project>/firmware/apk/bundle/base.apk .
rm -rf dex && unzip -oq base.apk 'classes*.dex' -d dex
ls dex | wc -l
for f in dex/*.dex; do
  for s in 00001542 00001543 0009af100700 weight_scale2 "MI SCALE2" 00002a2f MIBFS; do
    if grep -qa "$s" "$f"; then echo "$f: $s"; fi
  done
done
