"""Low-charge backstop for a running overnight supervisor on a Mac laptop."""

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "static/night"


def live_child(supervisor):
    commands = subprocess.check_output(["ps", "-axo", "pid=,ppid=,command="], text=True)
    for row in commands.splitlines():
        fields = row.strip().split(None, 2)
        if (
            len(fields) == 3
            and fields[1] == str(supervisor)
            and fields[2].endswith(f" {ROOT}/overnight.py work")
        ):
            return int(fields[0])
    return None


def watch(parent):
    held = None
    while True:
        try:
            os.kill(parent, 0)
        except ProcessLookupError:
            break
        pid = live_child(parent)
        if held != pid:
            held = None
        status = subprocess.check_output(["pmset", "-g", "batt"], text=True)
        charge = re.search(r"(\d+)%", status)
        level = int(charge[1]) if charge else 100
        on_ac = "AC Power" in status
        if pid and not held and on_ac and level <= 12:
            os.kill(pid, signal.SIGSTOP)
            held = pid
        elif held and on_ac and level >= 22:
            os.kill(held, signal.SIGCONT)
            held = None
        elif held and on_ac and level < 22:
            # The worker's own AC watchdog can also resume it on reconnection.
            os.kill(held, signal.SIGSTOP)
        state = {
            "charge": level,
            "paused": bool(held) or not on_ac,
            "updated": time.time(),
        }
        tmp = WEB / "power.tmp"
        tmp.write_text(json.dumps(state))
        tmp.replace(WEB / "power.json")
        time.sleep(15)


if __name__ == "__main__":
    watch(int(sys.argv[1]))
