# RESEARCH_NOTES.md — R&D Log (tested & concluded)

> เปิดไฟล์นี้เมื่อ user พูดถึง trigger words (ดูใน CLAUDE.md → "Research Notes — แยกไฟล์")
> Production config ปัจจุบัน = **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ดู CLAUDE.md ด้านบนสำหรับเลขที่ใช้คุยกับลูกค้า ไม่ต้องเปิดไฟล์นี้สำหรับงานทั่วไป

---

### Correlation Filter — ❌ ไม่ work (สำหรับ 6 pairs ปัจจุบัน)
- Tested แล้ว: ROI ตก + DD เพิ่มขึ้น
- เหตุผล: crypto 6 pairs correlate สูงอยู่แล้ว filter ลด trade แต่ไม่ลด risk จริง ตอน crash ลงพร้อมกันอยู่ดี แถมพลาด entry ช่วง altseason
- ✅ ใช้ position sizing + portfolio stop (15% DD halt) แทน — ดีกว่า
- ⚠️ เสนอใหม่ได้เมื่อ: เปลี่ยน pairs หรือเพิ่ม pairs ใหม่เท่านั้น

### Walk-Forward Validation — ✅ เสร็จแล้ว (backtest8_walkforward.py)
- TRAIN 2020-2023 / TEST 2024-2025 (independent runs, fresh $10k + DCA each)
- TP48_SL30_C65 (production): TRAIN ROI+83.6%/XIRR28.5%/yr/MaxDD15.0% → TEST ROI+24.2%/XIRR15.4%/yr/MaxDD8.5%
  - TEST XIRR 15.4%/yr > normalized CAGR ~12.5%/yr claim — out-of-sample เกินคาด
  - TEST MaxDD ดีขึ้น (8.5% < 15.0%)
  - CONF=0.65 > CONF=0.62 ใน TEST ทุก ATR combo (4/4) — confirm decision robust ไม่ใช่ 2021-driven
- ⚠️ Ranking flip: TRAIN best = TP50/32 (30.1%/yr, driven by 2021 supercycle), TEST best = TP45/29 (16.2%/yr)
  - TP48/30_C65 = 2nd ในทั้งสอง period, ไม่เคยแย่ที่สุด → ตัวเลือกที่ stable ที่สุด, ไม่ใช่ train-period cherry-pick
- สรุป: ผ่าน walk-forward, ไม่มี red flag ต้องทำ dynamic rule ก่อนขาย
- backtest8 pinned 2020-2025 (6 ปี, หลาย regime) ยังถือว่าเป็น ground truth
- ควรทำซ้ำเมื่อ: มีการปรับ parameters ใหม่, เพิ่ม pairs, หรือเปลี่ยน timeframe

### Mean-Reversion / Regime Breakdown — ❌ ไม่คุ้มทำแยก (tested, backtest8)
- SIDEWAYS regime (above MA200, range<5%) มีแค่ 88 trades/6ปี (~4% ของ total) PnL contribution ~4% เท่านั้น (positive แต่เล็ก: WR 42%, AvgPnL +0.44%)
- BULL regime = 605/693 trades, WR 47.3%, AvgPnL +2.42% — เป็นตัวขับ ROI หลักทั้งหมด
- BEAR regime = 0 trades ทุก config — confirm `should_buy` gate ทำงานถูกต้อง 100%
- สรุป: ไม่ broken, แต่ sample เล็กเกินไปที่จะ build mean-reversion module แยก — ไม่ priority

### 2026 YTD Segment Backtest — ⚠️ ติดลบ, ต้องทำ chop detector (backtest8_2026.py)
- Window: 2026-01-01 → 2026-06-13 (~5.4 เดือน, 979 bars, warm-up จาก 2025-09-01, clean — ไม่มี leak bug)
- Regime mix: BEAR 53% / SIDEWAYS 31% / BULL 16% (BTCUSDT) — BULL ขับ 96% ของ PnL ปกติ แต่มีแค่ 16% ของช่วงนี้
- TP48_SL30_C65 (production): Trades=38, **WR=23.7%** (ปกติ 45-48%), TP=7/SL=31 (**SL hit 81.6%**), ROI=-3.31%, MaxDD=5.2%
- TP45_SL29_C65: Trades=39, WR=28.2%, SL hit 76.9%, ROI=-2.64%, MaxDD=4.7%
- ✅ confirm เลข SL-hit 76-88% จากรันก่อนหน้า (ตอนยังมี leak bug) — เป็นของจริง ไม่ใช่ artifact
- MaxDD ยังคุมได้ (<5.5%) → ไม่ใช่ blow-up risk แต่เป็น "death by a thousand SL cuts" — entry timing พังในตลาด choppy
- live bot (state.json, Jun 2) = 0 trades, ทุกคู่ Regime=BEAR ตอนนี้ — สอดคล้องกับช่วงท้ายของ segment แต่ Jan-May มีเทรดแล้วและขาดทุน
- สรุป: walk-forward (2024-25) ผ่าน แต่ 2026 เป็น regime ใหม่ที่ rule-based ปัจจุบันรับมือไม่ได้ → ต้องทำ chop detector ก่อนเคลมเลขกับลูกค้าต่อ
- ✅ regime_sl บน 2026 segment — ทดสอบแล้ว (backtest8_2026_chop.py): **แย่กว่า baseline ทุกตัว**
  - TP48_SL30_C65: baseline ROI=-3.31%/WR=23.7%/SL=81.6% → regime_sl ROI=-4.03%/WR=17.9%/SL=87.2%
  - TP45_SL29_C65: baseline ROI=-2.64%/WR=28.2%/SL=76.9% → regime_sl ROI=-3.35%/WR=22.5%/SL=82.5%
  - เหตุผล: trailing SL ที่แน่นขึ้นใน SIDEWAYS ทำให้เทรดที่เคยไปถึง TP ปิดเร็วเกินไปกลายเป็น SL, แถมปิดเร็วทำให้ slot เปิดเทรดใหม่เพิ่ม (38→39, 39→40) ซึ่งส่วนใหญ่ก็โดน SL ซ้ำ
  - สรุป: **ตัด regime_sl ออกจาก chop fix ทั้งหมด** (ทั้ง full period และ 2026) — ปัญหาไม่ใช่ trailing stop ต้องแก้ที่ entry-side/exposure แทน
- ✅ MA200 cross-frequency chop_conf — ทดสอบแล้ว (backtest8_2026_chopdetector.py): **ไม่ช่วย, ทุก combo แย่กว่า baseline**
  - chop_score = rolling 30-bar count ของ close ตัด MA200; grid T=2-6 x boost=0.05-0.20 (20 combos) บน TP48_SL30_C65
  - baseline ROI=-3.31%/WR=23.7%/SL_hit=81.6% → best combo (T2_B0.15-0.2) = ROI=-3.18%/WR=25.9%/SL_hit=85.2% — ดีขึ้นนิดเดียวแต่ยังลบ, ส่วนใหญ่ combo อื่นแย่กว่า baseline
  - WR แทบไม่ขยับ (22-26% ทุก combo) แม้ trade count ลดจาก 38→27-37 — แสดงว่า conf-gate ไม่ discriminate ว่าเทรดไหนจะแพ้/ชนะ, เทรดที่ confidence สูงใน 2026 chop ก็แพ้พอๆกับเทรดทั่วไป
  - สรุป: **ตัด chop_conf (per-pair MA200-cross) ออก** — ปัญหาไม่ใช่ signal confidence ของแต่ละคู่ ต้องมองที่ market-wide regime แทน
