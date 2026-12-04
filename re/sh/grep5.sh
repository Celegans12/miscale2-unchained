#!/bin/bash
cd ~/mi-scale-re/apk
f=$(find out23 -path '*bt/model/o000000.java' | head -1); sed -n 1,35p $f
echo "== base profile history"
b=$(find out23 -path '*bt/profile/base/OooOO0O.java' | head -1); echo $b; wc -l $b
grep -n "new byte\[\]\|compiled from\|Oooo00o(\"BaseProfile\"\|OooOooO\|o000OOo\b" $b | head -60
