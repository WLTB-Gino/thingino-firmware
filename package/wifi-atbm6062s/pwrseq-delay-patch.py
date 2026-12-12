#!/usr/bin/env python3
"""inject-pwrseq-delay: restore power-off-delay-us handling in 4.4 vendor pwrseq_simple.

STOCK PHYSICS (why): Wyze stock kernel honours the pwrseq node's
power-off-delay-us=100000 as a real reset hold -> ATBM6062S gets a clean
hard reset before every SDIO scan. This vendor 4.4.94 tree dropped the
property entirely (zero refs), leaving a us-wide pulse: ROM enumerates
fine but the firmware's PLL/clock init dies at ITCM+0x50 (pc:[60050],
BIT16 never sets, reload loop). diag17-proven.

CHANGE: read the delay in alloc (pwrseq's own DT node), apply it inside
pre_power_on AFTER asserting reset and BEFORE post_power_on releases it:
assert -> hold delay_us -> release -> scan. Stock-identical waveform,
DT cells untouched (bulbcam: active-high per 7205a82fc, delay 100000).

Idempotent via POWER_OFF_DELAY marker; hard-fails if anchors drift.
"""
import re
import sys

MARKER = "POWER_OFF_DELAY"

# target: drivers/mmc/core/pwrseq_simple.c in a prepared 4.4 kernel tree
path = sys.argv[1].rstrip("/") + "/drivers/mmc/core/pwrseq_simple.c"

src = open(path).read()

if MARKER in src:
    print("pwrseq-delay: already patched, skipping")
    sys.exit(0)

# 1. delay include
anchor_inc = "#include <linux/slab.h>\n"
rep_inc = anchor_inc + "#include <linux/delay.h> /* " + MARKER + " */\n"
if src.count(anchor_inc) != 1:
    sys.exit("FAIL: include anchor not unique")
src = src.replace(anchor_inc, rep_inc)

# 2. struct field
anchor_struct = """	struct gpio_descs *reset_gpios;
};"""
rep_struct = """	struct gpio_descs *reset_gpios;
	u32 power_off_delay_us; /* """ + MARKER + """: dt-specified reset hold */
};"""
if src.count(anchor_struct) != 1:
    sys.exit("FAIL: struct anchor not unique")
src = src.replace(anchor_struct, rep_struct)

# 3. read DT property in alloc, right after reset_gpios acquisition
anchor_alloc = """	pwrseq->reset_gpios = gpiod_get_array(dev, "reset", GPIOD_OUT_HIGH);
	if (IS_ERR(pwrseq->reset_gpios)) {
		ret = PTR_ERR(pwrseq->reset_gpios);
		goto clk_put;
	}
"""
rep_alloc = anchor_alloc + """
	/* stock held the chip in reset for power-off-delay-us before the scan;
	 * this tree dropped it (us-wide pulse never resets the chip). */
	of_property_read_u32(dev->of_node, "power-off-delay-us",
			     &pwrseq->power_off_delay_us);
"""
if src.count(anchor_alloc) != 1:
    sys.exit("FAIL: alloc anchor not unique")
src = src.replace(anchor_alloc, rep_alloc)

# 4. hold inside pre_power_on after assert
anchor_pre = """	mmc_pwrseq_simple_set_gpios_value(pwrseq, 0);
}"""
rep_pre = """	mmc_pwrseq_simple_set_gpios_value(pwrseq, 0);

	/* hold the chip in reset for the dt-specified duration so the
	 * host scan starts against a clean, fully-reset device */
	if (pwrseq->power_off_delay_us)
		usleep_range(pwrseq->power_off_delay_us,
			     pwrseq->power_off_delay_us + 100);
}"""
if src.count(anchor_pre) != 1:
    sys.exit("FAIL: pre_power_on anchor not unique")
src = src.replace(anchor_pre, rep_pre)

open(path, "w").write(src)

# verify
chk = open(path).read()
for needle in ("linux/delay.h", "power_off_delay_us", "power-off-delay-us",
               "usleep_range(pwrseq->power_off_delay_us"):
    if needle not in chk:
        sys.exit("FAIL: post-patch verify missing: " + needle)
print("pwrseq-delay: patched OK (4 hunks, marker present)")
