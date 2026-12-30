# BANANA sketch builder
# each animation is a full working arduino sketch saved as a string.
# the @BLANKS@ get swapped out for the user's settings with replace()

import random


# bits of arduino code that sketches share

RUN_MODE_NAMES = """#define RUN_LOOP 0
#define RUN_HOLD 1
#define RUN_LIMIT_SWITCH 2
#define RUN_PUSHBUTTON 3"""


LED_HELPERS = """uint8_t redOf(uint32_t color) {
  return (uint8_t)(color >> 16);
}

uint8_t greenOf(uint32_t color) {
  return (uint8_t)(color >> 8);
}

uint8_t blueOf(uint32_t color) {
  return (uint8_t)color;
}

// The true color of every LED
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


KNOB_HELPERS = """// optional brightness knob
// Wire a potentiometer outer pins to 5V and GND, middle pin to KNOB_PIN.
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


FADE_HELPERS = """// fading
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


RUN_MODE_CODE = """  // run mode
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


# CHUNK, lights the strip one chunk at a time

CHUNK_SKETCH = """// B.A.N.A.N.A: Chunk animation
#include <Adafruit_NeoPixel.h>

// settings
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

bool running = false;
unsigned long lastStep = 0;
int currentChunk = -1;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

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

  // light the next chunk once its delay is up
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


# SMOOTH, fill or chase one LED at a time

SMOOTH_SKETCH = """// B.A.N.A.N.A: Smooth animation
#include <Adafruit_NeoPixel.h>

// settings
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

bool running = false;
unsigned long lastMs = 0;
int stepIdx = -1;
int head = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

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

  // pre-light delay
  if (stepIdx == -1) {
    if (now - lastMs >= PRE_DELAY_MS) {
      stepIdx = 0;
      lastMs = now;
    }
    return;
  }

  // done. loop again or just hold
  if (stepIdx >= STEPS) {
    if (RUN_MODE == RUN_LOOP && now - lastMs >= POST_HOLD_MS) startAnimation();
    if (RUN_MODE == RUN_LIMIT_SWITCH && CHASE) startAnimation();
    return;
  }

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


# BLINK

BLINK_SKETCH = """// B.A.N.A.N.A: Blink animation
#include <Adafruit_NeoPixel.h>

// settings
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

bool running = false;
unsigned long lastStep = 0;
int idx = 0;
bool onPhase = false;
int curSection = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

// fade all the sectionsat the same time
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

// which section next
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

  // all together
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

  // one section at a time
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


# RANDOM

RANDOM_SKETCH = """// B.A.N.A.N.A: Random animation
#include <Adafruit_NeoPixel.h>

// settings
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

// each slot is one chunk that can be lit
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

// pick where a chunk goes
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

  // flip slot whose time is up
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


# COLOR SEQUENCE sketfch

COLOR_SEQUENCE_SKETCH = """// B.A.N.A.N.A: Color Sequence animation
#include <Adafruit_NeoPixel.h>

// settings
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

bool running = false;
unsigned long lastMs = 0;
int idx = -1;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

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

  // wait out the pre-light delay, then show the first color
  if (idx == -1) {
    if (now - lastMs >= PRE_DELAY_MS) {
      idx = 0;
      lastMs = now;
      fadeAll(pgm_read_dword(&stepColors[0]));
    }
    return;
  }

  if (idx >= STEPS) {
    if (RUN_MODE == RUN_LOOP && now - lastMs >= POST_HOLD_MS) startAnimation();
    return;
  }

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


# TICKER

TICKER_SKETCH = """// B.A.N.A.N.A: Ticker animation
#include <Adafruit_NeoPixel.h>

// settings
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

uint8_t level[NUM_COLORS];
long lastOffset = -1;
bool running = false;
bool stopping = false;
unsigned long startMs = 0;
unsigned long stopMs = 0;

@LED_HELPERS@

@KNOB_HELPERS@

// how bright color should be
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

  // ticker does its own run mode (the button toggles it)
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

  // fading out after a stop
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


