# SETUP GUIDE — AI Crypto Trading Bot

## Quick Start (5 นาที)

### 1. ติดตั้ง dependencies
```bash
pip install -r requirements.txt
```

### 2. ตั้งค่า .env
```bash
cp .env.example .env
# แก้ไข .env ด้วย text editor ใส่ API keys
```

ค่าที่ต้องใส่:
- `BINANCE_API_KEY` / `BINANCE_SECRET_KEY` — จาก Binance → API Management (เปิด Trading permission)
- `ANTHROPIC_API_KEY` — จาก [console.anthropic.com](https://console.anthropic.com)
- `EMAIL_SENDER` / `EMAIL_PASSWORD` / `EMAIL_RECEIVER` — Gmail + App Password

### 3. ทดสอบด้วย Paper Trade ก่อน (แนะนำ)
```bash
# ใน .env ตั้งค่า:
PAPER_TRADE=True

# รัน bot
python bot.py
```
จะเห็น `[PAPER TRADE MODE]` ใน log — bot วิเคราะห์จริงแต่ไม่ส่ง order จริง

### 4. เมื่อพร้อม live trading
```bash
# ใน .env เปลี่ยนเป็น:
PAPER_TRADE=False

python bot.py
```

---

## วิธีรันแบบ Full System (3 terminal)
```bash
# Terminal 1 — signal scheduler
python scheduler.py

# Terminal 2 — bot controller (auto start/stop)
python bot_controller.py

# Terminal 3 — dashboard API
python api_server.py
# เปิด dashboard.html ใน browser
```

---

## สิ่งที่เห็นเมื่อรันสำเร็จ
```
[INFO] AI Trading Bot [Full Protection Version]
[INFO] ATR TP×4.2 SL×2.8 | conf>=65%
[INFO] Binance TH connected → https://api.binance.com
[INFO] USDT Balance: 1,000.00 USDT
[INFO] --- Scan 08:10:45 ---
[INFO] [F&G] 62/100 Greed
[INFO] [BTCUSDT] Regime=BULL score=+3.2 → Sonnet BUY conf=78%
```

---

# SETUP GUIDE — Crypto Bot + Signal System (Legacy)

## โครงสร้างโฟลเดอร์สุดท้าย

```
your_bot_folder/
│
│── ไฟล์ใหม่ที่โหลดมา (วางในโฟลเดอร์เดิมเลย)
├── config.py              ← แทนที่ config.py เดิม (เพิ่ม EMAIL + signal settings)
├── notifier.py            ← ระบบ noti ใหม่ (lite + full รวมกัน)
├── signal_writer.py       ← เขียน signal.json
├── bot_controller.py      ← start/stop bot.py อัตโนมัติ
├── scheduler.py           ← จัดตารางรัน notifier
├── requirements.txt       ← dependencies
│
│── ไฟล์เดิมของบอท (ไม่ต้องแตะ ยกเว้น bot.py)
├── bot.py                 ← แก้ 2 จุดเล็กน้อย (ดูด้านล่าง)
├── binance_client.py      ← ใช้เดิม ไม่แตะ
├── ai_analyzer.py         ← ใช้เดิม ไม่แตะ
├── indicators.py          ← ใช้เดิม ไม่แตะ
├── fear_greed.py          ← ใช้เดิม ไม่แตะ
├── state.json             ← auto-generated
│
│── auto-generated (ไม่ต้องสร้าง)
├── signal.json            ← notifier เขียน, controller อ่าน
├── bot.stop               ← stop flag (สร้าง/ลบอัตโนมัติ)
├── bot_controller.log
└── bot_pro.log
```

---

## ขั้นตอนติดตั้ง

### 1. ติดตั้ง dependencies ใหม่
```bash
pip install -r requirements.txt
```

### 2. แก้ config.py
เปิด `config.py` ใหม่แล้วใส่ค่าทุกอย่าง:
- `BINANCE_API_KEY` / `BINANCE_SECRET_KEY` ← copy จาก config.py เดิม
- `ANTHROPIC_API_KEY` ← copy จาก config.py เดิม
- `EMAIL_SENDER` / `EMAIL_PASSWORD` / `EMAIL_RECEIVER` ← ใส่ใหม่
- ค่าอื่นๆ ดู config.py เดิมแล้วก็อปมา

### 3. แก้ bot.py แค่ 2 จุด

**จุดที่ 1** — หาบรรทัดนี้ (~บรรทัด 20):
```python
from fear_greed import get_fear_greed
```
เพิ่มบรรทัดนี้ต่อท้าย:
```python
STOP_FLAG_FILE = Path("bot.stop")
```

**จุดที่ 2** — หาบรรทัดนี้ใน `while True:` loop (~บรรทัด 283):
```python
            logger.info(f"--- รอบสแกน {datetime.now().strftime('%H:%M:%S')} ---")
```
เพิ่ม 4 บรรทัดนี้ "ก่อน" บรรทัดนั้น:
```python
            # ── Stop flag (จาก bot_controller) ────────────────
            if STOP_FLAG_FILE.exists():
                logger.info("พบ stop flag — บันทึก state แล้วหยุด")
                save_state(state)
                break
```

### 4. แก้ notifier.py บรรทัดสุดท้าย
เปิด `notifier.py` หา block นี้ท้ายไฟล์:
```python
if __name__ == "__main__":
    # ทดสอบรัน full mode ตรงๆ
    run_full()
```
แทนที่ด้วย:
```python
if __name__ == "__main__":
    import sys
    mode = "full"
    for arg in sys.argv[1:]:
        if arg.startswith("--mode="):
            mode = arg.split("=")[1]
    if mode == "lite":
        run_lite()
    else:
        run_full()
```

---

## วิธีรัน

เปิด **3 terminal** พร้อมกัน:

```bash
# Terminal 1 — scheduler (notifier lite ทุก 1h + full วันละ 3 ครั้ง)
python scheduler.py

# Terminal 2 — controller (เฝ้า signal.json แล้ว start/stop bot)
python bot_controller.py

# Terminal 3 — (optional) ดู log แบบ real-time
tail -f bot_controller.log
```

> bot.py จะถูก start/stop โดย controller อัตโนมัติ ไม่ต้องรันเอง

---

## Flow การทำงาน

```
ทุก 1 ชั่วโมง:
  scheduler → notifier.run_lite()
    → ดึงราคา + indicators + F&G
    → เขียน signal.json (ไม่เรียก Claude ไม่ส่ง email)

08:00 / 16:00 / 00:00:
  scheduler → notifier.run_full()
    → ดึงทุกอย่าง + Claude AI + ข่าว + whale
    → เขียน signal.json
    → ส่ง email สรุป

ทุก 60 วินาที:
  bot_controller อ่าน signal.json
    → ถ้า should_stop=True  → สร้าง bot.stop → bot หยุดเอง
    → ถ้า should_run=True   → start bot.py ใหม่
```

---

## เงื่อนไข stop/start bot

| สถานการณ์ | ผล |
|---|---|
| BTC+ETH ทั้งคู่ HOLD + confidence < 35% | **stop** (dead vol) |
| Fear & Greed ≤ 20 | **stop** (extreme fear) |
| AI sentiment score < -50 | **stop** (bearish มาก) |
| มี BUY signal confidence ≥ 60% | **start** |
| Signal เก่ากว่า 2 ชั่วโมง | คงสถานะเดิม |

ปรับ threshold ได้ใน `config.py`

---

## Token cost ประมาณการ

| รายการ | ครั้ง/วัน | token/ครั้ง | รวม/เดือน | ค่า/เดือน |
|---|---|---|---|---|
| Bot ai_analyzer (เดิม) | ~1,440 รอบ × 7 เหรียญ | ~180 | ~38M | ~$11.40 |
| Notifier full (ใหม่) | 3 | ~600 | ~54K | ~$0.016 |
| Notifier lite (ใหม่) | 21 | 0 (ไม่ใช้ Claude) | 0 | $0 |
| **รวมเพิ่มจากระบบใหม่** | | | | **~$0.02/เดือน** |

---

## Gmail App Password

1. `myaccount.google.com` → Security
2. เปิด 2-Step Verification
3. App passwords → สร้างใหม่
4. คัดลอก 16 ตัวอักษร → ใส่ `EMAIL_PASSWORD` ใน config.py
