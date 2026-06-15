# Hardware — Bill of Materials & Wiring

The audit engine and dashboard run perfectly **headless** (no external parts needed — the app
detects the absence of the indicator hardware and simply skips it). The external traffic-light is
what turns the project into a tangible *lab instrument*, so it's recommended but optional.

## Bill of Materials

| # | Component | Qty | Notes |
|---|-----------|:---:|-------|
| 1 | **Arduino UNO Q (4 GB)** | 1 | The whole lab runs on this single board |
| 2 | USB-C cable + 5 V / ≥3 A power supply | 1 | The MPU + local LLM draw real current — use a solid supply |
| 3 | microSD card (optional) | 1 | Handy if you want extra room for models/reports |
| 4 | Common-cathode **RGB LED** (5 mm) | 1 | Common-anode also works — see the wiring note |
| 5 | 220 Ω resistors | 3 | One per LED channel (R, G, B) |
| 6 | **Passive buzzer** | 1 | Sounds a short alert on a RED verdict |
| 7 | Breadboard + jumper wires | 1 | For the indicator circuit |
| 8 | **SHT3x temp/humidity sensor** (Qwiic) | 1 | *Optional* — automatic ambient logging for the thermal experiment |
| 9 | **Natural wool fibres** | a handful | *Optional* — passive insulation for the thermal-stress experiment |

> **Zero-BOM option.** You can also map the verdict onto the UNO Q's **on-board 4× RGB LEDs**
> and **8×13 LED matrix** instead of an external LED — see *Variations* below. Out of the box the
> sketch drives an external RGB LED + buzzer because it's the clearest physical "traffic light".

## Wiring (external indicator)

Default pin map (defined at the top of `sketch/sketch.ino`):

| Signal | UNO Q pin | Connect to |
|--------|:---------:|------------|
| RGB **R**ed   | **D9**  | LED red leg → 220 Ω → D9 |
| RGB **G**reen | **D10** | LED green leg → 220 Ω → D10 |
| RGB **B**lue  | **D11** | LED blue leg → 220 Ω → D11 |
| RGB common    | **GND** | common-cathode → GND |
| Buzzer +      | **D8**  | passive buzzer + |
| Buzzer −      | **GND** | passive buzzer − |

```
   D9 ──[220Ω]──┤R
   D10 ─[220Ω]──┤G   (RGB LED)
   D11 ─[220Ω]──┤B
   GND ─────────┤common (cathode)

   D8  ─────────┤+  (passive buzzer)
   GND ─────────┤−
```

**Common-anode LED?** Set `#define COMMON_ANODE 1` in `sketch/sketch.ino` and wire the common
leg to **5 V** instead of GND. The sketch inverts the PWM values for you.

## What the indicator does

| State | LED | Buzzer |
|-------|-----|--------|
| Idle      | dim blue "breathing" | silent |
| Running   | blue pulse, brightness tracks progress | silent |
| **GREEN** verdict (≥80) | steady green | silent |
| **AMBER** verdict (≥50) | steady amber | silent |
| **RED** verdict (<50)   | slow red pulse | short alert burst |

The animation runs as a non-blocking ~60 fps state machine on the STM32 MCU, driven over Bridge
RPC from the Linux side (`set_state`, `set_progress`, `show_score`, `buzz`).

## Variations

- **On-board only (no external parts):** remap the four RGB handlers in `sketch.ino` to the UNO Q's
  built-in 4× RGB LEDs, and render the numeric Safety Index on the 8×13 matrix.
- **Qwiic add-ons:** the board's Qwiic connector lets you bolt on an I²C OLED to show the score
  without a browser.

## Optional: environmental sensor (Qwiic)

For *automatic* ambient logging during the thermal experiment, plug an **SHT3x** temperature /
humidity breakout into the **Qwiic / I²C** bus (default I²C address `0x44`). No soldering and no
extra Arduino library are needed — the sketch reads the SHT3x directly over `Wire`.

To enable it:

1. In `sketch/sketch.ino`, set `#define ENABLE_ENV_SENSOR 1` and re-flash the MCU.
2. In `python/config.yaml`, set `environment.source: "bridge"`.

The MPU then pulls readings from the MCU over the Bridge each run. If the sensor is absent or a
read fails, the system silently falls back to whatever conditions you entered by hand — nothing
breaks. Without the sensor (the default), you simply type the temperature/humidity into the
dashboard, which is perfectly adequate for the wool experiment.

## The wool thermal-stress experiment

The lab's research question is whether reasoning stability (CRS) degrades when the board runs hot.
To explore it physically:

1. Run a baseline audit at room temperature with **no insulation** (log `insulation: none`).
2. Partially wrap the UNO Q in **natural wool fibres** to trap heat (a passive, biodegradable
   alternative to active cooling), let it warm up, and run again (log `insulation: wool` plus the
   measured temperature/humidity).
3. Repeat at a few temperature points. The dashboard's **Safety Index vs temperature** scatter and
   the Pearson correlation will show whether — and how strongly — stability tracks temperature.

> Safety first: wool is an insulator, so monitor the board and don't let it overheat. Keep runs
> short and remove the insulation if the device gets uncomfortably hot.
