# ============================================================
# B.A.N.A.N.A sketch builder
#
# Every animation below is a complete, working Arduino sketch
# stored as text. Anything that changes from user to user is
# written as a blank like @NUM_LEDS@, and the Python fills the
# blanks in with code.replace().
# ============================================================

import random


# ===========================================================
# shared code
# ============================================================

RUN_MODE_NAMES = """#define RUN_LOOP 0
#define RUN_HOLD 1
#define RUN_LIMIT_SWITCH 2
#define RUN_PUSHBUTTON 3"""


LED_HELPERS = """// ---------- Color helpers ----------
uint8_t redOf(uint32_t color) {
  return (uint8_t)(color >> 16);
}

uint8_t greenOf(uint32_t color) {
  return (uint8_t)(color >> 8);
}

uint8_t blueOf(uint32_t color) {
  return (uint8_t)color;
}

// ---------- LED memory ----------
// The true color of every LED is kept here, so brightness can go
// down and back up without losing any color detail.
uint8_t trueRed[NUM_LEDS];
uint8_t trueGreen[NUM_LEDS];
uint8_t trueBlue[NUM_LEDS];
int brightness = BRIGHTNESS;

uint8_t dimmedValue(uint8_t value) {
  return ((unsigned int)value * (brightness + 1)) / 256;
}

void setLed(int i, uint32_t color) {
  if (i < 0 || i >= NUM_LEDS) return;
  trueRed[i] = redOf(color);
  trueGreen[i] = greenOf(color);
  trueBlue[i] = blueOf(color);
  strip.setPixelColor(i, dimmedValue(trueRed[i]), dimmedValue(trueGreen[i]), dimmedValue(trueBlue[i]));
}

uint32_t getLed(int i) {
  if (i < 0 || i >= NUM_LEDS) return 0;
  return strip.Color(trueRed[i], trueGreen[i], trueBlue[i]);
}

void clearLeds() {
  for (int i = 0; i < NUM_LEDS; i++) setLed(i, 0);
}

void redrawAll() {
  for (int i = 0; i < NUM_LEDS; i++) setLed(i, getLed(i));
  strip.show();
}"""


KNOB_HELPERS = """// ---------- Brightness knob (optional) ----------
// Wire a potentiometer: outer pins to 5V and GND, middle pin to KNOB_PIN.
// Turning it raises or lowers brightness from the starting BRIGHTNESS.
// With nothing wired, the pin reads a steady value and nothing changes.
int knobAnchor = -1;

void checkKnob() {
  int reading = analogRead(KNOB_PIN);
  if (knobAnchor == -1) {
    knobAnchor = reading;
    return;
  }
  int difference = reading - knobAnchor;
  if (difference > -8 && difference < 8) return;
  int newBrightness = brightness + difference / 4;
  if (newBrightness > 255) newBrightness = 255;
  if (newBrightness < 1) newBrightness = 1;
  knobAnchor = reading;
  if (newBrightness != brightness) {
    brightness = newBrightness;
    redrawAll();
  }
}"""


FADE_HELPERS = """// ---------- Fade helpers ----------
uint32_t stepToward(uint32_t current, uint32_t target, int stepsLeft) {
  int r = redOf(current) + (redOf(target) - redOf(current)) / stepsLeft;
  int g = greenOf(current) + (greenOf(target) - greenOf(current)) / stepsLeft;
  int b = blueOf(current) + (blueOf(target) - blueOf(current)) / stepsLeft;
  return strip.Color(r, g, b);
}

int fadeFrameCount() {
  int frames = FADE_MS / 15;
  if (frames < 4) frames = 4;
  if (frames > 40) frames = 40;
  return frames;
}

unsigned long fadeFrameDelay(int frames) {
  unsigned long frameDelay = FADE_MS / frames;
  if (frameDelay == 0) frameDelay = 1;
  return frameDelay;
}

void fadeRange(int first, int count, uint32_t target) {
  if (FADE_MS == 0) {
    for (int i = first; i < first + count; i++) setLed(i, target);
    strip.show();
    return;
  }
  int frames = fadeFrameCount();
  unsigned long frameDelay = fadeFrameDelay(frames);
  for (int f = 0; f < frames; f++) {
    for (int i = first; i < first + count; i++) {
      setLed(i, stepToward(getLed(i), target, frames - f));
    }
    strip.show();
    delay(frameDelay);
  }
  for (int i = first; i < first + count; i++) setLed(i, target);
  strip.show();
}

void fadeAll(uint32_t target) {
  fadeRange(0, NUM_LEDS, target);
}"""


RUN_MODE_CODE = """  // ---------- Run mode: start, stop or keep going ----------
  if (RUN_MODE == RUN_LIMIT_SWITCH) {
    if (digitalRead(INPUT_PIN) == HIGH) {
      if (running) fadeAll(0);
      running = false;
      return;
    }
    if (!running) startAnimation();
  } else if (RUN_MODE == RUN_PUSHBUTTON) {
    static bool lastState = HIGH;
    bool currentState = digitalRead(INPUT_PIN);
    if (lastState == HIGH && currentState == LOW) startAnimation();
    lastState = currentState;
    if (!running) return;
  } else {
    if (!running) startAnimation();
  }"""


# ===========================================================
# Chunk sketch: lights the strip one chunk at a time
# ============================================================

