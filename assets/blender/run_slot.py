"""run.sh, but at most 3 Blenders at once on this PC: waits for a free slot, then runs the script.

    python assets/blender/run_slot.py mobs_lost_a.py [quick] [only=Helicoprion]

A slot is a locked file: Windows frees it by itself when the run ends or is stopped.
"""
import msvcrt
import os
import subprocess
import sys
import tempfile
import time

SLOTS = 3
here = os.path.dirname(os.path.abspath(__file__))


def take():
    while True:
        for n in range(SLOTS):
            f = open(os.path.join(tempfile.gettempdir(), f"blender_slot_{n}.lock"), "a+")
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                return f
            except OSError:
                f.close()
        time.sleep(3)


lock = take()
sh = os.environ.get("SHELL_EXE") or r"C:\Program Files\Git\bin\sh.exe"
sys.exit(subprocess.call([sh if os.path.exists(sh) else "sh", os.path.join(here, "run.sh").replace("\\", "/"), *sys.argv[1:]]))
