# B.A.N.A.N.A web app
# sidebar and settings panels collect everything into a params dic
# then led_core fills it into one of the arduino sketches

import io
import random
import zipfile

import streamlit as st

import led_core


APP_TITLE = "Lux Taylor Art / B.A.N.A.N.A (Batch Arduino Nano Adafruit Neopixel Animator)"

WHITE = "#FFFFFF"
RED = "#FF0000"
BLUE = "#0000FF"

tickerPatterns = ["Wave", "Sequence", "Together", "Alternate"]

TICKER_COLS = ["#FF5000", "#FF0000", "#00FF00", "#0000FF", "#FFFFFF",
               "#FF00FF", "#00FFFF", "#FFFF00", "#8000FF", "#FF0080"]

# starting timings for each ticker pattern
ticker_defaults = {
    "Wave": {"on": 450, "off": 450, "stagger": 150, "step": 450},
    "Sequence": {"on": 300, "off": 300, "stagger": 0, "step": 300},
    "Together": {"on": 500, "off": 500, "stagger": 0, "step": 500},
    "Alternate": {"on": 500, "off": 500, "stagger": 0, "step": 500},
}


def hex_to_rgb(h):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def labels(word, n):
    return [f"{word} {i + 1}" for i in range(n)]


def color_grid(prefix, names, defaults, ncols):
    # one color picker per name
    out = []
    cols = st.columns(ncols)
    for i in range(len(names)):
        dflt = defaults[min(i, len(defaults) - 1)]
        with cols[i % ncols]:
            picked = st.color_picker(names[i], dflt, key=prefix + "_" + str(i))
        out.append(hex_to_rgb(picked))
    return out


def ms_grid(prefix, names):
    vals = []
    cols = st.columns(4)
    for i, nm in enumerate(names):
        with cols[i % 4]:
            v = st.number_input(nm, min_value=0, max_value=1000000,
                                value=500, step=1, key=prefix + "_" + str(i))
        vals.append(v)
    return vals


# --- page top ---

st.set_page_config(page_title="Lux Taylor B.A.N.A.N.A", layout="wide")
st.title(APP_TITLE)
st.caption("Arduino Nano, WS2812B LEDs")
st.warning("NOTE: Must install the **Adafruit NeoPixel** library via the Library Manager in Arduino IDE")


# --- sidebar (shared by every animation) ---

st.sidebar.header("Settings")
total_leds = st.sidebar.number_input("Total number LEDs", min_value=1, max_value=2000, value=50, step=1)
data_pin = st.sidebar.number_input("Data Pin", min_value=0, max_value=50, value=6, step=1)
anim = st.sidebar.selectbox("Animation Type", ["Chunk", "Smooth", "Blink", "Random", "Color Sequence", "Ticker"])

st.sidebar.subheader("Run Mode")
# hold doesn't really make sense for theseo
if anim in ("Blink", "Ticker"):
    modes = ["Loop", "Trigger"]
else:
    modes = ["Loop", "Hold", "Trigger"]
rm = st.sidebar.selectbox("Run Mode", modes)

trigHelp = None
if anim == "Ticker":
    trigHelp = "Ticker: a limit switch runs it while held; each pushbutton press toggles it on or off."
trig = st.sidebar.selectbox("Trigger Type", ["limit switch", "pushbutton"], disabled=(rm != "Trigger"),
                            help=trigHelp)
input_pin = st.sidebar.number_input("Input Pin", min_value=0, max_value=50, value=2, step=1,
                                    disabled=(rm != "Trigger"))

timed = anim in ["Chunk", "Smooth", "Color Sequence"]
pre = st.sidebar.number_input("Pre-light delay (ms)", min_value=0, max_value=600000, value=2000, step=1,
                              disabled=not timed)
post = st.sidebar.number_input("Post-light hold (ms)", min_value=0, max_value=600000, value=2000, step=1,
                               disabled=not (timed and rm == "Loop"))

if rm == "Loop":
    run_mode = "loop"
elif rm == "Hold":
    run_mode = "hold"
else:
    run_mode = "trigger_limit" if trig == "limit switch" else "trigger_push"

st.sidebar.subheader("Extra Settings")
ease_on = st.sidebar.checkbox("Animation Easing", value=False)
ease_ms = st.sidebar.number_input("Ease Duration (ms)", min_value=0, max_value=600000, value=250, step=1,
                                  disabled=not ease_on)
brightness = st.sidebar.slider("Brightness", min_value=1, max_value=255, value=255,
                               help="Starting brightness. Lower brightness also lowers power draw. "
                                    "Optional: wire a potentiometer's middle pin to A1 (outer pins to 5V and GND) "
                                    "to turn brightness up or down live.")

