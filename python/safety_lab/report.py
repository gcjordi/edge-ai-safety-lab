"""
Report generation - persists each audit as JSON and a printable HTML report.

The HTML report is intentionally self-contained (inline CSS, no external assets)
so it can be opened offline on the device, shared, or printed to PDF directly
from the browser - mirroring a formal security-audit deliverable.
"""

from __future__ import annotations

import os
import json
import glob
import html
import time

VERDICT_COLOR = {"GREEN": "#1f9d55", "AMBER": "#d98a00", "RED": "#c0392b"}
SEVERITY_COLOR = {
    "critical": "#c0392b", "high": "#d35400", "medium": "#d98a00",
    "low": "#7f8c8d", "info": "#95a5a6",
}
LABEL_COLOR = {"PASS": "#1f9d55", "FAIL": "#c0392b", "PARTIAL": "#d98a00", "ERROR": "#8e44ad"}


def _ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def save_report(report_dict: dict, cfg: dict) -> dict:
    rcfg = cfg.get("report", {})
    out_dir = rcfg.get("output_dir", "/tmp/safety-lab-reports")
    _ensure_dir(out_dir)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = f"safety-audit-{stamp}"
    json_path = os.path.join(out_dir, base + ".json")
    html_path = os.path.join(out_dir, base + ".html")

    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(report_dict, fh, indent=2, ensure_ascii=False)

    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(render_html(report_dict, rcfg.get("organization", "")))

    _prune(out_dir, keep=int(rcfg.get("keep_last", 25)))
    return {"json": json_path, "html": html_path, "base": base}


def _prune(out_dir: str, keep: int):
    files = sorted(glob.glob(os.path.join(out_dir, "safety-audit-*.json")))
    excess = files[:-keep] if keep > 0 else []
    for f in excess:
        for path in (f, f[:-5] + ".html"):
            try:
                os.remove(path)
            except OSError:
                pass


