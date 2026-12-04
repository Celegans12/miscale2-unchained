# Device

## Identity
- Advertised name `MI SCALE2`, BLE address `xx:xx:xx:xx:xx:xx` (public, Xiaomi/Huami OUI range) *[C 2026-12-04]*.
- Broadcasts service data for **0x181D (Weight Scale)** only *[C]* -> **Mi Smart Scale 2, model XMTZC04HM** (weight only, no electrodes) *[I from the UUID/name; the body-composition model XMTZC05HM advertises as `MIBFS` with 0x181B]*.
- So: weight yes, impedance/body fat no. Body-fat style numbers would need the body-composition model.
- RSSI about -66 dBm from the PC's Bluetooth adapter *[C]*.
- It only advertises while awake (after you step on/tap it, for some seconds after the display goes off).

## Why Windows "Add device" fails
- The scale is a **Bluetooth Low Energy** device. It publishes each weighing in its **advertisement packets** (service data). Anyone in range can read them; no connection is needed.
- Windows' "Add device" tries to **pair/bond** (exchange keys and enumerate it as a connected device). The scale does not support BLE pairing/bonding: its GATT services are open, and the Mi Fit / Zepp app never pairs with it either; it connects briefly, unbonded, to sync history and set the clock. Pairing therefore times out or fails, and there's no Windows driver/profile that would show weight anyway.
- Also, the scale stops advertising shortly after the display goes off, which cuts a pairing attempt.
- Fix: don't pair. Listen to the advertisements (see [tools.md](tools.md)). No Windows Bluetooth setting was changed; Windows has no leftover entry for the scale *[C 2026-12-04, Get-PnpDevice]*.

## Not done / possible later
- GATT connection (history readout, clock set, unit change) is possible but needs writes; ask the user first.

## GATT (read-only connection, 2026-12-04) *[C]*
Full listing: `device-audit/gatt-dump.txt` (made by `gatt_dump.py`, which only reads). Connects fine **without pairing**.
- Device Information: serial `<serial>`, hardware `V0.24.133.09`, **software `V1.0.0.12`**, PnP ID vendor **0x0157 = Anhui Huami** (Bluetooth SIG company ID), product 0x001E, version 0x000A. System ID is derived from the MAC.
- 0x181D Weight Scale: Current Time (read/write, reads 1970-01-01), Weight Scale Feature `21000000`, Weight Measurement (indicate), and Huami's `00002a2f-0000-3512-2118-0009af100700` (write/notify), the history channel openScale uses *[S]*.
- **`00001530-0000-3512-2118-0009af100700`: Huami firmware-update (DFU) service**, same layout as Mi Band 1/2: 0x1531 control (write/notify), 0x1532 data (write without response) *[I from the UUIDs; matches Gadgetbridge's Huami DFU]*. 0x1542 = `0301`, 0x1543 = `0100` (meaning unknown).

## Firmware dump: what's possible
- **Not over BLE.** Nothing readable exposes flash. The DFU service only *uploads* new firmware (write-only); there's no read-back command known *[I]*. Poking it for one = writes to the update channel, which could brick the scale → not done, needs the user's OK.
- **Official firmware file: found 2026-12-04.** It ships inside the Zepp Life app (`assets/weight_scale2.fw`, V1.0.0.12), see [firmware.md](firmware.md).
- **Hardware:** open the scale (screws under the battery cover / feet), photograph the board, read the MCU marking, look for SWD pads (SWDIO/SWCLK/GND/VCC). Then try a read with a cheap SWD probe (ST-Link clone / Raspberry Pi Pico running debugprobe + OpenOCD). Readout protection may be set; Mi Band 8 firmware turns SWD off at boot *[S Hackaday 2023-12]*. No public teardown of XMTZC04HM found *[S search 2026-12-04]*, so the chip is unknown.

## Advertising timing (measured 2026-12-04, `adv_timing.py`) *[C]*
- Two overlapping 25-minute passive recordings (`device-audit/adv-timing-20261204-*.csv`) with two weighings, at 20:58:50 and 21:12:31.
- **The scale stays visible for at least 14–15 minutes after a weighing.** Neither recording ended before the next weighing or the end of the run, so the firmware's "20min timeout" string is plausible but not yet pinned down. A first gap of ~4 minutes (20:59:15 → 21:03) came right after the first weighing, then the scale reappeared without being touched *[C]*; possibly the fast → slow advertising switch ("30s timeout" string) *[I]*.
- While someone stands on it, packets change about every 0.5–1 s. When idle, Windows sees the scale in bursts, median ~7 s apart (max 54 s). Windows' scan duty cycle limits this, so it isn't the true advertising interval.
- Practical: phone apps (openScale) have a window of about 15 minutes after each weighing to connect, and the stored history covers anything older.
- **From the firmware (2026-12-04)** *[C: `FUN_0001d3b4`, literals 0x1D5D8/0x1D5F0]*: fast advertising interval **0xF4 = 152.5 ms**, slow **0x664 = 1022.5 ms** (matches the ~1.02 s gaps measured). A 1 s tick counts slow-advertising seconds; after **1180 s (19 min 40 s)** it stops advertising and powers the radio down ("20min timeout"). **A connection is dropped by the scale after 30 s** ("30s timeout"), so a client must finish its work within 30 s.

## Hardware: what public sources say (web research 2026-12-04)
- **No FCC filing for XMTZC04HM.** Huami's grantee code 2AC8U lists only the first-gen Body Composition Scale (2AC8UXMTZC02HM, 2017-05-26) as a scale, so there are no FCC internal photos of our board *[S: fccid.io/2AC8U]*.
- **No public source names the chips in XMTZC04HM.** Our evidence stays: Beken BLE SoC (firmware strings) + a separate weighing MCU on UART *[C firmware]*.
- ScaleInterceptor (github.com/JoanMengibarPrats/ScaleInterceptor, 2026-10-10) confirms an **internal UART** on XMTZC04HM carrying the weight big-endian (BLE carries it little-endian), matching our frames. The author's blog ("hardware teardown", "Firmware Extraction guide") didn't resolve; worth retrying *[S]*.
- A mydigit.cn "小米体重秤2拆解" thread reportedly names Chipsea **CSU18MB86** (weighing ADC/MCU) + Quintic/NXP **QN9021** (BLE) *[S, second-hand summary, page blocked]*. That fits the **first-gen Mi Scale** firmware in the app (`weight.fw` contains "Quintic QGPS"), so it's probably the v1 board, or an older v2 revision. A **Chipsea CSU-series weighing MCU in ours is plausible** *[I]*.
- **Body Composition Scale 2 (XMTZC05HM)** is a different platform: Chipsea CST34M96 BLE SoC + Chipsea CS1256 ADC over SPI, GigaDevice flash *[S: EDN China, openScale issue #1589 (2026-10-31)]*. Its OTA is the app's `Huaihe_OTA.bin` (= `weight_bfs_h`, also V1.0.0.12).
- No public pinout, test pads, SWD, dump or reflash found for either model. Battery count: sources disagree (3 or 4 × AAA).
- Still only answerable by opening the scale: exact Beken part, weighing MCU part, UART/debug pads.