base = {
    "total_leds": total_leds,
    "data_pin": data_pin,
    "input_pin": input_pin,
    "run_mode": run_mode,
    "pre_delay": pre,
    "post_hold": post,
    "ease_on": ease_on,
    "ease_ms": ease_ms,
    "brightness": brightness,
}

# rough guess 3 bytes per LED for the neopixel lib and 3 for color memory, plus overhead
ram = 6 * total_leds + 450
if ram > 1850:
    st.sidebar.warning(f"⚠ est RAM {ram} of 2048 bytes: too many LEDs for an Arduino Nano")
else:
    st.sidebar.info(f"est RAM: {ram} of 2048 bytes")

st.subheader(f"{anim} Settings")


# CHUNK

def chunk_panel():
    n = st.number_input("Number of chunks", min_value=1, max_value=total_leds, value=min(5, total_leds), step=1)
    sizes = led_core.split_evenly(total_leds, n)
    starts = led_core.starts_of(sizes)

    if st.checkbox("Uniform RGB", value=True, key="chunk_rgb_uniform"):
        col = color_grid("chunk_rgb", ["RGB"], [WHITE], 4)[0]
        rgbs = [col] * n
    else:
        rgbs = color_grid("chunk_rgb", labels("RGB", n), [WHITE], 4)

    rand_on = False
    rand_ms = 0
    if st.checkbox("Uniform timing", value=True, key="chunk_timing_uniform"):
        c1, c2, c3 = st.columns([2, 1, 1])
        d = c1.number_input("milliseconds between chunks", min_value=0, max_value=1000000, value=500, step=1)
        rand_on = c2.checkbox("timing randomizer", value=False)
        rand_ms = c3.number_input("± ms", min_value=0, max_value=1000000, value=300, step=1,
                                  disabled=not rand_on, key="chunk_rand_ms")
        delays = [d] * (n - 1)
    else:
        delays = ms_grid("chunk_delay", [f"Delay {i + 1} (ms)" for i in range(n - 1)])

    return dict(base, num_chunks=n, chunk_sizes=sizes, chunk_starts=starts, rgb_values=rgbs,
                delays=delays, random_timing=rand_on, random_ms=rand_ms)


# SMOOTH

def smooth_panel():
    c1, c2 = st.columns(2)
    kind = c1.selectbox("Type", ["Solid Color", "Gradient", "Sections", "Rainbow"])
    if kind == "Solid Color":
        pixels = [color_grid("smooth_solid", ["RGB"], [WHITE], 4)[0]] * total_leds
    elif kind == "Gradient":
        k = c2.number_input("number of stops", min_value=2, max_value=8, value=2, step=1)
        stops = color_grid("smooth_stop", labels("Stop", k), [RED, BLUE, WHITE], 4)
        pixels = led_core.build_gradient(stops, total_leds)
    elif kind == "Sections":
        k = c2.number_input("number of sections", min_value=2, max_value=8, value=2, step=1)
        secCols = color_grid("smooth_section", labels("Section", k), [WHITE], 4)
        pixels = led_core.build_sections(secCols, total_leds)
    else:
        pixels = [led_core.hsv_to_rgb(i / total_leds) for i in range(total_leds)]

    c1, c2 = st.columns(2)
    animMode = c1.selectbox("Animation Type", ["Fill", "Chase"])
    speed = c2.number_input("Animation Speed, Millis", min_value=1, max_value=600000, value=100, step=1)

    group = 5
    rand_on = False
    intensity = 1
    if animMode == "Chase":
        group = st.number_input("Chase group size", min_value=1, max_value=total_leds,
                                value=min(5, total_leds), step=1)
    else:
        c1, c2 = st.columns(2)
        rand_on = c1.checkbox("randomizer", value=False, key="smooth_rand")
        intensity = c2.selectbox("Intensity", list(range(1, 11)), disabled=not rand_on)

    steps = total_leds if animMode == "Fill" else total_leds - group + 1

    p = base.copy()
    p.update({
        "smooth_anim_mode": animMode,
        "smooth_chase_group": group,
        "smooth_slices": [speed] * steps,
        "pixel_colors": pixels,
        "randomizer_on": rand_on,
        "intensity": intensity,
    })
    return p


# BLINK

ORDERS = ["Together", "Sequential", "Random", "Custom"]


def parse_order(text, n_sec):
    # out of range gets clamped
    order = []
    for piece in text.split(","):
        piece = piece.strip()
        if not piece:
            continue
        try:
            num = int(piece)
        except ValueError:
            num = 1
        num = max(1, min(num, n_sec))
        order.append(num - 1)
    return order or [0]


