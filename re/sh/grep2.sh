#!/bin/bash
cd ~/mi-scale-re/apk
for m in o000ooO o000oo0O o000oo0o o000ooOO o000ooo0; do
  echo "== .$m( callers"
  grep -rn "\.$m(" out20 out23 out25 | grep -v "profile/weight/OooOOO0.java" | head -6
done
echo "== OFMeasurement"; cat out23/sources/com/xiaomi/hm/health/bt/profile/weight/OooOO0.java | sed -n 1,44p
