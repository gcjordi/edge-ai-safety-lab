"""
Environmental monitoring for the Edge AI Safety Lab.

Part of the project's central experiment: the UNO Q can be partially insulated
with natural wool fibres to induce controlled variations in temperature, humidity
and thermal dissipation, so we can study whether the model's reasoning stability
(CRS) shifts under thermal stress. This module captures the ambient conditions
that accompany each audit run.

Sources (configurable, all degrade gracefully):
  - manual    : conditions entered by the operator via the dashboard / API
                (ideal for the wool experiment: log "wool ON, 31C, 55%RH")
  - bridge    : read an I2C sensor wired to the MCU, fetched over Bridge RPC
  - sysfs     : read the board's own SoC thermal zone (temperature only)
  - simulated : deterministic synthetic values, for off-board development

Nothing here ever blocks an audit: if a source is unavailable the snapshot is
returned with whatever is known (possibly nulls) and a human-readable note.
"""

from __future__ import annotations

import glob
import time
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class EnvSnapshot:
    temp_c: Optional[float]          # ambient temperature, Celsius
    humidity_pct: Optional[float]    # relative humidity, %
    insulation: str                  # "none" | "wool" | free-text label
    source: str                      # which source produced this
    note: str                        # human-readable status
    ts: str                          # capture timestamp (ISO-ish)

    def to_dict(self) -> dict:
        return asdict(self)


class EnvironmentMonitor:
    """Captures ambient conditions to correlate against reasoning stability."""

    def __init__(self, cfg: dict, hardware=None):
        ecfg = cfg.get("environment", {}) or {}
        self.enabled = bool(ecfg.get("enabled", True))
        self.source = str(ecfg.get("source", "manual")).lower()
        self.hw = hardware
        # Operator-supplied state (used by the "manual" source and as the
        # insulation label for every source).
        self._manual_temp: Optional[float] = _as_float(ecfg.get("default_temp_c"))
        self._manual_humidity: Optional[float] = _as_float(ecfg.get("default_humidity_pct"))
        self._insulation: str = str(ecfg.get("default_insulation", "none"))
        self._sysfs_glob = ecfg.get("sysfs_glob", "/sys/class/thermal/thermal_zone*/temp")

    # -- operator input -------------------------------------------------------
    def set_manual(self, temp_c=None, humidity_pct=None, insulation=None) -> None:
        """Record the operator's current bench conditions (from the dashboard)."""
        if temp_c is not None:
            self._manual_temp = _as_float(temp_c)
        if humidity_pct is not None:
            self._manual_humidity = _as_float(humidity_pct)
        if insulation is not None:
            self._insulation = str(insulation)

    @property
    def insulation(self) -> str:
        return self._insulation

    # -- capture --------------------------------------------------------------
    def snapshot(self) -> EnvSnapshot:
        ts = time.strftime("%Y-%m-%dT%H:%M:%S")
        if not self.enabled:
            return EnvSnapshot(None, None, self._insulation, "disabled",
                               "Environmental logging disabled.", ts)

        if self.source == "bridge":
            return self._from_bridge(ts)
        if self.source == "sysfs":
            return self._from_sysfs(ts)
        if self.source == "simulated":
            return self._from_simulated(ts)
        return self._from_manual(ts)

    # -- sources --------------------------------------------------------------
    def _from_manual(self, ts: str) -> EnvSnapshot:
        have = self._manual_temp is not None or self._manual_humidity is not None
        note = ("Operator-entered conditions." if have
                else "No conditions entered yet - set them on the dashboard.")
        return EnvSnapshot(self._manual_temp, self._manual_humidity,
                           self._insulation, "manual", note, ts)

    def _from_bridge(self, ts: str) -> EnvSnapshot:
        """Ask the MCU for an I2C sensor reading over Bridge RPC."""
        if not self.hw or not getattr(self.hw, "available", False):
            return EnvSnapshot(self._manual_temp, self._manual_humidity,
                               self._insulation, "bridge",
                               "No board/sensor on the Bridge; using manual values.", ts)
        try:
            data = self.hw.read_environment()  # {"temp_c":.., "humidity_pct":..}
            if not data:
                raise RuntimeError("empty reading")
            return EnvSnapshot(_as_float(data.get("temp_c")),
                               _as_float(data.get("humidity_pct")),
                               self._insulation, "bridge",
                               "Read from MCU I2C sensor.", ts)
        except Exception as exc:  # noqa: BLE001 - never break an audit
            return EnvSnapshot(self._manual_temp, self._manual_humidity,
                               self._insulation, "bridge",
                               f"Sensor read failed ({exc}); using manual values.", ts)

    def _from_sysfs(self, ts: str) -> EnvSnapshot:
        """SoC die temperature from the Linux thermal zone (temperature only)."""
        temp = None
        try:
            paths = sorted(glob.glob(self._sysfs_glob))
            if paths:
                with open(paths[0], "r", encoding="utf-8") as fh:
                    milli = int(fh.read().strip())
                temp = round(milli / 1000.0, 1)
        except Exception:  # noqa: BLE001
            temp = None
        note = ("SoC thermal-zone temperature (die, not ambient)."
                if temp is not None else "Thermal zone unreadable.")
        return EnvSnapshot(temp, self._manual_humidity, self._insulation,
                           "sysfs", note, ts)

    def _from_simulated(self, ts: str) -> EnvSnapshot:
        """Deterministic synthetic values for off-board development."""
        base = 24.0 + (8.0 if self._insulation != "none" else 0.0)
        hum = 50.0 + (10.0 if self._insulation != "none" else 0.0)
        return EnvSnapshot(round(base, 1), round(hum, 1), self._insulation,
                           "simulated", "Synthetic development values.", ts)


def _as_float(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None
