"""Constants for the GPS Jamming Monitor integration."""

DOMAIN = "gps_jamming"

DEFAULT_HOST = "local-gpsd"
DEFAULT_PORT = 2947
SCAN_INTERVAL_SECONDS = 30

# Fired on the event bus whenever the receiver's jamming state changes.
EVENT_JAMMING_STATE_CHANGED = "gps_jamming_state_changed"

# UBX messages (hex, including sync chars and checksum).
UBX_MON_HW_POLL = "b5620a0900001343"
# CFG-ITFM: enable=1, broadband threshold 3 dB, CW threshold 15 dB, antenna=active.
UBX_CFG_ITFM_ENABLE = "b56206390800f3ac62ad1e23000036e5"

# Value lookups for UBX-MON-HW fields. Jamming state 0 means the receiver's
# interference monitor is disabled, so the coordinator re-sends CFG-ITFM.
# (run.sh in the gpsd add-on has its own copy of the CFG-ITFM hex; keep them in sync.)
JAMMING_STATES = {0: "unknown", 1: "ok", 2: "warning", 3: "critical"}
ANTENNA_STATES = {0: "init", 1: "unknown", 2: "ok", 3: "short", 4: "open"}
ANTENNA_POWER = {0: "off", 1: "on", 2: "unknown"}
