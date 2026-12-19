################################################################################
#
# thingino-bulbcam
#
################################################################################

THINGINO_BULBCAM_LICENSE = GPL-2.0
THINGINO_BULBCAM_SOURCE =

ifeq ($(BR2_PACKAGE_THINGINO_WEBUI),y)
THINGINO_BULBCAM_DEPENDENCIES += thingino-webui
define THINGINO_BULBCAM_INSTALL_WWW_CMDS
	$(INSTALL) -d $(TARGET_DIR)/var/www/a
	$(INSTALL) -d $(TARGET_DIR)/var/www/x
	$(INSTALL) -d $(TARGET_DIR)/var/www/a/plugins
	$(INSTALL) -D -m 0644 $(THINGINO_BULBCAM_PKGDIR)/files/www/config-bulbcam.html \
		$(TARGET_DIR)/var/www/config-bulbcam.html
	$(INSTALL) -D -m 0644 $(THINGINO_BULBCAM_PKGDIR)/files/www/a/config-bulbcam.js \
		$(TARGET_DIR)/var/www/a/config-bulbcam.js
	$(INSTALL) -D -m 0755 $(THINGINO_BULBCAM_PKGDIR)/files/www/x/json-bulbcam.cgi \
		$(TARGET_DIR)/var/www/x/json-bulbcam.cgi
	$(INSTALL) -D -m 0644 $(THINGINO_BULBCAM_PKGDIR)/files/bulbcam.webui.json \
		$(TARGET_DIR)/var/www/a/plugins/bulbcam.webui.json
endef
endif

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
	$(THINGINO_BULBCAM_INSTALL_WWW_CMDS)
endef

$(eval $(generic-package))