CHUNK_SKETCH = """// B.A.N.A.N.A: Chunk animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define NUM_CHUNKS @NUM_CHUNKS@
@RUN_MODE_NAMES@
const int RUN_MODE = @RUN_MODE@;
const unsigned long PRE_DELAY_MS = @PRE_DELAY_MS@;
const unsigned long POST_HOLD_MS = @POST_HOLD_MS@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;

const int chunkStarts[NUM_CHUNKS] = {@CHUNK_STARTS@};
const int chunkLengths[NUM_CHUNKS] = {@CHUNK_LENGTHS@};
const unsigned long chunkDelays[NUM_CHUNKS - 1] = {@CHUNK_DELAYS@};
const uint32_t chunkColors[NUM_CHUNKS] = {@CHUNK_COLORS@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ----------Animation state ----------
bool running = false;
unsigned long lastStep = 0;
int currentChunk = -1;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ---------- Start the animation ---------
void startAnimation() {
  fadeAll(0);
  currentChunk = -1;
  lastStep = millis();
  running = true;
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  strip.show();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

@RUN_MODE_CODE@

  // ---------- one at a time ----------
  if (currentChunk == -1) {
    if (now - lastStep >= PRE_DELAY_MS) {
      currentChunk = 0;
      lastStep = now;
    }
  } else if (currentChunk < NUM_CHUNKS) {
    if (currentChunk == 0 || now - lastStep >= chunkDelays[currentChunk - 1]) {
      fadeRange(chunkStarts[currentChunk], chunkLengths[currentChunk], chunkColors[currentChunk]);
      lastStep = now;
      currentChunk++;
    }
  } else {
    if (RUN_MODE == RUN_LOOP && now - lastStep >= POST_HOLD_MS) startAnimation();
  }
}
"""


# ===========================================================
# Smooth fills or chases
# ============================================================

SMOOTH_SKETCH = """// B.A.N.A.N.A: Smooth animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define STEPS @STEPS@
@RUN_MODE_NAMES@
const int RUN_MODE = @RUN_MODE@;
const unsigned long PRE_DELAY_MS = @PRE_DELAY_MS@;
const unsigned long POST_HOLD_MS = @POST_HOLD_MS@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const bool CHASE = @CHASE@;
const int CHASE_GROUP = @CHASE_GROUP@;
const int CHASE_STEPS = @CHASE_STEPS@;

const uint32_t pixelColors[NUM_LEDS] PROGMEM = {
  @PIXEL_COLORS@
};
const unsigned long stepDelay[STEPS] PROGMEM = {@STEP_DELAYS@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Animation state ----------
bool running = false;
unsigned long lastMs = 0;
int stepIdx = -1;
int head = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ---------- Start (or restart) the animation ----------
void startAnimation() {
  fadeAll(0);
  running = true;
  lastMs = millis();
  stepIdx = -1;
  head = 0;
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  strip.show();
  clearLeds();
  strip.show();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

@RUN_MODE_CODE@

  // ---------- Wait for the pre-light delay ----------
  if (stepIdx == -1) {
    if (now - lastMs >= PRE_DELAY_MS) {
      stepIdx = 0;
      lastMs = now;
    }
    return;
  }

  // ---------- Finished: loop again, or hold ----------
  if (stepIdx >= STEPS) {
    if (RUN_MODE == RUN_LOOP && now - lastMs >= POST_HOLD_MS) startAnimation();
    if (RUN_MODE == RUN_LIMIT_SWITCH && CHASE) startAnimation();
    return;
  }

  // ---------- Next step ----------
  if (now - lastMs < pgm_read_dword(&stepDelay[stepIdx])) return;
  lastMs = now;

  if (!CHASE) {
    if (head < NUM_LEDS) {
      fadeRange(head, 1, pgm_read_dword(&pixelColors[head]));
      head++;
    }
  } else {
    int onIdx = head + CHASE_GROUP - 1;
    int offIdx = head - 1;
    if (onIdx >= 0 && onIdx < NUM_LEDS) fadeRange(onIdx, 1, pgm_read_dword(&pixelColors[onIdx]));
    if (offIdx >= 0 && offIdx < NUM_LEDS) fadeRange(offIdx, 1, 0);
    head++;
    if (head > CHASE_STEPS) head = CHASE_STEPS;
  }
  stepIdx++;
}
"""


# ============================================================
# Blink sketch
# ============================================================

BLINK_SKETCH = """// B.A.N.A.N.A: Blink animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define NUM_SECTIONS @NUM_SECTIONS@
@RUN_MODE_NAMES@
#define ORDER_TOGETHER 0
#define ORDER_SEQUENCE 1
#define ORDER_RANDOM 2
#define ORDER_CUSTOM 3
const int RUN_MODE = @RUN_MODE@;
const int BLINK_ORDER = @BLINK_ORDER@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const bool PER_SECTION_TIMING = @PER_SECTION_TIMING@;
const unsigned long uniformOnMs = @UNIFORM_ON_MS@;
const unsigned long uniformOffMs = @UNIFORM_OFF_MS@;

const int sectionStarts[NUM_SECTIONS] = {@SECTION_STARTS@};
const int sectionLengths[NUM_SECTIONS] = {@SECTION_LENGTHS@};
const uint32_t sectionColors[NUM_SECTIONS] = {@SECTION_COLORS@};
const unsigned long onMsBySection[NUM_SECTIONS] = {@ON_MS_BY_SECTION@};
const unsigned long offMsBySection[NUM_SECTIONS] = {@OFF_MS_BY_SECTION@};
const int customOrderLen = @CUSTOM_ORDER_LENGTH@;
const int customOrder[customOrderLen] = {@CUSTOM_ORDER@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Animation state ----------
bool running = false;
unsigned long lastStep = 0;
int idx = 0;
bool onPhase = false;
int curSection = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ---------- Fade every section to its own color at once ----------
void fadeSectionsOn() {
  int frames = 1;
  unsigned long frameDelay = 0;
  if (FADE_MS > 0) {
    frames = fadeFrameCount();
    frameDelay = fadeFrameDelay(frames);
  }
  for (int f = 0; f < frames; f++) {
    for (int s = 0; s < NUM_SECTIONS; s++) {
      for (int i = sectionStarts[s]; i < sectionStarts[s] + sectionLengths[s]; i++) {
        setLed(i, stepToward(getLed(i), sectionColors[s], frames - f));
      }
    }
    strip.show();
    if (frameDelay > 0) delay(frameDelay);
  }
}

// ---------- Choose which section blinks next ----------
int pickSection() {
  if (BLINK_ORDER == ORDER_RANDOM) return random(NUM_SECTIONS);
  if (BLINK_ORDER == ORDER_CUSTOM) {
    int s = customOrder[idx % customOrderLen];
    if (s < 0) s = 0;
    if (s >= NUM_SECTIONS) s = NUM_SECTIONS - 1;
    return s;
  }
  return idx % NUM_SECTIONS;
}

// ---------- Startthe animation ----------
void startAnimation() {
  running = true;
  idx = 0;
  onPhase = false;
  lastStep = millis();
  curSection = pickSection();
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  strip.show();
  randomSeed(analogRead(0));
  clearLeds();
  strip.show();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

@RUN_MODE_CODE@

  unsigned long onMs = uniformOnMs;
  unsigned long offMs = uniformOffMs;

  // ---------- Together ----------
  if (BLINK_ORDER == ORDER_TOGETHER) {
    if (!onPhase) {
      if (now - lastStep >= offMs) {
        onPhase = true;
        lastStep = now;
        fadeSectionsOn();
      }
    } else {
      if (now - lastStep >= onMs) {
        onPhase = false;
        lastStep = now;
        fadeAll(0);
      }
    }
    return;
  }

  // ---------- One at a time ----------
  if (PER_SECTION_TIMING) {
    onMs = onMsBySection[curSection];
    offMs = offMsBySection[curSection];
  }
  int first = sectionStarts[curSection];
  int count = sectionLengths[curSection];
  if (!onPhase) {
    if (now - lastStep >= offMs) {
      onPhase = true;
      lastStep = now;
      fadeRange(first, count, sectionColors[curSection]);
    }
  } else {
    if (now - lastStep >= onMs) {
      onPhase = false;
      lastStep = now;
      fadeRange(first, count, 0);
      idx++;
      curSection = pickSection();
    }
  }
}
"""


