# Mitsubishi PLC Dashboard (Phase 1)

โปรเจกต์นี้เป็นการดึงข้อมูลจาก Mitsubishi PLC นำมาแสดงผลผ่าน Web Application แบบ Real-time โดยไม่ต้องรีเฟรชหน้าเว็บ ในเฟสแรกจะใช้การอ่านเขียนไฟล์ JSON (`current_plc_data.json`) เป็นตัวกลางในการสื่อสารข้อมูลระหว่าง Python และ PHP **(ยังไม่ใช้ Database)** ทำให้รันระบบและทดสอบได้อย่างรวดเร็ว

---

## 📂 โครงสร้างโปรเจกต์

```text
z:\plc\
├── api.php                  # Backend รับข้อมูลจาก Python และส่งให้หน้าเว็บ
├── index.html               # Frontend Dashboard แสดงผล
├── read_plc.py              # สคริปต์ Python เชื่อมต่อ PLC และยิงข้อมูลไป API
├── pymcprotocol/            # โฟลเดอร์ไลบรารีสำหรับการคุยกับ Mitsubishi PLC (โหมด Offline)
└── current_plc_data.json    # [ระบบจะสร้างอัตโนมัติ] ไฟล์เก็บข้อมูลล่าสุด
```

---

## ⚙️ วิธีการติดตั้งและรันระบบ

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
1. `read_plc.py` อ่านข้อมูลจาก PLC ทุกๆ 2 วินาที
2. `read_plc.py` ยิง POST request ข้อมูลไปยัง `api.php`
3. `api.php` รับค่ามา และเซฟทับข้อมูลลงในไฟล์ `current_plc_data.json`
4. เบราว์เซอร์หน้า `index.html` จะทำการ fetch API ไปขอข้อมูลทุกๆ 2 วินาที และนำค่านั้นมาแสดงแบบ Real-time โดยไม่ต้องรีเฟรชหน้า
