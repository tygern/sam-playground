import numpy as np


def save(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def arrays(path, **values):
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as f:
        np.savez(f, **values)
    tmp.replace(path)


def worker(module, task, web):
    """Release accelerator memory between workers. Battery updates are informational."""
    import json
    import re
    import subprocess
    import sys
    import time

    proc = subprocess.Popen(
        [sys.executable, "-m", "sam_playground.experiments." + module, task]
    )
    try:
        while proc.poll() is None:
            if sys.platform == "darwin":
                status = subprocess.run(
                    ["pmset", "-g", "batt"], text=True, capture_output=True, check=False
                )
                if match := re.search(r"(\d+)%", status.stdout):
                    save(
                        web / "power.json",
                        json.dumps(
                            {
                                "paused": False,
                                "charge": int(match[1]),
                                "updated": time.time(),
                            }
                        ),
                    )
            try:
                return proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                continue
        return proc.returncode
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