# ============================================================
# Random sketch
# ============================================================

RANDOM_SKETCH = """// B.A.N.A.N.A: Random animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define MAX_SIMUL @MAX_SIMUL@
#define SUBSET_N @SUBSET_COUNT@
@RUN_MODE_NAMES@
#define COLOR_SOLID 0
#define COLOR_SUBSET 1
#define COLOR_RANDOM 2
const int RUN_MODE = @RUN_MODE@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const int CHUNK_SIZE = @CHUNK_SIZE@;
const bool RANDOM_PLACEMENT = @RANDOM_PLACEMENT@;
const unsigned long BASE_ON_MS = @BASE_ON_MS@;
const unsigned long BASE_OFF_MS = @BASE_OFF_MS@;
const unsigned long FREQ_RAND_MS = @FREQ_RAND_MS@;
const unsigned long JITTER_MS = @JITTER_MS@;
const int COLOR_MODE = @COLOR_MODE@;
const bool CONSISTENT_PLACEMENT = @CONSISTENT_PLACEMENT@;
const uint32_t SOLID_COLOR = @SOLID_COLOR@;
const uint32_t SUBSET_COLORS[SUBSET_N] = {@SUBSET_COLORS@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Animation state: one "slot" per chunk that can be lit ----------
bool running = false;
bool slotOn[MAX_SIMUL];
unsigned long slotNextMs[MAX_SIMUL];
int slotStart[MAX_SIMUL];
int slotLength[MAX_SIMUL];
uint32_t slotColor[MAX_SIMUL];
int pickedStart = 0;
int pickedLength = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ---------- Random helpers ----------
unsigned long randomNudge(unsigned long value, unsigned long amount) {
  if (amount == 0) return value;
  long change = random(amount + 1);
  if (random(2) == 0) change = -change;
  long result = (long)value + change;
  if (result < 0) result = 0;
  return result;
}

uint32_t randomConstrainedColor() {
  int total = random(80, 181);
  int a = random(0, total + 1);
  int b = random(0, (total - a) + 1);
  int c = total - a - b;
  int order = random(0, 6);
  if (order == 0) return strip.Color(a, b, c);
  if (order == 1) return strip.Color(a, c, b);
  if (order == 2) return strip.Color(b, a, c);
  if (order == 3) return strip.Color(b, c, a);
  if (order == 4) return strip.Color(c, a, b);
  return strip.Color(c, b, a);
}

// ---------- Choose where a chunk goes ----------
void pickRandomChunk() {
  pickedLength = CHUNK_SIZE;
  if (pickedLength > NUM_LEDS) pickedLength = NUM_LEDS;
  if (!RANDOM_PLACEMENT) {
    int chunkCount = (NUM_LEDS + pickedLength - 1) / pickedLength;
    pickedStart = random(chunkCount) * pickedLength;
    if (pickedStart + pickedLength > NUM_LEDS) pickedLength = NUM_LEDS - pickedStart;
    return;
  }
  pickedStart = random(NUM_LEDS);
  if (pickedStart + pickedLength > NUM_LEDS) pickedStart = NUM_LEDS - pickedLength;
  if (pickedStart < 0) pickedStart = 0;
}

bool overlaps(int startA, int lengthA, int startB, int lengthB) {
  if (startA + lengthA - 1 < startB) return false;
  if (startB + lengthB - 1 < startA) return false;
  return true;
}

void placeSlot(int k) {
  bool placed = false;
  for (int attempt = 0; attempt < 16; attempt++) {
    pickRandomChunk();
    bool clear = true;
    for (int i = 0; i < MAX_SIMUL; i++) {
      if (i != k && slotOn[i] && overlaps(pickedStart, pickedLength, slotStart[i], slotLength[i])) clear = false;
    }
    if (clear) {
      placed = true;
      break;
    }
  }
  if (!placed) pickRandomChunk();
  slotStart[k] = pickedStart;
  slotLength[k] = pickedLength;
}

// ---------- Draw every lit slot ----------
void drawSlots() {
  clearLeds();
  for (int s = 0; s < MAX_SIMUL; s++) {
    if (!slotOn[s]) continue;
    for (int i = slotStart[s]; i < slotStart[s] + slotLength[s]; i++) {
      if (COLOR_MODE == COLOR_RANDOM) {
        setLed(i, slotColor[s]);
      } else if (COLOR_MODE == COLOR_SUBSET && !CONSISTENT_PLACEMENT) {
        setLed(i, slotColor[s]);
      } else if (COLOR_MODE == COLOR_SUBSET) {
        long band = (long)i * SUBSET_N / NUM_LEDS;
        if (band >= SUBSET_N) band = SUBSET_N - 1;
        setLed(i, SUBSET_COLORS[band]);
      } else {
        setLed(i, SOLID_COLOR);
      }
    }
  }
  strip.show();
}

// ---------- Start  ----------
void resetSlots() {
  for (int i = 0; i < MAX_SIMUL; i++) {
    slotOn[i] = false;
    slotNextMs[i] = millis();
    slotStart[i] = 0;
    slotLength[i] = 0;
    slotColor[i] = SOLID_COLOR;
    placeSlot(i);
  }
}

void startAnimation() {
  running = true;
  resetSlots();
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  strip.show();
  randomSeed(analogRead(0));
  fadeAll(0);
  resetSlots();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

@RUN_MODE_CODE@

  // ---------- slot on or off ----------
  bool changed = false;
  for (int s = 0; s < MAX_SIMUL; s++) {
    if ((long)(now - slotNextMs[s]) < 0) continue;
    changed = true;
    if (!slotOn[s]) {
      slotOn[s] = true;
      if (COLOR_MODE == COLOR_RANDOM) slotColor[s] = randomConstrainedColor();
      if (COLOR_MODE == COLOR_SUBSET && !CONSISTENT_PLACEMENT) slotColor[s] = SUBSET_COLORS[random(SUBSET_N)];
      unsigned long t = randomNudge(BASE_ON_MS, FREQ_RAND_MS);
      t = randomNudge(t, JITTER_MS);
      slotNextMs[s] = now + t;
    } else {
      slotOn[s] = false;
      unsigned long t = randomNudge(BASE_OFF_MS, FREQ_RAND_MS);
      t = randomNudge(t, JITTER_MS);
      slotNextMs[s] = now + t;
      placeSlot(s);
    }
  }
  if (changed) drawSlots();
}
"""


