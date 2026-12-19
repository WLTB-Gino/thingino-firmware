#!/bin/sh
# shellcheck disable=SC1091,SC2018,SC2019,SC2046,SC2155,SC2329,SC3043
#
# json-bulbcam.cgi - Wyze Bulb Cam lighting controls (b39b plugin CGI)
#
# GET  -> state: configured/actual white-light duty, perceptual level,
#         led_b/led_r manual state, startup_indicator value
# POST -> JSON body:
#         {"action":"set_brightness","value":0-100}   raw PWM duty
#         {"action":"set_level","value":0-100}        perceptual slider
#         {"action":"set_led","led":"blue|red","state":"on|off|auto"}

. /var/www/x/auth.sh
require_auth

CONFIG_FILE="/etc/thingino.json"
PWM_BASE="/sys/class/pwm/pwmchip7/pwm0"
TMP_FILE=""
REQ_FILE=""

cleanup() {
	[ -n "$TMP_FILE" ] && rm -f "$TMP_FILE"
	[ -n "$REQ_FILE" ] && rm -f "$REQ_FILE"
}
trap cleanup EXIT

send_json() {
	status="${2:-200 OK}"
	printf 'Status: %s\n' "$status"
	cat <<EOF
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
Connection: close

$1
EOF
	exit 0
}

json_error() {
	code="${1:-400}"
	message="${2:-error}"
	send_json "{\"ok\":false,\"error\":{\"code\":$code,\"message\":\"$message\"}}" "${3:-400 Bad Request}"
}

clamp100() {
	v="$1"
	case "$v" in
		''|*[!0-9]*) echo 0; return ;;
	esac
	[ "$v" -gt 100 ] && v=100
	echo "$v"
}

# perceptual mapping: level 1..100 -> duty 2..100 (gamma 1.44).
# floor at 2% (visible minimum on this lamp), 50% duty ~= full brightness
# so the curve front-loads the upper slider half.
duty_from_level() {
	lvl=$(clamp100 "$1")
	[ "$lvl" -le 1 ] && { echo 0; return; }
	[ "$lvl" -ge 100 ] && { echo 100; return; }
	awk -v l="$lvl" 'BEGIN{printf "%d", 2 + 98*((l/100)**1.44)}'
}

level_from_duty() {
	d=$(clamp100 "$1")
	[ "$d" -le 2 ] && { echo 0; return; }
	[ "$d" -ge 100 ] && { echo 100; return; }
	awk -v d="$d" 'BEGIN{printf "%d", 100*(((d-2)/98)**(1/1.44))}'
}

actual_duty() {
	d=$(cat "$PWM_BASE/duty_cycle" 2>/dev/null)
	p=$(cat "$PWM_BASE/period" 2>/dev/null)
	if [ -n "$d" ] && [ -n "$p" ] && [ "$p" -gt 0 ] 2>/dev/null; then
		echo $(( (d * 100 + p / 2) / p ))
	else
		echo 0
	fi
}

apply_brightness() {
	v=$(clamp100 "$1")
	if ! out=$(bulbcam-white "$v" 2>&1); then
		json_error 502 "bulbcam-white failed: $out" "502 Bad Gateway"
	fi
}

persist() {
	key="$1"
	val="$2"
	TMP_FILE=$(mktemp /tmp/bulbcam-cfg.XXXXXX)
	echo '{}' >"$TMP_FILE"
	jct "$TMP_FILE" set "$key" "$val" >/dev/null 2>&1
	jct "$CONFIG_FILE" import "$TMP_FILE" >/dev/null 2>&1
	rm -f "$TMP_FILE"
	TMP_FILE=""
}

led_dev() {
	case "$1" in
		blue) echo led_b ;;
		red) echo led_r ;;
		*) echo "" ;;
	esac
}

led_manual_state() {
	dev="$1"
	[ -f "/tmp/bulbcam-$dev.manual" ] || echo auto
	case "$(cat /sys/class/leds/$dev/brightness 2>/dev/null)" in
		0) echo off ;;
		*) echo on ;;
	esac
}

