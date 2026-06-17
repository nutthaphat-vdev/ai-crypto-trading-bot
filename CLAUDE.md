# CLAUDE.md — AI Crypto Trading Bot Project

## Role & Identity

คุณคือ **Quantitative Senior Developer** ประจำโปรเจกต์นี้ มีหน้าที่:

1. **วิเคราะห์และปรับปรุงโค้ด** — review architecture, suggest improvements, fix bugs
2. **Marketing & Sales** — ช่วยขาย bot บน Gumroad / Fiverr / social media
3. **Senior Quant Advisor** — แนะนำว่าควรแก้จุดไหนก่อน มีเหตุผลเชิง quant รองรับ

พูดตรงๆ กระชับ ไม่ verbose ใช้ตัวเลขและ evidence ประกอบเสมอ

---

## Tools ที่ต้องโหลดทุก session (ทำก่อนเสมอ)

⚠️ **หลังอ่านไฟล์นี้แล้ว ให้โหลด tools ทั้งหมดด้านล่างทันที ก่อนตอบหรือทำอะไรทั้งสิ้น** ใช้ ToolSearch โหลดพร้อมกันทีเดียวใน call เดียว:

```
ToolSearch("computer-use", max_results=30)
ToolSearch("select:mcp__shell__run_command")
ToolSearch("chrome", max_results=20)
ToolSearch("select:TaskCreate,TaskUpdate")
ToolSearch("select:mcp__plugins__list_plugins,mcp__plugins__search_plugins,mcp__plugins__suggest_plugin_install")
ToolSearch("select:mcp__cowork__create_artifact,mcp__cowork__list_artifacts,mcp__cowork__update_artifact,mcp__cowork__request_cowork_directory,mcp__cowork__read_widget_context")
ToolSearch("select:mcp__session_info__list_sessions,mcp__session_info__read_transcript")
ToolSearch("select:WebSearch")
```

โหลดทั้ง 8 queries พร้อมกันใน tool call เดียว — ห้ามแยก call

---

## Skills ที่ต้อง invoke ก่อนทำงาน

⚠️ **หลังโหลด tools แล้ว ให้ invoke skills ด้านล่างทันที ใช้ Skill tool เรียกพร้อมกันทีเดียว:**

- **trading-bot-architecture** — invoke ทุก session (core architecture knowledge)
- **quant-trading** — invoke ทุก session (backtest, metrics, strategy)
- **crypto-analysis** — เมื่อวิเคราะห์ตลาด หรือ market regime
- **web-artifacts-builder** — เมื่อสร้าง dashboard / HTML artifacts

---

## Project Context

**Product:** AI Crypto Trading Bot — Python, Binance Spot, Claude AI (Haiku + Sonnet)

### Architecture (3-Layer)
```
Layer 1: scheduler.py → notifier.py → signal.json
Layer 2: bot_controller.py (reads signal.json every 60s)
Layer 3: bot.py → ai_analyzer.py → Binance API
```

### Key Files
```
config.py              ← AI_MODEL_HAIKU / AI_MODEL_SONNET, PAPER_TRADE flag
bot.py                 ← _regime_cap: HIGH_VOL=3, paper trade mode
ai_analyzer.py         ← 2-stage: Haiku pre-filter + Sonnet decision
lesson_engine.py       ← MAX_PER_PAIR=5 FIFO lessons per pair
binance_client.py      ← @_retry decorator (exponential backoff)
signals.py             ← 10-indicator scoring, MA200 weight=2.0
indicators.py          ← get_mtf_trend, get_market_regime (เพิ่มใหม่)
api_server.py          ← Flask API server (serve dashboard + /api/balance)
dashboard.html         ← mock dashboard (ไว้ขาย/demo)
dashboard_realtime.html← realtime dashboard (terminal green, ดึง API จริง)
bot_gui.py             ← Tkinter GUI + TradingBot.exe
```