- ✅ **market-wide BTC regime gate — ทดสอบแล้ว (backtest8_2026_btcgate.py): ดีขึ้นทุกมิติ ครั้งแรกที่ไม่ใช่ neutral/worse**
  - mode="btc_gate": skip entry ทุกคู่เมื่อ BTCUSDT regime==BEAR (521/979 bars = 53.2% ของ 2026 YTD)
  - TP48_SL30_C65: ROI -3.31%→**-2.43%**, WR 23.7%→25.0%, SL_hit 81.6%→80.6%, MaxDD 5.2%→4.3%, Trades 38→36
  - TP45_SL29_C65: ROI -2.64%→**-1.79%**, WR 28.2%→29.7%, SL_hit 76.9%→75.7%, MaxDD 4.7%→3.9%, Trades 39→37
  - ยังลบอยู่ แต่ดีขึ้นทุก metric ทั้ง 2 configs — candidate ที่ดีที่สุดจนถึงตอนนี้
  - ✅ **Re-validated กับ full 2020-2025 + walk-forward (backtest8_btcgate_full.py): ดีขึ้น 3/4 periods**
    - TP48_SL30_C65: FULL ROI +114.29%→**+117.31%** (MaxDD 15.0%→16.3%, Trades 693→639) | TRAIN +83.57%→+79.47% (แย่ลง -4.1pp) | TEST +24.21%→**+28.35%** (MaxDD 8.5%→**6.4%**, ดีขึ้นชัด) | 2026 -3.31%→-2.43%
    - TP45_SL29_C65: FULL +94.42%→**+97.54%** | TRAIN +58.63%→+55.27% (แย่ลง -3.4pp) | TEST +25.51%→**+29.76%** (MaxDD 7.8%→**6.2%**) | 2026 -2.64%→-1.79%
    - TRAIN (2020-2023) แย่ลงทั้งคู่ — เหตุผลที่เป็นไปได้: 2021 supercycle มี "BTC BEAR dip → recover แรง" หลายครั้ง, btc_gate skip การ buy-the-dip เหล่านั้น
    - TEST (2024-2025, out-of-sample, ใกล้ปัจจุบันที่สุด) ดีขึ้นชัดทั้ง ROI และ MaxDD ทั้ง 2 configs — สัญญาณดีว่า generalize กับสภาวะตลาดปัจจุบัน
    - FULL ดีขึ้นทั้งคู่ (+3pp ROI) แม้ trade count ลด ~8% — สรุป: **btc_gate เป็น net positive ข้าม 3/4 periods (FULL, TEST, 2026), แย่แค่ TRAIN ซึ่งเป็น 2021-specific**
  - **สรุป: btc_gate = candidate ที่ผ่าน validation ครบและ improve ground-truth numbers — รอ decision adopt เป็น default mode**
- ✅ **8-config sweep ด้วย btc_gate (backtest8_btcgate_sweep.py): ranking ไม่เปลี่ยน — TP48_SL30_C65 ยังชนะ, CONF=0.65 ยังดีกว่า 0.62 ทุก ATR combo**
  - btc_gate ranking (ROI%): TP48/30_C65=**117.31%** > TP48/30_C62=114.73% > TP50/32_C65=110.93% > TP50/32_C62=105.72% > TP45/29_C65=97.54% > TP45/29_C62=92.6% > TP42/28_C65=87.03% > TP42/28_C62=82.67%
  - ลำดับ ATR เหมือน baseline เป๊ะ (TP48/30 > TP50/32 > TP45/29 > TP42/28), CONF=0.65 > 0.62 ครบทั้ง 4 ATR combo (เหมือน baseline)
  - TP48_SL30_C65 + btc_gate: ROI=117.31%/XIRR=23.87%/yr/WR=47.9%/MaxDD=16.3%/Trades=639 (vs baseline ROI=114.29%/XIRR=23.42%/WR=46.6%/MaxDD=15.0%/Trades=693)
  - **สรุป: ไม่มี config selection เปลี่ยน — btc_gate เป็น additive improvement, adopt ได้โดยไม่กระทบ CONF=0.65/TP48_SL30 decision เดิม**
  - ⚠️ MaxDD เพิ่มเล็กน้อย 15.0%→16.3% (ทุก config MaxDD สูงขึ้นใกล้เคียงกันภายใต้ btc_gate ~16-17%) — ยังอยู่ในเกณฑ์ที่ขายได้ (<20%)
  - TODO ก่อน adopt จริง: (1) implement btc_gate logic ใน live bot (indicators.py/bot.py — ปัจจุบันมีแค่ใน backtest8.py), (2) คำนวณ Normalized CAGR (ตัด 2021) ใหม่ภายใต้ btc_gate, (3) อัพเดท CLAUDE.md headline + marketing numbers
- ✅ **Normalized CAGR ภายใต้ btc_gate (backtest8_btcgate_normalized.py): +12.49%/yr → +16.58%/yr (+4.1pp)**
  - Yearly ROI% (btc_gate) — TP48_SL30_C65: 2020=+1.84% | 2021=+148.99% | 2022=**+11.32%** | 2023=+24.06% | 2024=+41.20% | 2025=+8.44%
  - **2022 blackswan year พลิกจาก -0.05% (baseline, เกือบ breakeven) → +11.32% (btc_gate)** — เปลี่ยน narrative สำคัญ "2022 = breakeven" → "2022 = +11.32%, positive even in blackswan year"
  - Normalized CAGR +16.58%/yr > Two Sigma/Citadel tier (~10-15%/yr) — จาก "comparable to" เป็น **"beats"** ได้เลย ⚠️ (reconsidered ใน session ถัดมา — ดู correction ใน Time-based Exit section ด้านล่าง: "beats" claim ตัดออก, ใช้ BTC buy-and-hold comparison แทน)
  - Headline (full 6yr incl. 2021): ROI=+117.31%/XIRR=+23.87%/yr/MaxDD=16.3% (เดิม +114.29%/+23.42%/15.0%)
  - **สรุป: btc_gate ดีขึ้นทุกตัวเลขที่ใช้คุยกับลูกค้า — Normalized CAGR, 2022 blackswan, headline ROI/XIRR ทั้งหมด ดีขึ้น, MaxDD ขึ้นเล็กน้อย (15.0%→16.3%, ยังต่ำกว่า 20% threshold)**
  - TODO ที่เหลือก่อน adopt: (1) implement btc_gate ใน live bot (indicators.py/bot.py), (2) อัพเดท CLAUDE.md headline + MARKETING_PACKAGE.md ด้วยเลขใหม่ทั้งหมด

### Downtrend Mode (live bot, existing) — ❌ ไม่ช่วย 2026, ไม่ active เลยด้วยซ้ำ (backtest8_2026_downtrend.py)
- ทดสอบ bot.py's existing live downtrend filter (ema9<ema21<ema50 → conf>=90, size×0.5, SL cap×0.8) บน 2026 segment ผ่าน mode="downtrend_filter"/"downtrend_btc_gate" (เพิ่มใหม่ใน backtest8.py)
- ผล: downtrend_filter == baseline เป๊ะทุกตัวเลข (ROI/WR/Trades/SL_hit/MaxDD เหมือนกัน 100%) ทั้ง TP48_SL30_C65 (-3.31%) และ TP45_SL29_C65 (-2.64%); downtrend_btc_gate == btc_gate เป๊ะเช่นกัน (-2.43% / -1.79%)
- เหตุผล: get_signal() มี hardcoded gate อยู่แล้ว — `if not e9_21 and not e21_50: if conf_n<0.90 or action!="BUY": return HOLD`. ทุก BUY ที่เกิดตอน ema9<ema21<ema50 ต้อง conf>=90% โดยธรรมชาติอยู่แล้ว → downtrend mode's eff_conf=max(eff_conf,0.90) เป็น no-op
- Trade count เท่าเดิมเป๊ะ (38/39) → ไม่มี BUY trade ไหนใน 2026 เกิดขึ้นตอน ema9<ema21<ema50 เลย — downtrend mode ไม่ active ในช่วงนี้ ไม่ใช่แค่ไม่ช่วย
- สรุป: downtrend mode ที่มีอยู่แล้วใน live bot ไม่เกี่ยวกับปัญหา 2026 — btc_gate ยังเป็น candidate เดียวที่ improve ตัวเลข 2026

