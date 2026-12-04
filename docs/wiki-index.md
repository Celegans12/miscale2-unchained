# Mi scale wiki

Working knowledge base for the Xiaomi Mi Smart Scale 2 read from the Windows 11 PC. Read this page first. Every finding, decision, dead end or verified result goes into the right page **and** gets one dated line in [log.md](log.md).

## Pages
| Page | What it holds |
|---|---|
| [device.md](device.md) | Which model this is, BLE identity, why Windows pairing fails |
| [protocol.md](protocol.md) | Advertisement service-data format (0x181D, and 0x181B for the body-composition model) |
| [firmware.md](firmware.md) | Firmware file from the Zepp Life app, chip (Beken), header, next RE steps |
| [reverse-engineering.md](reverse-engineering.md) | Firmware RE: memory map, BLE chip + weighing MCU link, history, OTA update path and its checks, test mode |
| [integrations.md](integrations.md) | Getting weighings into Google Fit / Health Connect (no PC route; phone apps) |
| [security.md](security.md) | What anyone in Bluetooth range can do (no pairing, unsigned firmware updates), what's not at risk, advice |
| [custom-firmware.md](custom-firmware.md) | Image builder (header CRC, selftest), the `ota-lock` variant, what must happen before any flash |
| [tools.md](tools.md) | `miscale.py`: how to run it, options, output, CSV |
| [log.md](log.md) | Dated, append-only progress log |

## Current status (update this block)
- **Gap research 2026-12-04:** timers (stop advertising after 19 min 40 s slow, connections cut after 30 s), history capacity 100, 0x1543 = MCU state, `06 10` = app's "Weigh small object", **`06 12` = erase history + reboot** (corrected), ctrl bit1 = time stamp present [I], Beken UART reflash via ROM boot (possible flash-key catch). **Left for the hardware:** exact chips, pads, flash key, weighing-MCU firmware. **Still open in software:** `06 05/0A/0B/0E/11`, 0x1543 state meaning, `04 xx` factory commands, small-object storage rule.
- **Custom firmware 2026-12-04 (offline):** `re/build_image.py` rebuilds the vendor image byte for byte and built an `ota-lock` variant (OTA handlers return immediately). **Not flashed**; needs a UART recovery path first (custom-firmware.md). Unpacked app files deleted (−408 MB; `.apkm` kept).
- **2026-12-04 (end of day): one tool, `miscale.py`,** covers everything: watch, info, history (no erase by default), clock, unit, mode, onefoot, gatt, timing, with a built-in allow-list for 0x1542. See tools.md. Security summary in security.md.
- **2026-12-04:** scale identified as **Mi Smart Scale 2 (weight only, 0x181D, name `MI SCALE2`)** *[C]*, so there is **no impedance / body composition** on this unit. Windows pairing is not needed and not used. `miscale.py` (bleak 3.1.0, Python 3.14 venv) decodes the advertisements and logs final weights to `measurements.csv`. **Live test passed 2026-12-04:** a weighing was decoded and logged (FINAL 8.25 kg, probably a hand, not a person; a full-body weighing by the user is still to confirm).
- **GATT 2026-12-04:** read-only connection works unpaired; firmware **V1.0.0.12** (Huami). No BLE way to read the firmware back; options are the vendor update file or SWD after opening the scale (device.md).
- **Firmware 2026-12-04:** the exact V1.0.0.12 image is bundled in the Zepp Life app (`weight_scale2.fw`), saved in `firmware/`. Chip: Beken BLE SoC [I]. Next: Ghidra, or open the scale for the chip marking (firmware.md).
- **RE 2026-12-04:** firmware disassembled. The OTA path has **no signature** (only a sender-supplied CRC-16 and uid "BBBB"), but the boot code's header check is unknown, so no flashing yet. Weighing runs on a separate MCU over UART. See reverse-engineering.md.
- **Weighing-MCU link decoded 2026-12-04:** every `06 <sub>` command on 0x1542 mapped to its UART frame and reply. The scale supports a **One-Foot balance test** (`06 0F`, timed, tested) and a "small_things" mode toggle (`06 10`, works, but no visible effect with a 250 g phone; left off). protocol.md.
- **App decompiled 2026-12-04** (jadx 1.5.7 in WSL): unit command `06 04 00 <0 kg/1 lb/2 jin>` on 0x1542, the full history sync with `03` stop and `04 <id>` ack/erase, and that Zepp Life erases history after each sync. protocol.md.
- **History read 2026-12-04:** `miscale.py history` (then `history.py`) fetched **72 stored records** without the erasing ack; the count was still 72 afterwards *[C]*. Records span 1970 dates (clock reset after battery changes) and May–June 2025, from several people. Raw dump in `device-audit/history-*.txt` (personal data, local only).
- **Google Fit / Health Connect: working** via openScale + openScale sync on the phone (2026-12-04, integrations.md).
- **SDK + command map 2026-12-04:** update-header CRC solved (JAMCRC over bytes 16+, from Beken's public BK3435 SDK). Full GATT command map and history protocol in protocol.md. The 0x1542 characteristic is a bridge to the weighing MCU (unknown commands, don't write).
- **Clock set 2026-12-04** with `set_clock.py` (GATT write, user OK). Final readings now carry the right time. (Bit6 is **not** "clock not set"; it marks a reading that wasn't held stable long enough to be saved, per the user. See protocol.md.) The clock runs on the scale's battery and has to be set again after a battery change.

## Conventions
- **Status labels:** *[C]* = confirmed by measurement or code. *[I]* = inferred. *[S]* = from an external source (with a link and date).
- **When a page disagrees with a fresh measurement, trust the measurement and fix the page.**
- Raw data (`measurements.csv`) lives outside the wiki and stays local.
