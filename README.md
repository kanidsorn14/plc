# Mitsubishi PLC Dashboard (Phase 1)

โปรเจกต์นี้เป็นการดึงข้อมูลจาก Mitsubishi PLC นำมาแสดงผลผ่าน Web Application แบบ Real-time โดยไม่ต้องรีเฟรชหน้าเว็บ ในเฟสแรกจะใช้การอ่านเขียนไฟล์ JSON (`current_plc_data.json`) เป็นตัวกลางในการสื่อสารข้อมูลระหว่าง Python และ PHP **(ยังไม่ใช้ Database)** ทำให้รันระบบและทดสอบได้อย่างรวดเร็ว

---

## 📂 โครงสร้างโปรเจกต์

```text
z:\plc\
├── api.php                  # Backend รับข้อมูลจาก Python และส่งให้หน้าเว็บ
├── index.html               # Frontend Dashboard แสดงผล
├── plc_proxy.py             # ⭐ MC Protocol Proxy + Dashboard Reader (แนะนำให้ใช้)
├── read_plc.py              # [Legacy] เชื่อมต่อ PLC โดยตรง (ใช้ได้เมื่อไม่มี SCADA)
├── pymcprotocol/            # โฟลเดอร์ไลบรารีสำหรับการคุยกับ Mitsubishi PLC (โหมด Offline)
└── current_plc_data.json    # [ระบบจะสร้างอัตโนมัติ] ไฟล์เก็บข้อมูลล่าสุด
```

---

## 🔀 การทำงานพร้อมกันกับ SCADA (แนะนำ)

PLC Mitsubishi รองรับ TCP connection ต่อ port ได้จำกัด ทำให้ SCADA กับ `read_plc.py` ชนกันได้ วิธีแก้คือใช้ **`plc_proxy.py`** เป็น MC Protocol Proxy ซึ่ง**ไม่ต้องแก้ไขการตั้งค่าใน PLC เลย**

```
เดิม (ชนกัน):
  SCADA     ──► PLC:7007  ❌
  read_plc  ──► PLC:7007  ❌

ใหม่ (ทำงานพร้อมกัน):
  SCADA     ──► Proxy (server_ip):7007 ──┐
                                          ├──► PLC:7007  ✅
  Dashboard ◄── api.php  ◄──  Proxy ──────┘
```

### วิธีติดตั้ง

**ฝั่ง Server** — รัน Proxy แทน `read_plc.py`:
```bash
cd z:\plc
python plc_proxy.py
```

**ฝั่ง SCADA** — เปลี่ยน IP ของ PLC ในโปรแกรม SCADA เพียงอย่างเดียว:
- จาก: `192.168.3.40` (IP ของ PLC จริง)
- เป็น: IP ของเครื่อง Server ที่รัน `plc_proxy.py` อยู่
- Port ยังคงเป็น `7007` เหมือนเดิมทุกอย่าง

> SCADA จะ "คิดว่า" กำลังคุยกับ PLC โดยตรง เพราะ proxy ส่งต่อทุก request/response แบบโปร่งใส

---

## ⚙️ วิธีการติดตั้งและรันระบบ (แบบไม่มี SCADA)

เนื่องจากเครื่อง Server ไม่มีอินเทอร์เน็ต ระบบจึงถูกออกแบบมาให้เป็น **Offline-First** (Vanilla Setup)

### 1. ฝั่ง Web Server (หน้า Dashboard และ API)
1. นำโฟลเดอร์โปรเจกต์ไปรันบน Web Server ของคุณ (เช่น IIS, XAMPP, WAMP) ให้รองรับ PHP
2. ตรวจสอบให้แน่ใจว่า PHP มีสิทธิ์(Permission) ในการสร้างและเขียนไฟล์ `current_plc_data.json` ในโฟลเดอร์นี้
3. ลองเปิดหน้าเว็บผ่านเบราว์เซอร์ เช่น `http://localhost/plc/index.html` (เปลี่ยน path ตาม Web Server)
   - หน้าเว็บจะขึ้นว่า "Waiting for data connection..."

### 2. ฝั่ง Python (ตัวดึงข้อมูลจาก PLC)
> **หมายเหตุ:** ไม่ต้องติดตั้งไลบรารีเพิ่มเติมผ่าน `pip` เพราะเราใช้ `urllib` ที่ติดมากับ Python และก๊อปปี้ `pymcprotocol` มาวางไว้แล้ว

1. เปิดไฟล์ `read_plc.py` ด้วย Text Editor
2. ตรวจสอบและตั้งค่า 2 ส่วนหลักในหัวข้อ **CONFIGURATION**:
   - `PLC_IP`, `PLC_PORT`, `DEVICE` : ให้ตรงกับ IP และ Address ของ PLC ที่ต้องการดึง (ค่าเริ่มต้นคือ `192.168.3.40:7007` และอ่าน `D511`)
   - `API_URL` : เปลี่ยนเป็น URL ของไฟล์ `api.php` บนเครื่อง Server (เช่น `http://localhost/plc/api.php` หรือชี้ไปที่ IP ของเซิร์ฟเวอร์)
3. รันสคริปต์ผ่าน Terminal/Command Prompt:
   ```bash
   cd z:\plc
   python read_plc.py
   ```
4. หากการเชื่อมต่อสำเร็จ ใน Terminal จะมี Log ขึ้นว่า `Successfully updated web UI`

---

## 🔄 การทำงานของระบบ

### แบบมี SCADA (ใช้ plc_proxy.py)
1. `plc_proxy.py` เชื่อมต่อกับ PLC และเปิด port รอรับ connection จาก SCADA
2. SCADA ส่ง request มาที่ proxy → proxy forward ไปยัง PLC จริง → ส่ง response กลับ SCADA
3. `plc_proxy.py` อ่านค่า D511 ทุกๆ 2 วินาทีแบบ parallel กับ SCADA (ผ่าน connection เดียวกัน)
4. `plc_proxy.py` ยิง POST request ข้อมูลไปยัง `api.php`
5. `api.php` เซฟข้อมูลลงในไฟล์ `current_plc_data.json`
6. เบราว์เซอร์หน้า `index.html` fetch API ทุกๆ 2 วินาที แสดงผล Real-time

### แบบไม่มี SCADA (ใช้ read_plc.py)
1. `read_plc.py` อ่านข้อมูลจาก PLC ทุกๆ 2 วินาที
2. `read_plc.py` ยิง POST request ข้อมูลไปยัง `api.php`
3. `api.php` รับค่ามา และเซฟทับข้อมูลลงในไฟล์ `current_plc_data.json`
4. เบราว์เซอร์หน้า `index.html` จะทำการ fetch API ไปขอข้อมูลทุกๆ 2 วินาที และนำค่านั้นมาแสดงแบบ Real-time โดยไม่ต้องรีเฟรชหน้า
