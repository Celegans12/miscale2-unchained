#!/bin/bash
cd ~/mi-scale-re/apk/res_out/resources/res
grep -iE 'name="[^"]*(small|object|item_weigh|goods|thing|weigh_mode|scale_mode|weight_mode|unit_switch|lock|display)[^"]*"' values/strings.xml | grep -iE 'scale|weigh|weight|object|item|small' | head -30
echo "== zh"
grep -E '小物|物品|称物|称重模式|小重量|轻物|行李' values-zh-rCN/strings.xml | head -20