# ============================================================
# Color Sequence sketch
# ============================================================

COLOR_SEQUENCE_SKETCH = """// B.A.N.A.N.A: Color Sequence animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define STEPS @STEPS@
@RUN_MODE_NAMES@
const int RUN_MODE = @RUN_MODE@;
const unsigned long PRE_DELAY_MS = @PRE_DELAY_MS@;
const unsigned long POST_HOLD_MS = @POST_HOLD_MS@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const bool CS_LOOP = @CS_LOOP@;

const uint32_t stepColors[STEPS] PROGMEM = {@STEP_COLORS@};
const unsigned long stepDur[STEPS] PROGMEM = {@STEP_DURATIONS@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Animation state ----------
bool running = false;
unsigned long lastMs = 0;
int idx = -1;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ---------- Start  ----------
void startAnimation() {
  fadeAll(0);
  running = true;
  lastMs = millis();
  idx = -1;
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  strip.show();
  clearLeds();
  strip.show();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

@RUN_MODE_CODE@

  // ---------- Wait for the prelight delay then show first color ----------
  if (idx == -1) {
    if (now - lastMs >= PRE_DELAY_MS) {
      idx = 0;
      lastMs = now;
      fadeAll(pgm_read_dword(&stepColors[0]));
    }
    return;
  }

  // ---------- Finished ----------
  if (idx >= STEPS) {
    if (RUN_MODE == RUN_LOOP && now - lastMs >= POST_HOLD_MS) startAnimation();
    return;
  }

  // ---------- Next color ----------
  if (now - lastMs < pgm_read_dword(&stepDur[idx])) return;
  lastMs = now;
  idx++;
  if (idx >= STEPS) {
    if (RUN_MODE == RUN_LOOP || !CS_LOOP) return;
    idx = 0;
  }
  fadeAll(pgm_read_dword(&stepColors[idx]));
}
"""


# ============================================================
# Ticker sketch
# ============================================================

