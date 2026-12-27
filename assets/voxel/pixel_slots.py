"""Keeps the fish picture jobs out of the way of everything else on this PC. `import pixel_slots` first in a heavy script:
the job runs at the lowest priority and waits until fewer than 3 others run (only 1 at a time while the town videos record).

A slot is a locked file: Windows frees it by itself when the job ends or is stopped.
"""
import ctypes
import msvcrt
import os
import sys
import tempfile
import time

SLOTS = 3
FILMING = r"C:\Users\am1ra\Editing videos and automation\roblox_town\rec_slots\slot0.lock"  # only looked at, never changed
STALE = 180  # seconds, the same as in their rec_slot.py


def filming():
    try:
        return time.time() - os.path.getmtime(FILMING) < STALE
    except OSError:
        return False


def low():
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x40)  # idle


def take():
    start = time.time()
    told = False
    while True:
        for n in range(1 if filming() else SLOTS):
            f = open(os.path.join(tempfile.gettempdir(), f"pixel_slot_{n}.lock"), "a+")
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                return f
            except OSError:
                f.close()
        if not told and time.time() - start > 15:
            told = True
            print("pixel_slots: waiting for a free slot (3 picture jobs at a time on this PC, 1 while a film is recorded). "
                  "This is normal: give the command a timeout of 600000 ms and don't start more at once.", file=sys.stderr, flush=True)
        time.sleep(1)


low()
lock = take()
