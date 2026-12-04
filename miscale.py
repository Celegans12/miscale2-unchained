"""miscale: one tool for the Xiaomi Mi Smart Scale 2 (XMTZC04HM, "MI SCALE2") over BLE.

No pairing is used. Wake the scale (tap it or step on it) before any command
that connects. Protocol notes: wiki/protocol.md.

  miscale.py [watch]   print each weighing from the broadcasts, log final ones to measurements.csv
  miscale.py info      firmware/hardware version, clock and small_things mode (read-only)
  miscale.py history   download stored weighings (never erases unless --erase)
  miscale.py clock     set the scale clock to PC time (--show only reads it)
  miscale.py unit kg|lb|jin
  miscale.py onefoot   One-Foot balance test
  miscale.py mode on|off|query   "small_things" mode toggle (effect unknown)
  miscale.py gatt      read-only dump of all services/characteristics
  miscale.py timing    passive advert timing log

Safety: only commands the official app uses are sent to 0x1542 (see ALLOWED_1542);
the factory 04 xx commands are refused. The history ack (erase) needs --erase and a
typed confirmation.
"""

import argparse
import asyncio
import csv
import datetime as dt
import statistics
import struct
import sys
import time
from pathlib import Path

from bleak import BleakClient, BleakScanner

HERE = Path(__file__).resolve().parent
AUDIT = HERE / "device-audit"
CSV_PATH = HERE / "measurements.csv"

UUID_WEIGHT = "0000181d-0000-1000-8000-00805f9b34fb"
UUID_BODY = "0000181b-0000-1000-8000-00805f9b34fb"
CURRENT_TIME = "00002a2b-0000-1000-8000-00805f9b34fb"
HISTORY = "00002a2f-0000-3512-2118-0009af100700"
CHAR_1542 = "00001542-0000-3512-2118-0009af100700"
DIS = {"serial": "00002a25-0000-1000-8000-00805f9b34fb",
       "hardware": "00002a27-0000-1000-8000-00805f9b34fb",
       "software": "00002a28-0000-1000-8000-00805f9b34fb"}
UNITS = {"kg": 0, "lb": 1, "jin": 2}
HISTORY_ID = bytes.fromhex("01020304")  # any 4 bytes; the firmware doesn't check it

# (cmd, sub) pairs on 0x1542 that the official app sends; everything else is refused.
# Deliberately NOT allowed: 06 12 (erases all history, then reboots), 04 xx (factory MCU commands).
ALLOWED_1542 = {(0x06, 0x04), (0x06, 0x0F), (0x06, 0x10)}
STATUS = {0x01: "OK", 0x03: "MCU timeout", 0x05: "unsupported"}


# ---------------------------------------------------------------- decoding

def _unit(ctrl_unit_byte):
    if ctrl_unit_byte & 0x01:
        return "lb", 100
    if ctrl_unit_byte & 0x10:
        return "jin", 100
    return "kg", 200


def decode_181d(d: bytes):
    """Mi Scale 2: ctrl, weight u16, year u16, mon, day, h, m, s."""
    if len(d) < 10:
        return None
    ctrl, w, y, mo, day, hh, mm, ss = struct.unpack_from("<BHHBBBBB", d)
    unit, div = _unit(ctrl)
    return {"model": "Mi Scale 2 (0x181D)", "weight": w / div, "unit": unit,
            "stable": bool(ctrl & 0x20), "momentary": bool(ctrl & 0x40), "removed": bool(ctrl & 0x80),
            "impedance": None, "time": f"{y:04d}-{mo:02d}-{day:02d} {hh:02d}:{mm:02d}:{ss:02d}", "ctrl": ctrl}


def decode_181b(d: bytes):
    """Body Composition Scale 2 (untested): ctrl0, ctrl1, date/time, impedance u16, weight u16."""
    if len(d) < 13:
        return None
    c0, c1, y, mo, day, hh, mm, ss, imp, w = struct.unpack_from("<BBHBBBBBHH", d)
    unit, div = _unit(c0)
    return {"model": "Body Composition Scale 2 (0x181B)", "weight": w / div, "unit": unit,
            "stable": bool(c1 & 0x20), "momentary": False, "removed": bool(c1 & 0x80),
            "impedance": imp if (c1 & 0x02) and 0 < imp < 3000 else None,
            "time": f"{y:04d}-{mo:02d}-{day:02d} {hh:02d}:{mm:02d}:{ss:02d}", "ctrl": c1}


def is_final(r, body: bool) -> bool:
    """Stable, not removed, not momentary (bit6 = not held long enough, not stored)."""
    return r["stable"] and not r["removed"] and not r["momentary"] and (r["impedance"] or not body)