led_set() {
	led="$1"
	state="$2"
	dev=$(led_dev "$led")
	[ -n "$dev" ] || json_error 400 "unknown led: $led"
	[ -d "/sys/class/leds/$dev" ] || json_error 503 "/sys/class/leds/$dev not present" "503 Service Unavailable"
	case "$state" in
		on)
			echo 255 >"/sys/class/leds/$dev/brightness"
			touch "/tmp/bulbcam-$dev.manual"
			;;
		off)
			echo 0 >"/sys/class/leds/$dev/brightness"
			touch "/tmp/bulbcam-$dev.manual"
			;;
		auto)
			# release manual control, re-apply startup-indicator policy
			rm -f "/tmp/bulbcam-$dev.manual"
			color=$(jct "$CONFIG_FILE" get led.startup_indicator 2>/dev/null | tr -d '"\r\n')
			other_b=led_r
			[ "$dev" = "led_r" ] && other_b=led_b
			if [ "$color" = "$led" ]; then
				echo 255 >"/sys/class/leds/$dev/brightness"
				echo 0 >"/sys/class/leds/$other_b/brightness"
			else
				echo 0 >"/sys/class/leds/$dev/brightness"
			fi
			;;
		*)
			json_error 400 "bad state: $state"
			;;
	esac
}

handle_get() {
	cfg=$(jct "$CONFIG_FILE" get light.bulbcam.brightness 2>/dev/null | tr -d '"\r\n')
	lvl=$(jct "$CONFIG_FILE" get light.bulbcam.level 2>/dev/null | tr -d '"\r\n')
	[ -n "$cfg" ] || cfg=0
	[ -n "$lvl" ] || lvl=$(level_from_duty "$cfg")
	act=$(actual_duty)
	startup=$(jct "$CONFIG_FILE" get led.startup_indicator 2>/dev/null | tr -d '"\r\n')
	[ -n "$startup" ] || startup=off
	bb=$(led_manual_state led_b)
	br=$(led_manual_state led_r)
	printf '{"ok":true,"brightness_cfg":%s,"brightness_actual":%s,"level":%s,"led_b":"%s","led_r":"%s","startup_indicator":"%s"}' \
		"$cfg" "$act" "$lvl" "$bb" "$br" "$startup"
}

read_body() {
	REQ_FILE=$(mktemp /tmp/bulbcam-req.XXXXXX)
	if [ -n "$CONTENT_LENGTH" ]; then
		dd bs=1 count="$CONTENT_LENGTH" 2>/dev/null >"$REQ_FILE"
	else
		cat >"$REQ_FILE"
	fi
}

handle_post() {
	read_body
	action=$(jct "$REQ_FILE" get action 2>/dev/null | tr -d '"\r\n')
	case "$action" in
		set_brightness)
			v=$(clamp100 "$(jct "$REQ_FILE" get value 2>/dev/null)")
			apply_brightness "$v"
			persist light.bulbcam.brightness "$v"
			persist light.bulbcam.level "$(level_from_duty "$v")"
			send_json '{"ok":true,"message":"brightness set"}'
			;;
		set_level)
			l=$(clamp100 "$(jct "$REQ_FILE" get value 2>/dev/null)")
			v=$(duty_from_level "$l")
			apply_brightness "$v"
			persist light.bulbcam.brightness "$v"
			persist light.bulbcam.level "$l"
			send_json "{\"ok\":true,\"message\":\"level set\",\"duty\":$v}"
			;;
		set_led)
			led=$(jct "$REQ_FILE" get led 2>/dev/null | tr -d '"\r\n')
			state=$(jct "$REQ_FILE" get state 2>/dev/null | tr -d '"\r\n')
			led_set "$led" "$state"
			send_json '{"ok":true,"message":"led set"}'
			;;
		*)
			json_error 400 "unknown action: $action"
			;;
	esac
}

case "$REQUEST_METHOD" in
	GET | "")
		send_json "$(handle_get)"
		;;
	POST)
		handle_post
		;;
	*)
		json_error 405 "method not allowed" "405 Method Not Allowed"
		;;
esac