TICKER_SKETCH = """// B.A.N.A.N.A: Ticker animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
#define CHUNK_SIZE @CHUNK_SIZE@
#define NUM_COLORS @NUM_COLORS@
#define PATTERN_LEN ((long)CHUNK_SIZE * NUM_COLORS)
@RUN_MODE_NAMES@
const int RUN_MODE = @RUN_MODE@;
const unsigned long FADE_MS = @FADE_MS@;
const unsigned long FADE_DIVISOR = @FADE_DIVISOR@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const bool SCROLL = @SCROLL@;
const bool SCROLL_REVERSE = @SCROLL_REVERSE@;
const unsigned long STEP_MS = @STEP_MS@;
const long STEP_LEDS = @STEP_LEDS@;

const uint32_t COLORS[NUM_COLORS] = {@COLORS@};
const unsigned long ON_MS[NUM_COLORS] = {@ON_MS@};
const unsigned long OFF_MS[NUM_COLORS] = {@OFF_MS@};
const unsigned long PHASE_MS[NUM_COLORS] = {@PHASE_MS@};

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Animation state ----------
uint8_t level[NUM_COLORS];
long lastOffset = -1;
bool running = false;
bool stopping = false;
unsigned long startMs = 0;
unsigned long stopMs = 0;

@LED_HELPERS@

@KNOB_HELPERS@

// ---------- How bright ----------
uint8_t colorLevel(int c, unsigned long elapsed) {
  unsigned long period = ON_MS[c] + OFF_MS[c];
  if (period == 0 || ON_MS[c] == 0) return 0;
  if (OFF_MS[c] == 0) return 255;
  unsigned long pos = (elapsed + period - (PHASE_MS[c] % period)) % period;
  if (FADE_MS == 0) {
    if (pos < ON_MS[c]) return 255;
    return 0;
  }
  if (pos < ON_MS[c]) {
    if (pos >= FADE_MS) return 255;
    return (pos * 255UL) / FADE_DIVISOR;
  }
  unsigned long peak = 255;
  if (ON_MS[c] < FADE_MS) peak = (ON_MS[c] * 255UL) / FADE_DIVISOR;
  unsigned long d = pos - ON_MS[c];
  if (d >= FADE_MS) return 0;
  return peak - (peak * d) / FADE_DIVISOR;
}

uint32_t atLevel(uint32_t color, uint8_t amount) {
  if (amount == 255) return color;
  if (amount == 0) return 0;
  unsigned long r = (unsigned long)redOf(color) * amount / 255;
  unsigned long g = (unsigned long)greenOf(color) * amount / 255;
  unsigned long b = (unsigned long)blueOf(color) * amount / 255;
  return strip.Color(r, g, b);
}

// ---------- Draw the strip on change ----------
void drawTicker(unsigned long elapsed, uint8_t master) {
  bool changed = false;
  for (int c = 0; c < NUM_COLORS; c++) {
    uint8_t l = ((uint16_t)colorLevel(c, elapsed) * master) / 255;
    if (l != level[c]) {
      level[c] = l;
      changed = true;
    }
  }
  long offset = 0;
  if (SCROLL) offset = ((elapsed / STEP_MS) % PATTERN_LEN) * STEP_LEDS % PATTERN_LEN;
  if (offset != lastOffset) {
    lastOffset = offset;
    changed = true;
  }
  if (!changed) return;
  for (int i = 0; i < NUM_LEDS; i++) {
    long p = (long)i - offset;
    if (SCROLL_REVERSE) p = (long)i + offset;
    p = p % PATTERN_LEN;
    if (p < 0) p = p + PATTERN_LEN;
    int c = p / CHUNK_SIZE;
    setLed(i, atLevel(COLORS[c], level[c]));
  }
  strip.show();
}

// ---------- Start and stop ----------
void startTicker(unsigned long now) {
  running = true;
  stopping = false;
  startMs = now;
  lastOffset = -1;
}

void stopTicker(unsigned long now) {
  if (!running || stopping) return;
  stopping = true;
  stopMs = now;
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  clearLeds();
  strip.show();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

  // ---------- Run mode ----------
  if (RUN_MODE == RUN_LIMIT_SWITCH) {
    if (digitalRead(INPUT_PIN) == LOW) {
      if (!running || stopping) startTicker(now);
    } else {
      stopTicker(now);
    }
  } else if (RUN_MODE == RUN_PUSHBUTTON) {
    static int lastRaw = HIGH;
    static int stable = HIGH;
    static unsigned long lastChange = 0;
    int raw = digitalRead(INPUT_PIN);
    if (raw != lastRaw) {
      lastRaw = raw;
      lastChange = now;
    }
    if (now - lastChange >= 30 && raw != stable) {
      stable = raw;
      if (stable == LOW) {
        if (running && !stopping) stopTicker(now);
        else startTicker(now);
      }
    }
  } else {
    if (!running) startTicker(now);
  }
  if (!running) return;

  // ---------- Fade after stopping ----------
  uint8_t master = 255;
  if (stopping) {
    unsigned long d = now - stopMs;
    if (d >= FADE_MS) {
      running = false;
      stopping = false;
      for (int c = 0; c < NUM_COLORS; c++) level[c] = 0;
      clearLeds();
      strip.show();
      return;
    }
    master = 255UL - (d * 255UL) / FADE_DIVISOR;
  }
  drawTicker(now - startMs, master);
}
"""


# ============================================================
# Lightning sketch
# ============================================================