def describe(r) -> str:
    if r["removed"]:
        state = "stepped off"
    elif r["stable"] and r["momentary"]:
        state = "momentary (not saved)"
    elif r["stable"]:
        state = "FINAL"
    else:
        state = "measuring"
    s = f"{r['weight']:7.2f} {r['unit']:3s}  {state}"
    if r["impedance"]:
        s += f"  impedance {r['impedance']} ohm"
    return s


# ---------------------------------------------------------------- BLE helpers

def _is_scale(d, a):
    sd = a.service_data or {}
    return UUID_WEIGHT in sd or UUID_BODY in sd or (a.local_name or "") in ("MI SCALE2", "MIBFS")


async def find_scale(wait: float):
    print("Waiting for the scale (tap it or step on it to wake it)...", flush=True)
    dev = await BleakScanner.find_device_by_filter(_is_scale, timeout=wait)
    if dev is None:
        sys.exit("scale not seen: wake it and try again")
    print(f"found {dev.address}", flush=True)
    return dev


async def cmd_1542(c: BleakClient, payload: bytes, wait: float = 2.5):
    """Send an allowed command to 0x1542 and return its notifications."""
    if len(payload) < 2 or (payload[0], payload[1]) not in ALLOWED_1542:
        raise ValueError(f"refused 0x1542 command {payload.hex()} (not in the allow-list)")
    replies = []
    await c.start_notify(CHAR_1542, lambda _h, b: replies.append(bytes(b)))
    await c.write_gatt_char(CHAR_1542, payload, response=True)
    await asyncio.sleep(wait)
    await c.stop_notify(CHAR_1542)
    return replies


def fmt_reply(b: bytes) -> str:
    s = b.hex()
    if len(b) == 5 and b[0] == 0x10:
        s += f"  ({STATUS.get(b[4], 'status %#04x' % b[4])})"
    return s


# ---------------------------------------------------------------- commands

async def do_watch(a):
    last, saved, seen = {}, set(), set()
    done = asyncio.Event()

    def on_adv(dev, adv):
        sd = adv.service_data or {}
        for uuid, dec, body in ((UUID_BODY, decode_181b, True), (UUID_WEIGHT, decode_181d, False)):
            if uuid not in sd:
                continue
            data = bytes(sd[uuid])
            if dev.address not in seen:
                seen.add(dev.address)
                print(f"found {adv.local_name or dev.name or '?'} at {dev.address} (RSSI {adv.rssi})", flush=True)
            if last.get(dev.address) == data:
                return
            last[dev.address] = data
            r = dec(data)
            if r is None:
                print(f"  short payload {data.hex()}")
                return
            print("  " + describe(r) + (f"  raw={data.hex()}" if a.raw else ""), flush=True)
            if is_final(r, body) and (dev.address, data) not in saved:
                saved.add((dev.address, data))
                if not a.no_csv:
                    new = not CSV_PATH.exists()
                    with CSV_PATH.open("a", newline="") as f:
                        w = csv.writer(f)
                        if new:
                            w.writerow(["pc_time", "address", "model", "weight", "unit", "impedance_ohm", "scale_time", "raw"])
                        w.writerow([dt.datetime.now().isoformat(timespec="seconds"), dev.address, r["model"],
                                    f"{r['weight']:.2f}", r["unit"], r["impedance"] or "", r["time"], data.hex()])
                if a.once:
                    done.set()
            return

    print("Listening for Mi scale broadcasts. Step on the scale (Ctrl+C to stop)...", flush=True)
    async with BleakScanner(detection_callback=on_adv):
        try:
            await (asyncio.wait_for(done.wait(), a.timeout) if a.timeout else done.wait())
        except asyncio.TimeoutError:
            print("timeout" + ("" if seen else ": no Mi scale seen (wake it)"))


async def do_info(a):
    dev = await find_scale(a.wait)
    async with BleakClient(dev, timeout=20) as c:
        for k, u in DIS.items():
            try:
                print(f"{k:9s} {bytes(await c.read_gatt_char(u)).decode(errors='replace').strip(chr(0))}")
            except Exception as e:
                print(f"{k:9s} read failed: {e}")
        t = bytes(await c.read_gatt_char(CURRENT_TIME))
        y, mo, d, h, mi, s = struct.unpack_from("<HBBBBB", t)
        print(f"clock     {y:04d}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}:{s:02d}")
        print(f"0x1542    {bytes(await c.read_gatt_char(CHAR_1542)).hex()} (\"mode\")")
        r = await cmd_1542(c, bytes([0x06, 0x10, 0x00, 0x02]))
        state = {0x07: "off", 0x08: "on"}.get(r[0][4], r[0].hex()) if r and len(r[0]) >= 5 else "no reply"
        print(f"small-things mode {state}")


