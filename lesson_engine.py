# ============================================================
# lesson_engine.py — AI Learning System (Analytical)
# ใช้ Haiku วิเคราะห์ pattern ตอนแพ้ ส่ง context ให้ Sonnet
# ============================================================

import json
import logging
from datetime import datetime
from pathlib import Path
import anthropic
from config import ANTHROPIC_API_KEY, AI_MODEL_HAIKU

logger = logging.getLogger("ProTradingBot")
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

LESSONS_FILE     = Path("lessons.json")
MAX_PER_PAIR     = 5    # FIFO — เก็บไม่เกิน 5 lessons ต่อ pair
MATCH_BONUS      = 2    # max lessons ที่ส่งให้ Sonnet ต่อครั้ง

# ── System prompt ─────────────────────────────────────────────
# Analytical tone — ให้ Sonnet วิเคราะห์เองว่าสถานการณ์คล้ายหรือต่าง
# ไม่ใช่ warning/blame

LEARN_SYSTEM = (
    'Crypto trade analyst. A losing trade just closed. '
    'Extract what the market was doing — not what went wrong. '
    'JSON only: {"pattern":"<15words: indicator state at entry>", '
    '"rsi_min":0,"rsi_max":100,"vol_min":0.0,"vol_max":99.0,'
    '"bb_min":0,"bb_max":100,'
    '"context":"<12words: what market condition caused this>",'
    '"insight":"<12words: what signal to watch next time>"} '
    'Tone: curious analyst, not blame. Focus on market behavior.'
)

# ── File I/O ──────────────────────────────────────────────────

