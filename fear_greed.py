# ============================================================
# fear_greed.py — Crypto Fear & Greed Index
# ============================================================

import requests
import logging

logger = logging.getLogger("ProTradingBot")

# ─── Thresholds (อิงจาก config.py) ───────────────────────────
EXTREME_FEAR_THRESHOLD  = 15   # <= 15 → หยุด bot (จาก 25)
FEAR_THRESHOLD          = 35   # <= 35 → ระวัง
GREED_THRESHOLD         = 70   # >= 70 → ระวัง
EXTREME_GREED_THRESHOLD = 85   # >= 85 → TP เร็วขึ้น

_cache = {"ts": 0, "data": None}
CACHE_TTL = 3600  # 1 ชั่วโมง


def get_fear_greed() -> dict:
    """
    ดึง Fear & Greed Index จาก alternative.me
    ฟรี ไม่ต้อง API key
    คืน dict:
      value      : 0-100
      label      : Extreme Fear / Fear / Neutral / Greed / Extreme Greed
      should_buy : bool — ควรซื้อไหม
      tp_mult    : float — ปรับ TP
      sl_mult    : float — ปรับ SL
    """
    import time
    now = time.time()

    # ใช้ cache ถ้ายังไม่หมดอายุ
    if _cache["data"] and (now - _cache["ts"]) < CACHE_TTL:
        return _cache["data"]

    try:
        r    = requests.get(
            "https://api.alternative.me/fng/?limit=1",
            timeout=5,
        )
        data = r.json()["data"][0]
        val  = int(data["value"])
        lbl  = data["value_classification"]

        # ตัดสินใจตาม index
        if val <= EXTREME_FEAR_THRESHOLD:
            # Extreme Fear จริงๆ — หยุด bot ทั้งระบบ
            should_buy = False
            tp_mult    = 0.7
            sl_mult    = 0.8
            advice     = "🚨 EXTREME FEAR — หยุดเปิดใหม่"

        elif val <= FEAR_THRESHOLD:
            # Fear — เทรดได้แต่ระวัง
            should_buy = True
            tp_mult    = 0.85
            sl_mult    = 0.9
            advice     = "😨 FEAR — เทรดระวัง TP สั้นลง"

        elif val >= EXTREME_GREED_THRESHOLD:
            # Extreme Greed — TP เร็ว เพราะอาจ correction
            should_buy = True
            tp_mult    = 0.8
            sl_mult    = 1.0
            advice     = "🤑 EXTREME GREED — TP เร็ว ระวัง correction"

        elif val >= GREED_THRESHOLD:
            # Greed — ตลาดดี แต่เริ่มระวัง
            should_buy = True
            tp_mult    = 0.9
            sl_mult    = 1.0
            advice     = "😏 GREED — ตลาดดี แต่เริ่มระวัง"

        else:
            # Neutral — เทรดได้เต็มที่
            should_buy = True
            tp_mult    = 1.0
            sl_mult    = 1.0
            advice     = "😐 NEUTRAL — ตลาดปกติ"

        result = {
            "value":      val,
            "label":      lbl,
            "should_buy": should_buy,
            "tp_mult":    tp_mult,
            "sl_mult":    sl_mult,
            "advice":     advice,
        }

        _cache["ts"]   = now
        _cache["data"] = result

        logger.info(f"[F&G] {val}/100 — {advice}")
        return result

    except Exception as e:
        logger.warning(f"[F&G] ดึงข้อมูลไม่ได้: {e} — ใช้ค่า default")
        return {
            "value":      50,
            "label":      "Neutral",
            "should_buy": True,
            "tp_mult":    1.0,
            "sl_mult":    1.0,
            "advice":     "NEUTRAL (fallback)",
        }
