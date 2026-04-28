#!/usr/bin/env python3
"""
plc_proxy.py
MC Protocol 3E Binary transparent proxy + dashboard reader

ทำงานแทน read_plc.py โดยทำ 2 อย่างพร้อมกัน:
  1. รับ connection จาก SCADA แล้ว forward ทุก request ไปยัง PLC จริง
  2. อ่านค่า device ทุก READ_INTERVAL วินาที แล้วส่งไปที่ dashboard

สิ่งที่ต้องทำฝั่ง SCADA: เปลี่ยน IP ของ PLC จาก PLC_IP เป็น IP ของเครื่องที่รัน proxy นี้
(port ยังคงเป็น 7007 เหมือนเดิม ไม่ต้องแตะ PLC เลย)
"""

import asyncio
import struct
import logging
import json
import urllib.request
import urllib.error

# ==========================================
# CONFIGURATION
# ==========================================
PLC_IP           = "192.168.3.40"
PLC_PORT         = 7007

PROXY_HOST       = "0.0.0.0"   # รับ connection จากทุก interface
PROXY_PORT       = 7007         # SCADA เชื่อมต่อมาที่ port นี้

DEVICE           = "D"
DEVICE_NUMBER    = 511          # D511
READ_INTERVAL    = 2.0          # วินาที
API_URL          = "http://192.168.106.48/plc/api.php"
MONITORING_TIMER = 0x0010       # 16 × 250 ms = 4 วินาที timeout ฝั่ง PLC

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
log = logging.getLogger(__name__)

# ==========================================
# MC Protocol 3E Binary frame builder/parser
# ==========================================

# Device code สำหรับ Mitsubishi PLC (Binary mode)
_DEVICE_CODES = {
    "D": 0xA8, "M": 0x90, "X": 0x9C, "Y": 0x9D,
    "W": 0xB4, "L": 0x92, "F": 0x93, "B": 0xA0,
    "R": 0xAF, "Z": 0xCC, "T": 0xC1, "C": 0xC5,
}

# 3E frame: header คือ 9 bytes แรกเสมอ, bytes 7-8 (LE) บอก data length ที่ตามมา
_HEADER_LEN = 9


def build_batch_read_word(device_char, device_num, count=1):
    """สร้าง MC Protocol 3E Binary batchread_wordunits request"""
    code = _DEVICE_CODES.get(device_char.upper(), 0xA8)
    body = (
        struct.pack("<HH", 0x0401, 0x0000)  # command: batch read word
        + struct.pack("<I", device_num)[:3]  # head device number (3 bytes LE)
        + bytes([code])                      # device code
        + struct.pack("<H", count)           # number of points
    )
    data_len = 2 + len(body)  # timer (2 bytes) + body
    return (
        bytes([0x50, 0x00,        # subheader
               0x00,              # network no.
               0xFF,              # PC no.
               0xFF, 0x03,        # IO no. (CPU)
               0x00])             # channel
        + struct.pack("<H", data_len)
        + struct.pack("<H", MONITORING_TIMER)
        + body
    )


def decode_word_response(frame, count=1):
    """แยกค่า word จาก 3E Binary response frame, คืน list ของ signed int"""
    if len(frame) < _HEADER_LEN + 2:
        raise ValueError(f"Response too short: {len(frame)} bytes")
    end_code = struct.unpack_from("<H", frame, _HEADER_LEN)[0]
    if end_code != 0x0000:
        raise RuntimeError(f"PLC returned error code 0x{end_code:04X}")
    values = []
    for i in range(count):
        raw = struct.unpack_from("<H", frame, _HEADER_LEN + 2 + i * 2)[0]
        values.append(raw - 0x10000 if raw >= 0x8000 else raw)
    return values


async def read_frame(reader):
    """อ่าน 1 frame MC Protocol 3E จาก StreamReader (header 9 bytes + data body)"""
    header = await reader.readexactly(_HEADER_LEN)
    data_len = struct.unpack_from("<H", header, 7)[0]
    body = await reader.readexactly(data_len)
    return header + body


# ==========================================
# PLC Gateway: จัดการ connection เดียวกับ PLC
# ==========================================

