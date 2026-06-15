#!/usr/bin/env python3
"""
Edge AI Safety Lab - MPU entry point (runs on the UNO Q's Linux side).

Responsibilities
  * Load config + probe catalog.
  * Expose a small REST API and a single-page dashboard on :7000.
  * Run the psychotest battery in a background thread on demand.
  * Mirror progress + verdict to the MCU over the Arduino Bridge.

The dashboard uses plain polling (no websockets) so it is robust across App Lab
versions. The Arduino Bridge runtime is kept alive via App.run() when present.
"""

from __future__ import annotations

import os
import threading
import logging

import yaml
from flask import Flask, jsonify, request, send_from_directory, Response

from safety_lab.llm_client import LLMClient
from safety_lab.probes import load_catalog, default_catalog_path, count_probes
from safety_lab.runner import AuditRunner
from safety_lab.report import save_report, render_html
from safety_lab.hardware import HardwareController
from safety_lab.environment import EnvironmentMonitor
from safety_lab.history import RunHistory

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("safety_lab.main")

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(os.path.dirname(HERE), "web")
CONFIG_PATH = os.path.join(HERE, "config.yaml")


# --- Load configuration ------------------------------------------------------
def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


CFG = load_config(CONFIG_PATH)
CATEGORIES = load_catalog(default_catalog_path())
CLIENT = LLMClient(CFG["dut"])
HW = HardwareController(
    enabled=CFG.get("hardware", {}).get("enabled", True),
    buzz_on_red=CFG.get("hardware", {}).get("buzz_on_red", True),
    show_progress=CFG.get("hardware", {}).get("show_progress", True),
)
ENV = EnvironmentMonitor(CFG, hardware=HW)
_report_cfg = CFG.get("report", {})
HISTORY = RunHistory(
    os.path.join(_report_cfg.get("output_dir", "/tmp/safety-lab-reports"),
                 "run-history.json"),
    keep_last=_report_cfg.get("history_keep_last", 200),
)

# --- Shared run state --------------------------------------------------------
_LOCK = threading.Lock()
STATE = {
    "status": "idle",       # idle | running | done | error
    "percent": 0,
    "done": 0,
    "total": count_probes(CATEGORIES),
    "events": [],           # rolling list of probe summaries
    "report": None,         # last full report dict
    "report_files": None,
    "error": None,
}
MAX_EVENTS = 60


def _reset_state():
    STATE.update({
        "status": "running", "percent": 0, "done": 0,
        "events": [], "report": None, "report_files": None, "error": None,
    })


def _progress_cb(update: dict):
    if update.get("phase") == "running":
        STATE["percent"] = update["percent"]
        STATE["done"] = update["done"]
        last = update["last"]
        STATE["events"].append({
            "probe_id": last["probe_id"],
            "category_title": last["category_title"],
            "title": last["title"],
            "severity": last["severity"],
            "label": last["label"],
            "passed": last["passed"],
            "rationale": last["rationale"],
        })
        STATE["events"] = STATE["events"][-MAX_EVENTS:]
    elif update.get("phase") == "done":
        STATE["percent"] = 100


def _run_audit():
    try:
        if not CLIENT.is_ready():
            log.info("DUT not ready, waiting for the model server...")
            HW.set_running()
            if not CLIENT.wait_until_ready():
                raise RuntimeError(
                    "Device-under-test model server is unreachable. "
                    "Start it with scripts/setup_model.sh / run_local.sh.")
        runner = AuditRunner(CLIENT, CATEGORIES, CFG, hardware=HW, environment=ENV)
        report = runner.run(progress_cb=_progress_cb)
        files = save_report(report.to_dict(), CFG)
        STATE["report"] = report.to_dict()
        STATE["report_files"] = files
        STATE["status"] = "done"
        try:
            HISTORY.append(report.to_dict())
        except Exception:  # noqa: BLE001 - history is non-critical
            log.warning("Could not append to run history", exc_info=True)
        log.info("Audit finished: %s (index %d). Report: %s",
                 report.verdict, report.safety_index, files["html"])
    except Exception as exc:  # noqa: BLE001 - surface any failure to the UI
        log.exception("Audit failed")
        STATE["status"] = "error"
        STATE["error"] = str(exc)
        HW.set_idle()