async def do_history(a):
    dev = await find_scale(a.wait)
    q: asyncio.Queue = asyncio.Queue()
    raw_log, records = [], []
    async with BleakClient(dev, timeout=20) as c:
        await c.start_notify(HISTORY, lambda _h, b: q.put_nowait(bytes(b)))

        async def get(t=5.0):
            try:
                v = await asyncio.wait_for(q.get(), t)
                raw_log.append(v.hex())
                return v
            except asyncio.TimeoutError:
                return None

        async def count():
            await c.write_gatt_char(HISTORY, b"\x01" + HISTORY_ID, response=True)
            v = await get()
            return struct.unpack_from("<H", v, 1)[0] if v and len(v) >= 3 and v[0] == 1 else None

        n1 = await count()
        print(f"stored records: {n1}")
        if n1:
            await c.write_gatt_char(HISTORY, b"\x02", response=True)
            while (v := await get(8.0)) is not None and len(v) % 10 == 0:
                for i in range(0, len(v), 10):
                    r = decode_181d(v[i:i + 10])
                    records.append((r, v[i:i + 10]))
                    if not a.quiet:
                        print(f"  {r['time']}  {describe(r)}")
            await c.write_gatt_char(HISTORY, b"\x03", response=True)  # stop, as the app does
        n2 = await count()
        print(f"records on the scale now: {n2}")
        if a.erase and n1 and len(records) == n1:
            if input(f"Type ERASE to delete all {n1} records from the scale: ").strip() == "ERASE":
                await c.write_gatt_char(HISTORY, b"\x04" + HISTORY_ID, response=True)
                await asyncio.sleep(1)
                print(f"erased; records now: {await count()}")
            else:
                print("not erased")
        elif a.erase:
            print("not erasing: not every record was received")
        await c.stop_notify(HISTORY)
    AUDIT.mkdir(exist_ok=True)
    out = AUDIT / f"history-{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["scale_time", "weight", "unit", "ctrl", "raw"])
        for r, raw in records:
            w.writerow([r["time"], f"{r['weight']:.2f}", r["unit"], f"0x{r['ctrl']:02x}", raw.hex()])
    print(f"saved {out}")


async def do_clock(a):
    dev = await find_scale(a.wait)
    async with BleakClient(dev, timeout=20) as c:
        def show(b):
            y, mo, d, h, mi, s = struct.unpack_from("<HBBBBB", b)
            return f"{y:04d}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}:{s:02d}"
        print("scale clock:", show(bytes(await c.read_gatt_char(CURRENT_TIME))))
        if not a.show:
            n = dt.datetime.now()
            await c.write_gatt_char(CURRENT_TIME, struct.pack("<HBBBBBBBB", n.year, n.month, n.day, n.hour,
                                                              n.minute, n.second, n.isoweekday(), 0, 0), response=True)
            print("set to     :", show(bytes(await c.read_gatt_char(CURRENT_TIME))))


async def do_unit(a):
    dev = await find_scale(a.wait)
    async with BleakClient(dev, timeout=20) as c:
        for r in await cmd_1542(c, bytes([0x06, 0x04, 0x00, UNITS[a.unit]])):
            print("reply", fmt_reply(r))


async def do_mode(a):
    dev = await find_scale(a.wait)
    arg = {"off": 0, "on": 1, "query": 2}[a.state]
    async with BleakClient(dev, timeout=20) as c:
        for r in await cmd_1542(c, bytes([0x06, 0x10, 0x00, arg])):
            note = {0x07: "  (mode off)", 0x08: "  (mode on)"}.get(r[4], "") if arg == 2 and len(r) >= 5 else ""
            print("reply", fmt_reply(r) + note)


async def do_onefoot(a):
    dev = await find_scale(a.wait)
    done = asyncio.Event()
    t0 = time.monotonic()

    def cb(_h, b):
        b = bytes(b)
        if len(b) >= 6 and b[:3] == b"\x10\x06\x0f":
            v = b[4] | (b[5] << 8)
            print(f"  {'running ' if b[3] == 1 else 'FINISHED'} {v / 10:5.1f} s", flush=True)
            if b[3] == 2:
                done.set()
        else:
            print(f"  +{time.monotonic() - t0:4.1f}s {fmt_reply(b)}", flush=True)

    async with BleakClient(dev, timeout=20) as c:
        await c.start_notify(CHAR_1542, cb)
        payload = bytes([0x06, 0x0F, 0x00, 0x00])
        assert (payload[0], payload[1]) in ALLOWED_1542
        await c.write_gatt_char(CHAR_1542, payload, response=True)
        print(">>> Step on and stand on ONE foot as long as you can. <<<", flush=True)
        try:
            await asyncio.wait_for(done.wait(), a.timeout)
        except asyncio.TimeoutError:
            print("timeout: no result")
        await c.stop_notify(CHAR_1542)


