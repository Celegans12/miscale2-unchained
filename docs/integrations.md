# Integrations (getting weighings into other apps)

## Google Fit (checked 2026-12-04)
- **No PC route.** Google closed sign-ups for the Fit APIs on 2024-05-01 and supports them (incl. the REST API) only until the end of 2026 *[S: developer.android.com Fit migration FAQ, 2026]*. We can't create a new Fit API client, and anything built now would stop within weeks.
- Replacement: **Health Connect** (on-device store on Android, no cloud endpoint) for apps; the Google Health API for cloud. Reports say the consumer Google Fit app is being replaced by a Google Health app by the end of 2026 *[S: Wikipedia, unconfirmed by Google docs]*.
- So the path is **on the phone → Health Connect**, which Google's fitness app reads.

## Phone options
- **openScale** (open source, F-Droid) supports the Mi Scale 2; **openScale sync** exports to Health Connect (export-only by default) *[S: F-Droid, openScale-sync releases]*. No Xiaomi account. Recommended.
- **Zepp Life** (official Xiaomi/Huami) also works, but needs a Huami account and sends the data to their servers; it sends the history ack (`04 <id>`) after every complete sync, which erases the scale's stored records *[C: Zepp Life app code]*.
- Either way the scale **stores stable weighings** (72 records seen), so readings taken while the phone is away are picked up at the next sync *[C: history.py]*.

## Chosen setup (2026-12-04): openScale + openScale sync → Health Connect
- Versions checked on GitHub: **openScale v3.1.4** and **openScale sync v0.6.4** (both released 2026-10-31). openScale lists "Xiaomi Mi scale v1 and v2" as supported. openScale sync: F-Droid `com.health.openscale.sync` or Google Play `com.health.openscale.sync.oss`; targets Health Connect, MQTT (with Home Assistant discovery), InfluxDB, webhooks and more *[S: GitHub READMEs]*.
- Health Connect sync handles **one selected openScale user**; MQTT/InfluxDB/webhooks keep all users apart.
- The first sync from the scale may import all 72 stored records, many dated 1970, and other people's weights. Set up a user per person first so openScale sorts them by weight; skip or delete 1970-dated entries before turning on the Health Connect export *[I]*.
- **Status 2026-12-04: working.** User set up openScale + openScale sync; weighings reach Health Connect.
