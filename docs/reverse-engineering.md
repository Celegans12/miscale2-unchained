# Reverse engineering: Mi Smart Scale 2 firmware V1.0.0.12

Image `firmware/mi-scale2_V1.0.0.12.fw` (28,416 bytes). Raw outputs in `re/out/` (`decomp.c` all functions, `strings.txt` strings + callers, `oad.c` update code, `crc.c`). Tools in [tools.md](tools.md#ghidra-in-wsl).

## Memory map *[C unless marked]*
- **File offset 0 = 0x19010** (so the 16-byte header sits at 0x19010 and the ARM vector table at 0x19020). Proof: with this base, 73 code pointers land exactly on function prologues; every other base scores ≤ 9.
- Code is mostly **Thumb**, vectors and startup are ARM (ARMv5T, ARM968E-S class) *[I]*.
- RAM at **0x400000** (all data pointers: 0x4008b1, 0x400bc8, 0x400c98...).
- Calls below 0x19000 (`0x1bcc`, `0x1f3a`, `0x20ca`, `0x215e`, `0x21b4`, `0x17868` memcpy, `0x1788c` memset...) go to the **BLE stack / kernel in ROM or a separate stack image**, not in this file. The header-checking boot code is there too.
- Flash use seen from the app: **0x20000** = OTA backup area (erased as 62 × 512 B = 31 KB), **0x27C00** (word addr 0x9F00) = config block (unit, work mode, "small things", MCU/HW versions).

## Architecture: two chips *[C from code]*
- The **Beken BLE chip** only does Bluetooth, the clock, history and OTA. **Weighing is done by a separate MCU** on a UART link:
  - frame = `AA cmd len payload… xor` (XOR of all bytes before it), parser `FUN_0001f808` / dispatcher `FUN_0001f8bc`.
  - MCU→BLE `0x51 'Q'`: weight event, payload = weight hi, weight lo, control byte. The BLE chip swaps to little-endian, clears control bit 3 (0x08), adds its own date/time and publishes the 10-byte 0x181D service data (`FUN_0001c758` advertising, `FUN_0001c86a` also rebuilds the advertising packet). **So the stable/removed/unit flags come straight from the weighing MCU.**
  - MCU→BLE `0xF6`: wake → start advertising, answer `AA F6 00 5C`.
  - MCU→BLE `0xF8`: config (unit, work_mode, small_things, mcu_ver, hw_ver), saved to flash 0x27C00, answer `AA F8 00 52`.
  - BLE→MCU `AA FA 02 5A 5B 53` during OTA (OAD command 0x03), and `AA F7 01 xx 5C` on CRC failure.
- Consequence: calibration and the weighing algorithm live in the **MCU firmware, which we don't have** (not in the app). Custom BLE firmware can change what's broadcast/stored, not how weight is measured.

## History storage *[C code, I meaning]*
- A reading is stored in the flash history (`FUN_0001dc9a`, two ring "handles" first/second) only when control bit5 (stable) is set and bits 7 (removed), 6 and 3 are clear. Our live final packet had 0x62 (bit6 set) and the clock is unset, I first guessed bit6 = "time not set". **Wrong (corrected 2026-12-04):** the history holds many 1970-dated (clock unset) records with ctrl 0x22, and the 8.25 kg reading with 0x62 is absent. Bit6 blocks storage *[C code]*; per the user it marks a reading that wasn't held stable for a couple of seconds (momentary), which fits the 8.25 kg hand-press trace *[user observation]*. The flag comes from the weighing MCU.

## OTA / OAD update path *[C]*
Huami-style commands (same numbering as Mi Band 1/2 DFU: 0x01 start, 0x03 start data, 0x04 checksum, 0x05 reboot) on service 0x1530; responses are notifications `10 <cmd> <status>`.
1. **0x01 + 3-byte total length.** Rejected (status 4) if length > **0x7000** (28,672). Then the backup area is prepared.
2. **Data in 20-byte packets.** The first packet is the 16-byte image header (padded): the code logs `ver` (+4), `uid` (+8) and `rom_ver` (+0xE). Every packet is written to flash from 0x20000.
3. **0x04 + u16 CRC.** The scale re-reads the written flash and computes **CRC-16/CCITT-FALSE** (poly 0x1021, init 0xFFFF; `FUN_0001f1bc`) over all received bytes, header included. On a mismatch it sends `10 04 05`, tells the MCU and erases the backup; on a match `10 04 01`.
4. **0x05 commit.** The only check: header **uid == "BBBB"**. Then a reset timer (300 ms) → the boot code takes over.
- **No signature, no encryption, no keys anywhere in the image** (no AES/SHA/MD5 constants, no "sign/key" strings). The CRC value is supplied by whoever sends the update, so it's only a transfer check. **At the app level, the scale accepts any image that's ≤ 28 KB, has uid "BBBB" and arrives intact.** *[C]*
- **Header CRC solved 2026-12-04** *[C]*: Beken's BK3435 SDK (see below) defines `img_hdr_t {u32 crc; u16 ver; u16 len /*4-byte words*/; u32 uid; u8 crc_status; u8 sec_status; u16 rom_ver}`. So our header is crc **0xA8DB94BC**, ver 0x1111, len 7104, uid "BBBB" (= `OAD_APP_PART_UID`; "SSSS" = stack part), crc_status 0xFF, sec_status 0xFF, rom_ver 4. **crc = JAMCRC = `~zlib.crc32(image[16:])`** (CRC-32, init 0xFFFFFFFF, no final xor), verified on our image and both SDK sample OTA images (3/3). So we can now build a header the boot code will accept *[I: the boot copy step itself is in the precompiled stack/boot binary, not in source]*.
- Recovery: the SDK ships a "BK3435 Download by UART" guide, so the chip has a serial download mode; with UART pads on the board a bad flash should be recoverable *[I, not tried]*.
- **Old note (superseded):** what the boot code checks before it copies 0x20000 into the app area. The header's first two u16s (`0x94BC`, `0xA8DB`) are **not** any standard CRC-16 (30-variant catalogue, several start offsets and fill patterns tried) nor CRC-32 halves. The layout matches TI's OAD `img_hdr_t` {crc, crc_shadow, ver, len (4-byte words), uid "BBBB", res}. Until that's known, flashing a modified image can brick the scale (no fallback is proven) → **don't attempt it**; a test needs the boot code (SWD read) or a known-good modified image.

## Other findings
- **`FUN_0001e102` (first named `cfg_print`) is the history reset**, reached by BLE `06 12`: it rewrites the config block with zeroed history counters, erases both history sectors and clears the RAM buffer. Renamed `history_reset_and_cfg_print` in `re/names.txt` *[C]*.
- **Factory test mode** *[C]*: at boot, if GPIO 4 reads low (`FUN_0001f0e8`), it prints `test mode!!!`, reconfigures the radio registers and waits until the pin goes high (RF/DUT test). It's a hardware pin, not reachable over BLE.
- Strings name the vendor stack: `BEKEN SAS`, `BK-BLE-1.0`, Beken SDK handlers (`appm`, `gapc_*`, `fee0/fee1/fcc4` services). The advertised name is hard-coded `MI SCALE2`.
- Debug `printf`s go to a UART (`FUN_0001aa0a/0c`); a UART pad on the board would show these logs live *[I]*.

## Beken SDK (2026-12-04)
- Public copy: GitHub `zhw410/Tuya_ble_sdk_demo_project_bk3431q` (Tuya demo, bundles `ble_3435_sdk_ext_39_0F0E`, Beken stack symbols dated 2019-07-18, no license) cloned to `ext/beken-sdk/` *(local only, don't redistribute)*. Useful files: `sdk/ble_stack/common/profiles/oad/api/oads.h` (header), `projects/ble_app_gatt/app/app_oads.c`, `sdk/project_files/peripheral_stack_symbol.txt` (stack symbols), `projects/ble_app_gatt/output/BinConvert_3435_OAD.exe` (image tool; not run).
- Its stack is the same code as ours but linked differently, with a different shift per module, so symbol addresses don't transfer directly. Automatic cluster matching gave coincidences (e.g. it labelled memcpy as ke_timer_clear) → rejected. Names kept only where both the spacing and the usage agree: **0x20CB ke_timer_set, 0x215F ke_timer_clear, 0x21B5 ke_timer_active** (spacing 0x94/0x56 = SDK), **0x1BCD ke_msg_alloc, 0x1BFF ke_msg_send** (spacing 0x32 = SDK), 0x1F3B ke_state_get, 0x17869 memcpy, 0x1788D memset *[usage]*.
- App functions are named in Ghidra from `re/names.txt` (`ApplyNames.java`).
- GATT command map and history protocol: [protocol.md](protocol.md#gatt-command-map-from-firmware-v10012-2026-12-04).

## Next steps (ideas)
- Open the scale (read-only): chip markings (Beken part and the weighing MCU), UART log pads, SWD/debug pads.
- ~~Read the boot code to solve the header CRC~~ solved from the SDK. Custom BLE firmware is now buildable in principle; still needs a recovery path (UART download) before trying.
- Set the scale clock (GATT write to Current Time 0x2A2B, needs the user's OK) and check whether bit6 clears and history starts.
