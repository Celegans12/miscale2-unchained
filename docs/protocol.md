# BLE protocol

Service data in the advertisement, little-endian. Sources: openScale `MiScaleLib`/`BluetoothMiScale(2)` and the `xiaomi-ble` parser *[S, long-standing, unchanged as of 2026]*; checked against our own capture *[C]*.

## 0x181D, Mi Smart Scale 2 (our unit), 10 bytes
| Byte | Field |
|---|---|
| 0 | control: bit0 (0x01) lb, bit1 (0x02) always set on ours, bit3 cleared by the BLE chip, bit4 (0x10) jin, bit5 (0x20) **stable**, bit6 (0x40) **meaning unknown**: set on the 8.25 kg light-load reading, which was not stored in history; clear on all 72 stored records, including ones made with the clock unset (1970). So it's *not* "clock not set". **Likely meaning: the weight wasn't held stable for the couple of seconds needed to save it** (a momentary/live reading) *[user's observation 2026-12-04; fits the data: the 8.25 kg trace was a hand pressing, jumping 2–8 kg]*. Set by the weighing MCU, so not provable from the BLE firmware, bit7 (0x80) **weight removed** |
| 1-2 | weight u16: kg = /200, lb or jin = /100 |
| 3-4 | year u16 |
| 5..9 | month, day, hour, minute, second |

Example capture 2026-12-04, scale idle: `82 a005 b207 01 01 00 00 38` = removed, 1440/200 = 7.20 kg (last reading in memory), date 1970-01-01 00:00:56 (clock never set) *[C]*.

Live capture 2026-12-04 *[C]*: while loading, ctrl = `0x02` (bit1 always set on our unit, meaning unknown) and the weight climbs; final packet `62 7206 ...` = ctrl 0x62 = stable (0x20) + **0x40** + 0x02, 1650/200 = 8.25 kg. Idle/step-off packets have ctrl 0x82. Bit6 (0x40) came with the stable bit on the final reading; openScale calls it "date invalid" on the body model *[S]*, which fits the unset clock. The script only relies on 0x20/0x80.

## 0x181B, Body Composition Scale 2 (not our unit), 13 bytes
| Byte | Field |
|---|---|
| 0 | control0: bit0 lb, bit4 jin (unit; usually 0x02 = kg) |
| 1 | control1: bit1 (0x02) **impedance present**, bit5 **stable**, bit7 **removed** |
| 2-3 | year u16, then 4..8 month, day, h, m, s |
| 9-10 | impedance u16 (ohm) |
| 11-12 | weight u16 (same scaling) |
Implemented in `miscale.py` in case another scale shows up, but untested on hardware *[I]*.

## Final reading
The scale sends many packets while you stand on it; the value settles with the stable bit set. On step-off the removed bit is set and the last weight stays in the packet.

## GATT command map (from firmware V1.0.0.12, 2026-12-04)
Source: attribute tables at 0x1FA3C / 0x1FB0C and kernel message tables at 0x1FAC4, 0x1FB74, 0x1FD14, 0x1FD90 (see reverse-engineering.md). *[C]* = read in code; meanings marked *[I]* are inferred. **No pairing or authentication on any of these.**

### Service 0x181D (kernel task 0x4B)
| Char | Props | App message → handler | What a write does |
|---|---|---|---|
| 0x2A2B Current Time | read/write | 0x4B08 → `FUN_0001d896` | Stores the 10-byte time (`year u16, mon, day, h, m, s, wday, frac, reason`) *[C, tested 2026-12-04]* |
| 0x2A9E WS Feature | read | | `21000000` |
| 0x2A9D WS Measurement | indicate | | live weight indications while connected *[I]* |
| `00002a2f-0000-3512-2118-0009af100700` history | write/notify | 0x4B07 → `FUN_0001e35e`; 0x4B05 → stream next | see History below |

### History protocol (`…2a2f`) *[C code]*
- **Capacity: 2 flash rings × 50 records = 100 max.** Records are 10 bytes, written two per 20-byte slot. When a ring passes 49 records, the other ring is erased and reused, so the oldest 50 are dropped *[C: `history_store`, compare `0x31 < count`]*.
1. Enable notifications on the CCCD.
2. Write **`01 i0 i1 i2 i3`** (5 bytes; any 4-byte "user id", not checked). The scale reads its record counters from flash (0x27C00) and notifies **`01 <count u16 LE> i0 i1 i2 i3`**.
3. Write **`02`** (1 byte, must equal a stored byte, 0x02 per openScale *[S]*). The scale streams the records, **10 bytes each** (same layout as the 0x181D advert: ctrl, weight u16, year u16, mon, day, h, m, s), one or two per notification, from two flash ring areas ("handle1/handle2"). At the end it sends one byte (the counter) and flushes up to 5 RAM-buffered readings into flash.
4. **Ack = erase:** a 5-byte write that matches the stored ack pattern (`04 …` in openScale *[S]*) logs "app recv history data success" and resets the counters. **Don't send it** unless we want to clear the history.
- Streaming only counts down RAM copies; the counters are reloaded from flash on each `01`. **Confirmed 2026-12-04:** 72 records before and after a full fetch without ack *[C]*. Records come in ring order, not date order; the stream ends with a 1-byte packet (`03` seen).

### Service 0x1530 (Huami/Beken OAD + MCU bridge, kernel task 0x4A)
| Char | Props | App message → handler | What a write does |
|---|---|---|---|
| 0x1531 | write/notify | 0x4A0E → `oad_ctrl_write` | OTA control: `01 len24` start (≤ 0x7000), `03` (also sends `AA FA 02 5A 5B 53` to the MCU), `04 crc16` verify, `05` commit (uid must be "BBBB"). Replies `10 <cmd> <status>` |
| 0x1532 | write w/o resp | 0x4A0D → `oad_data_write` | 20-byte OTA data packets; the first one is the image header |
| 0x2A04 (in this service) | read/write/notify | 0x4A0F → `FUN_0001dac8` | 4 × u16 (min/max interval, latency, timeout) → sends a connection-parameter update request |
| 0x1542 | read/write/notify | 0x4A10 → `FUN_0001e8b6`; CCCD 0x4A09 | **Bridge to the weighing MCU**: `04 01`/`04 02` → MCU frame `AA 5B 01 05`, `04 03` → `AA 5C 01 06`, `06 xx xx xx` → MCU cmd `0x59` with 3 bytes. Other commands → notify `10 <cmd> 05` (unsupported). MCU replies come back as notifications here. Meanings now partly known from the official app (see "What the official app sends" below): `06 04 00 <unit>` = set unit; `04 xx` isn't used by the app → **don't write those**. Reads `0301`. |
| 0x1543 | read/write/notify | not traced | reads `0100` |

### Weighing-MCU UART (inside the scale) *[C]*
Frames `AA <cmd> <len> <payload> <xor>`. MCU→BLE: `51` weight, `F6` wake, `F8` config (unit, work mode, "small things", versions). BLE→MCU: `F4 00 5C` from the scale on BLE events, `FA 02 <counter…>` periodic keepalive, `59`, `5B`, `5C` from the 0x1542 bridge, `F7` OTA CRC failure.

## What the official app sends (Zepp Life 6.13.0, decompiled 2026-12-04) *[C from app code]*
Classes (jadx 1.5.7, `classes23/24.dex`): `WeightProfile` (Mi Scale 1/2), `WeightBfsProfile` (body composition), `WeightBaseProfile`, `HMWeightSyncDataProfile`, `HMWeightDevice`, `HMWeightUnit`.
- **History sync** (`HMWeightSyncDataProfile`, on `…2a2f`): `01 <id LE>` → reply `01 <count u16>`; subscribe, `02` → records until a packet ≤ 1 byte; **`03` = stop** (always sent after); **`04 <id LE>` = ack/erase**, sent only when the number of records received equals the count. So **Zepp Life erases the scale's history after every complete sync**. The id must match the one used with `01`.
- **0x1542 = "mode" / "Sandglass mode"** on our model: the app reads it as u16 LE; only if it equals 3 does it write `03 01 00 00 00` ("set user mode"). Ours reads `0301` = 0x0103, so the app leaves it. (Our firmware would answer `10 03 05` = unsupported.)
- **`06 04 00 <unit>` on 0x1542 = set display unit**: `HMWeightUnit` KG = 0, POUND = 1, JIN = 2. Our firmware forwards it to the weighing MCU as UART cmd `0x59` with `04 00 <unit>`. **Tested 2026-12-04** *[C]*: `06 04 00 01` → notify `10 06 04 01 01` (cmd 06/04, value 1, status 01 = OK), and the broadcast control byte then had bit0 set (lb) and the **display showed lb** (user confirmed); `06 04 00 00` → `10 06 04 00 01`, back to kg. Reading 0x1542 returns the last reply on that connection; a new connection reads `0301` again.
- Other `06` sub-commands in the shared base class (decoded in the next section; `06 0F` = One-Foot balance test, `06 10` = small-object mode): `06 10 00 <0/1>` toggle, `06 0F 00 00` "OF measurement" query (6-byte reply: flag 1/2 + value×100), `06 11 00 00`, `06 12 00 00`. Body-composition only: `06 0A/0B 00 00` set user mode, `06 05 00 00`.
- **Other open-source clients** *[S, 2026-12-04]*: Gadgetbridge (`MiSmartScaleDeviceSupport.java`, PR #3985, 2024-08) uses `06 04` unit, `06 10` "store weight of objects lighter than 10 kg" and `06 12` reset history; openScale (`MiScaleHandler.kt`, 2026-11) and Gadgetbridge first write `01 96 8A BD 62` to the history characteristic ("needed after a battery swap" per the openScale wiki); history ids are 4 bytes (openScale `FF FF <id16>` = only new records, `00 00 <id16>` = all). Gadgetbridge says unit and small-object state can't be queried; our `06 10 00 02` query (07/08) does that.
- **ctrl bit 0x02 = "time stamp present"** *[I, strong]*: Xiaomi's control byte follows the Bluetooth SIG Weight Measurement flags (bit0 imperial units, bit1 time stamp present, bit2 user ID present, bit3 BMI and height present). Our records always carry a time stamp (bit1 set), and the BLE firmware clears bit3 before broadcasting because no BMI/height is included. Bits 4–7 are Xiaomi's own (jin, stable, momentary, removed).
- **0x1542 read `03 01`**: possibly the scale state behind Xiaomi's "hourglass icon" FAQ (KA-06380); the app writes `03 01 00 00 00` only when it reads 3 *[weak lead, S/I]*.
- **Small-object mode, conflicting sources**: Gadgetbridge says it allows <10 kg readings into history; Xiaomi's FAQ (second-hand) and the app say they're not stored. Our test stored a 0.25 kg reading with the mode off too. Open; a clean test would be: mode off, wait for the scale to sleep, wake by stepping on, weigh a small object, fetch history.
- The firmware's `04 01/02/03` on 0x1542 (→ MCU `5B`/`5C`) are **not used by the app**: probably factory/test commands. Leave them alone.
- Current Time is set with the same 10-byte format we use (`year, mon, day, h, m, s, weekday, 0, 0`).

## 0x1542 `06 <sub>` commands ↔ weighing-MCU UART (decoded 2026-12-04)
From `FUN_0001e8b6` (BLE → MCU; inline switch table at 0x1E8FC on `sub-4`, 16 cases) and `FUN_0001eac4` (MCU → BLE replies). BLE writes are `06 <sub> 00 <arg>`; replies are notifications on 0x1542 **`10 06 <sub> <value> <status>`**. **Status: 01 = OK, 03 = MCU didn't answer (timeout), 05 = unsupported.** UART frames are `AA <cmd> <len> <payload> <xor>`. *[C code; meanings marked I]*

| BLE write | → MCU frame | MCU reply → BLE notify | Meaning |
|---|---|---|---|
| `06 04 00 u` | `AA 59 03 u x y` | `59` → `10 06 04 u 01`, plus the current weight re-sent in the new unit | **Set unit** (0 kg, 1 lb, 2 jin) *[C, tested]* |
| `06 05 00 00` | `AA 5A 01 A5` | `5A` → `10 06 05 00 st` | body-comp app only; unknown *[I]* |
| `06 0A 00 00` / `06 0B 00 00` | `AA 0A 01 00` / `AA 0A 00 01` | `0A` → `10 06 0A/0B 00 st` | "set user mode" (body-comp app) *[I]* |
| `06 0E 00 00` | `AA 69 00` | `69` → `10 06 0E 00 st` | unknown |
| `06 0F 00 00` | `AA 0F 00` | `0F` → `10 06 0F 00 st` (ack) | **Start One-Foot balance test** *[C code + app strings]* |
| | | MCU `0E` (person standing) → BLE starts a **100 ms** heartbeat: MCU `AA FA 02 <cnt>…`, BLE `10 06 0F 01 <cnt u16>` | test running; **1 count = 100 ms** *[C, tested 2026-12-04: ticks arrived every 0.1 s]* |
| | | MCU `2F` → `10 06 0F 02 <t u16>` (6 bytes) | test finished; duration in 100 ms units. **Tested 2026-12-04:** ack `10 06 0F 00 01`, then 87 ticks, final `10 06 0F 02 57 00` = **8.7 s**; the final came ~3.5 s after the last tick *[C]* |
| | | MCU `31` → BLE stops, answers `AA 31 00 9B`, no notify | test aborted/ended *[I]* |
| `06 10 00 0/1` | `AA 10 01 v` | `10` → `10 06 10 <v> st` | toggle stored as config "small_things". **Tested 2026-12-04:** on/off both acked (`01`), query flips 07↔08. With a ~250 g phone the display, broadcast and storage were the same in both modes (3 × 0.25 kg records stored, one with the mode off). **App name: "Weigh small object"** (小物件称重): "Objects with the weight among 100g～10kg can be measured", "Step on the scale to activate it before weighing", "Weight data won't be recorded for small objects" *[C: Zepp Life strings]*. The scale itself still stored the readings, so the "not recorded" part is likely app-side *[I]* |
| `06 10 00 02` | `AA 11 01 00` | `11` → `10 06 10 02 07/08` | query that mode: **07 = off, 08 = on** *[C, tested]* |
| `06 11 00 00` | `AA 0B 00` | `0B` → `10 06 11 00 st` | unknown |
| `06 12 00 00` | none at first | **ERASES ALL HISTORY**: `FUN_0001e102` resets the history counters in the config block (0x27C00), erases both history sectors and clears the RAM buffer (also prints the config to the debug UART), notifies `10 06 12 00 01`; 2 s later timer 0x0F0B sends `AA F4 00 5C` to the MCU, whose `F4` answer reboots the BLE chip | **history reset / factory reset** *[C code; Gadgetbridge names it CFG_RESET_HISTORY, S]*. Corrected 2026-12-04: earlier listed as harmless debug |
| other subs (06–09, 0C, 0D, 13+) | none | `10 06 05` | unsupported |

Other MCU → BLE frames: `51` weight (→ advert/history), `F6` wake (→ advertising, answer `AA F6 00 5C`), `F8` config save (answer `AA F8 00 52`), `60` → 2-byte state `01 00`/`01 01` notified on **0x1543** (message 0x4A0A; the four 0x4A notify messages map in table order 0x4A01→0x1531, 0x4A04→0x2A04, 0x4A07→0x1542, 0x4A0A→0x1543) *[C]*; meaning of the state still open, **`F4` = the MCU makes the BLE chip reboot** (it calls a reset routine and spins) *[C]*. `5B`/`5C` answer the factory `04 01/02/03` commands.
