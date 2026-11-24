#!/usr/bin/env python3
"""Expression pedal → AutoWah (CC mapping) via aseqdump.
Usage: exp_pedal.py [cc_channel] [cc_number] [effect_instance] [param]
Defaults: CC1 modwheel on any channel → autowah mix (instance 16, param mix)
"""
import re, subprocess, sys, socket, os

MIDI_CLIENT = sys.argv[1] if len(sys.argv) > 1 else "128:0"   # as found by aseqdump
CC_NUM = int(sys.argv[2]) if len(sys.argv) > 2 else 1
TARGET_INSTANCE = int(sys.argv[3]) if len(sys.argv) > 3 else 16
TARGET_PARAM = sys.argv[4] if len(sys.argv) > 4 else "mix"

def modcmd(line, timeout=2):
    try:
        with socket.create_connection(("127.0.0.1", 6600), timeout=timeout) as s:
            s.sendall((line + "\n").encode()); s.settimeout(timeout)
            return s.recv(1024).decode(errors="replace")
    except Exception:
        return ""

p = subprocess.Popen(["aseqdump", "-p", MIDI_CLIENT], stdout=subprocess.PIPE, text=True)
print(f"Listening MIDI CC {CC_NUM} on {MIDI_CLIENT} → instance {TARGET_INSTANCE}.{TARGET_PARAM}")
for line in p.stdout:
    m = re.search(r'note=c-(\d+),note=(\d+),velocity=(\d+)', line)    # ignore
    m2 = re.search(r'controller=(\d+),value=(\d+)', line)
    if m2 and int(m2.group(1)) == CC_NUM:
        v = int(m2.group(2)) / 127.0
        modcmd(f"param_set {TARGET_INSTANCE} {TARGET_PARAM} {v:.3f}")
        print(f"CC{CC_NUM} → {TARGET_PARAM}={v:.3f}")
