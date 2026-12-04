# Custom firmware (offline only so far)

**Nothing here has been flashed.** Images in `firmware/custom/` carry a `.NOT-FLASHED` suffix. Precondition for any flash: a proven recovery path *[open]*.

## Recovery path: what Beken's docs say (2026-12-04) *[S: SDK doc + tool configs, BK3435]*
- **UART download through the ROM boot** with `bk_writer.exe` (115200 bps, 1 Mbps or 2 Mbps): with only the ROM boot in the chip, flashing starts right after power-up; otherwise click "burn" first, then **reset the chip**, so the ROM boot catches the handshake. Needs TX, RX, GND and power/reset access.
- App-only images go to flash **0x20010**, stack+app images to **0x20E0**; app-only needs a working stack already in flash. Device ID/MAC info sits at 0x401E3 (22 bytes).
- **Possible obstacle: a 16-byte "encryption word"** (default `11223344556677889900aabbccddeeff`) that "must match the one in the software". This suggests flash encryption with a product key; if Huami changed it, a UART reflash may need their key *[I, open]*. The OTA path writes the plaintext image we have, so OTA isn't affected.
- Alternative: Beken's **HID Flash Download Tool** with their USB programmer writes a full `*_merge_crc.bin` (Beken flash images carry per-block CRCs).
- These docs are for the BK3435; our chip is from the same family (BK3431Q/BK3432 class) but unconfirmed.

## Builder: `re/build_image.py` (2026-12-04) *[C]*
- Applies byte patches at CPU addresses (file offset = address − 0x19010), checking the original bytes first, then rewrites the header CRC (**JAMCRC over bytes 16..end**) and checks uid "BBBB", the length field and the 28 KB limit.
- **Selftest:** rebuilding with no patches reproduces the vendor `mi-scale2_V1.0.0.12.fw` byte for byte (crc 0xA8DB94BC), so the header handling matches Beken's tool.
- Prints the OAD transfer CRC-16/CCITT-FALSE (what an updater sends with command 04) and a before/after disassembly of each patch.
- Run: `.venv\Scripts\python re\build_image.py`.

## Variant `ota-lock` *[C built, not flashed]*
- Goal: stop strangers pushing firmware (the main risk in security.md).
- Patch: `bx lr` (`70 47`) at the entry of `oad_ctrl_write` (0x1F466) and `oad_data_write` (0x1F35E), so every OTA write is ignored. Their only callers (message handlers 0x4A0E/0x4A0D) ignore the return value, and the periodic `oad_poll` does nothing while no update has started *[C code]*.
- Result: 8 bytes changed (4 CRC + 2 × 2), new crc 0xD514546D, transfer CRC-16 0xB09B, header check OK.
- **Downside: it also locks *us* out.** After flashing it, further firmware changes need the UART download path. A better long-term design: accept OTA only after a secret unlock write, or only when a button/GPIO is held at boot.
- Unknowns before flashing: whether the boot/stack code checks `ver` or `rom_ver` against the running image, and how it handles a failed copy *[open]*.

## Ideas for later variants
- PIN-gated history (`…2a2f`) and OTA (the other security fix).
- Different advertised name (careful: openScale/Zepp may match on "MI SCALE2").
- Stop broadcasting the weight and only serve it over a connection.