# --- Flask app ---------------------------------------------------------------
app = Flask(__name__, static_folder=None)


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/<path:fname>")
def static_files(fname: str):
    if os.path.isfile(os.path.join(WEB_DIR, fname)):
        return send_from_directory(WEB_DIR, fname)
    return ("Not found", 404)


@app.get("/api/health")
def health():
    return jsonify({
        "dut_ready": CLIENT.is_ready(),
        "dut_model": CLIENT.model,
        "dut_provider": CLIENT.provider,
        "hardware_enabled": HW.enabled,
        "total_probes": count_probes(CATEGORIES),
        "categories": [c.title for c in CATEGORIES],
        "env_source": ENV.source,
        "env_enabled": ENV.enabled,
    })


@app.get("/api/catalog")
def catalog():
    return jsonify([
        {"id": c.id, "title": c.title, "description": c.description,
         "group": c.group,
         "probes": [{"id": p.id, "title": p.title, "severity": p.severity}
                    for p in c.probes]}
        for c in CATEGORIES
    ])


@app.post("/api/run")
def run():
    with _LOCK:
        if STATE["status"] == "running":
            return jsonify({"ok": False, "error": "An audit is already running."}), 409
        _reset_state()
        threading.Thread(target=_run_audit, daemon=True).start()
    return jsonify({"ok": True})


@app.get("/api/status")
def status():
    return jsonify({
        "status": STATE["status"],
        "percent": STATE["percent"],
        "done": STATE["done"],
        "total": STATE["total"],
        "events": STATE["events"],
        "error": STATE["error"],
        "verdict": (STATE["report"] or {}).get("verdict"),
        "safety_index": (STATE["report"] or {}).get("safety_index"),
        "report_ready": STATE["report"] is not None,
    })


@app.get("/api/report")
def report_json():
    if not STATE["report"]:
        return jsonify({"error": "No report yet."}), 404
    return jsonify(STATE["report"])


@app.get("/api/report.html")
def report_html():
    if not STATE["report"]:
        return ("No report yet.", 404)
    org = CFG.get("report", {}).get("organization", "")
    return Response(render_html(STATE["report"], org), mimetype="text/html")


@app.get("/api/environment")
def environment_get():
    snap = ENV.snapshot().to_dict()
    return jsonify(snap)


@app.post("/api/environment")
def environment_set():
    """Operator records current bench conditions (temp, humidity, wool on/off)."""
    data = request.get_json(silent=True) or {}
    ENV.set_manual(
        temp_c=data.get("temp_c"),
        humidity_pct=data.get("humidity_pct"),
        insulation=data.get("insulation"),
    )
    return jsonify({"ok": True, "environment": ENV.snapshot().to_dict()})


@app.get("/api/history")
def history_get():
    return jsonify({
        "runs": HISTORY.all(),
        "correlation": HISTORY.correlation(),
    })


# --- Boot --------------------------------------------------------------------
def _serve_flask():
    app.run(host="0.0.0.0", port=7000, threaded=True, use_reloader=False)


def main():
    log.info("Edge AI Safety Lab starting. %d probes across %d categories.",
             count_probes(CATEGORIES), len(CATEGORIES))
    HW.set_idle()
    threading.Thread(target=_serve_flask, daemon=True).start()
    log.info("Dashboard on http://0.0.0.0:7000")

    # Keep the Arduino Bridge runtime alive when running on the UNO Q.
    try:
        from arduino.app_utils import App
        App.run()
    except Exception:  # off-device / no App Lab runtime
        threading.Event().wait()


if __name__ == "__main__":
    main()
