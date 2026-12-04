#!/bin/bash
cd ~/mi-scale-re/apk
for f in dex/*.dex; do
  for s in "profile/weight/OooOOO0;" "profile/weight/Oooo000;" "profile/weight/OooOOOO;" "OFMeasurement" "Sandglass" "WeightUnit" "weight_unit"; do
    c=$(grep -ac "$s" "$f"); [ "$c" != "0" ] && echo "$f: $s"
  done
done