### Mean-Reversion Sideways (mode="mean_reversion_sideways"/"mr_sideways_btcgate") — ❌ ไม่ work, แย่กว่า baseline ทั้ง FULL และ 2026 (backtest8_mr_sideways.py)
- Design: pair ที่ regime=="SIDEWAYS" (ของตัวเอง) → ข้าม trend-following ทั้งหมด ใช้ mean-reversion entry แทน (RSI<35 & bb_pct<15), exit ด้วย ATR TP1.5/SL1.0 หรือ RSI>=55
- **FULL 2020-2025**: btc_gate (production) ROI=117.31%/WR=47.9%/MaxDD=16.3%/Trades=639 → mr_sideways_btcgate ROI=**114.33%**(-3.0pp)/WR=47.7%/MaxDD=**17.1%**(+0.8pp)/Trades=600
  - mean_reversion_sideways (no btc_gate) vs baseline: ROI 114.29%→110.79% (-3.5pp), MaxDD 15.0%→14.8%
- **2026 YTD**: btc_gate (production) ROI=-2.43%/WR=25.0%/Trades=36 → mr_sideways_btcgate ROI=**-4.67%**(เกือบเท่าตัว)/WR=15.4%/Trades=26
  - mean_reversion_sideways (no btc_gate) vs baseline: ROI -3.31%→-5.19%, WR 23.7%→14.8%
- MR trades เอง: WR=29.6-30.0% ทุก window — breakeven WR ที่ต้องการสำหรับ R:R=1.5 (TP1.5/SL1.0) คือ 40% → MR trades ขาดทุนสุทธิ ไม่ใช่แค่ไม่ช่วย
- เหตุผล: SIDEWAYS regime เดิม (trend-following) มี WR~42%, AvgPnL+0.44% (near-breakeven แต่ positive, 88 trades/6yr) — mode นี้ตัด trend trades เหล่านั้นออก (693→625 non-MR ภายใต้ baseline, 639→573 ภายใต้ btc_gate) แล้วแทนด้วย MR trades แค่ 27-30 trades ที่ WR ต่ำกว่า breakeven → net negative ทั้งสองทาง (เสีย trend edge เดิม + ได้ MR ที่แพ้)
- สรุป: **ตัด mean_reversion_sideways ออกทั้งหมด** — ไม่ adopt เข้า live bot. btc_gate ยังเป็น production config เดียว (+117.31%/+23.87%/yr/MaxDD16.3%)
- "All-weather" feasibility: SIDEWAYS mean-reversion module (Phase 1 ที่เคยเสนอ) ไม่ผ่าน validation — กลับไปใช้ positioning เดิม "regime-adaptive with capital preservation in bear markets" (BULL=trend-following validated, SIDEWAYS=เก็บ trend-following เดิมไว้ (เล็กแต่ positive), BEAR=cash via btc_gate)

### Time-based Exit (mode="time_stop"/"time_stop_btcgate") — ✅ ADOPTED: TS35+btcgate เป็น production default (backtest8_time_stop.py + backtest8_time_stop_fine.py)
- Design: position เปิด >= TIME_STOP_BARS (4H bars) โดยไม่โดน TP/SL/MR_EXIT → force-close ที่ราคาตลาดปัจจุบัน reason="TIME_STOP" (ใช้กับทั้ง TREND และ MR positions). เป้าหมาย: แก้ "death by a thousand SL cuts" ของ 2026 (SL_hit=80.6% ภายใต้ btc_gate)
- Coarse sweep TIME_STOP_BARS = 12/18/24/30/36 บน TP48_SL30_C65 (production): TS36+btcgate ดูเหมือนชนะทุกมิติ (FULL ROI 117.31%→126.75%, 2026 -2.43%→-2.12%) แต่ FULL curve non-monotonic (62.62→110.52→109.82→95.11→126.75) — ต้อง fine-sweep ก่อนเชื่อ

**Fine-sweep TS33-42 (FULL 2020-2025)**:
- ROI range 112.32-126.75% — **TS36=126.75% confirmed เป็น noise spike**: TS37 (+1 bar) ตกทันที 115.83% (-10.9pp) ไม่ใช่ smooth peak, ไม่ trust
- **MaxDD: TS33-38 ทุกค่า = 14.0-14.6% (vs btc_gate 16.3%) — robust ทุกค่า ไม่ noisy เหมือน ROI** → TIME_STOP ลด MaxDD จริงจาก structure (ถือ position สั้นลง = exposure ต่อ adverse move น้อยลง), ไม่ขึ้นกับ bar count แม่นๆ

**Fine-sweep TS33-42 (2026 YTD)**:
- 9/10 ค่าดีกว่า btc_gate เล็กน้อย (+0.03 ถึง +0.46pp) ยกเว้น TS37 (-0.37pp) — effect size เล็ก (TS_trades 0-6), ยังลบทุกค่า
- TS35 ดีที่สุด: -1.97% (+0.46pp vs btc_gate -2.43%)

**Walk-forward TRAIN(2020-2023)/TEST(2024-2025) vs btc_gate (TRAIN=79.47%/TEST=28.35%)**:
- TS33,34: TRAIN แย่ลงชัด (-8.35pp, -3.77pp) — TEST ดีขึ้น (+1.18pp, +2.76pp)
- TS35: TRAIN=79.39% (flat, -0.08pp) — TEST=29.25% (+0.9pp)
- TS36: TRAIN=84.04% (+4.57pp) — TEST=29.75% (+1.4pp)
- TS37,39,41,42: TEST แย่ลงเล็กน้อย (-0.12 ถึง -1.25pp)

**สรุป — TS35+btcgate = candidate ที่ดีที่สุด: ไม่มี window ไหนแย่ลงเลย (Pareto improvement)**

| Window | btc_gate (prod) | TS35+btcgate | Δ |
|---|---|---|---|
| FULL ROI | 117.31% | 120.62% | +3.31pp |
| FULL XIRR | 23.87%/yr | 24.36%/yr | +0.49pp/yr |
| FULL MaxDD | 16.3% | 14.3% | -2.0pp |
| FULL SL_hit | 59.0% | 46.7% | -12.3pp |
| TRAIN ROI | 79.47% | 79.39% | -0.08pp (flat — ไม่มี tradeoff แบบตอน adopt btc_gate) |
| TEST ROI | 28.35% | 29.25% | +0.9pp |
| TEST XIRR | 17.9%/yr | 18.44%/yr | +0.54pp/yr |
| 2026 ROI | -2.43% | -1.97% | +0.46pp (ดีที่สุดของ fine-sweep, ยังลบ) |

- **TS36 (coarse-sweep "winner") reject แล้ว** — single-point spike จาก trade-path dependency, TS37 ข้างๆ ตก -10.9pp
- TS35 สะอาดกว่า btc_gate ตอน adopt (btc_gate เสีย TRAIN -4.1pp ตอนนั้น, TS35 ไม่เสียอะไรเลยใน 4 window)
- 2026 ยังลบอยู่ (-1.97%) — TIME_STOP ไม่ "แก้" 2026 ให้ positive ได้ แต่ลด SL_hit มาก (80.6%→70.3%) ตรงกับ design intent

