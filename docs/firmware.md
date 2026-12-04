# Firmware

## Source (2026-12-04) *[C]*
- Zepp Life (Mi Fit) **6.13.0** (build 50810) bundle from APKMirror, `firmware/apk/zepp-life-6.13.0.apkm`, 135,547,696 bytes, SHA-256 `d4381de1…e132c5` = the hash APKMirror publishes. Unpacked to `firmware/apk/bundle` and `firmware/apk/base` (about 0.5 GB, can be deleted and re-unzipped).
- The app ships scale firmware in `assets/`, listed in `assets/firmwares.json`:

| firmwares.json key | File | Version | Device *[I from strings]* |
|---|---|---|---|
| `weight_scale2` | `weight_scale2.fw` | **V1.0.0.12** | **our Mi Smart Scale 2** (strings `MI SCALE2`, `V1.0.0.12`) |
| `weight` | `weight.fw` | V0.5.8 | Mi Scale 1 (Quintic chip, string "Quintic QGPS") |
| `weight_bfs` | `weight_bfs.fw` | V0.3.2 | Body Composition Scale 1 (Quintic) |
| `weight_bfs_h` | `Huaihe_OTA.bin` | V1.0.0.12 | **Body Composition Scale 2 (XMTZC05HM)**, codename Huaihe, Chipsea CST34M96 platform [S], not inspected |

- The app's version for our scale equals what the scale reports over GATT (Software Revision `V1.0.0.12`), so **this file is the code the scale runs** *[C, version match]*. No SWD dump is needed just to get the application code. The boot ROM/bootloader and per-unit calibration data are *not* in it.
- Saved copy: `firmware/mi-scale2_V1.0.0.12.fw`, 28,416 bytes, SHA-256 `40ff80ea…7453675d` (all hashes in `firmware/SHA256SUMS`).
- Vendor code: keep it local, don't publish or redistribute it.

## What's inside `mi-scale2_V1.0.0.12.fw`
- **Chip: Beken BLE SoC** *[I]*: the string `BK-BLE-1.0`, Beken SDK log strings (`appm start advertising`, `rxHdr.ver`, `rxHdr.rom_ver`, `mcu_ver = 0x`, `hw_ver:`), and an **ARM-mode** vector table (`LDR PC,[PC,#0x18]` ×8 at 0x10), which fits Beken's ARM968E-S BLE parts (BK3431Q / BK3432 family). The exact part needs the chip marking.
- **16-byte OTA header** (fields below were first guesses; the correct layout is in [reverse-engineering.md](reverse-engineering.md): u32 JAMCRC, ver, len, uid, status, rom_ver):
  - 0x00 u16 `0x94BC`, probably a CRC (doesn't match plain CRC16-CCITT or CRC32-low over the body; algorithm unknown)
  - 0x02 u16 `0xA8DB` ver?
  - 0x04 u16 `0x1111` rom_ver
  - 0x06 u16 `7104` length in 4-byte words → 28,416 bytes = file size *[C]*
  - 0x08 `"BBBB"` uid, then `ffff 0400`
- **Done 2026-12-04, see [reverse-engineering.md](reverse-engineering.md).** Load base is 0x19010 (file offset 0), mostly Thumb. Header = Beken `img_hdr_t` {u32 crc 0xA8DB94BC = JAMCRC of bytes 16+, ver 0x1111, len 7104 words, uid BBBB, crc_status, sec_status, rom_ver 4} (solved 2026-12-04 from the Beken SDK).
- Original plan: load in Ghidra as ARM (32-bit, little-endian, base address from the vector targets, around 0x1_9000 region seen in the table), find the advertisement builder (0x181D packet) and the 0x1530 DFU handler (that shows whether the bootloader checks a signature or only the CRC).

## Getting the boot ROM / calibration
Only via the hardware: open the scale, read the chip marking, try SWD/the Beken debug port. Not done.
