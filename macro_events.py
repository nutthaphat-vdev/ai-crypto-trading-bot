# ============================================================
# macro_events.py — FOMC/CPI Event Window Detection
# Inject context into AI prompts to avoid trading during
# high-volatility macro events.
# ============================================================

from datetime import datetime, timezone, timedelta

# ── FOMC Meeting Dates (rate decision day) ────────────────────
# Source: federalreserve.gov schedule
FOMC_DATES = [
    # 2025
    "2025-01-29", "2025-03-19", "2025-05-07",
    "2025-06-18", "2025-07-30", "2025-09-17",
    "2025-10-29", "2025-12-10",
    # 2026
    "2026-01-28", "2026-03-18", "2026-04-29",
    "2026-06-17", "2026-07-29", "2026-09-16",
    "2026-11-04", "2026-12-16",
]

# ── US CPI Release Dates ──────────────────────────────────────
# Source: bls.gov schedule (released ~8:30 AM ET)
CPI_DATES = [
    # 2025
    "2025-01-15", "2025-02-12", "2025-03-12",
    "2025-04-10", "2025-05-13", "2025-06-11",
    "2025-07-15", "2025-08-12", "2025-09-10",
    "2025-10-15", "2025-11-12", "2025-12-10",
    # 2026
    "2026-01-14", "2026-02-11", "2026-03-11",
    "2026-04-10", "2026-05-13", "2026-06-10",
    "2026-07-15", "2026-08-12", "2026-09-09",
    "2026-10-14", "2026-11-12", "2026-12-09",
]

# ── Window settings (hours) ───────────────────────────────────
HOURS_BEFORE = 4   # pause window before event
HOURS_AFTER  = 2   # pause window after event


def get_macro_context() -> str:
    """
    Returns a string describing upcoming/recent macro events.
    Empty string if no event within window.

    Examples:
      "MACRO: FOMC in 2h — avoid new positions, high vol expected"
      "MACRO: CPI released 1h ago — wait for volatility to settle"
    """
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")

    events = [("FOMC", d) for d in FOMC_DATES] + [("CPI", d) for d in CPI_DATES]

    for name, date_str in events:
        try:
            # Events typically release ~14:00 UTC (FOMC) / 13:30 UTC (CPI)
            release_hour = 14 if name == "FOMC" else 13
            event_dt = datetime(
                *[int(x) for x in date_str.split("-")],
                release_hour, 30, tzinfo=timezone.utc
            )
        except ValueError:
            continue

        diff_hours = (event_dt - now).total_seconds() / 3600

        if 0 < diff_hours <= HOURS_BEFORE:
            h = int(diff_hours)
            return (
                f"MACRO: {name} in ~{h}h — avoid new positions, "
                f"high volatility expected"
            )
        elif -HOURS_AFTER <= diff_hours <= 0:
            h = int(abs(diff_hours))
            return (
                f"MACRO: {name} released ~{h}h ago — "
                f"wait for volatility to settle before new entries"
            )

    return ""


# ── CPI Hard Pause Window (v1.1, NOT YET BACKTESTED) ───────────
# Pause window: [release(13:30 UTC) - CPI_PAUSE_HOURS_BEFORE, UTC midnight
# of the day AFTER release] (~10.5h post-release).
# Gated by config.CPI_HARD_PAUSE_ENABLED (default False) — see
# ROADMAP.md Priority 2 item 4 for the backtest comparing this window
# vs the current soft -4h/+2h signal-only approach.
CPI_PAUSE_HOURS_BEFORE = 2


def is_cpi_hard_pause() -> tuple[bool, str]:
    """
    Hard pause check for CPI only (FOMC stays soft-signal via
    get_macro_context()). Returns (paused, reason).
    """
    now = datetime.now(timezone.utc)

    for date_str in CPI_DATES:
        try:
            y, m, d = [int(x) for x in date_str.split("-")]
            release_dt = datetime(y, m, d, 13, 30, tzinfo=timezone.utc)
        except ValueError:
            continue

        pause_start = release_dt - timedelta(hours=CPI_PAUSE_HOURS_BEFORE)
        resume_dt   = datetime(y, m, d, tzinfo=timezone.utc) + timedelta(days=1)  # UTC midnight, next day

        if pause_start <= now < resume_dt:
            if now < release_dt:
                h = (release_dt - now).total_seconds() / 3600
                return True, f"CPI in ~{h:.1f}h — hard pause, new entries blocked"
            h = (resume_dt - now).total_seconds() / 3600
            return True, f"CPI released — hard pause until UTC midnight (~{h:.1f}h left)"

    return False, ""