**Status: ✅ ADOPTED** — implemented ใน live bot:
- config.py: `TIME_STOP_ENABLED=True`, `TIME_STOP_BARS=35` (→ `TIME_STOP_HOURS=140`)
- bot.py: import TIME_STOP_* จาก config; `check_tp_sl()` เช็ค `elapsed_h >= TIME_STOP_HOURS` (หลัง TP/SL miss) → force-close reason="TIME_STOP"; position dict ใหม่มี `opened_at` (ISO timestamp ตอน buy); startup log แสดง Time Stop config
- CLAUDE.md headline อัพเดทเป็น TS35+btc_gate (ROI 117.31%→120.62%, XIRR 23.87%→24.36%/yr, MaxDD 16.3%→14.3%, SL_hit 59.0%→46.7%, Trades 639→704)
- ✅ Normalized CAGR ภายใต้ TS35+btcgate (backtest8_time_stop_normalized.py): +16.58%/yr (btc_gate pre-TS35) → **+15.94%/yr** (-0.64pp)
  - Yearly ROI% (TS35+btc_gate): 2020=+2.07% | 2021=+172.66% | 2022=+14.01% | 2023=+15.30% | 2024=+45.51% | 2025=+7.30%
  - 2022 blackswan ดีขึ้นต่อ: +11.32% (btc_gate) → **+14.01%** (TS35+btc_gate)
  - 2023 ลดลงชัด: +24.06% → +15.30% (-8.76pp) — ถูกชดเชยด้วย 2024 ที่ดีขึ้น (+41.20%→+45.51%) ในภาพ headline รวม แต่ลดผลของ geomean ลงเล็กน้อย
  - ❌ CORRECTION: "beats Two Sigma/Citadel" claim — ตัดออกทั้งหมด เพราะ (1) unverifiable, (2) BTC buy-and-hold ช่วงเดียวกัน (2020-2025) ทำ ~8.9x (~CAGR 35-40%/yr) สูงกว่า +15.94%/yr เกือบ 2 เท่า แม้ MaxDD ของ BTC จะแย่กว่ามาก (~-75% ปี 2022 vs bot -14.3%) — framing ใหม่ = "downside protection" ไม่ใช่ "beats elite funds"
- หมายเหตุ: position เก่าที่เปิดก่อน session ที่ adopt จะไม่มี `opened_at` → TIME_STOP จะ skip (ไม่ force-close) จนกว่าจะปิดด้วย TP/SL ปกติแล้วเปิดใหม่

### Candlestick Pattern Proxy (mode="candle_gate_ts35_btcgate"/"candle_confirm_ts35_btcgate") — ❌ ไม่ work, reject ทั้งคู่ (backtest8_candle_pattern.py)
- Design: `candle_bias` (+1/-1/0) จาก `candle_patterns.py`'s `detect_patterns()` บน trailing 3 candles, layer บน production TS35+btc_gate
  - candle_gate: veto BUY ถ้า candle_bias==-1 (bearish pattern ขัดกับ BUY signal)
  - candle_confirm: ต้อง candle_bias==+1 เท่านั้นถึง BUY (stricter)
- **candle_confirm_ts35_btcgate**: แย่กว่า baseline ทุก window ชัดเจน — FULL 120.62%→77.46% (-43.2pp), TRAIN 79.39%→68.33% (-11.1pp), TEST 29.25%→15.73% (-13.5pp), 2026 -1.97%→-3.62% — reject ทันที (trades 704→477 FULL, 245→159 TEST — ตัด trend trades ที่ดีออกไปเยอะเกิน)
- **candle_gate_ts35_btcgate**: red-flag pattern เดียวกับตอน adopt btc_gate แต่กลับทาง — TRAIN ดีขึ้น +12.9pp (79.39%→92.27%) แต่ TEST แย่ลง -5.4pp (29.25%→23.88%) และ 2026 แย่ลง -0.2pp (-1.97%→-2.19%); FULL แทบเท่าเดิม (120.62%→120.33%, -0.3pp)
  - TRAIN improvement ดูเหมือน 2021-supercycle-specific (เหมือน btc_gate ตอน adopt) — แต่ TEST/2026 (out-of-sample, ใกล้ปัจจุบันที่สุด) แย่ลง ไม่ generalize
  - Trade count ลด 704→651 (-7.5% FULL), 37→33 (-10.8% 2026) — candle_bias==-1 veto ตัด trade ที่ TEST/2026 "ควรจะชนะ" ออกไปด้วย
- สรุป: **ตัด candle pattern proxy ออกทั้ง gate และ confirm** — `candle_patterns.py` คงเป็น LIVE-only context สำหรับ Sonnet (bot.py) เหมือนเดิม ไม่เอาเข้า backtest8/live rule-based logic
- production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน

### Partial TP @ 1.5 ATR + Move SL to Breakeven (Gemini Approach 3) — ❌ REJECTED HARD (backtest8_partial_tp.py)
- Premise check (backtest8_mfe_diag.py) ดูดี: 51.0% ของ FULL losers / 63.3% ของ 2026 losers reach ≥1.5 ATR favorable ก่อนกลับตัว → illustrative uplift +0.92pp(FULL)/+1.25pp(2026)
- Full re-sim (sell 50% qty @ entry+1.5×ATR_entry, move SL ส่วนที่เหลือไป entry/breakeven, layer บน production TS35+btc_gate):
  - **FULL: ROI 120.62%→19.7% (-101pp!), XIRR 24.36%→5.37%/yr, MaxDD 14.3%→15.1% (แย่ลง), SL_hit 46.7%→71.7%, Trades 704→807**
  - **TRAIN: ROI 79.39%→18.08% (-61pp) | TEST: ROI 29.25%→5.21% (-24pp)**
  - 2026: ROI -1.97%→-1.5% (+0.47pp ดีขึ้นนิดเดียว ตาม premise), MaxDD 4.2%→2.3% (ดีขึ้น), แต่ SL_hit 70.3%→89.7% (แย่ลง)
- เหตุผล: TP trades (243/704 FULL, avg pnl +12.99%, มาจาก BULL regime 605/693 trades ซึ่งเป็นตัวขับ ROI หลักทั้งหมด) ถูกล็อคกำไรครึ่งหนึ่งไว้แค่ +1.5 ATR (เทียบ TP เดิม 4.8 ATR) แล้วครึ่งที่เหลือมักโดน breakeven-SL ก่อนวิ่งถึง TP เดิม → กลายเป็น reason="SL" (pnl~0%) แทน "TP" (pnl สูง) ทำให้ SL_hit พุ่ง 46.7%→71.7% และ avg pnl/trade พังทั้งระบบ
- MFE diagnostic's illustrative uplift ผิดพลาด เพราะไม่ได้ model "การลด position size กลางทางตัดกำไรของ winner ตัวใหญ่ที่สุดอย่างถาวร" (caveat ที่เตือนไว้ตอนทำ diagnostic คือเรื่องเล็กกว่านี้มาก คือ slot-freeing/re-entry sequence)
- สรุป: **ตัด Approach 3 (partial TP + BE) ออกทั้งหมด** — Gemini's 3 approaches reject ครบแล้วทั้ง 3 (1=chop_conf, 2=mean_reversion_sideways, 3=partial_tp_ts35_btcgate) ไม่มีตัวไหนผ่าน Pareto bar
- production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน
- ถ้าจะลองแนวนี้อีก ต้อง redesign กระทบ upside ของ big winner ให้น้อยกว่านี้มาก (เช่น partial_fraction เล็กลง ~10-15%, หรือ partial_tp_atr สูงขึ้นใกล้ TP เดิม) — ไม่ priority ตอนนี้

