# GPS Jamming Monitor for Home Assistant

A Home Assistant custom integration that watches a **u-blox GPS receiver for jamming and RF interference**. It reads the receiver's built-in interference monitor through [gpsd](https://gpsd.io/) and exposes it as sensors, a problem binary sensor, long-term statistics, and an event you can automate on.

This repo also contains a small **gpsd add-on** for Home Assistant OS and a ready-made **dashboard view** with graphs over time and an event list.

```
u-blox USB GPS ──► gpsd add-on (TCP 2947) ──► GPS Jamming Monitor ──► sensors / history / logbook / events
```

---

## In plain terms

Besides giving your location, a u-blox GPS chip can tell when something nearby is **drowning out the GPS signal**. That is called *jamming* or *interference*. It can be a deliberate jammer, or accidental noise from electronics such as USB 3 ports, cheap power supplies or TV boosters. This integration checks the chip every 30 seconds and shows the result in Home Assistant.

| Jamming state | Meaning | What to do |
|---|---|---|
| **ok** | No significant interference. | Nothing. |
| **warning** | Interference detected, but the receiver still has a position fix. | Check the time in the event list. Did something new get switched on near the receiver? |
| **critical** | Strong interference. The fix is lost or unreliable. | As above. If it persists, move the receiver away from other electronics (USB extension cable). |
| **unknown** | The chip's detector is off (briefly, after the receiver is plugged in). | Wait a minute. The integration turns it back on automatically. |
| *unavailable* | Home Assistant can't reach gpsd or the receiver. | See [Troubleshooting](#troubleshooting). |

---

## Requirements

- A **u-blox** receiver that supports `UBX-MON-HW` and `UBX-CFG-ITFM` (tested on a **u-blox 7** USB puck).
- **gpsd** reachable over TCP, either the included add-on or any gpsd server.
- A 2025 or later Home Assistant release (tested on 2026.11).

## Installation (step by step)

### 1. Run gpsd
**Home Assistant OS:** install the included add-on.
1. Copy the `gpsd-addon/` folder into your Home Assistant `/addons/` folder as `/addons/gpsd/`. Use the *Samba*, *Studio Code Server* or *Terminal & SSH* add-on.
2. Settings → Add-ons → **Add-on store** → ⋮ → **Check for updates**. **GPSD** appears under *Local add-ons*.
3. Install it. On the **Configuration** tab, pick your receiver under `device` (usually `/dev/serial/by-id/usb-u-blox…`).
4. Start it and open the **Log** tab. You should see `Sent jamming monitor config (CFG-ITFM) to receiver`.

**Other setups:** any gpsd works. Note its host and port (default `2947`).

### 2. Install the integration
**With HACS:** HACS → ⋮ → *Custom repositories* → add `https://github.com/WrongLebowski/GPS-Monitor` (type *Integration*) → install **GPS Jamming Monitor**.

**Manually:** copy `custom_components/gps_jamming/` into `/config/custom_components/gps_jamming/`.

Then **restart Home Assistant** (Settings → System → power icon → Restart).

### 3. Add it
Settings → Devices & services → **+ Add integration** → search **GPS Jamming Monitor**. Enter the gpsd host and port. For the add-on these are `local-gpsd` and `2947`, which are the defaults. Then click **Submit**.

### 4. (Optional) Add the dashboard
Open a dashboard → pencil → ⋮ → **Raw configuration editor**, and paste [`dashboard/gps-jamming-view.yaml`](dashboard/gps-jamming-view.yaml) as a new item under `views:`. You get:
- **Now:** tiles for every entity.
- **Jamming flags over time:** a 24 h history graph (state and interference as timeline bars; indicator and noise as lines) and a 30-day statistics graph. The statistics graph needs about 1 h of data before it shows anything.
- **Jamming events:** a logbook list of every state change, with date and time. *"No activity found" is good news.*

---

## Entities

All entities belong to one device named **GPS**.

| Entity | Type | Source (UBX-MON-HW) | Notes |
|---|---|---|---|
| `sensor.gps_jamming_state` | enum: unknown / ok / warning / critical | `flags` bits 2–3 | Attributes: `jamming_indicator`, `noise_per_ms`, `agc_percent`, `antenna`, `antenna_power`, `receiver` |
| `binary_sensor.gps_interference` | `problem` | derived | **on** when the state is warning or critical |
| `sensor.gps_jamming_indicator` | measurement, 0–255 | `jamInd` (byte 45) | Continuous-wave (narrowband) interference level |
| `sensor.gps_noise_level` | measurement | `noisePerMS` (U2 @ 16) | |
| `sensor.gps_agc` | measurement, % | `agcCnt` (U2 @ 18) / 8191 | A sudden drop suggests broadband noise |
| `sensor.gps_antenna` | enum, diagnostic | `aStatus` (U1 @ 20) | init / unknown / ok / short / open |