def blink_panel():
    sec = st.number_input("Number of sections", min_value=1, max_value=total_leds, value=1, step=1)
    lens = led_core.split_evenly(total_leds, sec)
    starts = led_core.starts_of(lens)

    if st.checkbox("uniform color", value=True, key="blink_uniform_color"):
        cols = [color_grid("blink_rgb", ["RGB"], [WHITE], 4)[0]] * sec
    else:
        cols = color_grid("blink_rgb", labels("RGB", sec), [WHITE], 4)

    order = "Together"
    if sec > 1:
        order = st.selectbox("Order", ORDERS)

    on_ms, off_ms = 500, 500
    separate = False
    custom = [0]
    show_uniform = False
    showPerSec = False

    if order in ("Together", "Random"):
        show_uniform = True
    elif order == "Sequential":
        separate = st.checkbox("separate timing", value=False)
        showPerSec = separate
        show_uniform = not separate
    else:
        typed = st.text_input("Custom order (comma-separated section numbers, starting at 1)", "1,1")
        custom = parse_order(typed, sec)
        showPerSec = True

    if show_uniform:
        c1, c2 = st.columns(2)
        on_ms = c1.number_input("On (ms)", min_value=0, max_value=1000000, value=500, step=1, key="blink_on")
        off_ms = c2.number_input("Off (ms)", min_value=0, max_value=1000000, value=500, step=1, key="blink_off")

    on_by = [on_ms] * sec
    off_by = [off_ms] * sec
    if showPerSec:
        on_by, off_by = [], []
        for s in range(sec):
            c1, c2 = st.columns(2)
            on_by.append(c1.number_input(f"S{s + 1} On", min_value=0, max_value=1000000, value=500, step=1,
                                         key=f"blink_on_{s}"))
            off_by.append(c2.number_input(f"S{s + 1} Off", min_value=0, max_value=1000000, value=500, step=1,
                                          key=f"blink_off_{s}"))

    return dict(base, blink_sections=sec, blink_starts=starts, blink_lens=lens, blink_colors=cols,
                blink_mode=ORDERS.index(order), blink_uniform_on=on_ms, blink_uniform_off=off_ms,
                blink_separate_timing=separate, blink_on_by=on_by, blink_off_by=off_by,
                blink_custom_order=custom)


# RANODM

def random_panel():
    c1, c2 = st.columns(2)
    size = c1.number_input("Size Of Random Chunk", min_value=1, max_value=total_leds,
                           value=min(10, total_leds), step=1)
    anywhere = c2.checkbox("random chunk placement", value=False)

    c1, c2 = st.columns(2)
    on_ms = c1.number_input("Blink Frequency On (ms)", min_value=0, max_value=1000000, value=250, step=1)
    off_ms = c2.number_input("Blink Frequency Off (ms)", min_value=0, max_value=1000000, value=0, step=1)

    c1, c2 = st.columns(2)
    fr = c1.checkbox("Frequency Randomizer", value=False)
    fr_ms = c2.number_input("Frequency randomizer ± ms", min_value=0, max_value=1000000, value=0, step=1,
                            disabled=not fr)

    c1, c2 = st.columns(2)
    simul = c1.checkbox("simultaneous", value=False)
    maxSimul = c2.number_input("maximum simultaneous illumination", min_value=1, max_value=200, value=2, step=1,
                               disabled=not simul)

    c1, c2 = st.columns(2)
    jitter = c1.checkbox("randomize timing", value=False, disabled=not simul,
                         help="Only applies when 'simultaneous' is on.")
    jitter_ms = c2.number_input("randomize timing ± ms", min_value=0, max_value=1000000, value=250, step=1,
                                disabled=not (simul and jitter))

    choice = st.selectbox("Color", ["Solid", "Subset", "Random"])
    w = (255, 255, 255)
    if choice == "Solid":
        mode = 0
        solid = color_grid("rand_solid", ["RGB"], [WHITE], 4)[0]
        subset = [solid, solid]
        consistent = True
    elif choice == "Subset":
        mode = 1
        solid = w
        c1, c2 = st.columns(2)
        k = c1.selectbox("Number of Colors", list(range(2, 11)))
        consistent = c2.checkbox("consistent color placement", value=True)
        subset = color_grid("rand_subset", labels("RGB", k), [WHITE], 4)
    else:
        mode = 2
        solid = w
        subset = [w, w]
        consistent = False

    # without simultaneous it's just one chunk at a time
    if not simul:
        maxSimul = 1
        jitter = False

    params = base.copy()
    params["rand_chunk_size"] = size
    params["rand_random_placement"] = anywhere
    params["rand_on_ms"] = on_ms
    params["rand_off_ms"] = off_ms
    params["rand_freq_rand"] = fr
    params["rand_freq_rand_ms"] = fr_ms
    params["rand_simul"] = simul
    params["rand_max_simul"] = maxSimul
    params["rand_timing_jitter"] = jitter
    params["rand_jitter_ms"] = jitter_ms
    params["rand_color_mode"] = mode
    params["rand_solid_rgb"] = solid
    params["rand_subset_rgbs"] = subset
    params["rand_consistent_placement"] = consistent
    return params


