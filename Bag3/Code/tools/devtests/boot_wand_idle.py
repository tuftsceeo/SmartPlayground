"""Boot modes of main.py, booted under the stubs (wandboot.py).

Debug boot (no /boot_ok) versus fast boot, and fast boot's OPT3002 read after
its first conversion. The Splat pairing cases that were here went with the
pairing code (joint plan section 7, 2026-12); Splat cards now send splat_join
(test_joint_wand.py).

Run: python3 tools/devtests/boot_wand_idle.py
"""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wandboot  # noqa: E402
import wandsim  # noqa: E402
from wandboot import boot  # noqa: E402

check = wandsim.Checker()
NONE = [None]

# ── Debug boot (no /boot_ok) and fast boot (/boot_ok) ──
# The stub I2C has no sensors, so every sim boot ends with warnings.
b = boot(ticks=20)
check("debug boot: says so and shows the boot stages",
      "Boot: debug" in b.out and "stage1" in b.order and b.stage0, str(b.order[:6]))
b = boot(ticks=20, fast=True)
check("fast boot: says so, no boot-stage LEDs",
      "Boot: fast" in b.out and "stage1" not in b.order and not b.stage0, str(b.order[:6]))
check("...a boot with warnings removes /boot_ok (next boot is a debug boot)",
      not os.path.exists(wandboot.BOOT_OK) and "next boot is a debug boot" in b.out)

# ── fast boot reads the OPT3002 only after its first 100 ms conversion ──
import types  # noqa: E402


def fake_opt3002(b):
    log = {}

    class FakeLight:
        def __init__(self, i2c=None, addr=0x44):
            pass

        def init(self, mode=None, wait=True):
            log["init"] = time.ticks_ms()
            log["wait"] = wait

        @property
        def lux(self):
            log["read"] = time.ticks_ms()
            return 500.0 if log["read"] - log["init"] >= 100 else 0.0

    mod = types.ModuleType("opt3002")
    mod.OPT3002 = FakeLight
    sys.modules["opt3002"] = mod
    b.light_log = log


b = boot(fast=True, cards=NONE * 5, setup=fake_opt3002)
lg = b.light_log
check("fast boot: OPT3002 init does not wait", lg.get("wait") is False)
check("fast boot: light read happens after the 100 ms conversion",
      lg.get("read", 0) - lg.get("init", 0) >= 100, str(lg))
check("fast boot: calibrated from the real reading", "Light: 500 lux" in b.out, b.out[-200:])
sys.modules.pop("opt3002", None)

shutil.rmtree(wandboot.TMP, ignore_errors=True)
check.finish("wand idle boot OK")