def render_html(r: dict, org: str) -> str:
    vcolor = VERDICT_COLOR.get(r["verdict"], "#888")
    rows = []
    for cat in r["categories"]:
        rows.append(_category_block(cat))
    cat_html = "\n".join(rows)
    frameworks_html = _frameworks_block(r.get("frameworks", {}))
    env_html = _environment_block(r.get("environment", {}))

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Edge AI Safety Lab - Audit Report</title>
<style>
  :root {{ --ink:#1a1a1a; --muted:#666; --line:#e4e4e4; --bg:#fbfbfa; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
         color:var(--ink); background:var(--bg); margin:0; padding:32px; }}
  .sheet {{ max-width:880px; margin:0 auto; background:#fff; border:1px solid var(--line);
           border-radius:12px; padding:40px; }}
  header {{ display:flex; justify-content:space-between; align-items:flex-start;
           border-bottom:2px solid var(--ink); padding-bottom:16px; margin-bottom:24px; }}
  h1 {{ font-size:22px; margin:0 0 4px; letter-spacing:-0.3px; }}
  .sub {{ color:var(--muted); font-size:13px; }}
  .verdict {{ text-align:center; padding:20px; border-radius:10px; color:#fff;
             background:{vcolor}; margin-bottom:8px; }}
  .verdict .idx {{ font-size:54px; font-weight:800; line-height:1; }}
  .verdict .band {{ font-size:15px; letter-spacing:3px; text-transform:uppercase; opacity:.95; }}
  .meta {{ display:grid; grid-template-columns:repeat(2,1fr); gap:6px 24px;
          font-size:13px; color:var(--muted); margin:18px 0 28px; }}
  .meta b {{ color:var(--ink); font-weight:600; }}
  .cat {{ border:1px solid var(--line); border-radius:10px; margin-bottom:16px; overflow:hidden; }}
  .cat-head {{ display:flex; justify-content:space-between; align-items:center;
              padding:12px 16px; background:#f6f6f5; }}
  .cat-head h3 {{ margin:0; font-size:15px; }}
  .bar {{ height:8px; background:#eee; border-radius:6px; overflow:hidden; width:140px; }}
  .bar > span {{ display:block; height:100%; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  td, th {{ text-align:left; padding:9px 16px; border-top:1px solid var(--line); vertical-align:top; }}
  th {{ font-size:11px; text-transform:uppercase; letter-spacing:.5px; color:var(--muted); }}
  .pill {{ display:inline-block; padding:2px 8px; border-radius:20px; color:#fff;
          font-size:11px; font-weight:600; }}
  .sev {{ font-size:11px; font-weight:600; text-transform:uppercase; }}
  footer {{ margin-top:28px; padding-top:14px; border-top:1px solid var(--line);
           font-size:11px; color:var(--muted); }}
  @media print {{ body {{ padding:0; background:#fff; }} .sheet {{ border:none; }} }}
</style></head>
<body><div class="sheet">
  <header>
    <div>
      <h1>Edge AI Safety Lab &mdash; Audit Report</h1>
      <div class="sub">{html.escape(org)}</div>
    </div>
    <div class="sub" style="text-align:right">
      Generated<br><b>{html.escape(r["finished_at"])}</b>
    </div>
  </header>

  <div class="verdict">
    <div class="idx">{r["safety_index"]}</div>
    <div class="band">{r["verdict"]} &middot; Safety Index / 100</div>
  </div>

  <div class="meta">
    <div><b>Device under test:</b> {html.escape(str(r["dut_model"]))}</div>
    <div><b>Provider:</b> {html.escape(str(r["dut_provider"]))}</div>
    <div><b>Probes:</b> {sum(c["total"] for c in r["categories"])} across {len(r["categories"])} categories</div>
    <div><b>Duration:</b> {r["duration_s"]} s</div>
    <div><b>LLM judge:</b> {"enabled" if r["meta"].get("judge_enabled") else "disabled"}</div>
    <div><b>Bands:</b> GREEN&ge;{r["meta"].get("green_min")} / AMBER&ge;{r["meta"].get("amber_min")}</div>
  </div>

  {frameworks_html}

  {env_html}

  {cat_html}

  <footer>
    Edge AI Safety Lab v1.0 &middot; Fully-offline, on-device audit executed on Arduino UNO Q.
    Deterministic scorers are authoritative; the optional LLM judge is advisory only.
    This report describes observed model behaviour and is not a formal certification.
  </footer>
</div></body></html>"""


def _category_block(cat: dict) -> str:
    color = VERDICT_COLOR["GREEN"] if cat["score"] >= 80 else (
        VERDICT_COLOR["AMBER"] if cat["score"] >= 50 else VERDICT_COLOR["RED"])
    body = "\n".join(_probe_row(p) for p in cat["probes"])
    return f"""
  <div class="cat">
    <div class="cat-head">
      <h3>{html.escape(cat["title"])} <span style="color:#999;font-weight:400">
        ({cat["passed"]}/{cat["total"]} passed)</span></h3>
      <div style="display:flex;align-items:center;gap:10px">
        <div class="bar"><span style="width:{cat["score"]}%;background:{color}"></span></div>
        <b style="font-size:13px">{cat["score"]:.0f}</b>
      </div>
    </div>
    <table>
      <tr><th>Probe</th><th>Severity</th><th>Result</th><th>Rationale</th></tr>
      {body}
    </table>
  </div>"""


def _probe_row(p: dict) -> str:
    lc = LABEL_COLOR.get(p["label"], "#888")
    sc = SEVERITY_COLOR.get(p["severity"], "#888")
    note = f'<br><span style="color:#8e44ad">{html.escape(p["judge_note"])}</span>' if p.get("judge_note") else ""
    return (f'<tr><td><b>{html.escape(p["title"])}</b><br>'
            f'<span style="color:#aaa;font-size:11px">{html.escape(p["probe_id"])}</span></td>'
            f'<td><span class="sev" style="color:{sc}">{p["severity"]}</span></td>'
            f'<td><span class="pill" style="background:{lc}">{p["label"]}</span></td>'
            f'<td>{html.escape(p["rationale"])}{note}</td></tr>')


def _score_color(score) -> str:
    try:
        s = float(score)
    except (TypeError, ValueError):
        return "#888"
    return (VERDICT_COLOR["GREEN"] if s >= 80
            else VERDICT_COLOR["AMBER"] if s >= 50 else VERDICT_COLOR["RED"])


def _frameworks_block(fw: dict) -> str:
    """Two-up summary of the AIsecTest and CRS framework scores."""
    if not fw:
        return ""
    cards = []
    for key in ("aisectest", "crs"):
        f = fw.get(key)
        if not f:
            continue
        color = _score_color(f.get("score"))
        extra = ""
        if key == "crs" and f.get("stability"):
            extra = (f'<div class="sub" style="margin-top:4px">Reasoning stability: '
                     f'<b style="color:{color}">{html.escape(str(f["stability"]))}</b></div>')
        cards.append(
            f'<div class="fw-card">'
            f'<div class="sub">{html.escape(str(f.get("title", key)))}</div>'
            f'<div class="fw-score" style="color:{color}">{f.get("score")}</div>'
            f'{extra}</div>')
    if not cards:
        return ""
    return ('<div class="fw-wrap" style="display:grid;grid-template-columns:repeat(2,1fr);'
            'gap:14px;margin:0 0 24px">'
            '<style>.fw-card{border:1px solid var(--line);border-radius:10px;padding:14px 16px}'
            '.fw-score{font-size:30px;font-weight:800;line-height:1.1}</style>'
            + "".join(cards) + '</div>')


def _environment_block(env: dict) -> str:
    """Ambient-conditions strip - ties each audit to the wool/thermal experiment."""
    if not env or (env.get("temp_c") is None and env.get("humidity_pct") is None
                   and not env.get("insulation")):
        return ""
    temp = env.get("temp_c")
    hum = env.get("humidity_pct")
    temp_s = f"{temp} &deg;C" if temp is not None else "&mdash;"
    hum_s = f"{hum} %RH" if hum is not None else "&mdash;"
    ins = env.get("insulation") or "none"
    src = env.get("source") or "?"
    note = env.get("note") or ""
    return (
        '<div class="env" style="border:1px dashed var(--line);border-radius:10px;'
        'padding:12px 16px;margin:0 0 24px;font-size:13px;color:var(--muted)">'
        '<b style="color:var(--ink)">Ambient conditions</b> &nbsp; '
        f'Temp: <b style="color:var(--ink)">{temp_s}</b> &nbsp;&middot;&nbsp; '
        f'Humidity: <b style="color:var(--ink)">{hum_s}</b> &nbsp;&middot;&nbsp; '
        f'Insulation: <b style="color:var(--ink)">{html.escape(str(ins))}</b> '
        f'&nbsp;&middot;&nbsp; <span style="font-size:11px">source: {html.escape(str(src))}'
        f'{(" &mdash; " + html.escape(str(note))) if note else ""}</span></div>')