Numeric sensors use `state_class: measurement`, so the recorder keeps hourly long-term statistics beyond the normal history window.

## Events and automations

Every jamming-state transition fires `gps_jamming_state_changed`:

```yaml
event_type: gps_jamming_state_changed
data:
  from_state: ok
  to_state: warning
  jamming_indicator: 47
  noise_per_ms: 131
  agc_percent: 28.4
```

Example: send a phone notification when interference starts.

```yaml
alias: GPS interference alert
triggers:
  - trigger: state
    entity_id: binary_sensor.gps_interference
    to: "on"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: GPS interference
      message: >-
        Jamming state {{ states('sensor.gps_jamming_state') }},
        indicator {{ states('sensor.gps_jamming_indicator') }}
```

---

## How it works

### Receiver configuration (UBX-CFG-ITFM)
u-blox 7 receivers ship with the interference monitor **disabled** and keep no settings across power loss. The monitor is enabled in three places:
1. The add-on's `run.sh`, about 8 s after gpsd starts.
2. The integration's `async_setup_entry`.
3. The coordinator, whenever MON-HW reports jamming state `0`.

Packet: `b5 62 06 39 08 00 f3 ac 62 ad 1e 23 00 00 36 e5`

| Field | Value | Meaning |
|---|---|---|
| `enable` | 1 | Interference detection on |
| `bbThreshold` | 3 dB | Broadband threshold (u-blox default) |
| `cwThreshold` | 15 dB | Continuous-wave threshold (u-blox default) |
| `antSetting` | 2 | Active antenna |
| `enable2` | 0 | Aux-band scan (n/a on single-band receivers) |

### Polling (UBX-MON-HW)
Every 30 s the coordinator opens a gpsd session and does the following:
1. Sends `?WATCH={"enable":true,"raw":1};`
2. Takes the receiver path from the `DEVICES` reply.
3. Sends `?DEVICE={"path":"…","hexdata":"b5620a0900001343"};`
4. Decodes the first `b5620a09…` hex packet after checking its length and Fletcher checksum.

Sessions time out after 8 s. A failure marks entities unavailable until the next good poll. The integration never opens the serial port itself, so it runs alongside Home Assistant's built-in **GPSD** integration.

### Code layout
| File | Purpose |
|---|---|
| `__init__.py` | Entry setup/unload; enables CFG-ITFM, first refresh, forwards platforms |
| `config_flow.py` | UI setup (host/port); validates with a live MON-HW poll; unique ID `host:port` |
| `coordinator.py` | `DataUpdateCoordinator` (30 s); re-enables CFG-ITFM; fires events on transitions |
| `gpsd.py` | Minimal asyncio gpsd client and UBX-MON-HW decoder |
| `entity.py`, `sensor.py`, `binary_sensor.py` | Entities |
| `const.py` | Constants, UBX packets, poll interval (`SCAN_INTERVAL_SECONDS`) |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| All entities *unavailable* | gpsd stopped or receiver unplugged | Start the GPSD add-on; reseat the USB cable; check the add-on log. |
| State stuck on *unknown* | CFG-ITFM not accepted | Restart the GPSD add-on and look for `Sent jamming monitor config` in its log. |
| Setup: "Could not connect to gpsd" | Wrong host/port or gpsd not running | With the add-on, use `local-gpsd` / `2947`. |
| Setup: "no GPS receiver attached" | gpsd has no device | Replug the receiver and restart gpsd. |
| Setup: "did not answer a u-blox MON-HW poll" | Not a u-blox receiver, or the receiver is in NMEA-only mode | Use a u-blox receiver with UBX output enabled. |
| 30-day graph: "No statistics found" | Less than ~1 h of data | Wait for the next hourly statistics run. |
| Frequent *warning* with low AGC | Local RF noise (USB 3, cheap PSUs) | Use a USB 2 port or a 1–2 m extension cable away from the host. |

## Limitations
- One receiver per gpsd server (the first device gpsd reports).
- u-blox 7 hardware detects jamming and interference only. It **cannot detect spoofing**.
- To change the thresholds, edit the CFG-ITFM payload in both `const.py` and `gpsd-addon/run.sh`, and recompute the UBX checksum.

## Changelog
- **1.0.1** (2026-11-27): gpsd client handles oversized lines and JSON-escapes the device path; config flow validates the port; add-on 1.0.6 no longer stops if the startup CFG-ITFM send fails. Added the MIT license.
- **1.0.0** (2026-11-27): first release. Jamming state, interference, jamming indicator, noise, AGC and antenna entities; `gps_jamming_state_changed` event; gpsd add-on 1.0.5; dashboard view.

## License

[MIT](LICENSE) © 2026 WrongLebowski

