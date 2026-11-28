"""Minimal async gpsd client for polling u-blox UBX-MON-HW."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass

from .const import ANTENNA_POWER, ANTENNA_STATES, JAMMING_STATES, UBX_MON_HW_POLL

# With "raw":1, gpsd echoes binary receiver packets as lowercase hex strings.
# A MON-HW packet starts with sync chars b5 62, class 0x0a, id 0x09.
_MON_HW_RE = re.compile(r"b5620a09[0-9a-f]+")


class GpsdError(Exception):
    """Raised when gpsd or the receiver cannot be queried."""


@dataclass
class MonHw:
    """Decoded UBX-MON-HW hardware status."""

    jamming_state_code: int
    jamming_state: str
    jamming_indicator: int
    noise_per_ms: int
    agc_count: int
    agc_percent: float
    antenna_status: str
    antenna_power: str


def parse_mon_hw(packet: bytes) -> MonHw:
    """Decode a full UBX-MON-HW packet (sync chars through checksum)."""
    # Frame layout: sync(2) class(1) id(1) length(2, little-endian) payload checksum(2)
    if len(packet) < 8 or packet[:4] != b"\xb5\x62\x0a\x09":
        raise GpsdError("Not a MON-HW packet")
    length = packet[4] | (packet[5] << 8)
    payload = packet[6 : 6 + length]
    # Byte 45 (jamInd) is the last field we read, so need at least 46 bytes.
    if len(payload) < 46 or len(payload) != length:
        raise GpsdError(f"Truncated MON-HW payload ({len(payload)} of {length} bytes)")
    # UBX 8-bit Fletcher checksum over class, id, length and payload.
    ck_a = ck_b = 0
    for byte in packet[2 : 6 + length]:
        ck_a = (ck_a + byte) & 0xFF
        ck_b = (ck_b + ck_a) & 0xFF
    if packet[6 + length : 8 + length] != bytes((ck_a, ck_b)):
        raise GpsdError("MON-HW checksum mismatch")

    # Payload offsets from the u-blox 7 protocol spec (UBX-MON-HW).
    noise = int.from_bytes(payload[16:18], "little")  # noisePerMS
    agc = int.from_bytes(payload[18:20], "little")  # agcCnt, 0..8191
    code = (payload[22] >> 2) & 0x03  # flags bits 2-3: jammingState
    return MonHw(
        jamming_state_code=code,
        jamming_state=JAMMING_STATES[code],
        jamming_indicator=payload[45],
        noise_per_ms=noise,
        agc_count=agc,
        agc_percent=round(agc * 100 / 8191, 1),
        antenna_status=ANTENNA_STATES.get(payload[20], "unknown"),
        antenna_power=ANTENNA_POWER.get(payload[21], "unknown"),
    )


async def async_gpsd_session(
    host: str,
    port: int,
    send_hex: list[str] | None = None,
    want_mon_hw: bool = False,
    timeout: float = 8.0,
) -> tuple[str | None, MonHw | None]:
    """Connect to gpsd, find the receiver, optionally send UBX and read MON-HW.

    Returns (device_path, mon_hw). device_path is None when gpsd has no receiver.
    """
    to_send = list(send_hex or [])
    if want_mon_hw:
        to_send.append(UBX_MON_HW_POLL)

    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port, limit=1 << 20), 5
        )
    except (OSError, asyncio.TimeoutError) as err:
        raise GpsdError(f"Cannot connect to gpsd at {host}:{port}: {err}") from err

    path: str | None = None
    result: MonHw | None = None
    sent = False
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    try:
        # Subscribe with raw=1 so gpsd forwards the receiver's binary UBX replies
        # as hex. gpsd answers with a DEVICES line listing attached receivers.
        writer.write(b'?WATCH={"enable":true,"raw":1};\n')
        await writer.drain()
        while (remaining := deadline - loop.time()) > 0:
            try:
                line = await asyncio.wait_for(reader.readline(), remaining)
            except asyncio.TimeoutError:
                break
            except ValueError as err:  # line longer than the stream limit
                raise GpsdError(f"Oversized line from gpsd: {err}") from err
            if not line:
                break
            text = line.decode(errors="ignore").strip()

            if path is None and text.startswith('{"class":"DEVICES"'):
                try:
                    devices = json.loads(text).get("devices", [])
                except ValueError:
                    devices = []
                if devices:
                    path = devices[0].get("path")
                else:
                    break  # gpsd is up but no receiver attached

            # Once the receiver path is known, send the UBX commands through
            # gpsd's ?DEVICE passthrough, which writes the bytes to the receiver.
            if path and not sent:
                for hexdata in to_send:
                    command = json.dumps({"path": path, "hexdata": hexdata})
                    writer.write(f"?DEVICE={command};\n".encode())
                await writer.drain()
                sent = True
                if not want_mon_hw:
                    await asyncio.sleep(0.5)  # give gpsd time to forward it
                    break

            # Scan the incoming lines for the MON-HW reply to our poll.
            if want_mon_hw and sent:
                match = _MON_HW_RE.search(text)
                if match:
                    hexstr = match.group(0)
                    # Trim to an even length so bytes.fromhex() accepts it.
                    try:
                        result = parse_mon_hw(bytes.fromhex(hexstr[: len(hexstr) // 2 * 2]))
                    except (GpsdError, ValueError):
                        continue  # wait for the next one
                    break
    except OSError as err:
        raise GpsdError(f"gpsd connection error: {err}") from err
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
    return path, result
