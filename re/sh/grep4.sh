#!/bin/bash
cd ~/mi-scale-re/apk
echo "== model o000000"; f=$(find out23 out24 out25 -path '*bt/model/o000000.java' | head -1); grep -n "compiled from\|return\|int \|public" $f | head -30
for m in o00O0 o00O000o o00O0O0O o00O0O0 o00O0OO o00O00O; do
  echo "== .$m( in UI/kvkit"
  grep -rn "\.$m(" out25 out24 | grep -v "scope/bt/device/" | head -5
done