### Exit-side btc_gate — force-close on BTC BEAR flip (mode="btc_exit_ts35_btcgate") — ❌ REJECTED (backtest8_btc_exit.py)
- Design: layer บน production TS35+btc_gate — entry-side เหมือนเดิม (skip BUY ตอน BTC BEAR) + ใหม่: เมื่อ BTCUSDT regime flip เป็น BEAR, force-close **ทุก position ที่เปิดอยู่ทันที** (ไม่ใช่แค่กัน entry ใหม่) reason="BTC_EXIT"
- **FULL: ROI 120.62%→104.8% (-15.8pp), XIRR 24.36%→21.98%/yr (-2.4pp), MaxDD 14.3%→14.9% (แย่ลง), SL_hit 46.7%→42.8%**
- **TRAIN: ROI 79.39%→64.17% (-15.2pp), MaxDD 14.3%→14.9% (แย่ลง)**
- TEST: ROI 29.25%→28.74% (-0.5pp, แทบเท่าเดิมแต่ลบ), MaxDD 6.5%→7.1% (แย่ลง)
- **2026 (target window): 0 effect เป๊ะ** — BE_trades=0, ทุกตัวเลขเหมือน baseline 100% ทศนิยม (ไม่มี position เปิดอยู่ตอน BTC regime flip เป็น BEAR เลยในช่วงนี้ — mechanism ไม่ engage กับปัญหาที่ต้องการแก้)
- BTC_EXIT trades เอง (58 FULL/49 TRAIN/9 TEST): avg pnl -3.34%/-3.68%/-1.48%, WR 24.1%/26.5%/11.1% — แย่กว่า TIME_STOP trades เดิมมาก (avg pnl +1.41~+1.98%)
- เหตุผล: premise ที่ว่า "position ที่ค้างตอน BTC BEAR มักจะแย่อยู่แล้ว" ผิด — ส่วนใหญ่กลับไปจบที่ TIME_STOP/TP ด้วย pnl บวก (recovery หลัง BEAR สั้นๆ) การ force-close ตัด recovery เหล่านั้นออกแล้วล็อคขาดทุนแทน เหมือนที่กังวลไว้เรื่อง 2021 dip-then-recover แต่แย่กว่าที่คิด (เกิดทุก period ไม่ใช่แค่ TRAIN)
- สรุป: **ตัด btc_exit ออกทั้งหมด** — ไม่ผ่าน Pareto bar (FULL/TRAIN แย่ลงชัด, TEST flat-worse, 2026 ไม่เปลี่ยนเลย — แก้ปัญหาที่ตั้งใจไม่ได้ด้วย) production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน

### Live Bot 4-Branch Regime Overlay (get_market_regime, 1H) — ✅ DECOMPOSED → bull_highvol ADOPTED (backtest8_live_regime_full.py, backtest8_regime_decompose.py, backtest8_regime_decompose2.py)
- Context: indicators.py's `get_market_regime()` (1H-based, 4-branch: HIGH_VOL/BEAR/SIDEWAYS/BULL) ถูก wire เข้า bot.py ไปแล้วในอดีต — ทุก live entry's TP/SL multiplier + per-pair BEAR-skip (separate from btc_gate) + HIGH_VOL position cap=3
- **Round 0 — live_full (all 4 branches, original AS-IS)**: layer บน production TS35+btc_gate TP48_SL30_C65:

| Window | base ROI% | live ROI% | dROI | base MaxDD | live MaxDD | dMaxDD | base XIRR | live XIRR |
|---|---|---|---|---|---|---|---|---|
| FULL | 120.62 | 140.56 | +19.94pp | 14.3 | 15.7 | +1.4pp | 24.36 | 27.15 |
| TRAIN | 79.39 | 102.23 | +22.84pp | 14.3 | 15.7 | +1.4pp | 27.37 | 33.56 |
| TEST | 29.25 | 27.56 | **-1.69pp** | 6.5 | 6.9 | +0.4pp | 18.44 | 17.43 |
| 2026 | -1.97 | -0.63 | +1.34pp | 4.2 | 3.0 | -1.2pp | -4.34 | -1.40 |

- Pareto bar (FULL/TRAIN/TEST dROI>=0): **FAIL** — TEST regress -1.69pp, SL_hit 46.5%→50.8%

- **Round 1 — decompose 4 branches เดี่ยวๆ** (backtest8_regime_decompose.py, dROI vs base):

| Variant | FULL | TRAIN | TEST | 2026 | Pareto(F/T/T) |
|---|---|---|---|---|---|
| bull_only (BULL tp1.2) | +24.67 | +12.76 | **+4.60** | 0.00 | PASS |
| highvol_only (HIGH_VOL tp1.3/sl1.3+cap3) | +19.34 | +14.92 | **+1.58** | 0.00 | PASS |
| sideways_only (SIDEWAYS tp0.8/sl0.9) | -21.92 | -6.83 | -6.46 | +0.92 | FAIL (worst) |
| bearskip_only (BEAR skip 1H) | -4.59 | -2.99 | -0.69 | +0.45 | FAIL |
| no_bull_widen (live_full ยกเว้น BULL) | -2.28 | +6.97 | -3.82 | +1.34 | FAIL |

- **Surprise**: hypothesis เดิม (BULL-widen ทำ TEST แย่) **ผิด** — bull_only เดี่ยวๆ ช่วย TEST ด้วย (+4.60pp) เพราะ regime label เป็น mutually exclusive ต่อ bar. ตัวที่ทำ TEST แย่จริงคือ **SIDEWAYS-tighten** (-6.46pp, แย่สุดทุก window) และ bearskip (-0.69pp)

- **Round 2 — รวม bull+highvol (2 ตัวที่ pass เดี่ยวๆ) + ลองเติม branch อื่นกลับ** (backtest8_regime_decompose2.py, dROI vs base):

| Variant | FULL | TRAIN | TEST | 2026 | Pareto(F/T/T) |
|---|---|---|---|---|---|
| **bull_highvol** | **+45.65** | **+31.8** | **+4.93** | 0.00 | **PASS** |
| bull_highvol_bearskip | +37.26 | +25.71 | +4.20 | +0.45 | PASS (ดีกว่า 2026 แต่ FULL/TRAIN/TEST ต่ำกว่า) |
| bull_highvol_sideways | +27.46 | +25.91 | -0.31 | +0.92 | FAIL |

- **DECISION: ADOPTED bull_highvol** — BULL tp_mult=1.2, HIGH_VOL tp_mult=1.3/sl_mult=1.3+cap3, **BEAR/SIDEWAYS → neutral (1.0/1.0, no skip)**
  - Pass Pareto สะอาดทั้ง FULL/TRAIN/TEST, dMaxDD FULL เพิ่มแค่ +0.3pp (14.3→14.6)
  - ดีกว่า live_full (เดิม) ทุก window ยกเว้น 2026 (bull_highvol=-1.97% เท่า base, live_full=-0.63%) — แต่ live_full FAIL Pareto บน TEST อยู่แล้ว ไม่ใช้
  - bull_highvol_bearskip ดีกว่าบน 2026 (+0.45pp) แต่เสีย FULL -8.4pp/TRAIN -6.1pp/TEST -0.7pp — ไม่คุ้ม, เลือก bull_highvol (เน้น FULL/TRAIN/TEST ที่ pass ใหญ่กว่า)
- **Code changes (this session)**:
  - `indicators.py get_market_regime()`: BEAR และ SIDEWAYS branch → `tp_multiplier=1.0, sl_multiplier=1.0, should_trade=True` (เดิม BEAR=0.8/1.0/False, SIDEWAYS=0.8/0.9/True). HIGH_VOL และ BULL ไม่เปลี่ยน
  - `bot.py`: ลบ per-pair 1H BEAR-skip block (`if not open_pos and regime["regime"]=="BEAR": skip`) — btc_gate (BTCUSDT 4H BEAR, แยกกัน) ยังอยู่