LIGHTNING_SKETCH = """// B.A.N.A.N.A: Lightning animation
#include <Adafruit_NeoPixel.h>

// ---------- Settings ----------
#define LED_PIN @LED_PIN@
#define NUM_LEDS @NUM_LEDS@
#define INPUT_PIN @INPUT_PIN@
#define KNOB_PIN A1
@RUN_MODE_NAMES@
#define AREA_WHOLE_STRIP 0
#define AREA_RANDOM_SECTION 1
#define AREA_TRAVELING_BOLT 2
#define BOLT_FORWARD 0
#define BOLT_REVERSE 1
#define BOLT_RANDOM 2
const int RUN_MODE = @RUN_MODE@;
const unsigned long FADE_MS = @FADE_MS@;
const uint8_t BRIGHTNESS = @BRIGHTNESS@;
const int STRIKE_AREA = @STRIKE_AREA@;
const int SECTION_SIZE = @SECTION_SIZE@;
const int BOLT_LENGTH = @BOLT_LENGTH@;
const unsigned long BOLT_STEP_MS = @BOLT_STEP_MS@;
const int BOLT_DIRECTION = @BOLT_DIRECTION@;
const int MIN_FLICKERS = @MIN_FLICKERS@;
const int MAX_FLICKERS = @MAX_FLICKERS@;
const unsigned long MIN_GAP_MS = @MIN_GAP_MS@;
const unsigned long MAX_GAP_MS = @MAX_GAP_MS@;
const uint32_t FLASH_COLOR = @FLASH_COLOR@;
const uint32_t GLOW_COLOR = @GLOW_COLOR@;

Adafruit_NeoPixel strip(NUM_LEDS, LED_PIN, NEO_GRB + NEO_KHZ800);

// ---------- Storm state ----------
bool running = false;
unsigned long nextStrikeMs = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// ----------  helpers ----------
uint32_t atPercent(uint32_t color, int percent) {
  unsigned long r = (unsigned long)redOf(color) * percent / 100;
  unsigned long g = (unsigned long)greenOf(color) * percent / 100;
  unsigned long b = (unsigned long)blueOf(color) * percent / 100;
  return strip.Color(r, g, b);
}

void fillRange(int first, int count, uint32_t color) {
  for (int i = first; i < first + count; i++) setLed(i, color);
}

void showGlow() {
  fillRange(0, NUM_LEDS, GLOW_COLOR);
  strip.show();
}

// ---------- One strike ----------
void flickerFlash(int first, int count) {
  int flickers = random(MIN_FLICKERS, MAX_FLICKERS + 1);
  for (int f = 0; f < flickers; f++) {
    fillRange(first, count, atPercent(FLASH_COLOR, random(40, 101)));
    strip.show();
    delay(random(20, 80));
    if (f < flickers - 1) {
      fillRange(first, count, GLOW_COLOR);
      strip.show();
      delay(random(30, 150));
    }
  }
  fadeRange(first, count, GLOW_COLOR);
}

// ---------- Traveling bolt ----------
void travelingBolt() {
  bool reverse = false;
  if (BOLT_DIRECTION == BOLT_REVERSE) reverse = true;
  if (BOLT_DIRECTION == BOLT_RANDOM && random(2) == 1) reverse = true;
  uint32_t leaderColor = atPercent(FLASH_COLOR, 35);

  for (int head = 0; head < NUM_LEDS; head++) {
    fillRange(0, NUM_LEDS, GLOW_COLOR);
    for (int k = 0; k < BOLT_LENGTH; k++) {
      int i = head - k;
      if (i >= 0) {
        if (reverse) setLed(NUM_LEDS - 1 - i, leaderColor);
        else setLed(i, leaderColor);
      }
    }
    strip.show();
    delay(BOLT_STEP_MS);
  }
  flickerFlash(0, NUM_LEDS);
}

// ---------- Pick the kind of strike ----------
void strike() {
  if (STRIKE_AREA == AREA_WHOLE_STRIP) {
    flickerFlash(0, NUM_LEDS);
  } else if (STRIKE_AREA == AREA_RANDOM_SECTION) {
    int size = SECTION_SIZE;
    if (size > NUM_LEDS) size = NUM_LEDS;
    int first = random(0, NUM_LEDS - size + 1);
    flickerFlash(first, size);
  } else {
    travelingBolt();
  }
}

void scheduleNextStrike() {
  nextStrikeMs = millis() + random(MIN_GAP_MS, MAX_GAP_MS + 1);
}

void setup() {
  pinMode(INPUT_PIN, INPUT_PULLUP);
  pinMode(KNOB_PIN, INPUT_PULLUP);
  strip.begin();
  randomSeed(analogRead(0));
  clearLeds();
  strip.show();
  if (RUN_MODE == RUN_PUSHBUTTON) showGlow();
}

void loop() {
  unsigned long now = millis();
  checkKnob();

  // ---------- Pushbutton: every press fires one strike ----------
  if (RUN_MODE == RUN_PUSHBUTTON) {
    static int lastRaw = HIGH;
    static int stable = HIGH;
    static unsigned long lastChange = 0;
    int raw = digitalRead(INPUT_PIN);
    if (raw != lastRaw) {
      lastRaw = raw;
      lastChange = now;
    }
    if (now - lastChange >= 30 && raw != stable) {
      stable = raw;
      if (stable == LOW) strike();
    }
    return;
  }

  // ---------- Limit switch ----------
  if (RUN_MODE == RUN_LIMIT_SWITCH) {
    if (digitalRead(INPUT_PIN) == HIGH) {
      if (running) fadeAll(0);
      running = false;
      return;
    }
    if (!running) {
      running = true;
      showGlow();
      strike();
      scheduleNextStrike();
    }
  } else {
    if (!running) {
      running = true;
      showGlow();
      scheduleNextStrike();
    }
  }

  // ---------- Strike when random wait is over ----------
  if ((long)(now - nextStrikeMs) >= 0) {
    strike();
    scheduleNextStrike();
  }
}
"""


# ============================================================
# Python values into Arduino text
# ===========================================================

def c_list(values, separator, ending):
    text = ""
    for i in range(len(values)):
        if i > 0:
            text = text + separator
        text = text + str(values[i]) + ending
    return text


def c_bool(value):
    if value:
        return "true"
    return "false"


def hex_color(color):
    number = color[0] * 65536 + color[1] * 256 + color[2]
    return "0x" + format(number, "06X") + "UL"


def hex_color_list(colors, separator):
    texts = []
    for color in colors:
        texts.append(hex_color(color))
    return c_list(texts, separator, "")


def limit_to_600000(values):
    limited = []
    for value in values:
        if value > 600000:
            limited.append(600000)
        else:
            limited.append(value)
    return limited


# ============================================================
# blanks every sketch shares
# ============================================================

def fill_common_blanks(code, params):
    code = code.replace("@RUN_MODE_CODE@", RUN_MODE_CODE)
    code = code.replace("@LED_HELPERS@", LED_HELPERS)
    code = code.replace("@KNOB_HELPERS@", KNOB_HELPERS)
    code = code.replace("@FADE_HELPERS@", FADE_HELPERS)
    code = code.replace("@RUN_MODE_NAMES@", RUN_MODE_NAMES)

    if params["run_mode"] == "loop":
        run_mode = "RUN_LOOP"
    elif params["run_mode"] == "hold":
        run_mode = "RUN_HOLD"
    elif params["run_mode"] == "trigger_limit":
        run_mode = "RUN_LIMIT_SWITCH"
    else:
        run_mode = "RUN_PUSHBUTTON"

    if params["ease_on"]:
        fade_ms = params["ease_ms"]
    else:
        fade_ms = 0

    code = code.replace("@LED_PIN@", str(params["data_pin"]))
    code = code.replace("@NUM_LEDS@", str(params["total_leds"]))
    code = code.replace("@INPUT_PIN@", str(params["input_pin"]))
    code = code.replace("@RUN_MODE@", run_mode)
    code = code.replace("@PRE_DELAY_MS@", str(params["pre_delay"]) + "UL")
    code = code.replace("@POST_HOLD_MS@", str(params["post_hold"]) + "UL")
    code = code.replace("@FADE_MS@", str(fade_ms) + "UL")
    code = code.replace("@BRIGHTNESS@", str(params["brightness"]))
    return code


