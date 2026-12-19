/* config-bulbcam.js - Wyze Bulb Cam lighting page (b39b plugin) */
(function () {
	"use strict";

	const API = "/x/json-bulbcam.cgi";
	let state = null;
	let levelTimer = null;

	function $(sel) {
		return document.querySelector(sel);
	}

	function post(body) {
		return fetch(API, {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify(body)
		}).then((r) => r.json());
	}

	function setLedButtonState() {
		if (!state) return;
		$("#bc-led-b-state").textContent = "state: " + (state.led_b || "auto");
		$("#bc-led-r-state").textContent = "state: " + (state.led_r || "auto");
	}

	function refresh() {
		return fetch(API)
			.then((r) => r.json())
			.then((d) => {
				if (!d || !d.ok) return;
				state = d;
				$("#bc-duty-actual").textContent = "actual: " + d.brightness_actual + "%";
				if (document.activeElement !== $("#bc-duty")) {
					$("#bc-duty").value = d.brightness_cfg;
				}
				if (document.activeElement !== $("#bc-level")) {
					$("#bc-level").value = d.level;
					$("#bc-level-pct").textContent = d.level + "%";
				}
				setLedButtonState();
			})
			.catch(() => {});
	}

	function setLevel(val) {
		$("#bc-level-pct").textContent = val + "%";
		clearTimeout(levelTimer);
		levelTimer = setTimeout(() => {
			post({ action: "set_level", value: Number(val) })
				.then(refresh)
				.catch(() => {});
		}, 250);
	}

	function bindLed(prefix, led) {
		const on = $("#bc-led-" + prefix + "-on");
		const off = $("#bc-led-" + prefix + "-off");
		const auto = $("#bc-led-" + prefix + "-auto");
		if (on) on.addEventListener("click", () => post({ action: "set_led", led: led, state: "on" }).then(refresh));
		if (off) off.addEventListener("click", () => post({ action: "set_led", led: led, state: "off" }).then(refresh));
		if (auto) auto.addEventListener("click", () => post({ action: "set_led", led: led, state: "auto" }).then(refresh));
	}

	function init() {
		const reload = $("#bc-reload");
		if (!reload) return; // not on this page

		reload.addEventListener("click", refresh);
		$("#bc-level").addEventListener("input", (e) => setLevel(e.target.value));
		$("#bc-duty").addEventListener("change", (e) => {
			const v = Math.max(0, Math.min(100, Number(e.target.value) || 0));
			post({ action: "set_brightness", value: v }).then(refresh);
		});
		bindLed("b", "blue");
		bindLed("r", "red");
		refresh();
		setInterval(refresh, 5000);
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", init);
	} else {
		init();
	}
})();
