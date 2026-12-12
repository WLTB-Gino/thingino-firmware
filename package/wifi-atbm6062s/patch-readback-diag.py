#!/usr/bin/env python3
"""patch-readback-diag.py — READBACK DIAGNOSTIC for the 60050 freeze.

Inserts a post-download readback into atbm_start_load_firmware (fwio.c):
after ICCM/DCCM/SRAM writes complete and BEFORE the CPU release, read back
the head of each region over SDIO via atbm_ahb_read() (exact mirror of the
atbm_fw_write()/atbm_ahb_write() path the loader itself uses) and print
got-vs-expected bytes.

Splits the failure space:
  - bytes MATCH   -> host writes land fine; chip-side problem (clock/PLL/
                     power during fw init; next lever = full power-off hold)
  - bytes DIFFER  -> host msc1 write path corrupts (DMA/ADMA/timing)
  - read FAILS    -> bus/chip unresponsive even pre-release (bridge dead)

Idempotent (RDBK marker), hard-fails on anchor drift. Called from
wifi-atbm6062s.mk COPY_CONFIG against $(@D)/hal_apollo/fwio.c.
"""
import sys

MARK = "RDBK ITCM"
ANCHOR = '\tatbm_dbg(ATBM_APOLLO_DBG_MSG, "FIRMWARE DOWNLOAD SUCCESS\\n");'

BLOCK = '''\t/* RDBK DIAGNOSTIC: verify downloaded bytes actually landed in chip RAM,
\t * BEFORE CPU release. Reads back region heads via the AHB read mirror of
\t * the write path. Match = host fine (chip-side problem); mismatch = host
\t * write path corrupt; read-fail = bus/chip dead pre-release. */
\t{
\t\tu8 rdbk_itcm[32], rdbk_dccm[16];
\t\tu8 rdbk_sram[16];
\t\tu8 *src;
\t\tint i, mm;

\t\tmm = 0;
\t\tret = atbm_ahb_read(priv, DOWNLOAD_ITCM_ADDR, rdbk_itcm, sizeof(rdbk_itcm));
\t\tif (ret < 0) {
\t\t\tatbm_printk_err("RDBK: ITCM read FAILED rc=%d\\n", ret);
\t\t} else {
\t\t\tsrc = (u8 *)fw_altobeam.fw_iccm;
\t\t\tfor (i = 0; i < (int)sizeof(rdbk_itcm); i++)
\t\t\t\tif (rdbk_itcm[i] != src[i])
\t\t\t\t\tmm++;
\t\t\tatbm_printk_err("RDBK ITCM @%06x: mism=%d/%d\\n",
\t\t\t\tDOWNLOAD_ITCM_ADDR, mm, (int)sizeof(rdbk_itcm));
\t\t\tatbm_printk_err("RDBK got: %02x %02x %02x %02x %02x %02x %02x %02x\\n",
\t\t\t\trdbk_itcm[0], rdbk_itcm[1], rdbk_itcm[2], rdbk_itcm[3],
\t\t\t\trdbk_itcm[4], rdbk_itcm[5], rdbk_itcm[6], rdbk_itcm[7]);
\t\t\tatbm_printk_err("RDBK exp: %02x %02x %02x %02x %02x %02x %02x %02x\\n",
\t\t\t\tsrc[0], src[1], src[2], src[3],
\t\t\t\tsrc[4], src[5], src[6], src[7]);
\t\t}

\t\tmm = 0;
\t\tret = atbm_ahb_read(priv, DOWNLOAD_DTCM_ADDR, rdbk_dccm, sizeof(rdbk_dccm));
\t\tif (ret < 0) {
\t\t\tatbm_printk_err("RDBK: DCCM read FAILED rc=%d\\n", ret);
\t\t} else {
\t\t\tsrc = (u8 *)fw_altobeam.fw_dccm;
\t\t\tfor (i = 0; i < (int)sizeof(rdbk_dccm); i++)
\t\t\t\tif (rdbk_dccm[i] != src[i])
\t\t\t\t\tmm++;
\t\t\tatbm_printk_err("RDBK DCCM @%06x: mism=%d/%d\\n",
\t\t\t\tDOWNLOAD_DTCM_ADDR, mm, (int)sizeof(rdbk_dccm));
\t\t}

#ifdef CONFIG_ATBM_BLE_CODE_SRAM
\t\tif (priv->loader_ble == 1 && fw_altobeam.hdr.sram_len) {
\t\t\tmm = 0;
\t\t\tret = atbm_ahb_read(priv, fw_altobeam.hdr.sram_addr,
\t\t\t\t\t    rdbk_sram, sizeof(rdbk_sram));
\t\t\tif (ret < 0) {
\t\t\t\tatbm_printk_err("RDBK: SRAM read FAILED rc=%d\\n", ret);
\t\t\t} else {
\t\t\t\tsrc = (u8 *)fw_altobeam.fw_sram;
\t\t\t\tfor (i = 0; i < (int)sizeof(rdbk_sram); i++)
\t\t\t\t\tif (rdbk_sram[i] != src[i])
\t\t\t\t\t\tmm++;
\t\t\t\tatbm_printk_err("RDBK SRAM @%08x: mism=%d/%d\\n",
\t\t\t\t\tfw_altobeam.hdr.sram_addr, mm, (int)sizeof(rdbk_sram));
\t\t\t}
\t\t}
#endif
\t\tret = 0; /* readback is diagnostic-only: never fail the download */
\t}

'''


def main(path):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    if MARK in src:
        print("readback-diag: already patched (marker present)")
        return 0

    n = src.count(ANCHOR)
    if n != 1:
        print(f"readback-diag: ANCHOR DRIFT — expected 1 occurrence, found {n}")
        return 1

    patched = src.replace(ANCHOR, BLOCK + ANCHOR)

    if MARK not in patched:
        print("readback-diag: post-insert assertion failed")
        return 1

    with open(path, "w", encoding="utf-8") as f:
        f.write(patched)
    print("readback-diag: patched OK (RDBK readback inserted before CPU release)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
