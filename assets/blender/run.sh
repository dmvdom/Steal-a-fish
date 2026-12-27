#!/bin/sh
# Runs a Blender script headless at low priority (so it never slows a recording) and prints only what matters.
#   sh assets/blender/run.sh mobs_eels.py [quick] [only=MorayEel,WolfEel]
cd "$(dirname "$0")" || exit 1
script=$1; shift
nice -n 10 "/c/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --factory-startup -t 2 --python-exit-code 1 --python "$script" -- "$@" 2>&1 |
  grep -vE "^Fra:|^Saved:|^ *Time:|^Blender |^INFO|^$|^[0-9:.]+ +render|glTF" | tail -60
