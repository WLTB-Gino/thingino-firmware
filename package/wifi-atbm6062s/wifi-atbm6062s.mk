WIFI_ATBM6062S_SITE_METHOD = git
WIFI_ATBM6062S_SITE = https://github.com/gtxaspec/atbm-wifi
WIFI_ATBM6062S_SITE_BRANCH = atbm-606x
WIFI_ATBM6062S_VERSION = 97a1572bf2588de4a0edbda80e5b238faf0994e5

WIFI_ATBM6062S_LICENSE = GPL-2.0

ATBM6062S_MODULE_NAME = atbm6062s
ATBM6062S_MODULE_OPTS = atbm_printk_mask=2097151 wifi_bt_comb=1

WIFI_ATBM6062S_MODULE_MAKE_OPTS = \
	KDIR=$(LINUX_DIR)

define WIFI_ATBM6062S_LINUX_CONFIG_FIXUPS
	$(call KCONFIG_ENABLE_OPT,CONFIG_WLAN)
	$(call KCONFIG_ENABLE_OPT,CONFIG_WIRELESS)
	$(call KCONFIG_ENABLE_OPT,CONFIG_WIRELESS_EXT)
	$(call KCONFIG_ENABLE_OPT,CONFIG_WEXT_CORE)
	$(call KCONFIG_ENABLE_OPT,CONFIG_WEXT_PROC)
	$(call KCONFIG_ENABLE_OPT,CONFIG_WEXT_PRIV)
	$(call KCONFIG_SET_OPT,CONFIG_CFG80211,m)
	$(call KCONFIG_ENABLE_OPT,CONFIG_CFG80211_WEXT)
	$(call KCONFIG_SET_OPT,CONFIG_MAC80211,y)
	$(call KCONFIG_ENABLE_OPT,CONFIG_MAC80211_RC_MINSTREL)
	$(call KCONFIG_ENABLE_OPT,CONFIG_MAC80211_RC_MINSTREL_HT)
	$(call KCONFIG_ENABLE_OPT,CONFIG_MAC80211_RC_DEFAULT_MINSTREL)
	$(call KCONFIG_SET_OPT,CONFIG_MAC80211_RC_DEFAULT,"minstrel_ht")
endef

LINUX_CONFIG_LOCALVERSION = $(shell awk -F "=" '/^CONFIG_LOCALVERSION=/ {print $$2}' $(BR2_LINUX_KERNEL_CUSTOM_CONFIG_FILE))

define WIFI_ATBM6062S_INSTALL_CONFIGS
	$(INSTALL) -m 0755 -d $(TARGET_DIR)/usr/lib/modules/$(KERNEL_VERSION)$(LINUX_CONFIG_LOCALVERSION)
	touch $(TARGET_DIR)/usr/lib/modules/$(KERNEL_VERSION)$(LINUX_CONFIG_LOCALVERSION)/modules.builtin.modinfo

	$(INSTALL) -m 0755 -d $(TARGET_DIR)/usr/share/wifi
	$(INSTALL) -m 0644 -t $(TARGET_DIR)/usr/share/wifi \
		$(WIFI_ATBM_WIFI_PKGDIR)/files/*.txt

	# stock firmware overwrite (carved from stock atbm606x_wifi6_sdio.ko):
	# stock Nov-2024 DPLL24M+BLE build with 3rd SRAM segment; needs driver built
	# with CONFIG_ATBM_BLE_CODE_SRAM=y (see COPY_CONFIG below)
	$(INSTALL) -D -m 0644 $(WIFI_ATBM6062S_PKGDIR)/atbm6062s_fw.bin \
		$(TARGET_DIR)/usr/lib/firmware/atbm6062s_fw.bin
endef

WIFI_ATBM6062S_POST_INSTALL_TARGET_HOOKS += WIFI_ATBM6062S_INSTALL_CONFIGS
# STOCK_DRIVER_OVERWRITE marker (registration above; kept for patch9 idempotency)

define WIFI_ATBM6062S_COPY_CONFIG
	$(INSTALL) -D -m 0644 $(@D)/configs/atbm6062s.config \
		$(@D)/.config
	$(SED) 's/^# CONFIG_ATBM_FUNC_P2P_ENABLE_WIFI6 is not set/CONFIG_ATBM_FUNC_P2P_ENABLE_WIFI6=y/' \
		$(@D)/.config
	# BLE_CODE_SRAM is not in this tree's Kconfig/.config — it must be a compiler
	# define. Append to hal_apollo/Makefile's ccflags-y (Kbuild loads hal_apollo's
	# own Makefile, so the define reaches fwio.c's #ifdef gates).
	# Idempotent: guard so repeat runs don't duplicate the line.
	if ! grep -q '^ccflags-y += -DCONFIG_ATBM_BLE_CODE_SRAM' $(@D)/hal_apollo/Makefile; then \
		echo 'ccflags-y += -DCONFIG_ATBM_BLE_CODE_SRAM' >> $(@D)/hal_apollo/Makefile; \
	fi
	# PATIENT BOOT RELEASE: stock polls BIT16 for ~10s before proceeding; the
	# 606x tree breaks after one 10ms poll (BIT16 check commented out) — our
	# chip stays in ROM. Asserted, idempotent standalone patcher (no inline
	# heredoc — build-script quoting kills those).
	python3 $(WIFI_ATBM6062S_PKGDIR)/patch-boot-release.py $(@D)/hal_apollo/hwio_sdio.c
	if ! grep -q 'BIT16 release verify timeout' $(@D)/hal_apollo/hwio_sdio.c; then \
		echo "ERROR: boot-release patch did not land"; exit 1; \
	fi
	# READBACK DIAGNOSTIC: dump got-vs-expected firmware bytes after download
	# (pre-release). Splits host-write-path corruption from chip-side init
	# failure for the 60050 freeze. Diagnostic-only, never fails the download.
	python3 $(WIFI_ATBM6062S_PKGDIR)/patch-readback-diag.py $(@D)/hal_apollo/fwio.c
	if ! grep -q 'RDBK ITCM' $(@D)/hal_apollo/fwio.c; then \
		echo "ERROR: readback-diag patch did not land"; exit 1; \
	fi
	cp $(@D)/Kbuild.4.4 $(@D)/Kbuild
endef

WIFI_ATBM6062S_PRE_CONFIGURE_HOOKS += WIFI_ATBM6062S_COPY_CONFIG

# STOCK PARITY: stock kernel honoured the pwrseq node's power-off-delay-us
# (100ms reset hold before every SDIO scan); this vendor 4.4 tree dropped the
# property, leaving a us-wide pulse -> ATBM6062S ROM enumerates but fw init
# dies at ITCM+0x50 (pc:[60050], BIT16 never sets). Patch lands in the kernel
# tree right before compile (same pattern as button DT injection); no-op for
# boards whose pwrseq nodes omit the delay.
ifeq ($(BR2_PACKAGE_WIFI_ATBM6062S)$(KERNEL_VERSION),y4.4.94)
define WIFI_ATBM6062S_KERNEL_PWRSEQ_DELAY
	python3 $(WIFI_ATBM6062S_PKGDIR)/pwrseq-delay-patch.py $(LINUX_DIR)
endef
LINUX_PRE_BUILD_HOOKS += WIFI_ATBM6062S_KERNEL_PWRSEQ_DELAY
endif

$(eval $(kernel-module))
$(eval $(generic-package))
