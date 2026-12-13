# APOE Photobooth

## เปิดโปรเจกต์บนเครื่องใหม่

- โปรเจกต์นี้เป็น Photobooth บน Windows ใช้ React ใน `frontend/` และ Python ใน `backend/`
- เปิด `START-WEB-APP.cmd` จากโฟลเดอร์โปรเจกต์ ตัวเปิดจะติดตั้งของที่ขาด สร้างฐานข้อมูล อัปเกรด และเปิด Photobooth Main ที่ `http://127.0.0.1:8121/`
- วิธีรันแบบดูผลในเทอร์มินัลใช้ `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start-studio.ps1 -NoBrowser` และเช็ก `/api/health` หลังเปิด
- หน้า Admin อยู่ที่ `/admin` ใช้ชื่อ `admin` กับรหัสที่สร้างใน `.local/Main/config/admin-password.txt` ถ้าเบราว์เซอร์ยังไม่จับคู่ ให้เปิด START เพื่อจับคู่เบราว์เซอร์บนเครื่องนั้น
- ฐานข้อมูลใหม่ต้องมีโปรไฟล์งานที่ Activate แล้วจึงเริ่มถ่ายได้ เลือกขนาด **2×6 · 3 shots** ถ้าต้องการถ่าย 3 รูปแล้วรับ JPG แยก 3 รูป รูปรวมกรอบ และ GIF

## ข้อมูลในเครื่อง

- เก็บรหัส รูป ฐานข้อมูล และ OAuth ใน `.local/` ใช้ค่าจากไฟล์โดยไม่แสดงเนื้อหาลับในแชตหรือ log
- วิธีเชื่อม Drive และย้ายการเชื่อมเดิมอยู่ใน [GOOGLE-DRIVE-SETUP.md](GOOGLE-DRIVE-SETUP.md) เครื่องใหม่สร้าง `photobooth.env` ของตนเอง ส่วน `google-drive.json` ย้ายแยกเป็นส่วนตัวได้
- รอบจากหน้าถ่ายรูปผู้ร่วมงานอัปโหลดขึ้น Drive เมื่อเชื่อมแล้ว รอบจากหน้า Admin **Test booth** ใช้ QR แบบ Wi-Fi
- หน้าแรกมีปุ่ม **เริ่มถ่ายรูป** และ **หน้าจัดการ** แสดงเฉพาะชื่อปุ่ม ส่วนตำแหน่งไฟล์รหัสอยู่ในคู่มือและหน้าต่าง START

## ตรวจการแก้ไข

- Backend ใช้ `backend/.venv/Scripts/python.exe -m pytest backend/tests` และ migration อยู่ที่ `backend/alembic/versions/`
- Frontend ใช้ `npm run build` และ `npm test` ใน `frontend/` ถ้า Node ยังไม่อยู่ใน PATH หลังตั้งค่า ให้ใช้ Node ใน `.local/Sandbox/tools/node24/`
- กรอบและสติกเกอร์ที่ติดมากับแอปอยู่ที่ `backend/src/photobooth/frames_data/builtin/` และ `backend/src/photobooth/stickers_data/builtin/` กรอบใหม่ต้องโปร่งใสตรงช่องรูปตาม template และมี migration ลงทะเบียนโดยรักษากรอบเดิม


Also read MICE_AI_RULES.md and CODE_MAP.md first.
