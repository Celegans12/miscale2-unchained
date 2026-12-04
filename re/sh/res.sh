#!/bin/bash
cd ~/mi-scale-re/apk
if [ ! -d res_out ]; then
  ~/ota-tools/jadx/bin/jadx -q --no-src -d res_out base.apk > res.log 2>&1
fi
S=res_out/resources/res/values/strings.xml
ls -la $S res_out/resources/res/values-zh-rCN/strings.xml 2>/dev/null
grep -iE 'small (object|item|thing)|small_thing|smallthing|light object|baby|pet|luggage|hourglass|sandglass|one.?foot|balance' $S | head -40
