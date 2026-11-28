#!/usr/bin/with-contenv bashio
DEVICE=$(bashio::config 'device')
bashio::log.info "Starting gpsd on ${DEVICE}"
gpsd -N -G -n -D 1 "${DEVICE}" &
GPSD_PID=$!
# Enable the u-blox jamming/interference monitor (UBX-CFG-ITFM):
# enable=1, broadband threshold 3 dB, CW threshold 15 dB, antenna=active.
# The receiver forgets this when it loses power, so re-apply on every start.
# bashio enables errexit/pipefail, so a failed send must not end the script
# (that would stop the add-on). The integration re-sends it anyway.
sleep 8
if printf '?DEVICE={"path":"%s","hexdata":"b56206390800f3ac62ad1e23000036e5"};\n' "${DEVICE}" \
  | timeout 3 nc 127.0.0.1 2947 >/dev/null 2>&1; then
  bashio::log.info "Sent jamming monitor config (CFG-ITFM) to receiver"
else
  bashio::log.warning "Could not send CFG-ITFM to gpsd; the integration will retry"
fi
wait "${GPSD_PID}"