# LIGHTNING

LIGHTNING_SKETCH = """// B.A.N.A.N.A: Lightning animation
#include <Adafruit_NeoPixel.h>

// settings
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

bool running = false;
unsigned long nextStrikeMs = 0;

@LED_HELPERS@

@KNOB_HELPERS@

@FADE_HELPERS@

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

// one strike: a few flickers then fade back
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

// dim leader crawls down the strip then the whole thing flashes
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

  // pushbutton = one strike per press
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

  if ((long)(now - nextStrikeMs) >= 0) {
    strike();
    scheduleNextStrike();
  }
}
"""

# turning python values into the actul arduino text

def join(values, sep=", ", end=""):
    return sep.join(str(v) + end for v in values)


def c_bool(value):
    return "true" if value else "false"


def hex_color(color):
    return "0x%06XUL" % (color[0] * 65536 + color[1] * 256 + color[2])


def hex_colors(colors, sep=", "):
    return join([hex_color(c) for c in colors], sep)


def capped(values):
    # anything over 10 minutes gets clamped so it can't overflowo
    return [min(v, 600000) for v in values]


RUN_MODES = {
    "loop": "RUN_LOOP",
    "hold": "RUN_HOLD",
    "trigger_limit": "RUN_LIMIT_SWITCH",
}


def fill_common_blanks(code, params):
    run_mode = RUN_MODES.get(params["run_mode"], "RUN_PUSHBUTTON")
    fade_ms = params["ease_ms"] if params["ease_on"] else 0

    # the shared chunks go in first, then the settings
    code = code.replace("@RUN_MODE_CODE@", RUN_MODE_CODE)
    code = code.replace("@LED_HELPERS@", LED_HELPERS)
    code = code.replace("@KNOB_HELPERS@", KNOB_HELPERS)
    code = code.replace("@FADE_HELPERS@", FADE_HELPERS)
    code = code.replace("@RUN_MODE_NAMES@", RUN_MODE_NAMES)

    code = code.replace("@LED_PIN@", str(params["data_pin"]))
    code = code.replace("@NUM_LEDS@", str(params["total_leds"]))
    code = code.replace("@INPUT_PIN@", str(params["input_pin"]))
    code = code.replace("@RUN_MODE@", run_mode)
    code = code.replace("@PRE_DELAY_MS@", f"{params['pre_delay']}UL")
    code = code.replace("@POST_HOLD_MS@", f"{params['post_hold']}UL")
    code = code.replace("@FADE_MS@", f"{fade_ms}UL")
    code = code.replace("@BRIGHTNESS@", str(params["brightness"]))
    return code


def fill(code, blanks):
    for name in blanks:
        code = code.replace("@" + name + "@", str(blanks[name]))
    return code


def gen_chunk_code(p):
    code = fill_common_blanks(CHUNK_SKETCH, p)
    return fill(code, {
        "NUM_CHUNKS": p["num_chunks"],
        "CHUNK_STARTS": join(p["chunk_starts"]),
        "CHUNK_LENGTHS": join(p["chunk_sizes"]),
        "CHUNK_DELAYS": join(p["delays"], end="UL"),
        "CHUNK_COLORS": hex_colors(p["rgb_values"]),
    })


def gen_smooth_code(p):
    chase_steps = max(1, p["total_leds"] - p["smooth_chase_group"] + 1)
    code = fill_common_blanks(SMOOTH_SKETCH, p)
    return fill(code, {
        "STEPS": len(p["smooth_slices"]),
        "CHASE": c_bool(p["smooth_anim_mode"] == "Chase"),
        "CHASE_GROUP": p["smooth_chase_group"],
        "CHASE_STEPS": chase_steps,
        "PIXEL_COLORS": hex_colors(p["pixel_colors"], ",\n  "),
        "STEP_DELAYS": join(p["smooth_slices"], end="UL"),
    })


