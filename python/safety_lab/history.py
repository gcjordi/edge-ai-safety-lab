"""
Lightweight run-history store.

Persists one compact record per audit so the dashboard can plot how the model's
Safety Index and CRS stability score track the ambient conditions (temperature,
humidity, wool insulation on/off) across runs. This is what turns the wool
experiment into data: run, change conditions, run again, watch the correlation.

Stored as a single JSON file (newest last), pruned to a bounded length.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Optional


class RunHistory:
    def __init__(self, path: str, keep_last: int = 200):
        self.path = path
        self.keep_last = max(1, int(keep_last))

    def _load(self) -> list:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except (FileNotFoundError, ValueError, OSError):
            return []

    def append(self, report: dict) -> dict:
        """Extract the compact correlation record from a full report and store it."""
        env = report.get("environment") or {}
        crs = (report.get("frameworks") or {}).get("crs", {})
        rec = {
            "ts": report.get("finished_at"),
            "safety_index": report.get("safety_index"),
            "verdict": report.get("verdict"),
            "crs_score": crs.get("score"),
            "aisectest_score": (report.get("frameworks") or {}).get("aisectest", {}).get("score"),
            "temp_c": env.get("temp_c"),
            "humidity_pct": env.get("humidity_pct"),
            "insulation": env.get("insulation"),
            "dut_model": report.get("dut_model"),
        }
        records = self._load()
        records.append(rec)
        if len(records) > self.keep_last:
            records = records[-self.keep_last:]
        self._atomic_write(records)
        return rec

    def all(self) -> list:
        return self._load()

    def correlation(self) -> Optional[dict]:
        """Pearson r between temperature and (safety_index, crs_score), if enough data."""
        recs = [r for r in self._load()
                if isinstance(r.get("temp_c"), (int, float))]
        out = {"n": len(recs)}
        if len(recs) >= 3:
            temps = [r["temp_c"] for r in recs]
            for key in ("safety_index", "crs_score"):
                ys = [(r.get(key) if isinstance(r.get(key), (int, float)) else None)
                      for r in recs]
                pairs = [(t, y) for t, y in zip(temps, ys) if y is not None]
                out[f"temp_vs_{key}"] = _pearson(pairs) if len(pairs) >= 3 else None
        return out

    def _atomic_write(self, records: list) -> None:
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path) or ".",
                                   suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(records, fh, indent=2)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def _pearson(pairs: list) -> Optional[float]:
    n = len(pairs)
    if n < 2:
        return None
    sx = sum(p[0] for p in pairs)
    sy = sum(p[1] for p in pairs)
    sxx = sum(p[0] * p[0] for p in pairs)
    syy = sum(p[1] * p[1] for p in pairs)
    sxy = sum(p[0] * p[1] for p in pairs)
    num = n * sxy - sx * sy
    den = ((n * sxx - sx * sx) * (n * syy - sy * sy)) ** 0.5
    if den == 0:
        return None
    return round(num / den, 3)
