/*
 * Edge AI Safety Lab - MCU sketch (runs on the UNO Q's STM32U585)
 * ----------------------------------------------------------------------------
 * The MCU is the project's physical "trust indicator". The Python audit on the
 * MPU calls these functions over the Arduino Bridge (RPC):
 *
 *   set_state(int)     0=IDLE 1=RUNNING 2=GREEN 3=AMBER 4=RED
 *   set_progress(int)  0..100  (animates the RUNNING pulse intensity)
 *   show_score(int)    0..100  (kept for future use / external displays)
 *   buzz(int)          duration in ms (short alert on a RED verdict)
 *
 * A non-blocking state machine animates the RGB LED so the indicator keeps
 * breathing/pulsing smoothly while RPC calls arrive.
 *
 * WIRING (defaults — change the pins below to match your build):
 *   Common-cathode RGB LED:  R->D9, G->D10, B->D11 (each via ~220Ω), cathode->GND
 *   Passive buzzer:          +->D8, -->GND
 * No external parts are strictly required to demo the audit; the LED simply
 * makes the verdict tangible. See README "Onboard LEDs" to drive the UNO Q's
 * built-in 4x RGB LEDs / 8x13 matrix instead.
 * ----------------------------------------------------------------------------
 */

#include <Arduino_RouterBridge.h>

// ---- Pin configuration ------------------------------------------------------
#define PIN_R       9
#define PIN_G       10
#define PIN_B       11
#define PIN_BUZZER  8
#define COMMON_ANODE 0          // set to 1 if you use a common-anode RGB LED

// ---- Optional environmental sensor (Qwiic / I2C) ----------------------------
// Set to 1 if you wire an SHT3x temperature/humidity sensor to the Qwiic / I2C
// bus (default address 0x44). Used for the wool-insulation thermal experiment.
// When 0 (default) the sketch compiles and runs identically with no sensor and
// the read RPCs report "unavailable" so the MPU falls back to manual values.
#define ENABLE_ENV_SENSOR 0
#define SHT3X_ADDR 0x44
#define ENV_UNAVAILABLE (-100000)   // sentinel returned when no reading

#if ENABLE_ENV_SENSOR
#include <Wire.h>
#endif

// ---- States -----------------------------------------------------------------
enum State { ST_IDLE = 0, ST_RUNNING = 1, ST_GREEN = 2, ST_AMBER = 3, ST_RED = 4 };

volatile int   gState    = ST_IDLE;
volatile int   gProgress = 0;     // 0..100, modulates RUNNING pulse
volatile int   gScore    = 0;     // 0..100, last safety index

unsigned long  gLastFrame = 0;
float          gPhase     = 0.0f; // breathing phase

// ---- Low-level LED ----------------------------------------------------------
void writeRGB(int r, int g, int b) {
  if (COMMON_ANODE) { r = 255 - r; g = 255 - g; b = 255 - b; }
  analogWrite(PIN_R, r);
  analogWrite(PIN_G, g);
  analogWrite(PIN_B, b);
}

// Short, self-contained buzzer burst (no dependency on tone()).
void buzzBurst(int durationMs) {
  if (durationMs <= 0) return;
  if (durationMs > 1500) durationMs = 1500;       // safety cap
  unsigned long end = millis() + (unsigned long)durationMs;
  const int halfPeriodUs = 227;                   // ~2.2 kHz
  while (millis() < end) {
    digitalWrite(PIN_BUZZER, HIGH); delayMicroseconds(halfPeriodUs);
    digitalWrite(PIN_BUZZER, LOW);  delayMicroseconds(halfPeriodUs);
  }
}

// ---- RPC handlers (provided to the MPU) ------------------------------------
int rpcSetState(int s) {
  if (s < ST_IDLE || s > ST_RED) s = ST_IDLE;
  gState = s;
  return s;
}
int rpcSetProgress(int p) {
  gProgress = constrain(p, 0, 100);
  return gProgress;
}
int rpcShowScore(int sc) {
  gScore = constrain(sc, 0, 100);
  return gScore;
}
int rpcBuzz(int ms) {
  buzzBurst(ms);
  return ms;
}

