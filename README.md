<div align="center">

# Mi Scale 2 Unchained

**A bathroom scale that talks to anyone in range, read from a Windows PC with no app and no pairing.**

Reverse engineering, tools and a full protocol write-up for the Xiaomi Mi Smart Scale 2
(XMTZC04HM, BLE name `MI SCALE2`, firmware V1.0.0.12).

![pairing](https://img.shields.io/badge/pairing-not%20needed-brightgreen)
![firmware](https://img.shields.io/badge/firmware-V1.0.0.12%20decompiled-blue)
![ota](https://img.shields.io/badge/OTA-unsigned-red)
![license](https://img.shields.io/badge/license-MIT%20%2F%20CC%20BY--SA-lightgrey)

</div>

---

## What this is

Windows lists the scale under Bluetooth devices, but "Add device" always fails. That's expected: the scale is a
Bluetooth Low Energy device that **puts every weighing in its advertisements** and has no pairing at all.
Starting from that, we:

- read weighings live from a PC with a small Python tool (no app, no account),
- pulled the scale's firmware out of the official Zepp Life app and disassembled it in Ghidra,
- decompiled the app's scale code with jadx to label the commands,
- mapped every Bluetooth command, the internal link to the weighing chip, the timers and the history storage,
- tested what was safe to test on a real scale (clock, unit, history download, a hidden balance test),
- wrote up what an outsider in range can do with it.

All tests ran on one scale on 2026-12-04. Labels in the docs: *[C]* confirmed by measurement or code,
*[I]* inferred, *[S]* from an external source.

## Quick start (Windows 10/11)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python miscale.py            # step on the scale, watch the weight appear
.venv\Scripts\python miscale.py --help     # all commands
```

| Command | What it does | Writes to the scale? |
|---|---|---|
| *(none)* / `watch` | prints each weighing from the broadcasts, logs final ones to `measurements.csv` | no |
| `info` | serial, hardware/firmware version, clock, small-object mode | only a mode query |
| `history` | downloads stored weighings (up to 100) to CSV; never erases unless `--erase` + typed confirmation | no |
| `clock` | sets the scale clock to PC time (needed after a battery change) | yes |
| `unit kg\|lb\|jin` | changes the display unit | yes |
| `onefoot` | runs the One-Foot balance test (stand on one foot, get a time) | starts the test |
| `mode on\|off\|query` | "Weigh small object" toggle | yes |
| `gatt` | read-only dump of every service and characteristic | no |
| `timing` | passive log of the advertising pattern | no |

Wake the scale (tap it or step on it) before any command that connects. The tool only sends commands the
official app uses; the history-erase command `06 12` and the factory `04 xx` commands are refused in code.

Works with `bleak` on Linux and macOS too (`python miscale.py`), though we only tested Windows 11.

## Highlights

- **No pairing, no PIN, anywhere.** Live weight in the advertisement (service data 0x181D), full history
  over an open characteristic, every setting writable by anyone. Details: [docs/protocol.md](docs/protocol.md).
- **Two chips.** A Beken BLE SoC (ARM968E-S class) handles radio, clock and history; a separate weighing MCU
  does the measuring and talks to it over UART (`AA cmd len payload xor`). We mapped that link from the BLE side.
- **Firmware updates are unsigned.** The OTA path checks size, an `"BBBB"` tag and CRCs the sender computes
  itself. The image header CRC is plain JAMCRC (`~crc32` over bytes 16+), found via Beken's public SDK and
  verified on three images. Details: [docs/reverse-engineering.md](docs/reverse-engineering.md).
- **A hidden feature:** the One-Foot balance test, sold only with the Body Composition Scale 2, works on this
  weight-only scale too (`06 0F`).
- **Timings from the code, confirmed on air:** fast advertising every 152.5 ms, slow every 1022.5 ms, radio off
  after 19 min 40 s, and any connection is cut after 30 s.
- **History:** two flash rings of 50 records (100 max). `06 12` erases everything and reboots the scale.
- **Google Fit / Health Connect:** the Fit API is closing (no new clients since May 2024), so the working route
  is openScale + openScale sync on Android. See [docs/integrations.md](docs/integrations.md).

## Security in one paragraph

Anyone within Bluetooth range can read every weighing as it happens, download or erase the whole household's
history, change the unit or clock, and replace the firmware. The scale has no Wi-Fi and stores no secrets, so it
can't be used to reach your network: the risks are privacy and tampering. Sync often, and take the batteries out
if you're away for a long time. Full write-up: [docs/security.md](docs/security.md).

## Custom firmware

[re/build_image.py](re/build_image.py) rebuilds the vendor image byte for byte from its parts, which proves the
header handling, and can apply patches. Our example `ota-lock` variant makes the update handlers return
immediately. **Nothing has been flashed**: first we need a proven recovery path (Beken's UART download through
the ROM boot), which means opening the scale. See [docs/custom-firmware.md](docs/custom-firmware.md).

## What's not in this repo, and how to get it yourself

- **The scale firmware.** It ships inside the Zepp Life (Mi Fit) app as `assets/weight_scale2.fw`
  (V1.0.0.12, 28,416 bytes, SHA-256 `40ff80ea…7453675d`). Unzip the app and copy it to `firmware/`.
- **Decompiled vendor code** (firmware and app), the Beken SDK and our raw device logs. They're not ours to
  publish. The scripts in `re/` regenerate the decompilation from your own copy.

## Repository layout

| Path | What |
|---|---|
| `miscale.py`, `run-scale.cmd` | the tool |
| `docs/` | the project wiki: [wiki-index](docs/wiki-index.md), device, protocol, reverse engineering, firmware, custom firmware, security, integrations, tools, dated log |
| `re/` | Ghidra scripts (headless import, function seeding, export), jadx helper scripts, function names, load-address probe, image builder |

## Still open

Exact chip part numbers, UART/debug pads and the flash key need the scale opened. Unknown commands: `06 05`,
`06 0A/0B`, `06 0E`, `06 11`, the factory `04 xx`, and what the state on characteristic 0x1543 means.
Contributions welcome. If you've opened an XMTZC04HM, a board photo would answer most of it.

## Credits

[openScale](https://github.com/oliexdev/openScale) and [Gadgetbridge](https://codeberg.org/Freeyourgadget/Gadgetbridge)
for years of Mi Scale protocol work; [ScaleInterceptor](https://github.com/JoanMengibarPrats/ScaleInterceptor)
for confirming the internal UART; [Ghidra](https://github.com/NationalSecurityAgency/ghidra),
[jadx](https://github.com/skylot/jadx), [bleak](https://github.com/hbldh/bleak) and
[Capstone](https://www.capstone-engine.org/). Xiaomi, Huami/Zepp and Beken are trademarks of their owners; this
project isn't affiliated with them.

## License

Code: [MIT](LICENSE). Documentation (`docs/`, this README): [CC BY-SA 4.0](LICENSE-docs).
