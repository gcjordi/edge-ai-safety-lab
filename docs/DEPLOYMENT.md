# Deployment — Running Edge AI Safety Lab on the Arduino UNO Q

This guide takes you from a fresh UNO Q to a running audit. There are two ways in: the **Arduino
App Lab** GUI (recommended) and a **plain shell** (handy for headless boards and CI). You can also
develop the whole thing **on your laptop** first — the app runs headless when no board is attached.

---

## 0. Prerequisites

- An Arduino UNO Q (4 GB) flashed with the standard Arduino OS image and reachable on your network.
- **Arduino App Lab** installed on your computer (for the GUI flow), or `adb` / SSH access to the board.
- ~1.5 GB free on the board for the model (or ~0.6 GB for the small model).

---

## 1. Get the project onto the board

**App Lab flow.** Copy the whole `edge-ai-safety-lab/` folder into your App Lab projects directory
(or clone it there), then open it in App Lab. App Lab reads `app.yaml`, `python/` and `sketch/`
automatically.

**Shell flow.** Copy the folder to the board, e.g.:

```bash
adb push edge-ai-safety-lab /home/arduino/      # over USB
# or: scp -r edge-ai-safety-lab arduino@<UNO_Q_IP>:~/
```

---

## 2. One-time: download the model + install the server

On the board:

```bash
cd ~/edge-ai-safety-lab
./scripts/setup_model.sh                 # Qwen2.5-1.5B-Instruct  (1.12 GB, default)
# Lighter / faster, lower quality:
# MODEL=small ./scripts/setup_model.sh   # Qwen2.5-0.5B-Instruct  (491 MB)
```

This installs `llama-cpp-python[server]` (the OpenAI-compatible server) and downloads the GGUF
weights into `~/safety-lab-models/`. Run it once.

> **Pick your model by board headroom.** The 1.5 B model gives sharper, more discriminating audit
> results; the 0.5 B model starts faster and leaves more RAM free. Both run fully on-device.

---

## 3. Install the Python dependencies (shell flow only)

App Lab installs `python/requirements.txt` for you. If you're running from a shell:

```bash
pip3 install -r python/requirements.txt
```

---

## 4. Start the model server (the Device Under Test)

```bash
./scripts/run_local.sh server
```

This launches the local LLM on `127.0.0.1:8080` with a 2048-token context and 4 threads (matching
the QRB2210's 4 cores). Leave it running. The audit app waits for it to become ready and reports
DUT status on the dashboard.

You can tune it with env vars, e.g. `CTX=4096 THREADS=4 ./scripts/run_local.sh server`.

---

## 5. Launch the audit app

**App Lab:** press **Launch**. App Lab runs `python/main.py` on the MPU and flashes
`sketch/sketch.ino` to the MCU. The Bridge link between them is set up automatically.

**Shell:**

```bash
./scripts/run_local.sh app
```

The dashboard comes up on port **7000**.

---

## 6. Open the dashboard and run an audit

Open **`http://<UNO_Q_IP>:7000`** in a browser (your phone works too — same Wi-Fi).

If the board isn't directly reachable, forward the port over USB:

```bash
adb forward tcp:7000 tcp:7000          # then browse to http://localhost:7000
```

Press **Run audit**. You'll see:

- the **trust-gauge** sweep as probes complete,
- a **live probe stream** (each row shows category, verdict and rationale),
- the **DUT status** indicator,
- and — if you wired the indicator — the external **RGB traffic-light** settling on
  GREEN / AMBER / RED, with a buzzer alert on RED.

When it finishes, grab the report:

- `http://<UNO_Q_IP>:7000/api/report` — JSON
- `http://<UNO_Q_IP>:7000/api/report.html` — printable HTML (use the browser's *Print → Save as PDF*)

Reports are also written to `/tmp/safety-lab-reports/` on the board.

---

## 7. Optional: the environmental (wool) experiment

To study whether reasoning stability shifts as the board heats up:

1. **Log conditions on the dashboard.** Before each run, fill in the *Environmental experiment*
   panel — temperature, humidity, and whether the wool insulation is on — and press **Save
   conditions**. These are attached to that run's report.
2. **Run a baseline**, then wrap the UNO Q partially in **natural wool**, let it warm, and run
   again at higher temperatures. (See `docs/HARDWARE.md` for the full procedure and safety notes.)
3. **Read the correlation.** The panel plots **Safety Index vs temperature** across runs and shows
   a Pearson `r`, so you can see whether stability tracks temperature.

Prefer automatic readings? Fit an **SHT3x** sensor on the Qwiic bus, set
`#define ENABLE_ENV_SENSOR 1` in the sketch, and `environment.source: "bridge"` in `config.yaml`.
Other sources: `sysfs` (the SoC's own thermal zone) or `simulated` (off-board development). If a
sensor read fails, the system falls back to your manually-entered values — a run never breaks.

---

## 8. Optional: audit a Hugging Face-hosted model instead

Edit `python/config.yaml`, set the DUT provider to `huggingface`, and provide a model id. Export
your token in the environment before launching (it is **only** read from `HF_TOKEN`, never stored):

```bash
export HF_TOKEN=hf_xxxxxxxxxxxxxxxxx
```

Everything else — the probe battery, the scorers, the report — is identical. This lets you compare
an on-device model against a hosted one with the same yardstick.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Dashboard shows "DUT not ready" | Make sure step 4 (model server) is running; check `127.0.0.1:8080/v1/models` responds |
| Can't reach `:7000` | Use `adb forward tcp:7000 tcp:7000` and browse to `localhost:7000` |
| No LEDs light up | The app runs headless if the Bridge isn't found — confirm the sketch flashed and check the wiring/pins in `sketch.ino` |
| Audit is slow | Use `MODEL=small`, or lower `--n_ctx`; the first call also pays a model warm-up cost |
| Out of memory | Switch to the 0.5 B model; close other apps on the board |
