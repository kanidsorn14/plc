import pymcprotocol
import urllib.request
import urllib.error
import json
import time
import logging
import subprocess
import platform
import socket

# ==========================================
# CONFIGURATION
# ==========================================
PLC_IP = "192.168.3.40"
PLC_PORT = 7007
DEVICE = "D511"
READ_INTERVAL_SECONDS = 2.0
API_URL = "http://192.168.106.48/plc/api.php" 

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def check_ping(ip):
    """เช็คว่าเครื่องเรามองเห็น PLC ในวงแลนไหม"""
    param = '-n' if platform.system().lower() == 'windows' else '-c'
    command = ['ping', param, '1', ip]
    return subprocess.call(command, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT) == 0

def check_port(ip, port):
    """เช็คว่า PLC เปิด Port นี้รับการเชื่อมต่อแบบ TCP หรือยัง"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    result = sock.connect_ex((ip, port))
    sock.close()
    return result == 0

def main():
    logging.info("--- เริ่มโหมดตรวจสอบระบบ (Diagnostic) ---")
    
    # 1. เช็คสายแลน/วงแลน
    logging.info(f"1. กำลัง Ping ไปที่ {PLC_IP}...")
    if not check_ping(PLC_IP):
        logging.error(f"❌ PING FAILED: มองไม่เห็น IP {PLC_IP} สายแลนหลุด หรืออยู่คนละวงแลน (Subnet) ครับ")
        return
    logging.info("✅ PING OK: มองเห็น PLC ใน Network")

    # 2. เช็คการตั้งค่า Port ของ PLC
    logging.info(f"2. กำลังเช็ค Port {PLC_PORT}...")
    if not check_port(PLC_IP, PLC_PORT):
        logging.error(f"❌ PORT FAILED: Ping เจอ แต่ Port {PLC_PORT} ปิดอยู่ ไม่ยอมรับการเชื่อมต่อ")
        logging.error("👉 วิธีแก้: เปิด GX Works (2 หรือ 3) ไปที่ Network/Ethernet Configuration")
        logging.error("👉 ตรวจสอบว่าเปิดการตั้งค่า MC Protocol (หรือ SLMP) เป็นแบบ TCP และตั้งค่า Data Code เป็น Binary หรือยังครับ")
        return
    logging.info("✅ PORT OK: Port เปิดพร้อมใช้งาน")

    # 3. ลองเชื่อมต่อจริง
    logging.info("3. กำลังเชื่อมต่อ MC Protocol...")
    pymc3e = pymcprotocol.Type3E()
    # ขยายเวลา Timeout ออกเป็น 3 วินาทีเผื่อ Network ช้า
    pymc3e.setaccessopt(commtype="binary", timer_sec=3) 
    
    try:
        pymc3e.connect(PLC_IP, PLC_PORT)
        logging.info("✅ Connected successfully! เริ่มดึงข้อมูล...")
        
        while True:
            try:
                word_values = pymc3e.batchread_wordunits(headdevice=DEVICE, readsize=1)
                value = word_values[0]
                logging.info(f"Read {DEVICE}: {value}")
                
                payload = {"action": "insert", "device": DEVICE, "value": value}
                data = json.dumps(payload).encode('utf-8')
                req = urllib.request.Request(API_URL, data=data, headers={'Content-Type': 'application/json'})
                
                with urllib.request.urlopen(req, timeout=5) as response:
                    res_body = response.read().decode('utf-8')
                    api_resp = json.loads(res_body)
                    if api_resp.get("status") == "success":
                        logging.info("Successfully updated web UI")
                    else:
                        logging.warning(f"API Error: {api_resp.get('message')}")
                        
            except Exception as e:
                logging.error(f"Error in data loop: {e}")
                
            time.sleep(READ_INTERVAL_SECONDS)
            
    except Exception as e:
        logging.error(f"Connection failed at Protocol level: {e}")
    finally:
        pymc3e.close()

if __name__ == "__main__":
    main()
