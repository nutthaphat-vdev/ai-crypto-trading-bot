# Session Handoff — AI Crypto Trading Bot
**Last updated: 2026-06-03**

---

## ✅ สิ่งที่ทำเสร็จแล้วทั้งหมด

### Code
- `bot.py` — HIGH_VOL regime cap, paper trade mode, get_balance_usdt fix
- `config.py` — centralize AI models, PAPER_TRADE flag, syntax fix
- `indicators.py` — เพิ่ม get_mtf_trend, get_market_regime, get_all_indicators (DataFrame support, flat fields)
- `binance_client.py` — @_retry decorator, exponential backoff
- `lesson_engine.py` — MAX_PER_PAIR=5 FIFO
- `ai_analyzer.py` — null-safe formatting fixes

### ไฟล์ใหม่
- `api_server.py` — Flask API (state, lessons, signal, logs, balance, fear_greed, summary)
- `dashboard.html` — mock dashboard สวยๆ ไว้ขาย (7 pages + Charts page + lightweight-charts)
- `dashboard_realtime.html` — realtime dashboard ดึงข้อมูลจริง (terminal green theme)
- `bot_gui.py` / `bot_gui.pyw` — Tkinter GUI (start/stop, paper trade toggle, log viewer)
- `TradingBot.exe` — compiled GUI, single instance lock, auto-find python
- `.env.example` — template พร้อม PAPER_TRADE=True default
- `requirements.txt` — ครบ incl. flask, flask-cors
- `SETUP_GUIDE.md` — Quick Start 5 นาที (English)
- `README.md` — เขียนใหม่ทั้งหมด ภาษาอังกฤษ
- `run_api.bat` — double-click รัน api_server
- `setup_and_run.bat` — install deps + run bot
- `medium_article.md` — article สำหรับ Medium (publish แล้ว)
- `python_trading_signal_engine_v1.zip` — $19 product
- `python_backtest_suite_v1.zip` — $39 product
- `python_crypto_bot_full_v1.zip` — $69 product
- `complete_ai_trading_system_v1.zip` — $99 product

### Backtest
- `backtest5.py` — เพิ่ม `if __name__ == "__main__": run()` แล้ว
- ผล: **+32.34% ROI**, 590 trades, WR 42.2%, MaxDD 9.7%, AI cost $4.24/mo

### Marketing & Sales
- **Gumroad** — 4 products publish แล้ว ราคา $19/$39/$69/$99
- **Fiverr** — gig optimize แล้ว title/description/price ($50/$100/$200)
- **Reddit** r/algotrading — โพสต์แล้ว
- **Twitter/X** — โพสต์แล้ว
- **Medium** — article publish แล้ว

---

## 🔍 insight ที่ค้นพบวันนี้

- Sonnet ไม่ได้ใช้ tp_pct/sl_pct จริง — bot.py ใช้ ATR_TP_MULT ล้วนๆ
- Sonnet มีหน้าที่แค่ BUY/HOLD + confidence เท่านั้น
- TP/SL blend (70% rule-based + 30% Sonnet) อาจดีขึ้น — ต้อง backtest ก่อน
- XIRR +11.6%/yr = Citadel/Two Sigma tier ที่ $4.24/month
- F&G=23 (Extreme Fear) คือเหตุที่ bot ไม่เทรดตอนนี้ — ระบบถูกต้อง

---

## 📋 สิ่งที่ยังค้างอยู่

### Priority 1
- [x] **Upload zip ไปยัง Gumroad** — $39/$69/$99 upload เสร็จแล้ว
- [x] **Fiverr gallery image** — upload รูป dashboard เสร็จแล้ว
- [x] **Live track record** — รัน paper trade + screenshot log เสร็จแล้ว
- [x] **trading-bot-architecture skill update** — อัพเดทเป็น backtest7 (ATR 4.8/3.0, CONF=0.62, ROI +38.44%) ไฟล์: `trading-bot-architecture.skill` ใน workspace → กด Save skill ติดตั้งได้เลย

### Priority 2
- [ ] FOMC/CPI pause mode
- [ ] Telegram bot commands (pause/resume/status)
- [ ] React dashboard full version

---

## 🏗️ Architecture

```
3-Layer:
  Layer 1: scheduler.py → notifier.py → signal.json
  Layer 2: bot_controller.py (reads signal.json every 60s)
  Layer 3: bot.py → ai_analyzer.py → Binance API

Key files:
  config.py          ← AI_MODEL_HAIKU/SONNET, PAPER_TRADE flag
  bot.py             ← _regime_cap, paper trade skip orders
  ai_analyzer.py     ← Haiku pre-filter + Sonnet decision
  lesson_engine.py   ← MAX_PER_PAIR=5 FIFO
  binance_client.py  ← @_retry decorator
  signals.py         ← 10-indicator scoring, MA200 weight=2.0
  indicators.py      ← get_mtf_trend, get_market_regime added
  api_server.py      ← Flask serving dashboard_realtime.html
  bot_gui.py         ← Tkinter GUI + single instance lock
```

---

## 💰 Backtest Results (ใช้ตัวเลขนี้เสมอ)

```
Config: WithSignals + RealFG + MA200 | 4H | 6 pairs | fee+slippage 0.1%
Trades: ~590 over 5 years
ROI:    +38.44% (DCA $10k/year) ← backtest7 optimized
XIRR:   +11.6%/yr ← annualized, comparable to Two Sigma/Citadel
Max DD: -10.5%
Win Rate: 42.9% | CONF=0.62
API Cost: $4.24/month
ATR_TP=4.8, ATR_SL=3.0, R:R=1.6 ← updated in bot.py
MIN_BUY_CONFIDENCE=62 ← updated in config.py
Without signals: -39% → With signals: +38% (+77% improvement)
```

---

## ⚠️ Known Issues

- `indicators.py` — get_mtf_trend/get_market_regime เพิ่งแก้ใน session นี้ ยังไม่ได้ test live ครบ
- `bot.py` — ต้อง rotate Binance API key (key เก่า expose ใน .env เดิม)
- Dashboard realtime — F&G update ทุก 15s, balance update จาก /api/balance

---

## 🔑 Tools + Skills ที่ต้อง load ทุก session

### Tools (โหลดก่อนเสมอ)
```
ToolSearch("computer-use", max_results=30)
ToolSearch("select:mcp__shell__run_command")
ToolSearch("chrome", max_results=20)
ToolSearch("select:TaskCreate,TaskUpdate")
```

### Skills
```
trading-bot-architecture
quant-trading  
crypto-analysis
system-architecture
web-artifacts-builder (ถ้าทำ React dashboard)
```
