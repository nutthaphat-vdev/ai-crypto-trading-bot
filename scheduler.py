# ============================================================
# scheduler.py — รัน notifier lite ทุก 1h / full วันละ 3 ครั้ง
# รัน: python scheduler.py
# ============================================================

import schedule
import time
import subprocess
import sys
import os
from datetime import datetime

from config import FULL_CHECK_HOURS

DIR = os.path.dirname(os.path.abspath(__file__))


def _run(mode: str):
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] scheduler → notifier {mode}")
    result = subprocess.run(
        [sys.executable, os.path.join(DIR, "notifier.py"), f"--mode={mode}"],
        capture_output=True, text=True,
    )
    if result.stdout: print(result.stdout.strip())
    if result.stderr: print("[err]", result.stderr[:200])


def run_lite(): _run("lite")
def run_full(): _run("full")


# lite ทุก 1 ชั่วโมง
schedule.every().hour.at(":00").do(run_lite)

# full ตามเวลาที่ตั้งใน config
for t in FULL_CHECK_HOURS:
    schedule.every().day.at(t).do(run_full)

if __name__ == "__main__":
    print("[*] Scheduler started")
    print(f"[*] Lite: ทุก 1h | Full: {FULL_CHECK_HOURS}")
    print("[*] Ctrl+C เพื่อหยุด\n")
    run_full()   # รัน full 1 ครั้งทันที
    while True:
        schedule.run_pending()
        time.sleep(30)