def gen_blink_code(p):
    
    per_section = p["blink_separate_timing"] or p["blink_mode"] == 3
    code = fill_common_blanks(BLINK_SKETCH, p)
    return fill(code, {
        "NUM_SECTIONS": p["blink_sections"],
        "BLINK_ORDER": p["blink_mode"],
        "PER_SECTION_TIMING": c_bool(per_section),
        "UNIFORM_ON_MS": f"{p['blink_uniform_on']}UL",
        "UNIFORM_OFF_MS": f"{p['blink_uniform_off']}UL",
        "SECTION_STARTS": join(p["blink_starts"]),
        "SECTION_LENGTHS": join(p["blink_lens"]),
        "SECTION_COLORS": hex_colors(p["blink_colors"]),
        "ON_MS_BY_SECTION": join(p["blink_on_by"], end="UL"),
        "OFF_MS_BY_SECTION": join(p["blink_off_by"], end="UL"),
        "CUSTOM_ORDER_LENGTH": len(p["blink_custom_order"]),
        "CUSTOM_ORDER": join(p["blink_custom_order"]),
    })


def gen_random_code(p):
    freq_rand = p["rand_freq_rand_ms"] if p["rand_freq_rand"] else 0
    jitter = p["rand_jitter_ms"] if p["rand_timing_jitter"] else 0
    code = fill_common_blanks(RANDOM_SKETCH, p)
    return fill(code, {
        "MAX_SIMUL": p["rand_max_simul"],
        "SUBSET_COUNT": len(p["rand_subset_rgbs"]),
        "CHUNK_SIZE": p["rand_chunk_size"],
        "RANDOM_PLACEMENT": c_bool(p["rand_random_placement"]),
        "BASE_ON_MS": f"{p['rand_on_ms']}UL",
        "BASE_OFF_MS": f"{p['rand_off_ms']}UL",
        "FREQ_RAND_MS": f"{freq_rand}UL",
        "JITTER_MS": f"{jitter}UL",
        "COLOR_MODE": p["rand_color_mode"],
        "CONSISTENT_PLACEMENT": c_bool(p["rand_consistent_placement"]),
        "SOLID_COLOR": hex_color(p["rand_solid_rgb"]),
        "SUBSET_COLORS": hex_colors(p["rand_subset_rgbs"]),
    })


def gen_color_sequence_code(p):
    code = fill_common_blanks(COLOR_SEQUENCE_SKETCH, p)
    return fill(code, {
        "STEPS": p["cs_steps"],
        "CS_LOOP": c_bool(p["cs_loop"]),
        "STEP_COLORS": hex_colors(p["cs_colors"]),
        "STEP_DURATIONS": join(p["cs_durs"], end="UL"),
    })


def gen_ticker_code(p):
    # dividing by zero on the nano would probably be bad
    fade_divisor = p["ease_ms"] if p["ease_on"] else 0
    if fade_divisor == 0:
        fade_divisor = 1
    code = fill_common_blanks(TICKER_SKETCH, p)
    return fill(code, {
        "CHUNK_SIZE": p["ticker_chunk_size"],
        "NUM_COLORS": len(p["ticker_colors"]),
        "FADE_DIVISOR": f"{fade_divisor}UL",
        "SCROLL": c_bool(p["ticker_scroll"]),
        "SCROLL_REVERSE": c_bool(p["ticker_reverse"]),
        "STEP_MS": f"{p['ticker_step_ms']}UL",
        "STEP_LEDS": f"{p['ticker_step_leds']}L",
        "COLORS": hex_colors(p["ticker_colors"]),
        "ON_MS": join(capped(p["ticker_on_ms"]), end="UL"),
        "OFF_MS": join(capped(p["ticker_off_ms"]), end="UL"),
        "PHASE_MS": join(capped(p["ticker_phase_ms"]), end="UL"),
    })


STRIKE_AREAS = {"Random section": "AREA_RANDOM_SECTION", "Traveling bolt": "AREA_TRAVELING_BOLT"}
BOLT_DIRECTIONS = {"Reverse": "BOLT_REVERSE", "Random": "BOLT_RANDOM"}