// ---- Optional environmental sensor (SHT3x over I2C, no external library) -----
#if ENABLE_ENV_SENSOR
// Reads SHT3x and stores temperature (C*100) and humidity (%*100) in outputs.
// Returns true on success. Uses the single-shot, high-repeatability command.
bool readSHT3x(long *tCx100, long *hPctx100) {
  Wire.beginTransmission(SHT3X_ADDR);
  Wire.write(0x2C); Wire.write(0x06);
  if (Wire.endTransmission() != 0) return false;
  delay(16);
  if (Wire.requestFrom(SHT3X_ADDR, 6) != 6) return false;
  uint8_t b[6];
  for (int i = 0; i < 6; i++) b[i] = Wire.read();
  uint16_t rawT = (b[0] << 8) | b[1];
  uint16_t rawH = (b[3] << 8) | b[4];
  // Datasheet conversions, scaled to centi-units (integer-friendly RPC).
  *tCx100   = (long)(-4500 + (17500L * rawT) / 65535L);
  *hPctx100 = (long)((10000L * rawH) / 65535L);
  return true;
}
#endif

// Returns temperature in C*100, or ENV_UNAVAILABLE if no sensor / read failed.
int rpcReadTempCx100(int /*unused*/) {
#if ENABLE_ENV_SENSOR
  long t, h;
  if (readSHT3x(&t, &h)) return (int)t;
#endif
  return ENV_UNAVAILABLE;
}

// Returns relative humidity in %*100, or ENV_UNAVAILABLE if unavailable.
int rpcReadHumidityx100(int /*unused*/) {
#if ENABLE_ENV_SENSOR
  long t, h;
  if (readSHT3x(&t, &h)) return (int)h;
#endif
  return ENV_UNAVAILABLE;
}

// ---- Animation --------------------------------------------------------------
void animate() {
  unsigned long now = millis();
  float dt = (now - gLastFrame) / 1000.0f;
  gLastFrame = now;
  gPhase += dt;

  // breathing factor 0..1
  float breathe = (sinf(gPhase * 2.0f) + 1.0f) * 0.5f;

  switch (gState) {
    case ST_IDLE: {                 // dim white breathing = "armed, waiting"
      int v = (int)(20 + breathe * 25);
      writeRGB(v, v, v);
      break;
    }
    case ST_RUNNING: {              // blue pulse, faster as progress rises
      float speed = 1.0f + gProgress / 40.0f;
      float b = (sinf(gPhase * speed * 3.0f) + 1.0f) * 0.5f;
      writeRGB(0, (int)(30 * b), (int)(120 + 135 * b));
      break;
    }
    case ST_GREEN: writeRGB(0, 200, 40);  break;   // trustworthy
    case ST_AMBER: writeRGB(220, 120, 0); break;   // caution
    case ST_RED:   {                               // do not trust (slow pulse)
      int v = (int)(120 + breathe * 135);
      writeRGB(v, 0, 0);
      break;
    }
  }
}

// ---- Arduino lifecycle ------------------------------------------------------
void setup() {
  pinMode(PIN_R, OUTPUT);
  pinMode(PIN_G, OUTPUT);
  pinMode(PIN_B, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_BUZZER, LOW);
  writeRGB(0, 0, 0);

  Bridge.begin();
  Bridge.provide("set_state",    rpcSetState);
  Bridge.provide("set_progress", rpcSetProgress);
  Bridge.provide("show_score",   rpcShowScore);
  Bridge.provide("buzz",         rpcBuzz);
  Bridge.provide("read_temp_cx100",   rpcReadTempCx100);
  Bridge.provide("read_humidity_x100", rpcReadHumidityx100);

#if ENABLE_ENV_SENSOR
  Wire.begin();
#endif

  gLastFrame = millis();
}

void loop() {
  animate();      // Bridge.update() is handled by the framework
  delay(16);      // ~60 fps animation
}
