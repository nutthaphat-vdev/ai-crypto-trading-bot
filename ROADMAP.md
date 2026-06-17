# ROADMAP.md — Progress & Priorities

> เปิดไฟล์นี้เมื่อ user พูดถึง trigger words: "priority", "roadmap", "ทำอะไรไปแล้ว", "ELITE", "v1.1", "FOMC", "telegram bot", "paper trade", "Sonnet blend"
> Production config ปัจจุบัน = **bull_highvol** (TS35+btc_gate + regime overlay) (+166.27%/+30.47%/yr/MaxDD14.6%/684trades, Normalized CAGR ex-2021 +18.87%/yr) — ดู CLAUDE.md สำหรับเลขที่ใช้คุยกับลูกค้า

---

## สิ่งที่ทำไปแล้ว

- [x] HIGH_VOL regime cap (bot.py → `_regime_cap=3`)
- [x] Centralize AI model strings (config.py → `AI_MODEL_HAIKU/SONNET`)
- [x] Retry + exponential backoff (binance_client.py → `@_retry`)
- [x] Lessons FIFO max 5/pair (lesson_engine.py → `MAX_PER_PAIR=5`)
- [x] README — ลบ "experimental", เปลี่ยนเป็น Risk Disclosure
- [x] `backtest_report.html` — performance report
- [x] `dashboard.html` — mock data dashboard (7 pages)
- [x] `SENIOR_QUANT_REVIEW.md` — code review
- [x] `MARKETING_PACKAGE.md` — Gumroad + Fiverr + social copy
- [x] btc_gate implemented ใน live bot (config.py `BTC_GATE_ENABLED=True`, bot.py)
- [x] time_stop (TS35) implemented ใน live bot (config.py `TIME_STOP_ENABLED=True`/`TIME_STOP_BARS=35`, bot.py)

---

## สิ่งที่ต้องทำต่อ (priority order)

### Priority -1 — ✅ DONE
0. **Chop detector (2026 fix) — ✅ ADOPTED (btc_gate + TS35)**: btc_gate + time_stop(TS35) implement แล้วใน live bot.
1. **bull_highvol regime overlay — ✅ ADOPTED** (indicators.py + bot.py, แทน live_full 4-branch overlay เดิม): MARKETING_PACKAGE.md อัพเดทครบแล้ว (+166.27%/+30.47%/yr/MaxDD14.6%/SL_hit47.4%/WR47.4%/684trades/2022=+15.93%) + Normalized CAGR ex-2021 (+18.87%/yr) ใส่ไว้แล้ว
   - 2026 segment ยังลบอยู่ (-1.97%, unchanged จาก base) — ต้อง monitor live performance ช่วง BEAR/chop ต่อไป (disclosed ใน FAQ แล้ว)

### Priority 1 — ✅ DONE
1. ✅ **`.env.example`** — มีครบแล้ว (`BTC_GATE_ENABLED=True`, `TIME_STOP_ENABLED=True`, `TIME_STOP_BARS=35`)
2. ✅ **`api_server.py`** (Flask) — serve `state.json`/`lessons.json`/`signal.json` ครบ, มี `btc_gate_active` + `regime_filters` block
3. ✅ **Realtime dashboard** — `dashboard_realtime.html` (terminal-green, vanilla JS + Chart.js + lightweight-charts) ดึงจาก `/api/*` จริง — ทำหน้าที่แทน "React dashboard" เดิม

### Priority 0 — ELITE tier $299 (trigger เมื่อมียอดขายแล้ว)
- Gumroad page ใหม่: backtest8 + "downside protection vs BTC buy-and-hold" positioning
- GUI ปรับให้สวยขึ้น + แก้หน่วง (ตอนนี้ ping CMD หา server ทุกครั้ง → เปลี่ยนเป็น async background thread)
- Package: backtest7 results + optimized params + macro_events.py + priority support

### Priority 2 — v1.1
4. ⚠️ FOMC/CPI pause mode — CODE DONE, default OFF (ยังไม่ backtest)
   - `macro_events.is_cpi_hard_pause()`: hard skip new entries [CPI release(13:30 UTC) -2h, UTC midnight วันถัดไป (~10.5h post-release)]
   - `config.CPI_HARD_PAUSE_ENABLED=False` (default) + `bot.py` gate ใน main loop (เหมือน btc_gate)
   - FOMC ยังเป็น soft signal เดิม (get_macro_context) — ไม่ได้ hard pause
   - **TODO ก่อนเปิดใช้**: backtest เทียบ window — (a) current soft -4h/+2h, (b) hard -2h/+2h, (c) hard -2h/UTC midnight (~10.5h) — บน backtest8 period, เช็คว่า "midnight resume" ไม่ทำให้ miss breakout post-CPI
5. Paper trade mode (dry run)
6. Telegram bot commands
7. **TP/SL Sonnet blend** (70% ATR + 30% Sonnet) — รอ API budget (~$0.50/backtest run) ก่อนทำ