- **New headline (bull_highvol, FULL 2020-2025)**: ROI +166.27% | XIRR +30.47%/yr | MaxDD -14.6% | Trades=684 | TRAIN +111.19%/+35.86%/yr | TEST +34.18%/+21.36%/yr/MaxDD-6.4% | 2026=-1.97% (unchanged) — ดู CLAUDE.md "Validated Backtest Results"
- **Normalized CAGR (ex-2021 geomean, bull_highvol, re-run via backtest8_regime_normalized.py)**: +18.87%/yr (เดิม TS35+btc_gate ไม่มี overlay = +15.94%/yr, +2.93pp)
  - Yearly ROI%: 2020=+6.44% | 2021=+238.66% | 2022=+15.93% | 2023=+16.50% | 2024=+52.66% | 2025=+8.12%
  - ทุกปี (รวม 2021) ดีขึ้นกว่า TS35+btc_gate baseline (2020=+2.07%→+6.44%, 2022=+14.01%→+15.93%, 2023=+15.30%→+16.50%, 2024=+45.51%→+52.66%, 2025=+7.30%→+8.12%, 2021=+172.66%→+238.66%) — สอดคล้องกับ BULL/HIGH_VOL widen ที่ apply ทั่วทุก window ไม่จำกัดเฉพาะปีใดปีหนึ่ง
- Caveat (จาก round 0): `live_BearSkip` เป็น loop-iteration counter ไม่ใช่ unique blocked-trade — overcount

### get_market_regime() BEAR-vs-HIGH_VOL precedence reorder — ❌ NO-OP, ไม่ต้องแก้ (backtest8_live_regime_bearfirst.py)
- Context: code review พบว่า `get_market_regime()` เช็ค `atr_pct > 4.0` (HIGH_VOL) **ก่อน** `not above_ma200` (BEAR) — ไม่ตรงกับ backtest8's BEAR definition (`close <= ma200`, ไม่มี ATR involved) ที่ใช้ทำ btc_gate. เสนอ patch: สลับให้เช็ค BEAR ก่อน HIGH_VOL
- Isolated test (reuse 1H fetch เดียวกัน คำนวณทั้ง 2 ordering): asis (current, HIGH_VOL-first) vs bearfirst (proposed) บน FULL/TRAIN/TEST/2026

| Window | asis ROI | bf ROI | asis Trades | bf Trades | dROI(bf-asis) |
|---|---|---|---|---|---|
| FULL | 140.56 | 140.56 | 728 | 728 | 0.0 |
| TRAIN | 102.23 | 102.23 | 464 | 464 | 0.0 |
| TEST | 27.56 | 27.56 | 258 | 258 | 0.0 |
| 2026 | -0.63 | -0.63 | 39 | 39 | 0.0 |

- **ผลลัพธ์ identical 100% ทุก window** (ROI/XIRR/MaxDD/SL_hit/Trades เหมือนกันถึงทศนิยม)
- เหตุผล: `simulate_live_regime`'s entry-side มี 4H ma200 filter ซ้ำอยู่แล้ว (`if row["close"] < ma200v: continue`, จาก base logic) — bar ที่ close(4H)<ma200(4H) ถูก block การเข้า trade อยู่แล้วไม่ว่า 1H regime label จะเป็น HIGH_VOL หรือ BEAR → reorder ไม่เปลี่ยน trade แม้แต่ตัวเดียวในข้อมูลนี้
- สรุป: **bug นี้ "real" เชิง semantic (regime label ไม่ตรง def ของ backtest8) แต่ zero impact ต่อตัวเลข validated ใดๆ** — ไม่ priority แก้, ถ้าจะแก้ในอนาคตก็ทำได้แบบ zero-risk (proven no-op) เพื่อความสะอาดของ code เท่านั้น
- production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน

### score_atr_regime dead-weight (weight=0.5, score=0 เสมอ) — ❌ FIX แล้วแย่ลง, ไม่แก้ (backtest8_atrregime_weightfix.py)
- Context: code review พบว่า `score_atr_regime()` ใน signals.py return score=0 ทุก branch (HIGH_VOL/NORMAL_VOL/LOW_VOL เป็น label เฉยๆ) แต่ `DEFAULT_WEIGHTS["atr_regime"]=0.5` ยังถูกบวกเข้า `max_w` ใน `aggregate_score()` → max_w=10.0 (ของจริงควรเป็น 9.5) → conf ถูก dilute ลง ~5.26% relative ทุก bar
- `backtest8.get_signal()` เทียบ `conf_n=conf/100` กับ `CONF=0.65` ตรงๆ เป็น BUY gate → fix นี้ไม่ cosmetic เหมือน regime-reorder เปลี่ยน trade selection จริง
- Test: monkeypatch `DEFAULT_WEIGHTS["atr_regime"]=0.0` (max_w 10.0→9.5, conf x1.0526) รัน FULL/TRAIN/TEST/2026 เทียบ before/after

| Window | dTrades | dROI% | dMaxDD |
|---|---|---|---|
| FULL | +1 | -2.34 | 0.0 |
| TRAIN | 0 | 0.00 | 0.0 |
| TEST | +1 | -1.00 | 0.0 |
| 2026 | 0 | 0.00 | 0.0 |

- **Pareto FAIL** (FULL -2.34, TEST -1.00) — fix เพิ่ม trade มาแค่ 1 ตัวใน FULL/TEST แต่ทั้งสอง trade ทำ ROI แย่ลง
- สรุป: **bug นี้ "real" เชิง semantic (dead weight ใน denominator) แต่ fix แล้วผลลัพธ์แย่ลง** — เก็บ DEFAULT_WEIGHTS ไว้ตามเดิม (atr_regime=0.5) ไม่แก้
- production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน

### volume double-counting (score_volume w0.5 + score_volume_spike w1.5 ทับซ้อน) — ❌ FIX แล้วแย่ลง, ไม่แก้ (backtest8_volumeweight_fix.py)
- Context: code review พบว่า `score_volume(vol_ratio)`(w0.5) และ `score_volume_spike(vol_ratio, price_change_pct)`(w1.5) ทั้งคู่ derive จาก vol_ratio ตัวเดียวกัน — ในช่วงที่ทับซ้อน (vol_ratio>1.5 หรือ <0.5) ทั้งสองชี้ทิศเดียวกันเสมอ, vol_spike เป็น superset (มี threshold 2.0/3.0+momentum) → score_volume ไม่ได้ข้อมูลใหม่ แค่เพิ่ม weight ให้ "volume" เป็น effective 2.0
- Fix tested: `DEFAULT_WEIGHTS["volume"]=0.0` (ตัด score_volume, เก็บ vol_spike) → max_w 10.0→9.5, รัน FULL/TRAIN/TEST/2026 เทียบ before/after

| Window | dTrades | dROI% | dMaxDD |
|---|---|---|---|
| FULL | +3 | -1.84 | +0.5 |
| TRAIN | +2 | -0.99 | +0.5 |
| TEST | +1 | -0.33 | 0.0 |
| 2026 | 0 | 0.00 | 0.0 |

- **Pareto FAIL** (FULL/TRAIN/TEST ทั้งหมดลบ, MaxDD เพิ่มด้วย) — เก็บ DEFAULT_WEIGHTS ไว้ตามเดิม (volume=0.5) ไม่แก้
- production ยังคงเป็น **TS35+btc_gate** (+120.62%/+24.36%/yr/MaxDD14.3%/704trades) — ไม่เปลี่ยน

### HIGH_VOL position-size dampening (candidate #1, MaxDD reduction) — ❌ REJECTED, ไม่ใช้ (backtest8_highvol_sizedamp.py)
- Context: bull_highvol ทำให้ FULL MaxDD เพิ่ม +0.3pp (14.3%→14.6%) เทียบ TS35+btc_gate base, มาจาก HIGH_VOL TP/SL widen ×1.3/×1.3 (position-count cap=3 อยู่แล้ว แต่ size ไม่ถูก cap) — เสนอ dampen **size** (ไม่ใช่ count) ของ entry ที่เปิดตอน regime==HIGH_VOL ด้วย multiplier <1.0, บน top ของ bull_highvol (production ปัจจุบัน)
- Sweep `high_vol_size_mult = 1.0(=bull_highvol baseline)/0.9/0.8/0.7/0.6/0.5`, รัน FULL/TRAIN/TEST/2026, sm1.0 ตรงกับ bull_highvol headline เป๊ะ (sanity check ผ่าน: 166.27%/30.47%/14.6%/684trades/47.4%)

