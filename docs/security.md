# Security and privacy

What anyone within Bluetooth range can do to this scale, based on what we read in the firmware and tested ourselves on 2026-12-04. Range indoors is typically 10–30 m (the PC saw it at -54 to -66 dBm in the next room) *[I for range]*.

## The short version
- **There is no pairing, PIN or authentication on anything.** Every read and write below works from any phone or PC with no prior contact. *[C: firmware has no security handling on these characteristics; every test here was done unpaired]*
- **Every weighing is broadcast in the clear** for about 15 minutes after it happens. *[C]*
- **Firmware updates are accepted from anyone.** The only checks are a size limit, the "BBBB" tag and checksums the sender computes itself. No signature. *[C]*
- The scale holds no passwords, keys or network access. Risks are **privacy** (household weights and times) and **tampering** (wrong data, a bricked or reprogrammed scale), not access to your other devices.

## What an outsider in range can do
| Action | How | Effect | Tested by us |
|---|---|---|---|
| Read each weighing live | listen to broadcasts (0x181D service data) | weight, unit, scale time, every time someone steps on it | yes |
| Read the full history | `01 id` / `02` on `…2a2f` | all stored weighings of everyone in the household (75 records with dates) | yes |
| Erase the history | `04 id` ack, or **`06 12 00 00`** (erases both history sectors, then reboots) | stored records gone (data loss before your app syncs) | no (by design) |
| Change the unit | `06 04 00 u` on 0x1542 | display and data in lb/jin | yes |
| Set a wrong clock | write 0x2A2B | wrong timestamps on new records | yes (correct time) |
| Run tests/modes | `06 0F`, `06 10` | harmless but uninvited | yes |
| Send factory commands to the weighing chip | `04 01/02/03` on 0x1542 | unknown (possibly calibration) | no |
| **Replace the firmware** | OAD on 0x1531/0x1532 | brick the scale, or a modified firmware that lies about weights, broadcasts something else or locks out updates | no |
| Track the device | static public MAC `xx:xx:xx:xx:xx:xx`, fixed name | the scale is recognisable over time | yes |

## What's not at risk
- No Wi-Fi, no internet: it can't be used to reach your network.
- No secrets stored on it; the Zepp/openScale accounts are on your phone, not the scale.
- Weighing accuracy can't be changed over Bluetooth **except** through the untested factory commands or a firmware replacement.

## Practical advice
- For a home scale this is low risk. The realistic exposure is a neighbour or passer-by quietly logging household weights.
- To reduce it: sync often (openScale) so little stays on the scale; take the batteries out when away for a long time.
- Don't rely on the scale's history as the only copy: anyone can erase it, and Zepp Life erases it on purpose after each sync.
- A custom firmware could lock the update service and require a code for history access. An `ota-lock` image is built and checked (custom-firmware.md) but not flashed; it needs a recovery path first.

## Evidence
protocol.md (command map, tests), reverse-engineering.md (OAD checks, no crypto in the image), device.md (advertising timing), log.md.
