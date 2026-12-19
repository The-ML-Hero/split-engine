#!/usr/bin/env python3
"""Run a command and print its peak resident memory (MB), measured by the kernel (wait4 ru_maxrss)."""
import os, subprocess, sys
env = dict(os.environ)
p = subprocess.Popen(sys.argv[1:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
_, status, ru = os.wait4(p.pid, 0)
print(f"{ru.ru_maxrss / 1024:.0f}")