def _load_lessons() -> list:
    if not LESSONS_FILE.exists():
        return []
    try:
        return json.loads(LESSONS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []

def _save_lessons(lessons: list):
    # FIFO per pair — เก็บไม่เกิน MAX_PER_PAIR ต่อ symbol
    by_pair: dict[str, list] = {}
    for l in lessons:
        sym = l.get("symbol", "UNKNOWN")
        by_pair.setdefault(sym, []).append(l)
    trimmed: list = []
    for sym, entries in by_pair.items():
        # เรียงตาม date แล้วเก็บแค่ MAX_PER_PAIR ล่าสุด (FIFO)
        entries.sort(key=lambda x: x.get("date", ""), reverse=False)
        trimmed.extend(entries[-MAX_PER_PAIR:])
    LESSONS_FILE.write_text(
        json.dumps(trimmed, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

# ── Learn from losing trade ───────────────────────────────────

def learn_from_loss(symbol: str, trade: dict, indicators: dict) -> dict | None:
    """
    เรียก Haiku วิเคราะห์ market condition ตอนที่ trade แพ้
    บันทึกเป็น analytical context ใน lessons.json
    เรียกเฉพาะตอน SL หรือ TRAIL_SL เท่านั้น
    """
    reason = trade.get("reason", "")
    if reason not in ("SL", "TRAIL_SL"):
        return None

    pnl   = trade.get("pnl_pct", 0)
    entry = trade.get("entry_price", 0)
    exit_ = trade.get("exit_price", 0)
    rsi   = indicators.get("rsi", 50)
    vol   = indicators.get("volume_ratio", 1.0)
    bb    = indicators.get("bb_pct", 50)
    macd  = indicators.get("macd_hist", 0)
    atr   = indicators.get("atr", 0)

    prompt = (
        f"{symbol} {reason} pnl={pnl:+.2f}% | "
        f"entry={entry:.4g} exit={exit_:.4g} | "
        f"RSI={rsi:.1f} Vol={vol:.1f}x BB={bb:.1f}% "
        f"MACD={macd:.4f} ATR={atr:.4f}"
    )

    try:
        r = client.messages.create(
            model=AI_MODEL_HAIKU,
            max_tokens=150,
            system=LEARN_SYSTEM,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = r.content[0].text.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        if not raw.endswith("}"): raw = raw[:raw.rfind("}")+1]
        d = json.loads(raw)

        lesson = {
            "id":       datetime.now().strftime("%Y%m%d_%H%M%S"),
            "symbol":   symbol,
            "reason":   reason,
            "pnl_pct":  round(pnl, 2),
            "pattern":  d.get("pattern", ""),
            "context":  d.get("context", ""),
            "insight":  d.get("insight", ""),
            "rsi_min":  float(d.get("rsi_min", max(0, rsi-15))),
            "rsi_max":  float(d.get("rsi_max", min(100, rsi+15))),
            "vol_min":  float(d.get("vol_min", max(0, vol-0.5))),
            "vol_max":  float(d.get("vol_max", vol+0.5)),
            "bb_min":   float(d.get("bb_min",  max(0, bb-15))),
            "bb_max":   float(d.get("bb_max",  min(100, bb+15))),
            "count":    1,
            "date":     datetime.now().isoformat(),
            "snapshot": {
                "rsi": round(rsi, 1),
                "vol": round(vol, 2),
                "bb":  round(bb, 1),
            }
        }

        lessons = _load_lessons()
        matched = False
        for ex in lessons:
            if ex["symbol"] == symbol and ex["pattern"] == lesson["pattern"]:
                ex["count"] += 1
                ex["date"]   = lesson["date"]
                matched = True
                break

        if not matched:
            lessons.append(lesson)

        _save_lessons(lessons)
        logger.info(
            f"[LEARN] {symbol} {reason} | "
            f"context='{lesson['context']}' | "
            f"insight='{lesson['insight']}'"
        )
        return lesson

    except Exception as e:
        logger.warning(f"[LEARN] {symbol}: {e}")
        return None


# ── Get analytical context for Sonnet ────────────────────────

def get_relevant_lessons(symbol: str, indicators: dict) -> str:
    """
    หา lessons ที่ indicators ตอนนี้คล้ายกับตอนที่เคยแพ้
    ส่งเป็น analytical context ให้ Sonnet วิเคราะห์เองว่า
    สถานการณ์เหมือนหรือต่างจากครั้งก่อน
    """
    lessons = _load_lessons()
    if not lessons:
        return ""

    rsi = indicators.get("rsi", 50)
    vol = indicators.get("volume_ratio", 1.0)
    bb  = indicators.get("bb_pct", 50)

    sym_lessons = [l for l in lessons if l["symbol"] == symbol]
    if not sym_lessons:
        return ""

    matched = []
    for l in sym_lessons:
        rsi_match = l["rsi_min"] <= rsi <= l["rsi_max"]
        vol_match = l["vol_min"] <= vol <= l["vol_max"]
        bb_match  = l["bb_min"]  <= bb  <= l["bb_max"]
        if sum([rsi_match, vol_match, bb_match]) >= 2:
            matched.append({**l, "match_score": sum([rsi_match, vol_match, bb_match])})

    if not matched:
        return ""

    matched.sort(key=lambda x: x["match_score"] + x.get("count", 1), reverse=True)
    top = matched[:MATCH_BONUS]

    parts = []
    for l in top:
        prev_rsi = l["snapshot"].get("rsi", "?")
        prev_vol = l["snapshot"].get("vol", "?")
        prev_bb  = l["snapshot"].get("bb", "?")
        parts.append(
            f"[PAST x{l.get('count',1)}] "
            f"setup: RSI={prev_rsi} vol={prev_vol}x BB={prev_bb}% → {l['reason']} {l['pnl_pct']:+.1f}% | "
            f"context: {l['context']} | "
            f"insight: {l['insight']} | "
            f"NOW: RSI={rsi:.1f} vol={vol:.1f}x BB={bb:.1f}% — "
            f"same setup or different this time?"
        )

    result = "LEARNING CONTEXT: " + " || ".join(parts)
    logger.info(f"[LEARN] {symbol} matched {len(matched)} lessons → Sonnet analyzes")
    return result


def has_past_losses(symbol: str) -> bool:
    lessons = _load_lessons()
    return any(l["symbol"] == symbol for l in lessons)


# ── Summary log ───────────────────────────────────────────────

def log_lesson_summary():
    lessons = _load_lessons()
    if not lessons:
        return

    by_symbol = {}
    for l in lessons:
        s = l["symbol"]
        if s not in by_symbol:
            by_symbol[s] = {"count": 0, "patterns": set()}
        by_symbol[s]["count"]    += l.get("count", 1)
        by_symbol[s]["patterns"].add(l.get("pattern", "")[:30])

    logger.info("── Learning Summary ─────────────────────────")
    for sym, data in sorted(by_symbol.items(),
                            key=lambda x: x[1]["count"], reverse=True):
        logger.info(
            f"  {sym:<12} losses={data['count']:>3} "
            f"patterns={len(data['patterns'])}"
        )
    logger.info("─────────────────────────────────────────────")