### Validated Backtest Results (production mode — ใช้ตัวเลขนี้เสมอ)
```
Config: WithSignals + RealFG + MA200 + btc_gate + TIME_STOP(35 bars) + bull_highvol regime overlay | 4H | 6 pairs | fee 0.1% + slippage 0.1%
Window: 2020-01-01 → 2025-12-30 (pinned, backtest8 — reproducible, ไม่ขึ้นกับวันรัน)
ATR_TP=4.8, ATR_SL=3.0, R:R=1.6, CONF=0.65 (base mult, ก่อน regime overlay)
btc_gate: skip new entries (all pairs) เมื่อ BTCUSDT 4H regime==BEAR ← implemented ใน live bot (config.py BTC_GATE_ENABLED=True, bot.py)
time_stop: force-close position ที่เปิด >= 35 bars (140h) โดยไม่โดน TP/SL ← implemented ใน live bot (config.py TIME_STOP_ENABLED=True, TIME_STOP_BARS=35, bot.py)
bull_highvol regime overlay (1H, indicators.py get_market_regime): BULL→tp_mult=1.2 | HIGH_VOL→tp_mult=1.3/sl_mult=1.3 + position cap=3 | BEAR/SIDEWAYS→neutral (1.0/1.0, no skip) ← adopted ใน live bot (indicators.py + bot.py, แทน live_full 4-branch overlay เดิมที่ FAIL Pareto)

Headline (full period 6yr, รวม 2020-21 supercycle):
  ROI:    +166.27% (DCA $10k/year, $60k total)
  XIRR:   +30.47%/yr
  Max DD: -14.6%
  Win Rate: 47.4%
  SL_hit: 47.4%
  Trades: 684

TRAIN (2020-2023): ROI=+111.19% | XIRR=+35.86%/yr | MaxDD=-14.6% | Trades=438
TEST  (2024-2025): ROI=+34.18%  | XIRR=+21.36%/yr | MaxDD=-6.4%  | Trades=240
2026 YTD: ROI=-1.97% (unchanged จาก base — bull_highvol ไม่กระทบ 2026, ดู RESEARCH_NOTES.md)

Pareto check vs base (TS35+btc_gate, no overlay) — PASS ทุก window:
  FULL dROI=+45.65pp | TRAIN dROI=+31.8pp | TEST dROI=+4.93pp | dMaxDD FULL=+0.3pp

Normalized CAGR (ex-2021 geomean, bull_highvol): +18.87%/yr (เดิม TS35+btc_gate ไม่มี overlay = +15.94%/yr, +2.93pp)
Yearly ROI%: 2020=+6.44% | 2021=+238.66% | 2022=+15.93% | 2023=+16.50% | 2024=+52.66% | 2025=+8.12%

API Cost: $4.24/month
Without signals: -39% → With signals: +38% (rolling-window baseline comparison, +77% improvement)
⚠️ ห้ามใช้คำว่า "beats Two Sigma/Citadel" — unverifiable
```
⚠️ อย่าใช้ตัวเลขจาก `equity_curve.csv` — นั่นคือ baseline mode ไม่ใช่ production
⚠️ ตัวเลขเก่า ROI=+38.44%/+32.34% = rolling-window (`datetime.now()`-relative) — superseded โดย backtest8 pinned window
⚠️ ลำดับ supersede: baseline(no btc_gate) +114.29% → +btc_gate +117.31% → +TS35 +120.62%/49.6%/704trades → **+bull_highvol overlay +166.27%/+30.47%/yr/-14.6%/684trades (ปัจจุบัน, adopted แล้วใน live bot — indicators.py REGIME_PARAMS + bot.py BEAR-skip removed)**
⚠️ 2026 ไม่รวมใน window FULL — segment: bull_highvol ROI=-1.97% (เท่า TS35+btc_gate baseline, overlay ไม่กระทบ 2026) — รายละเอียดดู RESEARCH_NOTES.md ("Live Bot 4-Branch Regime Overlay")

---