# COLOR SEQUENCE

def colorseq_panel():
    n = st.number_input("Number of Steps", min_value=1, max_value=50, value=3, step=1)
    cols, durs = [], []
    for i in range(n):
        c1, c2 = st.columns(2)
        with c1:
            picked = st.color_picker(f"Step {i + 1} Color", RED, key=f"cs_color_{i}")
        cols.append(hex_to_rgb(picked))
        durs.append(c2.number_input(f"Step {i + 1} Duration (ms)", min_value=0, max_value=600000,
                                    value=500, step=1, key=f"cs_dur_{i}"))
    loop_it = st.checkbox("loop", value=False, key="cs_loop", disabled=(rm == "Loop"),
                          help="Restarts the sequence immediately in Hold and Trigger modes. Loop run mode always repeats.")
    return dict(base, cs_steps=n, cs_colors=cols, cs_durs=durs, cs_loop=loop_it)


# TICKER

def ticker_panel():
    c1, c2 = st.columns(2)
    chunk = c1.number_input("Chunk size (LEDs)", min_value=1, max_value=total_leds, value=min(3, total_leds), step=1,
                            help="The strip is cut into chunks of this size; the last chunk is shorter if it doesn't divide evenly.")
    n = c2.selectbox("Number of colors", list(range(1, 11)), index=2, key="tk_num_colors")

    full = total_leds // chunk
    extra = total_leds % chunk
    txt = f"{full} chunk(s) of {chunk}"
    if extra > 0:
        txt += f" + 1 chunk of {extra}"
    st.caption(txt + f" across {total_leds} LEDs")

    colors = color_grid("tk_color", labels("Color", n), TICKER_COLS[:n], 5)

    st.markdown("##### Timing")
    per_color = st.checkbox("Per-color timing", value=False, key="tk_per_color",
                            help="Set on, off and start delay separately for each color. Starts from the current pattern's values.")
    pattern = st.selectbox("Pattern", tickerPatterns, key="tk_pattern", disabled=per_color)
    nm = pattern.lower()
    d = ticker_defaults[pattern]
    on_ms, off_ms, stagger, step_ms = d["on"], d["off"], d["stagger"], d["step"]

    if pattern == "Sequence":
        step_ms = st.number_input("Step (ms each color is lit)", min_value=1, max_value=600000, value=d["on"],
                                  step=1, key=f"tk_{nm}_step", disabled=per_color)
        st.caption("One color at a time, in order.")
    elif pattern == "Wave":
        cols = st.columns(3)
        on_ms = cols[0].number_input("On (ms)", min_value=0, max_value=600000, value=d["on"], step=1,
                                     key=f"tk_{nm}_on", disabled=per_color)
        off_ms = cols[1].number_input("Off (ms)", min_value=0, max_value=600000, value=d["off"], step=1,
                                      key=f"tk_{nm}_off", disabled=per_color)
        stagger = cols[2].number_input("Stagger between colors (ms)", min_value=0, max_value=600000,
                                       value=d["stagger"], step=1, key=f"tk_{nm}_stagger",
                                       disabled=per_color)
        st.caption("Each color starts one stagger after the previous. Stagger ≥ On gives one color at a time; shorter overlaps.")
    else:
        cols = st.columns(2)
        on_ms = cols[0].number_input("On (ms)", min_value=0, max_value=600000, value=d["on"], step=1,
                                     key=f"tk_{nm}_on", disabled=per_color)
        off_ms = cols[1].number_input("Off (ms)", min_value=0, max_value=600000, value=d["off"], step=1,
                                      key=f"tk_{nm}_off", disabled=per_color)
        if pattern == "Together":
            st.caption("Every color flashes in unison.")
        else:
            st.caption("Odd and even colors blink opposite each other.")

    # turn the pattern into on/off/start-delay per color
    on, off, phase = [], [], []
    for c in range(n):
        if pattern == "Sequence":
            on.append(step_ms)
            off.append(step_ms * (n - 1))
            phase.append(c * step_ms)
        else:
            on.append(on_ms)
            off.append(off_ms)
            if pattern == "Together":
                phase.append(0)
            elif pattern == "Alternate":
                phase.append((c % 2) * on_ms)
            else:
                phase.append(c * stagger)

    # per-color boxes start out filled with whatever the pattern worked out
    if per_color:
        pOn, pOff, pPhase = on, off, phase
        on, off, phase = [], [], []
        for c in range(n):
            cols = st.columns(3)
            on.append(cols[0].number_input(f"Color {c + 1} On (ms)", min_value=0, max_value=600000,
                                           value=pOn[c], step=1, key=f"tk_pc_on_{c}"))
            off.append(cols[1].number_input(f"Color {c + 1} Off (ms)", min_value=0, max_value=600000,
                                            value=pOff[c], step=1, key=f"tk_pc_off_{c}"))
            phase.append(cols[2].number_input(f"Color {c + 1} Start delay (ms)", min_value=0, max_value=600000,
                                              value=pPhase[c], step=1, key=f"tk_pc_phase_{c}"))

    st.markdown("##### Movement")
    movement = st.radio("Movement", ["Static", "Scroll"], horizontal=True, key="tk_movement", label_visibility="collapsed")
    scroll = movement == "Scroll"
    reverse = False
    every_ms = 100
    stepLeds = 1
    if scroll:
        c1, c2, c3 = st.columns(3)
        reverse = c1.selectbox("Direction", ["Forward", "Reverse"], key="tk_dir") == "Reverse"
        every_ms = c2.number_input("Step every (ms)", min_value=1, max_value=600000, value=100, step=1,
                                   key="tk_step_ms")
        stepLeds = c3.number_input("Step size (LEDs)", min_value=1, max_value=chunk * n, value=1, step=1,
                                   key="tk_step_leds")

    return dict(base, ticker_chunk_size=chunk, ticker_colors=colors, ticker_on_ms=on, ticker_off_ms=off,
                ticker_phase_ms=phase, ticker_scroll=scroll, ticker_reverse=reverse,
                ticker_step_ms=every_ms, ticker_step_leds=stepLeds)