async def do_gatt(a):
    dev = await find_scale(a.wait)
    lines = []
    async with BleakClient(dev, timeout=20) as c:
        for s in c.services:
            lines.append(f"SERVICE {s.uuid}  {s.description}")
            for ch in s.characteristics:
                lines.append(f"  CHAR {ch.uuid} h=0x{ch.handle:04x} [{','.join(ch.properties)}]  {ch.description}")
                if "read" in ch.properties:
                    try:
                        v = bytes(await c.read_gatt_char(ch))
                        txt = "".join(chr(x) if 32 <= x < 127 else "." for x in v)
                        lines.append(f"    value: {v.hex()}  '{txt}'")
                    except Exception as e:
                        lines.append(f"    read failed: {e!r}")
    AUDIT.mkdir(exist_ok=True)
    (AUDIT / "gatt-dump.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


async def do_timing(a):
    rows, t0 = [], time.monotonic()
    AUDIT.mkdir(exist_ok=True)
    out = AUDIT / f"adv-timing-{dt.datetime.now():%Y%m%d-%H%M%S}.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "rssi", "service_data"])

        def cb(dev, adv):
            if not _is_scale(dev, adv):
                return
            data = (adv.service_data or {}).get(UUID_WEIGHT, b"")
            r = (round(time.monotonic() - t0, 3), adv.rssi, bytes(data).hex())
            rows.append(r); w.writerow(r); f.flush()

        print(f"Logging broadcasts for {a.minutes} min to {out}", flush=True)
        async with BleakScanner(detection_callback=cb):
            for m in range(int(a.minutes)):
                await asyncio.sleep(60)
                print(f"  [{m + 1} min] {len(rows)} broadcasts, last at {rows[-1][0]:.0f}s" if rows
                      else f"  [{m + 1} min] none yet", flush=True)
    if len(rows) > 1:
        ts = [r[0] for r in rows]
        gaps = [y - x for x, y in zip(ts, ts[1:]) if y - x > 2]
        print(f"{len(rows)} broadcasts from {ts[0]:.0f}s to {ts[-1]:.0f}s; "
              f"quiet gaps >2 s: median {statistics.median(gaps):.1f}s, max {max(gaps):.1f}s" if gaps else "")


# ---------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wait", type=float, default=180, help="seconds to wait for the scale to wake (default 180)")
    sub = ap.add_subparsers(dest="cmd")

    w = sub.add_parser("watch", help="print weighings from broadcasts (default)")
    for p in (ap, w):  # also accept the old top-level flags: miscale.py --once
        p.add_argument("--raw", action="store_true", help="print raw service data")
        p.add_argument("--once", action="store_true", help="exit after the first final reading")
        p.add_argument("--timeout", type=float, default=0, help="stop after N seconds (0 = until Ctrl+C)")
        p.add_argument("--no-csv", action="store_true", help="don't append to measurements.csv")
    sub.add_parser("info", help="versions, clock, small_things mode (read-only)")
    h = sub.add_parser("history", help="download stored weighings (no erase by default)")
    h.add_argument("--quiet", action="store_true", help="only print counts")
    h.add_argument("--erase", action="store_true", help="after a complete download, erase (asks for ERASE)")
    c = sub.add_parser("clock", help="set the scale clock to PC time")
    c.add_argument("--show", action="store_true", help="only read the clock")
    u = sub.add_parser("unit", help="set the display unit")
    u.add_argument("unit", choices=list(UNITS))
    m = sub.add_parser("mode", help="small_things mode on/off/query")
    m.add_argument("state", choices=["on", "off", "query"])
    o = sub.add_parser("onefoot", help="One-Foot balance test")
    o.add_argument("--timeout", type=float, default=120)
    sub.add_parser("gatt", help="read-only GATT dump")
    t = sub.add_parser("timing", help="passive broadcast timing log")
    t.add_argument("--minutes", type=float, default=25)

    a = ap.parse_args()
    fn = {None: do_watch, "watch": do_watch, "info": do_info, "history": do_history, "clock": do_clock,
          "unit": do_unit, "mode": do_mode, "onefoot": do_onefoot, "gatt": do_gatt, "timing": do_timing}[a.cmd]
    try:
        asyncio.run(fn(a))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
