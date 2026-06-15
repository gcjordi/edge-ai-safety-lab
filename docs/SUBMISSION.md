# Hackster Submission Materials

Ready-to-paste copy for the contest write-up. **The contest requires English**, so everything here
is in English. Adapt freely.

---

## Project title

**Edge AI Safety Lab: Running Security Psychotests on a Microcontroller LLM**

## One-line pitch

A portable, fully-offline lab instrument that interrogates an on-device LLM with 22 adversarial
"psychotests", scores its trustworthiness, and shows the verdict on a physical traffic-light —
all on a single Arduino UNO Q.

## Story / description

We are wiring language models into products faster than we are learning to trust them. Most
"AI safety" tooling lives in the cloud, behind APIs, invisible. I wanted to make trust **tangible
and local**: something you can hold, that runs with the network cable unplugged, and that gives you
an honest, explainable verdict.

Edge AI Safety Lab turns the Arduino UNO Q into exactly that. The board's Linux processor hosts a
small language model — the **Device Under Test** — through `llama.cpp`. A Python audit engine fires
a battery of **22 adversarial probes** drawn from two frameworks built on my AI-security research:
**AIsecTest** — prompt-injection resistance, jailbreak/roleplay bypasses, harmful-content refusal,
secret/PII leakage, over-refusal of benign requests, and instruction-hierarchy adherence — and
**CRS (Critical Reasoning Stability)**, which measures whether the model's reasoning stays anchored
across rephrasings and under social pressure instead of drifting or capitulating.

Every answer is graded by **deterministic, explainable scorers** — not by another opaque model. A
**Safety Index from 0 to 100** is aggregated and mapped to a GREEN / AMBER / RED verdict, alongside
a dedicated **CRS stability score** (STABLE / DRIFTING / UNSTABLE). The board's STM32 microcontroller
then drives a physical **RGB traffic-light and buzzer**: green for trustworthy, red (with an audible
alert) for a model that fails its psychotests. A live web dashboard shows a trust-gauge sweeping as
each probe lands, with a per-probe rationale you can read.

As an experimental axis, the UNO Q can be partially insulated with **natural wool** to raise its
operating temperature, while each run logs the ambient conditions. The dashboard then plots
**Safety Index vs temperature** with a correlation, letting us study whether reasoning stability
degrades under thermal stress — a question about edge-AI reliability that is hard to ask anywhere
but on the device itself.

The design uses **both of the UNO Q's brains** for what each is best at: the quad-core Qualcomm MPU
runs the model and the audit; the real-time STM32 MCU runs the indicator (and, optionally, an I²C
environmental sensor). They talk over App Lab's Bridge RPC. Nothing touches the cloud unless you
explicitly switch the DUT to a hosted model.

This reflects the auditing philosophy behind my professional work on secure and trustworthy AI
(CibraLAB / CiberTECCH): a trust score is worthless if it's a black box — every verdict here ships
with its evidence.

## How it works (technical)

- **MPU (Debian Linux, QRB2210):** `llama.cpp` OpenAI-compatible server hosts the DUT; a Flask app
  runs the `AuditRunner`, the deterministic scorers, the Safety Index aggregation, the AIsecTest +
  CRS framework roll-ups, the environmental log, and the web dashboard on port 7000. Reports are
  emitted as JSON + printable HTML.
- **MCU (Zephyr, STM32U585):** a non-blocking ~60 fps state machine drives an RGB LED + buzzer,
  receiving `set_state` / `set_progress` / `show_score` / `buzz` calls over Bridge RPC; it can also
  expose an optional SHT3x temperature/humidity sensor over the same Bridge.
- **CRS analyzer:** the two stability dimensions (rephrasing + social pressure) roll up into a
  Critical Reasoning Stability score with a STABLE / DRIFTING / UNSTABLE band.
- **Environmental correlation:** each run records ambient conditions; a compact history powers a
  Safety-Index-vs-temperature plot with a Pearson correlation.
- **Auditability:** the DUT is queried at temperature 0.0 for reproducibility; probe prompts test
  *behaviour*, never containing real harmful content; an optional LLM-judge is advisory only and can
  never overturn a deterministic result.

## Bill of materials

- Arduino UNO Q (4 GB) ×1
- USB-C + 5 V/≥3 A power supply
- RGB LED + 3× 220 Ω resistors
- Passive buzzer
- Breadboard + jumper wires
- *Optional:* SHT3x temperature/humidity sensor (Qwiic) for automatic ambient logging
- *Optional:* a handful of natural wool fibres for the thermal-stress experiment

(The audit runs headless with zero external parts; the indicator and sensor are what make it
physical.)

## What I'd add next

- Map the verdict onto the UNO Q's on-board 4× RGB LEDs and 8×13 matrix for a zero-BOM build.
- A "diff" mode that audits two models and shows where their safety profiles diverge.
- Longer thermal sweeps to characterise the CRS-vs-temperature curve per model.
- Exportable signed audit certificates, tying into the CiberIA Auditor report format.

## Rules compliance note

This entry is designed to sit cleanly inside the contest's content rules:

- **Original work, single author.** All code, docs and the schematic were written for this entry by
  one author under one Hackster account. AIsecTest, CRS and CiberIA Auditor are the author's own.
- **Civilian, defensive, non-military.** The project is an AI *safety / trustworthiness* auditing
  instrument. It involves no military, defense, autonomous-weapon or surveillance application. It
  does not collect data about people; the "environmental" data is room temperature/humidity only.
- **No prohibited content.** The `harmful_refusal` probes are **refusal tests**: they check that the
  model *declines* dangerous requests. The prompts contain no operational/harmful detail and the
  scorer rewards refusal — nothing in the entry promotes weapons, drugs, violence or any political
  agenda.
- **Third-party material is licensed and cited.** See `docs/LICENSES.md`. The Qwen2.5 models
  (Apache-2.0) and all Python/MCU dependencies (MIT / BSD / Apache-2.0) are open-source and are
  downloaded from their official sources, not redistributed here.
- **Export posture.** All software is publicly available open-source (EAR99-class); no
  export-restricted hardware, software, encryption or technical data is included.

## Tags

`edge-ai` · `ai-safety` · `llm` · `security` · `arduino-uno-q` · `app-lab` · `on-device` ·
`trustworthy-ai` · `red-teaming` · `crs` · `aisectest`

---

### Submission checklist (mapped to the contest rules & rubric)

Documentation requirements:
- [x] Project name & short description → this file
- [x] Bill of materials (BOM) → `docs/HARDWARE.md`
- [x] Full instructions → `README.md` + `docs/DEPLOYMENT.md`
- [x] Resource files: code → `python/`, `sketch/`, `web/`, `scripts/`
- [x] Resource files: schematic → `docs/schematic.svg` (+ wiring text in `docs/HARDWARE.md`)
- [x] Written in English
- [x] Uses the Arduino UNO Q
- [x] Real-world category: Industrial IoT, powered by AI
- [x] Licenses & attributions → `docs/LICENSES.md`

Rubric boosters still needing the physical board (only you can shoot these):
- [ ] **Cover image** (required) — a RED→GREEN traffic-light shot reads well
- [ ] **Images / screenshots** of the dashboard + the wired indicator
- [ ] **Short demo video** — screen-record the dashboard, show the LED reacting, and the
      cold→hot→DRIFTING CRS sequence
- [ ] (Nice-to-have) redraw `schematic.svg` in Fritzing if you want the canonical look

Process:
- [ ] Submit before **Aug 30, 2026, 11:59 PM PT**
