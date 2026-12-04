#!/bin/bash
W=~/mi-scale-re/apk; cd $W
for n in 20 23 25; do
  ~/ota-tools/jadx/bin/jadx -q -j 4 --no-res --show-bad-code -d out$n dex/classes$n.dex > jadx$n.log 2>&1
  echo "classes$n: $(find out$n -name '*.java' | wc -l) java files, errors: $(grep -c ERROR jadx$n.log)"
done
grep -rlE "0009af100700|weight_scale2|MIBFS|00001542|1542" out20 out23 out25 | head -40
