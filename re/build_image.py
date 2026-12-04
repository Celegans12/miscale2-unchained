"""Build a modified Mi Scale 2 OTA image offline (Beken OAD format) and check it.

NOTHING here talks to the scale. Images go to firmware/custom/ and must not be
flashed until a recovery path (UART download) is proven: see wiki/custom-firmware.md.

Header (Beken img_hdr_t, 16 bytes):
  u32 crc        JAMCRC (CRC-32, init 0xFFFFFFFF, no final xor) over bytes 16..end
  u16 ver, u16 len (4-byte words), u32 uid ("BBBB" = app part),
  u8 crc_status, u8 sec_status, u16 rom_ver
The OAD transfer check is a separate CRC-16/CCITT-FALSE over the whole file,
sent by the updater with command 04.

Run:  .venv\\Scripts\\python re\\build_image.py            (selftest + all variants)
"""

import hashlib
import struct
import sys
import zlib
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "firmware" / "mi-scale2_V1.0.0.12.fw"
OUT = ROOT / "firmware" / "custom"
BASE = 0x19010           # load address of file offset 0
MAX_LEN = 0x7000          # app rejects bigger images

# Thumb "bx lr" = 70 47: returns immediately (used at a function entry, before its push)
BX_LR = bytes.fromhex("7047")

# Patch sets: name -> list of (address, expected original bytes, new bytes, note)
VARIANTS = {
    "ota-lock": [
        (0x1F466, bytes.fromhex("f0b5"), BX_LR, "oad_ctrl_write: ignore OTA control (0x1531)"),
        (0x1F35E, bytes.fromhex("f0b5"), BX_LR, "oad_data_write: ignore OTA data (0x1532)"),
    ],
}


def jamcrc(b: bytes) -> int:
    return (~zlib.crc32(b)) & 0xFFFFFFFF


def crc16_ccitt(b: bytes, c: int = 0xFFFF) -> int:
    # same byte-wise routine as the firmware's FUN_0001f1bc
    for x in b:
        u = x ^ (((c >> 8) | (c << 8)) & 0xFFFF)
        u = ((u & 0xFF) >> 4) ^ u
        u = ((u << 12) ^ u) & 0xFFFF
        c = (((u & 0xFF) << 5) ^ u) & 0xFFFF
    return c


def parse_header(img: bytes) -> dict:
    crc, ver, ln, uid, cs, ss, rom = struct.unpack_from("<IHHIBBH", img)
    return {"crc": crc, "ver": ver, "len_words": ln, "uid": uid.to_bytes(4, "little"),
            "crc_status": cs, "sec_status": ss, "rom_ver": rom}


def check(img: bytes) -> list:
    """Return a list of problems (empty = header and size are consistent)."""
    h, errs = parse_header(img), []
    if h["uid"] != b"BBBB":
        errs.append(f"uid {h['uid']!r} != b'BBBB'")
    if h["len_words"] * 4 != len(img):
        errs.append(f"len field {h['len_words'] * 4} != file size {len(img)}")
    if len(img) > MAX_LEN:
        errs.append(f"size {len(img)} > {MAX_LEN}")
    if jamcrc(img[16:]) != h["crc"]:
        errs.append(f"header crc {h['crc']:#010x} != JAMCRC {jamcrc(img[16:]):#010x}")
    if h["crc"] in (0, 0xFFFFFFFF):
        errs.append("crc must not be 0 or 0xFFFFFFFF")
    return errs


def build(src: bytes, patches) -> bytes:
    img = bytearray(src)
    for addr, old, new, note in patches:
        off = addr - BASE
        if not 16 <= off < len(img) - len(new):
            raise ValueError(f"{addr:#x} outside the image body")
        if img[off:off + len(old)] != old:
            raise ValueError(f"{addr:#x}: expected {old.hex()}, found {img[off:off + len(old)].hex()} ({note})")
        img[off:off + len(new)] = new
    struct.pack_into("<I", img, 0, jamcrc(bytes(img[16:])))
    return bytes(img)


def disasm(img: bytes, addr: int, n: int = 3) -> str:
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    off = addr - BASE
    return "; ".join(f"{i.mnemonic} {i.op_str}".strip() for i in md.disasm(img[off:off + 2 * n + 4], addr, count=n))


def main():
    src = SRC.read_bytes()
    print(f"source {SRC.name}: {len(src)} bytes, sha256 {hashlib.sha256(src).hexdigest()[:16]}…")
    errs = check(src)
    print("  header check:", "OK" if not errs else errs, f"(crc {parse_header(src)['crc']:#010x})")

    # selftest: rebuilding with no patches must reproduce the vendor file byte for byte
    same = build(src, [])
    print("  selftest rebuild identical:", same == src)
    if same != src or errs:
        sys.exit("builder doesn't reproduce the vendor image: stop")

    OUT.mkdir(parents=True, exist_ok=True)
    for name, patches in VARIANTS.items():
        img = build(src, patches)
        errs = check(img)
        diff = [i for i in range(len(src)) if src[i] != img[i]]
        out = OUT / f"mi-scale2_V1.0.0.12_{name}.fw.NOT-FLASHED"
        out.write_bytes(img)
        print(f"\nvariant {name}: {out.name}")
        print(f"  header check: {'OK' if not errs else errs}, new crc {parse_header(img)['crc']:#010x}")
        print(f"  bytes changed: {len(diff)} (offsets {', '.join(hex(d) for d in diff)})")
        print(f"  OAD transfer CRC-16 (cmd 04): {crc16_ccitt(img):#06x}")
        for addr, old, new, note in patches:
            print(f"  {addr:#x} {note}\n     before: {disasm(src, addr)}\n     after : {disasm(img, addr)}")


if __name__ == "__main__":
    main()