| size_mult | FULL dROI | FULL dMaxDD | TRAIN dROI | TRAIN dMaxDD | TEST dROI | TEST dMaxDD | 2026 |
|---|---|---|---|---|---|---|---|
| 0.9 | -3.68 | -0.3 | -2.96 | -0.3 | -0.18 | 0.0 | unchanged |
| 0.8 | -7.29 | -0.6 | -5.89 | -0.6 | -0.36 | 0.0 | unchanged |
| 0.7 | -10.85 | -0.8 | -8.78 | -0.8 | -0.54 | 0.0 | unchanged |
| 0.6 | -14.36 | -1.1 | -11.62 | -1.1 | -0.72 | 0.0 | unchanged |
| 0.5 | -17.81 | -1.4 | -14.43 | -1.4 | -0.90 | 0.0 | unchanged |

- **Pareto FAIL ทุก size_mult** — dROI ติดลบเยอะกว่า dMaxDD ที่ได้คืนมาเสมอ (ratio ~12:1 ที่ sm0.9: เสีย ROI -3.68pp(FULL)/-2.96pp(TRAIN) แลก MaxDD -0.3pp)
- SL_hit% ไม่เปลี่ยนเลยที่ size_mult ใดๆ (FULL 47.4%, TRAIN 47.0%, TEST 47.1%) — size dampening ไม่เปลี่ยนว่า trade ไหนชนะ/แพ้ แค่ scale ทุก HIGH_VOL trade ลงเท่าๆกัน (ทั้ง winner และ loser) + ลด compounding base ให้ trade ถัดไปด้วย → ROI cost สะสมเร็วกว่า MaxDD benefit
- 2026 ไม่เปลี่ยนเลยที่ size_mult ใดๆ — แสดงว่า segment 2026 (-1.97%, SL_hit 70.3%) ไม่มี/มีน้อย HIGH_VOL entries ที่ได้รับผลกระทบ → candidate นี้ไม่ช่วย 2026 chop problem ด้วย
- สรุป: **MaxDD +0.3pp ของ bull_highvol ผูกกับ TP/SL widening เอง (ไม่ใช่ size) — ลด size ไม่ตัดความเสี่ยงที่ root cause, แค่ scale P&L ทั้งสองทางลงพร้อมกัน** — เก็บ bull_highvol ไว้ตามเดิม ไม่เพิ่ม size dampening
- production ยังคงเป็น **bull_highvol** (+166.27%/+30.47%/yr/MaxDD-14.6%/684trades) — ไม่เปลี่ยน

### Per-pair consecutive-SL anti-martingale sizing (candidate #4, เป้า 2026 chop) — ❌ REJECTED, ไม่ใช้ (backtest8_streak_antimartingale.py)
- Context: 2026 segment ยังลบ (-1.97%, SL_hit 70.3%) ไม่ถูกแก้โดย candidate #1 เลย — เสนอ per-pair streak counter: โดน SL ติดกัน >= threshold ครั้ง → ลด size entry ถัดไปด้วย mult, reset เมื่อ TP/TIME_STOP/END (ไม่ใช่ SL)
- Sweep (threshold, mult) บน top ของ bull_highvol: t1_m0.5, t1_m0.7, t2_m0.5, t2_m0.7 vs baseline (=bull_highvol, no dampening)

| Variant | FULL dROI | FULL dMaxDD | TRAIN dROI | TRAIN dMaxDD | TEST dROI | TEST dMaxDD | **2026 dROI** | 2026 dMaxDD |
|---|---|---|---|---|---|---|---|---|
| t1_m0.5 | -20.97 | -4.2 | -5.25 | -4.2 | -4.07 | -0.4 | **-0.34** | -0.4 |
| t1_m0.7 | -12.32 | -2.5 | -3.01 | -2.5 | -2.34 | -0.6 | **-0.23** | -0.2 |
| t2_m0.5 | -20.12 | -0.8 | -15.79 | -0.8 | -1.19 | -0.8 | **-0.08** | +0.1 |
| t2_m0.7 | -11.96 | -0.5 | -9.42 | -0.5 | -0.65 | -0.6 | **-0.05** | 0.0 |

- **2026 (primary target): dROI < 0 ทุก variant** — ไม่มี combo ไหนช่วย 2026 เลย แม้แต่ t2_m0.7 (dampen เบาที่สุด, damp_ct=10) ก็ยังแย่ลง -0.05pp
- FULL/TRAIN: dROI ติดลบหนักมาก (t1_m0.5 FULL -20.97pp, TRAIN -5.25pp; t2_m0.5 TRAIN -15.79pp) — แม้ MaxDD ลดได้มากกว่า candidate #1 (t1_m0.5 ได้ -4.2pp MaxDD) แต่ ratio ROI:MaxDD ยังแย่ (~5:1 ถึง ~25:1)
- เหตุผล: streak มักเกิดช่วง 2021 recovery rally (โดน SL ก่อน breakout จริง) — dampen entry ถัดไปดันไปโดนพลาด leg ใหญ่ที่ทำ ROI ส่วนใหญ่ของ FULL/TRAIN (2021=+238.66% ของ bull_highvol)
- สรุป: **position-sizing layer ไม่มี combo ไหนช่วย 2026 chop ได้เลย** (สอดคล้องกับ signal/exit-side ที่ rejected หมดแล้วใน RESEARCH_NOTES) — 2026 chop (-1.97%, SL_hit 70.3%) ยังเป็น **known/disclosed limitation**, ไม่ใช่สิ่งที่แก้ได้ด้วย sizing rule แบบนี้
- production ยังคงเป็น **bull_highvol** (+166.27%/+30.47%/yr/MaxDD-14.6%/684trades) — ไม่เปลี่ยน

### Continuous volatility-targeted sizing (candidate #2) — ❌ REJECTED, แย่ที่สุดในกลุ่ม (backtest8_voltarget_sizing.py)
- Context: ลองกลไกที่ไม่ใช่ label-trigger — `size_mult = clip(REFERENCE_ATR_PCT / btc_atr_pct(ts), MULT_MIN, MULT_MAX)`, REFERENCE_ATR_PCT = median BTCUSDT 4H atr% ของ FULL window (fixed const), ใช้กับทุก entry (ไม่ใช่แค่ HIGH_VOL)
- Sweep บน top ของ bull_highvol: baseline(1,1), vt_0.7_1.3, vt_0.5_1.5, vt_0.5_2.0

| Variant | FULL dROI | FULL dMaxDD | TRAIN dROI | TRAIN dMaxDD | **TEST dROI** | **TEST dMaxDD** | 2026 dROI | 2026 dMaxDD |
|---|---|---|---|---|---|---|---|---|
| vt_0.7_1.3 | -35.22 | -3.5 | -20.11 | -3.5 | **-4.65** | **+0.8** | -0.53 | +0.4 |
| vt_0.5_1.5 | -41.94 | -4.6 | -23.01 | -4.6 | **-6.03** | **+1.3** | -0.64 | +0.6 |
| vt_0.5_2.0 | -34.00 | -4.6 | -17.15 | -4.6 | **-4.63** | **+1.6** | -1.09 | +1.0 |