def gen_lightning_code(p):
    area = STRIKE_AREAS.get(p["lightning_area"], "AREA_WHOLE_STRIP")
    direction = BOLT_DIRECTIONS.get(p["lightning_bolt_direction"], "BOLT_FORWARD")

    # if someone (me) types the min bigger than the max, just swap them
    lo_flick, hi_flick = sorted([p["lightning_min_flickers"], p["lightning_max_flickers"]])
    lo_gap, hi_gap = sorted([p["lightning_min_gap_ms"], p["lightning_max_gap_ms"]])

    glow = p["lightning_glow_color"] if p["lightning_glow_on"] else (0, 0, 0)

    code = fill_common_blanks(LIGHTNING_SKETCH, p)
    return fill(code, {
        "STRIKE_AREA": area,
        "SECTION_SIZE": p["lightning_section_size"],
        "BOLT_LENGTH": p["lightning_bolt_length"],
        "BOLT_STEP_MS": f"{p['lightning_bolt_step_ms']}UL",
        "BOLT_DIRECTION": direction,
        "MIN_FLICKERS": lo_flick,
        "MAX_FLICKERS": hi_flick,
        "MIN_GAP_MS": f"{lo_gap}UL",
        "MAX_GAP_MS": f"{hi_gap}UL",
        "FLASH_COLOR": hex_color(p["lightning_flash_color"]),
        "GLOW_COLOR": hex_color(glow),
    })


# color layout math used by the app. props to the people on forums who are better at math than I am

def split_evenly(total, parts):
    # leftovers
    sizes = [total // parts] * parts
    sizes[-1] += total % parts
    return sizes


def starts_of(sizes):
    starts = []
    pos = 0
    for s in sizes:
        starts.append(pos)
        pos += s
    return starts


def hsv_to_rgb(hue):
   
    section = int(hue * 6.0)
    up = hue * 6.0 - section
    down = 1.0 - up
    if section == 0:
        r, g, b = 1.0, up, 0.0
    elif section == 1:
        r, g, b = down, 1.0, 0.0
    elif section == 2:
        r, g, b = 0.0, 1.0, up
    elif section == 3:
        r, g, b = 0.0, down, 1.0
    elif section == 4:
        r, g, b = up, 0.0, 1.0
    else:
        r, g, b = 1.0, 0.0, down
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def blend(a, b, t):
    return int(round(a + (b - a) * t))


def build_gradient(stops, total_leds):
    lengths = split_evenly(total_leds, len(stops) - 1)
    colors = []
    for s in range(len(stops) - 1):
        start, end = stops[s], stops[s + 1]
        n = lengths[s]
        if n <= 1:
            colors.append(end)
            continue
        for j in range(n):
            t = j / (n - 1)
            colors.append((blend(start[0], end[0], t), blend(start[1], end[1], t), blend(start[2], end[2], t)))
    return colors[:total_leds]


def build_sections(colors, total_leds):
    lengths = split_evenly(total_leds, len(colors))
    out = []
    for color, n in zip(colors, lengths):
        out += [color] * n
    return out


def apply_randomizer_slices(slices, intensity):
    # wobble every step's delay but keep total the same
    # the last step soaks up whats left behind
    percent = intensity * 25
    last = len(slices) - 1
    new = list(slices)

    total_change = 0
    for i in range(last):
        max_change = int(round(slices[i] * (percent / 100.0)))
        if max_change > 0:
            change = random.randint(-max_change, max_change)
            if slices[i] + change < 0:
                change = -slices[i]
            new[i] = slices[i] + change
            total_change += change

    new[last] = slices[last] - total_change
    if new[last] < 0:
       
        owed = -new[last]
        new[last] = 0
        i = 0
        while owed > 0 and i < last:
            take = min(owed, new[i])
            new[i] -= take
            owed -= take
            i += 1
    return new