# ============================================================
# One per animation type
# ============================================================

def gen_chunk_code(params):
    code = fill_common_blanks(CHUNK_SKETCH, params)
    code = code.replace("@NUM_CHUNKS@", str(params["num_chunks"]))
    code = code.replace("@CHUNK_STARTS@", c_list(params["chunk_starts"], ", ", ""))
    code = code.replace("@CHUNK_LENGTHS@", c_list(params["chunk_sizes"], ", ", ""))
    code = code.replace("@CHUNK_DELAYS@", c_list(params["delays"], ", ", "UL"))
    code = code.replace("@CHUNK_COLORS@", hex_color_list(params["rgb_values"], ", "))
    return code


def gen_smooth_code(params):
    chase_steps = params["total_leds"] - params["smooth_chase_group"] + 1
    if chase_steps < 1:
        chase_steps = 1

    code = fill_common_blanks(SMOOTH_SKETCH, params)
    code = code.replace("@STEPS@", str(len(params["smooth_slices"])))
    code = code.replace("@CHASE@", c_bool(params["smooth_anim_mode"] == "Chase"))
    code = code.replace("@CHASE_GROUP@", str(params["smooth_chase_group"]))
    code = code.replace("@CHASE_STEPS@", str(chase_steps))
    code = code.replace("@PIXEL_COLORS@", hex_color_list(params["pixel_colors"], ",\n  "))
    code = code.replace("@STEP_DELAYS@", c_list(params["smooth_slices"], ", ", "UL"))
    return code


def gen_blink_code(params):
    per_section_timing = params["blink_separate_timing"]
    if params["blink_mode"] == 3:
        per_section_timing = True

    code = fill_common_blanks(BLINK_SKETCH, params)
    code = code.replace("@NUM_SECTIONS@", str(params["blink_sections"]))
    code = code.replace("@BLINK_ORDER@", str(params["blink_mode"]))
    code = code.replace("@PER_SECTION_TIMING@", c_bool(per_section_timing))
    code = code.replace("@UNIFORM_ON_MS@", str(params["blink_uniform_on"]) + "UL")
    code = code.replace("@UNIFORM_OFF_MS@", str(params["blink_uniform_off"]) + "UL")
    code = code.replace("@SECTION_STARTS@", c_list(params["blink_starts"], ", ", ""))
    code = code.replace("@SECTION_LENGTHS@", c_list(params["blink_lens"], ", ", ""))
    code = code.replace("@SECTION_COLORS@", hex_color_list(params["blink_colors"], ", "))
    code = code.replace("@ON_MS_BY_SECTION@", c_list(params["blink_on_by"], ", ", "UL"))
    code = code.replace("@OFF_MS_BY_SECTION@", c_list(params["blink_off_by"], ", ", "UL"))
    code = code.replace("@CUSTOM_ORDER_LENGTH@", str(len(params["blink_custom_order"])))
    code = code.replace("@CUSTOM_ORDER@", c_list(params["blink_custom_order"], ", ", ""))
    return code


def gen_random_code(params):
    if params["rand_freq_rand"]:
        freq_rand_ms = params["rand_freq_rand_ms"]
    else:
        freq_rand_ms = 0

    if params["rand_timing_jitter"]:
        jitter_ms = params["rand_jitter_ms"]
    else:
        jitter_ms = 0

    code = fill_common_blanks(RANDOM_SKETCH, params)
    code = code.replace("@MAX_SIMUL@", str(params["rand_max_simul"]))
    code = code.replace("@SUBSET_COUNT@", str(len(params["rand_subset_rgbs"])))
    code = code.replace("@CHUNK_SIZE@", str(params["rand_chunk_size"]))
    code = code.replace("@RANDOM_PLACEMENT@", c_bool(params["rand_random_placement"]))
    code = code.replace("@BASE_ON_MS@", str(params["rand_on_ms"]) + "UL")
    code = code.replace("@BASE_OFF_MS@", str(params["rand_off_ms"]) + "UL")
    code = code.replace("@FREQ_RAND_MS@", str(freq_rand_ms) + "UL")
    code = code.replace("@JITTER_MS@", str(jitter_ms) + "UL")
    code = code.replace("@COLOR_MODE@", str(params["rand_color_mode"]))
    code = code.replace("@CONSISTENT_PLACEMENT@", c_bool(params["rand_consistent_placement"]))
    code = code.replace("@SOLID_COLOR@", hex_color(params["rand_solid_rgb"]))
    code = code.replace("@SUBSET_COLORS@", hex_color_list(params["rand_subset_rgbs"], ", "))
    return code


def gen_color_sequence_code(params):
    code = fill_common_blanks(COLOR_SEQUENCE_SKETCH, params)
    code = code.replace("@STEPS@", str(params["cs_steps"]))
    code = code.replace("@CS_LOOP@", c_bool(params["cs_loop"]))
    code = code.replace("@STEP_COLORS@", hex_color_list(params["cs_colors"], ", "))
    code = code.replace("@STEP_DURATIONS@", c_list(params["cs_durs"], ", ", "UL"))
    return code


