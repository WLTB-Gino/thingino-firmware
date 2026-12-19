################################################################################
#
# thingino-bulbcam
#
################################################################################

THINGINO_BULBCAM_LICENSE = GPL-2.0
THINGINO_BULBCAM_SOURCE =

define THINGINO_BULBCAM_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(THINGINO_BULBCAM_PKGDIR)/files/S04bulbcam-pa15 \
		$(TARGET_DIR)/etc/init.d/S04bulbcam-pa15
	# Floodlight safe state: light white off at boot/stop (no-op until
	# gpio.white exists and the PWM build wires it).
	$(INSTALL) -D -m 0755 $(THINGINO_BULBCAM_PKGDIR)/files/S05bulbcam-white-off \
		$(TARGET_DIR)/etc/init.d/S05bulbcam-white-off
	# PWM7/PB16 brightness tool (0-100%) + boot park; the sysfs PWM
	# channel only exists on PWM kernels, both are no-ops otherwise.
	$(INSTALL) -D -m 0755 $(THINGINO_BULBCAM_PKGDIR)/files/usr/sbin/bulbcam-white \
		$(TARGET_DIR)/usr/sbin/bulbcam-white
	$(INSTALL) -D -m 0755 $(THINGINO_BULBCAM_PKGDIR)/files/etc/init.d/S06bulbcam-white \
		$(TARGET_DIR)/etc/init.d/S06bulbcam-white
endef

$(eval $(generic-package))
