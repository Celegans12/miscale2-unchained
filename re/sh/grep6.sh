#!/bin/bash
cd ~/mi-scale-re/apk
for f in dex/*.dex; do
  for s in OneFoot oneFoot one_foot single_leg SingleLeg OFMeasurement BalanceTest balance_test standOnOneFoot weight_one_foot; do
    c=$(grep -ac "$s" "$f"); [ "$c" != "0" ] && echo "$f: $s"
  done
done
unzip -l base.apk | grep -iE "one_?foot|single_?leg|balance" | head