def gen_ticker_code(params):
    if params["ease_on"]:
        fade_divisor = params["ease_ms"]
    else:
        fade_divisor = 0
    if fade_divisor == 0:
        fade_divisor = 1

    code = fill_common_blanks(TICKER_SKETCH, params)
    code = code.replace("@CHUNK_SIZE@", str(params["ticker_chunk_size"]))
    code = code.replace("@NUM_COLORS@", str(len(params["ticker_colors"])))
    code = code.replace("@FADE_DIVISOR@", str(fade_divisor) + "UL")
    code = code.replace("@SCROLL@", c_bool(params["ticker_scroll"]))
    code = code.replace("@SCROLL_REVERSE@", c_bool(params["ticker_reverse"]))
    code = code.replace("@STEP_MS@", str(params["ticker_step_ms"]) + "UL")
    code = code.replace("@STEP_LEDS@", str(params["ticker_step_leds"]) + "L")
    code = code.replace("@COLORS@", hex_color_list(params["ticker_colors"], ", "))
    code = code.replace("@ON_MS@", c_list(limit_to_600000(params["ticker_on_ms"]), ", ", "UL"))
    code = code.replace("@OFF_MS@", c_list(limit_to_600000(params["ticker_off_ms"]), ", ", "UL"))
    code = code.replace("@PHASE_MS@", c_list(limit_to_600000(params["ticker_phase_ms"]), ", ", "UL"))
    return code


def gen_lightning_code(params):
    if params["lightning_area"] == "Random section":
        area = "AREA_RANDOM_SECTION"
    elif params["lightning_area"] == "Traveling bolt":
        area = "AREA_TRAVELING_BOLT"
    else:
        area = "AREA_WHOLE_STRIP"

    if params["lightning_bolt_direction"] == "Reverse":
        direction = "BOLT_REVERSE"
    elif params["lightning_bolt_direction"] == "Random":
        direction = "BOLT_RANDOM"
    else:
        direction = "BOLT_FORWARD"

    min_flickers = params["lightning_min_flickers"]
    max_flickers = params["lightning_max_flickers"]
    if min_flickers > max_flickers:
        min_flickers = params["lightning_max_flickers"]
        max_flickers = params["lightning_min_flickers"]

    min_gap = params["lightning_min_gap_ms"]
    max_gap = params["lightning_max_gap_ms"]
    if min_gap > max_gap:
        min_gap = params["lightning_max_gap_ms"]
        max_gap = params["lightning_min_gap_ms"]

    if params["lightning_glow_on"]:
        glow_color = hex_color(params["lightning_glow_color"])
    else:
        glow_color = hex_color((0, 0, 0))

    code = fill_common_blanks(LIGHTNING_SKETCH, params)
    code = code.replace("@STRIKE_AREA@", area)
    code = code.replace("@SECTION_SIZE@", str(params["lightning_section_size"]))
    code = code.replace("@BOLT_LENGTH@", str(params["lightning_bolt_length"]))
    code = code.replace("@BOLT_STEP_MS@", str(params["lightning_bolt_step_ms"]) + "UL")
    code = code.replace("@BOLT_DIRECTION@", direction)
    code = code.replace("@MIN_FLICKERS@", str(min_flickers))
    code = code.replace("@MAX_FLICKERS@", str(max_flickers))
    code = code.replace("@MIN_GAP_MS@", str(min_gap) + "UL")
    code = code.replace("@MAX_GAP_MS@", str(max_gap) + "UL")
    code = code.replace("@FLASH_COLOR@", hex_color(params["lightning_flash_color"]))
    code = code.replace("@GLOW_COLOR@", glow_color)
    return code


# ============================================================
# Color math 
# ============================================================

def split_evenly(total, parts):
    sizes = []
    for i in range(parts):
        sizes.append(total // parts)
    sizes[parts - 1] = sizes[parts - 1] + total % parts
    return sizes


def starts_of(sizes):
    starts = []
    position = 0
    for size in sizes:
        starts.append(position)
        position = position + size
    return starts


def hsv_to_rgb(hue):
    section = int(hue * 6.0)
    rising = hue * 6.0 - section
    falling = 1.0 - rising
    if section == 0:
        red = 1.0
        green = rising
        blue = 0.0
    elif section == 1:
        red = falling
        green = 1.0
        blue = 0.0
    elif section == 2:
        red = 0.0
        green = 1.0
        blue = rising
    elif section == 3:
        red = 0.0
        green = falling
        blue = 1.0
    elif section == 4:
        red = rising
        green = 0.0
        blue = 1.0
    else:
        red = 1.0
        green = 0.0
        blue = falling
    return (int(round(red * 255)), int(round(green * 255)), int(round(blue * 255)))


def blend(a, b, t):
    return int(round(a + (b - a) * t))


def build_gradient(stops, total_leds):
    segment_count = len(stops) - 1
    lengths = split_evenly(total_leds, segment_count)
    colors = []
    for s in range(segment_count):
        start = stops[s]
        end = stops[s + 1]
        length = lengths[s]
        if length <= 1:
            colors.append(end)
        else:
            for j in range(length):
                t = j / (length - 1)
                red = blend(start[0], end[0], t)
                green = blend(start[1], end[1], t)
                blue = blend(start[2], end[2], t)
                colors.append((red, green, blue))
    return colors[:total_leds]


def build_sections(colors, total_leds):
    lengths = split_evenly(total_leds, len(colors))
    pixel_colors = []
    for i in range(len(colors)):
        for j in range(lengths[i]):
            pixel_colors.append(colors[i])
    return pixel_colors


# ============================================================
# Smooth randomizer
# ============================================================

def apply_randomizer_slices(slices, intensity):
    percent = intensity * 25
    count = len(slices)
    last = count - 1
    new_slices = []
    for value in slices:
        new_slices.append(value)

    total_change = 0
    for i in range(last):
        max_change = int(round(slices[i] * (percent / 100.0)))
        if max_change > 0:
            change = random.randint(-max_change, max_change)
            if slices[i] + change < 0:
                change = -slices[i]
            new_slices[i] = slices[i] + change
            total_change = total_change + change

    new_slices[last] = slices[last] - total_change
    if new_slices[last] < 0:
        still_needed = -new_slices[last]
        new_slices[last] = 0
        i = 0
        while still_needed > 0 and i < last:
            take = min(still_needed, new_slices[i])
            new_slices[i] = new_slices[i] - take
            still_needed = still_needed - take
            i = i + 1
    return new_slices