- **Pareto FAIL หนักสุดในกลุ่ม 3 candidates**: FULL/TRAIN เสีย ROI -17 ถึง -42pp (มากกว่า #1/#4 ทุกตัว) **และ TEST/2026 ทำ MaxDD แย่ลง (+0.8 ถึง +1.6pp)** — คนละทิศกับ FULL/TRAIN ที่ MaxDD ลดลง
- เหตุผล: avg_size_mult ใน TRAIN <1.0 (0.885-0.908, เพราะ 2020-2022 ผันผวนกว่า median) แต่ใน TEST/2026 avg_size_mult >1.0 (1.10-1.39, เพราะ 2024-2026 ผันผวนน้อยกว่า median FULL) → vol-targeting ดัน position **ใหญ่ขึ้น** ช่วง TEST/2026 พอดี ทำให้ MaxDD แย่ลงในช่วงที่สำคัญที่สุด (2026 chop) แทนที่จะดีขึ้น
- สรุป: **vol-targeting แบบ symmetric (scale up เมื่อ vol ต่ำ) เป็นความเสี่ยงเพิ่มในช่วงล่าสุด (TEST/2026) ที่ vol ต่ำกว่าค่าเฉลี่ยประวัติศาสตร์** — REJECTED ชัดเจนกว่า #1/#4
- production ยังคงเป็น **bull_highvol** (+166.27%/+30.47%/yr/MaxDD-14.6%/684trades) — ไม่เปลี่ยน

### MaxDD-reduction ผ่าน position-sizing layer — สรุปรวม 3 candidates (#1, #2, #4) ❌ ทั้งหมด REJECTED
- #1 HIGH_VOL size dampening: FULL ratio ROI:MaxDD ~12:1 (เสีย ROI มากกว่า MaxDD ที่ได้ 12 เท่า)
- #4 per-pair anti-martingale streak: ratio ~5:1 ถึง 25:1, ไม่ช่วย 2026 เลยแม้แต่ตัวเดียว
- #2 vol-targeted sizing: ratio แย่สุด (~7-9:1 บน FULL) **และทำ TEST/2026 MaxDD แย่ลง** (ผิดทิศทาง)
- **สรุปสุดท้าย**: position-sizing/portfolio-risk layer **ไม่มี free lunch** สำหรับบอทนี้ — edge กระจุกอยู่ใน trend ใหญ่ไม่กี่ครั้ง (โดยเฉพาะ 2021 supercycle, ROI +238.66%) การลด/เพิ่ม exposure ตาม regime/streak/volatility ใดๆ จะไปกระทบ leg เหล่านั้นเสมอ ทำให้ trade-off ติดลบเป็นระบบ
- **candidate #3 (tiered DD de-risking) ไม่ทดสอบต่อ** — pattern จาก 3 candidates ชัดเจนพอว่า sizing-layer R&D ถึงจุด diminishing/negative returns แล้ว เหมือนกับ signal/exit-side (9 แนวทางก่อนหน้า)
- production ยังคงเป็น **bull_highvol** (+166.27%/+30.47%/yr/MaxDD-14.6%/684trades, 684trades) — **ถือว่าเป็น local optimum ของ architecture ปัจจุบันแล้ว** ทั้ง signal/exit-side และ sizing-side R&D หมด candidate ที่สมเหตุสมผลแล้ว
- 2026 chop (-1.97%, SL_hit 70.3%) ยังเป็น disclosed known-limitation — ไม่มีวิธีแก้ที่ทดสอบแล้วได้ผล ต้อง monitor live performance ต่อไปตามที่ disclose ใน FAQ

---

## Entry-side signal-component analysis (2026 chop, post-sizing pivot)

### Premise
หลัง sizing-layer (#1/#2/#4) REJECTED หมด — เปลี่ยน scope จาก position-sizing ไปดู entry-side signal components (signals.py 10 ตัว) ว่าตัวไหน behave ต่างกันระหว่าง 2026-SL vs FULL-TP ตอน entry (`backtest8_entrydiag.py`, replica time_stop_btcgate, entry SET เดียวกับ bull_highvol สำหรับ 2026)

### HEAD-TO-HEAD mean score @ entry
| component | 2026 SL | 2026 TP+TS | FULL SL | FULL TP |
|---|---|---|---|---|
| vol_spike | 1.19 | 0.59 | 0.79 | 0.96 |
| rsi | -0.35 | 0.00 | -0.41 | -0.49 |
| ma200_dist_pct | 6.85 | 5.66 | 26.35 | 25.45 |
| atr_pct_val | 1.59 | 1.68 | 2.98 | 3.11 |
| agg_score | 7.11 | 6.80 | 6.02 | 6.10 |
| conf_n | 0.75 | 0.72 | 0.65 | 0.65 |

- ma200_dist_pct: FULL ~25-26% (deep-trend entries) vs 2026 ~6-7% — 2026 ทั้ง segment เป็น weak-trend regime คนละแบบจาก FULL โดยพื้นฐาน (ไม่ discriminate ภายใน 2026)
- vol_spike: gap ใหญ่สุดภายใน 2026 (SL=1.19 vs TP+TS=0.59, +0.60) **และ sign กลับทางจาก FULL** (FULL: SL=0.79 < TP=0.96, ตามดีไซน์) → ตั้งสมมติฐาน "volume spike ใกล้ MA200 = fakeout ไม่ใช่ breakout" — แต่ sample 2026 TP+TS = 11 trades เท่านั้น

### vol_spike x ma200_dist veto — ❌ REJECTED (backtest8_voldist_screen.py)
Veto BUY เมื่อ `vol_ratio >= VOL_MULT` AND `ma200_dist_pct < DIST_MAX` (บน TS35+btc_gate base, ไม่รวม bull_highvol overlay)

| Variant | FULL dROI | FULL dXIRR | TRAIN dTrades | TEST dTrades | **2026 dROI** | 2026 dWR | 2026 dSLhit |
|---|---|---|---|---|---|---|---|
| vs2x_d8  | -14.50 | -2.18 | -25 | -32 | **+1.66** | +10.3 | -6.3 |
| vs2x_d10 | -12.31 | -1.84 | -35 | -40 | **+1.54** | +10.3 | -6.3 |
| vs2x_d15 | -40.64 | -6.47 | -55 | -62 | **+1.39** | +12.0 | -7.8 |
| vs3x_d8  | -12.22 | -1.83 | -5  | -9  | **+0.59** | +4.6  | -1.7 |
| vs3x_d10 | -13.37 | -2.00 | -8  | -12 | **+0.46** | +4.6  | -1.7 |
| vs3x_d15 | -18.65 | -2.82 | -11 | -17 | **+0.41** | +4.6  | -1.7 |

- Pareto FAIL ทุก variant — best ratio (vs2x_d10) FULL ROI เสีย -12.31pp เพื่อ 2026 ได้ +1.54pp (~8:1) แย่กว่า/เท่ากับ sizing candidates ที่ rejected ไปแล้ว (5:1-25:1)
- เหตุผล: vol_spike ที่ "บอกถูก" ใน FULL (n~320+ trades, ส่วนใหญ่ established trend) มีจำนวนมากกว่า vol_spike ที่ "บอกผิด" ใน 2026 (n=37) มาก — global veto กระทบ FULL/TRAIN/TEST หนักกว่าที่ช่วย 2026 เสมอ แม้ sign จะกลับทางจริงใน 2026
- สรุป: **entry-side component-level filter (vol_spike) ก็ไม่รอด Pareto เหมือน sizing-layer** — ปัญหา "2026 มี ma200_dist ~6% แทน ~25%" เป็น regime-level structural gap ที่ filter ระดับ component เดียวแก้ไม่ได้ (เคยลอง chop_conf ที่ใช้ MA200-cross frequency ไปแล้วก็ rejected เหมือนกัน)
- production ยังคงเป็น **bull_highvol** (+166.27%/+30.47%/yr/MaxDD-14.6%/684trades) — ไม่เปลี่ยน
- 2026 chop ยังเป็น disclosed known-limitation — ตอนนี้ candidate ที่ทดสอบแล้ว (sizing 3 + signal/exit 9 + entry-component 1) = 13 รายการ ทั้งหมด REJECTED — แนะนำหยุด R&D รอบนี้ และ monitor live data เพิ่ม (sample 2026 ยังเล็ก, 37 trades) ก่อนลอง candidate ใหม่
