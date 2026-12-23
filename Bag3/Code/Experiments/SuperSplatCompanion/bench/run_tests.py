"""Bag3 experiment: super splat companion bench. All off-device tests, in parallel: python3 run_tests.py"""
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)


def ids(suite):
    for t in suite:
        yield from ids(t) if isinstance(t, unittest.TestSuite) else [t.id()]


def one(name):
    p = subprocess.run([sys.executable, "-m", "unittest", name], capture_output=True, text=True, timeout=120)
    return name, p.returncode, p.stdout + p.stderr


names = sorted(ids(unittest.defaultTestLoader.discover(HERE, "test_*.py")))
with ThreadPoolExecutor(8) as pool:         # timing tests: do not crowd the computer
    results = list(pool.map(one, names))
bad = [r for r in results if r[1]]
for name, code, text in results:
    print("%s %s" % ("FAIL" if code else "ok  ", name))
for name, code, text in bad:
    print("\n=== %s\n%s" % (name, text))
sys.exit(1 if bad or not names else 0)
