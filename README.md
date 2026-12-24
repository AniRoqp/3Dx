# 3Dx — Claude Skill สำหรับงาน 3D ที่ตรงบรีฟและตรวจงานด้วยเครื่อง

Skill นี้ทำให้ Claude สร้างโมเดล 3D แบบ **วัดผลได้จริง ไม่เดา**: แปลงบรีฟ/รูปอ้างอิงเป็นข้อกำหนดเชิงตัวเลข
→ ปั้นด้วย **Three.js** → ตรวจด้วย engine ที่เขียนใหม่ด้วย **Rust** (`tdx`) → ย้ายลง **Blender** → วนตรวจจนกว่าผู้ใช้จะพอใจ

```
บรีฟ + รูป ─► brief.json ─► model.mjs ─► model.glb ─► tdx verify ─► รายงาน + ภาพตรวจ
                (ตัวเลข)     (Three.js)                    │ ไม่ผ่าน: แก้แล้ววนใหม่
                                                           ▼ ผ่าน
                        ผู้ใช้ตรวจ ◄─ viewer.html ◄─ Blender (.blend + render + ตรวจ parity)
```

## มีอะไรบ้าง

| ส่วน | ที่อยู่ | หน้าที่ |
|---|---|---|
| Skill | `.claude/skills/3dx/SKILL.md` | ขั้นตอนทำงาน 8 รอบ (Round 0–7) พร้อมเกณฑ์ผ่านแต่ละรอบ และกฎห้ามละเมิด |
| Engine (Rust) | `.claude/skills/3dx/engine/` | โหลด GLB, เรนเดอร์ 6 มุม (สี / depth ใกล้-ไกล / แยกชิ้น / normal), เทียบ silhouette กับรูปอ้างอิง + หามุมกล้องอัตโนมัติ, ตรวจขนาด สัดส่วน ความหนา การสัมผัส ชิ้นลอย จุดศูนย์ถ่วง/การล้ม |
| Three.js | `scripts/export_glb.mjs`, `scripts/make_viewer.mjs` | รันโมเดลแบบ headless (ไม่ต้องมีเบราว์เซอร์/GPU) → GLB, และสร้างหน้า viewer ไฟล์เดียวให้ผู้ใช้หมุนดู |
| Blender | `scripts/blender_stage.py` | นำเข้า GLB, ใส่ bevel/subdivision ตาม hint, ตั้งกล้องให้ตรงกับ engine, บันทึก `.blend`, เรนเดอร์ Cycles, export กลับมาตรวจซ้ำ |
| เอกสารอ้างอิง | `references/` | สเปก `brief.json`, สูตรการปั้นใน Three.js, ความหมายของค่าที่ engine วัด, ขั้น Blender |
| ตัวอย่าง | `examples/chair/` | เก้าอี้ไม้พร้อมบรีฟครบ |

## ใช้งาน

เปิด Claude Code ใน repo นี้ (หรือคัดลอก `.claude/skills/3dx` ไปไว้ใน `~/.claude/skills/`) แล้วสั่งงาน เช่น
“ทำโมเดล 3D แก้วกาแฟตามรูปนี้ สูง 9.5 ซม.” — Skill จะถูกเรียกเอง หรือพิมพ์ `/3dx`

ต้องมี: `node` + `npm`, `cargo` (Rust) และ Blender หรือ `pip install bpy` สำหรับขั้น Blender
(engine และ three.js จะ build/ติดตั้งเองในครั้งแรก)

ทดสอบว่าเครื่องพร้อม:

```bash
.claude/skills/3dx/scripts/selftest.sh
```

รันเองทีละขั้น:

```bash
cd .claude/skills/3dx
node scripts/export_glb.mjs examples/chair/model.mjs /tmp/chair.glb
scripts/tdx verify /tmp/chair.glb --spec examples/chair/brief.json --out /tmp/chair_out
python3 scripts/blender_stage.py /tmp/chair.glb --blend /tmp/chair.blend --glb /tmp/chair_blender.glb --render /tmp/chair_r
scripts/tdx diff /tmp/chair.glb /tmp/chair_blender.glb
```

## สิ่งที่ engine ตรวจ (เหตุและผล / ความสมจริง)

- **ขนาดและสัดส่วน** ตามบรีฟ (ช่วงค่า, อัตราส่วน, จำนวนชิ้น, สมมาตร)
- **หนา–บาง**: ยิงรังสีเข้าเนื้อชิ้นงานเพื่อวัดความหนาผนังจริง
- **ตื้น–ลึก / ใกล้–ไกล**: depth map ทุกมุม + ข้อกำหนด `in_front_of` / `behind` / ช่วงความลึก
- **การรองรับ**: ทุกชิ้นต้องต่อถึงพื้นผ่านชิ้นที่สัมผัสกัน (ไม่มีชิ้นลอย ไม่จมพื้น)
- **ความเสถียร**: จุดศูนย์ถ่วงต้องอยู่ในฐานรองรับ (ไม่ล้ม)
- **ตรงตามรูป**: silhouette IoU เทียบรูปอ้างอิง พร้อมคำแนะนำว่าช่วงความสูงไหนกว้าง/แคบเกินเท่าไร

## ข้อจำกัดที่ควรรู้

- การตรวจฟิสิกส์เป็นแบบสถิต (การต่อถึงกัน การล้ม การทะลุ ความหนา) ไม่ได้จำลองการเคลื่อนไหว/แรงตามเวลา
- การเทียบรูปดูเฉพาะเส้นรอบรูป ต้องมีพื้นหลังที่แยกได้ (alpha, สีเรียบ หรือ mask) รายละเอียดภายในใช้ข้อกำหนด + การตรวจด้วยตา (Round 5)
- รองรับ GLB แบบ triangle mesh + สีพื้นผิว ยังไม่รองรับ texture/animation
- viewer โหลด three.js จาก CDN จึงต้องต่ออินเทอร์เน็ตตอนเปิด
