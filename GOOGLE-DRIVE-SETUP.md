# เชื่อม Google Drive กับ APOE Photobooth

เมื่อเชื่อมแล้ว Photobooth Main จะสร้างโฟลเดอร์ย่อยให้แต่ละรอบที่ถ่ายเสร็จ และแสดง QR ที่เปิดโฟลเดอร์ของรอบนั้นได้

## ย้ายเครื่องโดยใช้การเชื่อมต่อเดิม

ใช้วิธีนี้เมื่อย้ายไปเครื่องของคุณเอง และสิทธิ์ Google ที่เชื่อมไว้ยังใช้งานได้

1. คัดลอกไฟล์ `.local/Main/config/google-drive.json` จากโฟลเดอร์ Photobooth บนเครื่องเดิม
2. บนเครื่องใหม่ เปิดโฟลเดอร์ Photobooth แล้ววางไฟล์ใน `.local/Main/config/` สร้างโฟลเดอร์นี้ได้ถ้ายังไม่มี
3. ดับเบิลคลิก `START-WEB-APP.cmd` รอข้อความ **APOE PHOTOBOOTH READY** และดูว่าหน้าต่าง START แสดง **QR delivery: Google Drive** ระบบจะใช้โฟลเดอร์ Drive เดิมโดยอัตโนมัติ

ย้ายไฟล์ JSON ผ่านช่องทางส่วนตัวและเก็บแยกจาก GitHub เพราะไฟล์นี้ใช้สิทธิ์ของบัญชี Google ได้ ไฟล์ `photobooth.env` ให้ START บนเครื่องใหม่สร้างขึ้นเอง เพราะเก็บพาธเฉพาะเครื่อง

## เชื่อมครั้งแรก

### 1. เตรียม Google Cloud

1. เข้า Google Cloud ด้วยบัญชีเจ้าของโฟลเดอร์ Drive สร้างหรือเลือกโปรเจกต์ Photobooth แล้วกด **Enable** ให้ทั้งสอง API ในโปรเจกต์นั้น [Google Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) · [Google Picker API](https://console.cloud.google.com/apis/library/picker.googleapis.com)
2. เข้า **Google Auth Platform → Branding → Get started** กรอกชื่อแอปและอีเมลติดต่อ ถ้าใช้ Gmail ส่วนตัว ให้เลือก **External** ใน **Audience** แล้วทำตามหน้าจอจนกด **Create** ได้ [หน้าตั้งค่าของ Google](https://developers.google.com/workspace/guides/configure-oauth-consent)
3. ถ้าโปรเจกต์แสดงสถานะ **Testing** ให้ไปที่ **Audience → Test users → Add users** เพิ่ม Gmail ที่จะใช้เชื่อม Drive แล้วกด **Save** [หน้า Audience](https://console.cloud.google.com/auth/audience)
4. ไปที่ **Clients → Create client** เลือกชนิด **Desktop app** ตั้งชื่อแล้วกด **Create** จากนั้นดาวน์โหลดไฟล์ JSON [หน้า Clients](https://console.cloud.google.com/auth/clients) · [คู่มือ Google Picker](https://developers.google.com/workspace/drive/picker/guides/desktop-mobile-picker)

### 2. วางไฟล์และอนุญาตให้ Photobooth ใช้ Drive

1. เปิด `START-WEB-APP.cmd` ให้โปรแกรมสร้างโฟลเดอร์ Main รอจนขึ้น READY แล้วกด `STOP-WEB-APP.cmd`
2. เปลี่ยนชื่อไฟล์ JSON ที่ดาวน์โหลดเป็น `google-drive-client.json` แล้ววางใน `.local/Main/config/`
3. สร้างหรือเลือกโฟลเดอร์ปลายทางใน **My Drive** ตั้ง **แชร์ → การเข้าถึงทั่วไป → จำกัด** และให้โฟลเดอร์หลักเป็นส่วนตัว จากนั้นคัดลอกลิงก์โฟลเดอร์ไปวางหนึ่งบรรทัดในไฟล์ `.local/Main/config/google-drive-folder.txt` [การตั้งค่าการแชร์ใน Drive](https://support.google.com/drive/answer/7166529?co=GENIE.Platform%3DDesktop)
4. ดับเบิลคลิก `CONNECT-GOOGLE-DRIVE.cmd` ถ้าเบราว์เซอร์ไม่เปิด ให้คัดลอกลิงก์จากหน้าต่างคำสั่งไปวางในช่องที่อยู่ของ Chrome ภายใน 5 นาที
5. เลือก Gmail เจ้าของโฟลเดอร์ กดอนุญาต แล้วเลือกโฟลเดอร์ที่ใส่ลิงก์ไว้ เมื่อหน้าต่างคำสั่งขึ้น **Google Drive is connected** ให้เปิด `START-WEB-APP.cmd` อีกครั้ง

## ลองถ่ายเพื่อเช็ก QR

กด **เริ่มถ่ายรูป** ถ่ายให้ครบแล้วกด **Finish** หน้ารับรูปจะแสดงปุ่ม **เปิด Google Drive** กับ QR ที่เปิดโฟลเดอร์ย่อยของรอบนั้น คนที่มีลิงก์ QR จะเปิดดูและดาวน์โหลดรูปในโฟลเดอร์ย่อยได้

งาน 3 ช็อตจะได้ JPG แยก 3 รูป รูปรวมกรอบ 1 รูป และ GIF 1 ไฟล์ หากอัปโหลดสะดุด ยังดาวน์โหลดจากหน้ารับรูปได้และกด **ลองอัปโหลดอีกครั้ง** ได้ รอบจากหน้า **Test booth** ใช้ QR แบบ Wi-Fi

## ถ้าเชื่อมไม่สำเร็จ

| ข้อความหรืออาการ | วิธีแก้ |
| --- | --- |
| `403: access_denied` และแอปยังอยู่ใน Testing | เพิ่ม Gmail ที่ใช้ลงชื่อเข้าใช้ใน **Audience → Test users** แล้วเปิดตัวเชื่อมอีกครั้ง |
| ระบบแจ้งว่าโฟลเดอร์หลักยังแชร์อยู่ | ใช้โฟลเดอร์ส่วนตัวใน My Drive ที่ตั้ง **จำกัด** และมีเจ้าของเป็นผู้เข้าถึง จากนั้นเปิดตัวเชื่อมอีกครั้งแล้วเลือกโฟลเดอร์เดิม |
| ลิงก์ลงชื่อเข้าใช้หมดเวลา | เปิด `CONNECT-GOOGLE-DRIVE.cmd` อีกครั้ง แล้วใช้ลิงก์ล่าสุดจากหน้าต่างคำสั่ง |

ถ้าแอป **External** อยู่ในสถานะ **Testing** สิทธิ์ที่ Photobooth ใช้ต่ออายุการเชื่อมต่อ Drive จะหมดใน 7 วันนับจากการอนุญาต ถ้าจะใช้งานระยะยาว ให้เปลี่ยนสถานะใน **Audience** เป็น **In production** แล้วเชื่อมใหม่หนึ่งครั้ง [อายุสิทธิ์ตามเอกสาร Google](https://developers.google.com/identity/protocols/oauth2#expiration)
