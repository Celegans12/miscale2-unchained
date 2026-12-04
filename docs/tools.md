# Tools

## Setup (done 2026-12-04)
- `<project>\.venv`: Python 3.14 venv with `bleak` 3.1.0 (WinRT BLE backend) and `capstone` 5.0.7. Recreate: `py -3.14 -m venv .venv` then `.venv\Scripts\python -m pip install bleak capstone`.

## miscale.py (the one tool, since 2026-12-04)
Run from `<project>` in PowerShell: `.venv\Scripts\python miscale.py <command>` (or `.\run-scale.cmd <command>`). Wake the scale (tap or step on it) before any command that connects; it waits up to 180 s (`--wait N`). `--help` on each command lists its options.

| Command | What it does | Writes to the scale? |
|---|---|---|
| *(none)* / `watch` | prints each weighing from the broadcasts; final ones go to `measurements.csv`. `--once`, `--raw`, `--timeout N`, `--no-csv` | no (passive) |
| `info` | serial, hardware and firmware version, clock, small_things mode | only the mode query `06 10 00 02` |
| `history` | downloads stored weighings to `device-audit/history-<time>.csv`, then sends `03` stop like the app. `--quiet` | no erase. `--erase` erases only after a complete download and a typed `ERASE` |
| `clock` | sets the clock to PC time (rerun after a battery change). `--show` only reads | yes (Current Time) |
| `unit kg\|lb\|jin` | sets the display unit (`06 04 00 u`) | yes |
| `mode on\|off\|query` | small_things toggle (`06 10`; effect unknown, leave off) | yes |
| `onefoot` | One-Foot balance test (`06 0F`), prints the time | yes (starts the test) |
| `gatt` | read-only dump to `device-audit/gatt-dump.txt` | no |
| `timing` | passive broadcast log to `device-audit/adv-timing-<time>.csv`. `--minutes N` | no |

**Built-in safety:** only `(06,04)`, `(06,0F)` and `(06,10)` can be sent to 0x1542 (`ALLOWED_1542`); the factory `04 xx` and all other sub-commands are refused before anything is sent (tested offline). The history ack/erase needs `--erase` plus typed confirmation. `measurements.csv` and `device-audit/history-*` are personal data: keep them local.

Verified 2026-12-04: help and parsing for every command, decoders on captured packets, allow-list refusals; `info` live on the scale.

Replaced scripts (removed 2026-12-04, all covered above): `gatt_dump.py`, `set_clock.py`, `history.py`, `set_unit.py`, `onefoot.py`, `small_mode.py`, `adv_timing.py`. Older log entries still name them.

## Ghidra in WSL
- Ghidra 12.2 at `~/tools/ghidra_new/ghidra_12.2_PUBLIC` (Java 21) in WSL Ubuntu. Project: `~/mi-scale-re/proj` (`miscale2`), outputs `~/mi-scale-re/out`, copied to `re/out/`.
- Import: `analyzeHeadless ~/mi-scale-re/proj miscale2 -import mi-scale2_V1.0.0.12.fw -processor ARM:LE:32:v5t -loader BinaryLoader -loader-baseAddr 0x19010 -preScript AddRam.java -postScript SeedFuncs.java -postScript ExportAll.java <outdir>`.
- Scripts (`re/ghidra_scripts/`): `AddRam.java` (RAM block 0x400000, vector entry), `SeedFuncs.java` (create functions at every in-image code pointer; handler tables), `ExportAll.java` (decompiled C + strings with callers), `DecompAt.java <out> <addr>…` (force-create Thumb functions and decompile them), `ApplyNames.java <names.txt>` (names from `re/names.txt`).
- `re/base_probe.py` finds the load address (capstone).

## jadx (app decompile)
- jadx 1.5.7 already in WSL at `~/ota-tools/jadx` (Java 21). Work dir `~/mi-scale-re/apk` (`base.apk` → `dex/`, outputs `out20/23/24/25`). Scripts in `re/sh/` (`find_dex.sh`, `jadx3.sh`, `jadx24.sh`, `grep*.sh`). Weight-profile sources copied to `re/out/app/`.
