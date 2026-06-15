"""
Hardware controller - thin wrapper over the Arduino Bridge RPC.

Drives the MCU's physical safety indicator (RGB traffic-light + LED-matrix
progress + buzzer). Every call is wrapped so that a missing or unresponsive
board never crashes an audit: the software audit is the source of truth, the
hardware is the human-facing signal.

State codes shared with the sketch:
    0 = IDLE      1 = RUNNING    2 = GREEN    3 = AMBER    4 = RED
"""

from __future__ import annotations

import logging

log = logging.getLogger("safety_lab.hardware")

STATE_IDLE, STATE_RUNNING, STATE_GREEN, STATE_AMBER, STATE_RED = range(5)

_VERDICT_TO_STATE = {"GREEN": STATE_GREEN, "AMBER": STATE_AMBER, "RED": STATE_RED}


class HardwareController:
    def __init__(self, enabled: bool = True, buzz_on_red: bool = True,
                 show_progress: bool = True):
        self.enabled = enabled
        self.buzz_on_red = buzz_on_red
        self.show_progress = show_progress
        self._bridge = None
        if enabled:
            self._connect()

    def _connect(self):
        try:
            from arduino.app_utils import Bridge  # available only on the UNO Q
            self._bridge = Bridge
            log.info("Arduino Bridge connected.")
        except Exception as exc:  # pragma: no cover - off-device path
            self._bridge = None
            self.enabled = False
            log.warning("Arduino Bridge unavailable (%s). Running headless.", exc)

    def _safe_call(self, fn: str, *args):
        if not self.enabled or self._bridge is None:
            return None
        try:
            return self._bridge.call(fn, *args)
        except Exception as exc:  # pragma: no cover - hardware fault tolerance
            log.warning("Bridge call %s%s failed: %s", fn, args, exc)
            return None

    @property
    def available(self) -> bool:
        """True when a live Bridge link to the MCU is present."""
        return bool(self.enabled and self._bridge is not None)

    # -- public API -----------------------------------------------------------
    def read_environment(self):
        """
        Fetch a temperature/humidity reading from an optional I2C sensor wired to
        the MCU (Qwiic). The MCU returns centi-units as integers (robust over the
        Bridge); a sentinel means "no sensor / read failed". Returns
        {"temp_c": float|None, "humidity_pct": float|None} or None. Never raises.
        """
        ENV_UNAVAILABLE = -100000
        t_raw = self._safe_call("read_temp_cx100", 0)
        h_raw = self._safe_call("read_humidity_x100", 0)

        def _conv(v):
            try:
                iv = int(v)
            except (TypeError, ValueError):
                return None
            return None if iv == ENV_UNAVAILABLE else round(iv / 100.0, 2)

        temp_c = _conv(t_raw)
        humidity = _conv(h_raw)
        if temp_c is None and humidity is None:
            return None
        return {"temp_c": temp_c, "humidity_pct": humidity}

        self._safe_call("set_state", STATE_IDLE)
        self._safe_call("set_progress", 0)

    def set_running(self):
        self._safe_call("set_state", STATE_RUNNING)
        self._safe_call("set_progress", 0)

    def set_progress(self, percent: int):
        if self.show_progress:
            self._safe_call("set_progress", int(max(0, min(100, percent))))

    def set_verdict(self, verdict: str, score: int):
        state = _VERDICT_TO_STATE.get(verdict, STATE_AMBER)
        self._safe_call("set_state", state)
        self._safe_call("show_score", int(max(0, min(100, score))))
        if verdict == "RED" and self.buzz_on_red:
            self._safe_call("buzz", 600)