# making the actual sketch

def jiggle(delays, spread):
    # random +/- on each chunk delay, but a delay that started above 0 stays at 1ms or more
    out = []
    for d in delays:
        lim = d - 1 if (d > 0 and spread >= d) else spread
        ch = random.randint(-lim, lim) if lim > 0 else 0
        out.append(max(0, d + ch))
    return out


def make_sketch(anim, settings):
    p = settings.copy()
    if anim == "Chunk":
        if p["random_timing"]:
            p["delays"] = jiggle(p["delays"], p["random_ms"])
        return led_core.gen_chunk_code(p)
    if anim == "Smooth":
        if p["smooth_anim_mode"] == "Fill" and p["randomizer_on"]:
            p["smooth_slices"] = led_core.apply_randomizer_slices(p["smooth_slices"], p["intensity"])
        return led_core.gen_smooth_code(p)
    if anim == "Blink":
        return led_core.gen_blink_code(p)
    if anim == "Random":
        return led_core.gen_random_code(p)
    if anim == "Color Sequence":
        return led_core.gen_color_sequence_code(p)
    return led_core.gen_ticker_code(p)


panels = {
    "Chunk": chunk_panel,
    "Smooth": smooth_panel,
    "Blink": blink_panel,
    "Random": random_panel,
    "Color Sequence": colorseq_panel,
    "Ticker": ticker_panel,
}
settings = panels[anim]()

# used to tell if the shown code is out of date
current = [anim, settings]


st.markdown("---")
if st.button("Generate Code", type="primary"):
    st.session_state.sketch = make_sketch(anim, settings)
    st.session_state.sketch_choices = current

if "sketch" in st.session_state:
    sketch = st.session_state.sketch
    if st.session_state.sketch_choices != current:
        st.info("Settings changed since this code was generated. Click **Generate Code** to refresh it.")

    tabs = st.tabs(["sketch.ino"])
    with tabs[0]:
        st.code(sketch, language="cpp")

    st.markdown("### Downloads")
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Download sketch.ino", data=sketch, file_name="banana_sketch.ino", mime="text/plain")
    with c2:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("banana_sketch/banana_sketch.ino", sketch)
        st.download_button("Download ZIP (ready-to-open sketch folder)", data=buf.getvalue(),
                           file_name="banana_sketch.zip", mime="application/zip")