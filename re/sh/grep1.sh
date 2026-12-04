#!/bin/bash
cd ~/mi-scale-re/apk
find out20 out23 out25 -path '*weight*' -name '*.java' | head -30
echo ---
grep -rn "0009af100700" out23/sources/com/xiaomi/hm/health/bt/model/OooOO0O.java out23/sources/com/xiaomi/hm/health/bt/profile/impl/OooOOOO.java | head -20
echo ---
grep -rln "2a2f\|0x2A2F\|10799\|UUID_CHARACTERISTIC_WEIGHT\|WeightScale\|weightscale" out23 out25 | head -20