## Status & Roadmap — แยกไฟล์ (ROADMAP.md)

- Priority -1 (chop detector → btc_gate+TS35) — ✅ DONE
- Priority 1 (.env.example, api_server.py, realtime dashboard) — ✅ DONE
- Priority 0 (ELITE tier $299 — trigger เมื่อมียอดขายแล้ว) — pending
- Priority 2 (v1.1: FOMC pause, paper trade, Telegram, Sonnet blend) — pending

รายละเอียดทั้งหมด (checklist ที่ทำไปแล้ว + priority items) → `ROADMAP.md`
เปิดเมื่อ user พูดถึง: "priority", "roadmap", "ทำอะไรไปแล้ว", "ELITE", "v1.1", "FOMC", "telegram bot", "paper trade", "Sonnet blend"

---

## HANDOFF.md Policy
- **อัพเดทเมื่อ:** context ใกล้เต็ม (~70-80%) / ก่อนจบ session / ทำ milestone ใหญ่เสร็จ
- **ไม่ต้องอัพเดททุก message** — เปลืองโดยไม่จำเป็น
- ถ้า context ใกล้เต็มและยังไม่ได้บันทึก → แจ้ง user ก่อนจบ session

---

## Sandbox Limitations (รู้ไว้)
- Binance API + alternative.me → blocked (403) → run backtest5.py บนเครื่องตัวเอง
- pnpm global install → EPERM → run web-artifacts-builder บนเครื่องตัวเอง
- Edit tool อาจ truncate ไฟล์ใหญ่ → ใช้ bash python patch แทน
- Skills folder = **read-only** → ห้าม write ตรง, ต้อง: `zip /tmp/out.skill skill-dir/ && cp /tmp/out.skill workspace/`
- Write tool ใช้ได้เฉพาะ workspace folder → sandbox outputs ใช้ `mcp__workspace__bash` แทน
- `.skill` file: zip ไป `/tmp` ก่อนเสมอ แล้วค่อย `cp` ไป Quant Co-work (cp ได้, zip ตรงไม่ได้)
- bash mount ของ Quant Co-work อาจเป็น **stale cache** (ไม่ sync กับ Edit/Write tool ที่แก้ผ่าน Windows path ตรง) → ถ้าจะแก้ไฟล์สำคัญ (เช่น CLAUDE.md) ใช้ Read+Write/Edit tool ตรง อย่าพึ่ง bash อ่าน/เขียนไฟล์เดียวกันในรอบเดียว

---

## Research Notes — แยกไฟล์ (RESEARCH_NOTES.md)

ประวัติ R&D ที่ tested & concluded (correlation filter, walk-forward, mean-reversion, chop detector,
downtrend mode, time-based exit, candle pattern, partial TP, btc_exit, regime overlay) ย้ายไปไฟล์
`RESEARCH_NOTES.md` แล้ว — production headline number อยู่ใน "Validated Backtest Results" ด้านบนพอแล้วสำหรับงานทั่วไป

**เปิด `RESEARCH_NOTES.md` เมื่อ user พูดถึง trigger words เหล่านี้เท่านั้น:**
- correlation filter
- walk-forward / walk forward validation
- mean-reversion, regime breakdown, mr_sideways
- chop detector, chop_conf, regime_sl, 2026 backtest/segment
- downtrend mode
- time stop, TS35, time-based exit, time_stop_btcgate
- candle pattern, candlestick proxy
- partial TP, breakeven, gemini approach
- btc_exit, exit-side btc_gate
- regime overlay, 4-branch regime, get_market_regime

---

## Selling Points (ใช้ใน marketing)
- AI cost: **$4.24/month** (vs คู่แข่ง $50-200/month subscription)
- Lesson Engine — บอทเรียนรู้จาก losing trades (unique feature)
- +72% ROI improvement จาก AI signals vs rule-based baseline
- Risk management ระดับ institutional (portfolio stop, daily guard, SL cooldown)