class PLCGateway:
    """เก็บ TCP connection เดียวกับ PLC และ serialize ทุก request ด้วย asyncio.Lock"""

    def __init__(self):
        self._reader = None
        self._writer = None
        self._lock = asyncio.Lock()

    def _is_connected(self):
        return self._writer is not None and not self._writer.is_closing()

    async def ensure_connected(self):
        """ต่อใหม่กับ PLC ถ้ายังไม่ได้เชื่อมต่อหรือหลุดไป"""
        while not self._is_connected():
            try:
                self._reader, self._writer = await asyncio.wait_for(
                    asyncio.open_connection(PLC_IP, PLC_PORT), timeout=5.0
                )
                log.info(f"✅ Connected to PLC {PLC_IP}:{PLC_PORT}")
            except Exception as exc:
                log.error(f"PLC connect failed: {exc}. Retry in 5 s…")
                self._writer = None
                await asyncio.sleep(5)

    async def transact(self, request_frame):
        """ส่ง request ไปยัง PLC และรับ response กลับ (thread-safe)"""
        async with self._lock:
            await self.ensure_connected()
            try:
                self._writer.write(request_frame)
                await self._writer.drain()
                return await asyncio.wait_for(read_frame(self._reader), timeout=5.0)
            except Exception as exc:
                log.error(f"PLC transaction error: {exc}. Will reconnect.")
                self._writer = None
                raise


gateway = PLCGateway()


# ==========================================
# SCADA Proxy Handler
# ==========================================

async def handle_scada(reader, writer):
    """รับทุก request จาก SCADA แล้ว forward ไปยัง PLC ผ่าน gateway"""
    peer = writer.get_extra_info("peername")
    log.info(f"SCADA connected: {peer}")
    try:
        while True:
            # รอ request จาก SCADA (timeout 5 นาที ถ้า SCADA ไม่ส่งอะไรมา)
            request = await asyncio.wait_for(read_frame(reader), timeout=300.0)
            response = await gateway.transact(request)
            writer.write(response)
            await writer.drain()
    except asyncio.IncompleteReadError:
        log.info(f"SCADA {peer} disconnected")
    except asyncio.TimeoutError:
        log.info(f"SCADA {peer} idle timeout")
    except Exception as exc:
        log.error(f"SCADA {peer} error: {exc}")
    finally:
        writer.close()


# ==========================================
# Dashboard Periodic Reader
# ==========================================

async def post_to_api(device_label, value):
    """POST ค่าไปยัง web dashboard API"""
    payload = json.dumps({
        "action": "insert",
        "device": device_label,
        "value": value
    }).encode()
    req = urllib.request.Request(
        API_URL, data=payload,
        headers={"Content-Type": "application/json"}
    )
    loop = asyncio.get_event_loop()
    resp = await loop.run_in_executor(
        None, lambda: urllib.request.urlopen(req, timeout=5).read()
    )
    return json.loads(resp)


async def dashboard_reader():
    """อ่านค่า D511 ทุก READ_INTERVAL วินาที และส่งไปที่ dashboard"""
    label = f"{DEVICE}{DEVICE_NUMBER}"
    request = build_batch_read_word(DEVICE, DEVICE_NUMBER, count=1)
    while True:
        await asyncio.sleep(READ_INTERVAL)
        try:
            frame = await gateway.transact(request)
            value = decode_word_response(frame)[0]
            log.info(f"Dashboard read {label} = {value}")
            result = await post_to_api(label, value)
            if result.get("status") == "success":
                log.info("Dashboard updated ✅")
            else:
                log.warning(f"API response: {result}")
        except Exception as exc:
            log.warning(f"Dashboard read skipped: {exc}")


# ==========================================
# MAIN
# ==========================================

async def main():
    log.info("=== PLC Proxy + Dashboard Reader ===")
    log.info(f"Connecting to PLC at {PLC_IP}:{PLC_PORT}…")
    await gateway.ensure_connected()

    server = await asyncio.start_server(handle_scada, PROXY_HOST, PROXY_PORT)
    log.info(f"Proxy listening on port {PROXY_PORT}")
    log.info(f"👉 เปลี่ยน IP ใน SCADA จาก {PLC_IP} เป็น IP ของเครื่องนี้ (port ยังคง {PROXY_PORT})")

    asyncio.create_task(dashboard_reader())

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Proxy stopped.")
