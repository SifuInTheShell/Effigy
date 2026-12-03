"""Research 20's slot clips for a symbol rig, procedural on the root bone and the additive `glow` slot, from an
intensity (0-1), a duration and loop. SP1: `idle`, `land`, `win`; SP2 (2026-12-03): `float`, `anticipation`,
`big_win`, `dim`, `transform`, `shine` (a bright band sweeping across, clipped to the symbol's outline: the rig's
`shine` bone and slot, `steps/rig2d.py` adds them with the clip). Names and default lengths: research 20 §10
(decided 2026-12-03; `shine` 1 s, ours). A looping clip ends where it begins. The template moves the anchor
(`steps/rig2d.py`): a `pendulum` hangs from it, so its idle sways round it instead of breathing; a `stack`
(letters, cards) plays each clip on every piece, one after another (`staggered`)."""

import math

EASE = [0.42, 0.0, 0.58, 1.0]  # in and out
EASE_IN = [0.55, 0.0, 1.0, 0.45]  # falling
EASE_OUT = [0.0, 0.55, 0.45, 1.0]  # rising, settling
DEFAULTS = {
    "idle": (2.0, True),
    "float": (1.5, True),
    "anticipation": (1.0, True),
    "land": (0.4, False),
    "win": (1.0, False),
    "big_win": (2.0, False),
    "dim": (0.3, False),
    "transform": (0.8, False),
    "shine": (1.0, False),
    "ambient": (8.0, True),  # a background's (SP3)
}
SHINE_TILT = 20  # degrees the band leans from upright
TEMPLATES = ("single", "pivot-bottom", "pendulum", "stack")
STAGGER = 0.08  # s between one piece's clip and the next's in a stack
WHITE, CLEAR = [1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 0.0]


def _key(t: float, value, curve="linear") -> dict:
    return {"time": round(t, 4), "value": value, "curve": curve}


def _idle(h: float, k: float, d: float, template: str, w: float) -> dict:
    """Breathing (the symbol swells by up to 6 % and back); a pendulum sways up to 6 degrees either way."""
    if template == "pendulum":
        a = 6 * k
        sway = [_key(0, 0.0, EASE), _key(d / 4, a, EASE), _key(3 * d / 4, -a, EASE), _key(d, 0.0)]
        return {"bones": {"root": {"rotate": sway}}}
    a = 1 + 0.06 * k
    scale = [_key(0, [1.0, 1.0], EASE), _key(d / 2, [a, a], EASE), _key(d, [1.0, 1.0])]
    return {"bones": {"root": {"scale": scale}}}


def _float(h: float, k: float, d: float, template: str, w: float) -> dict:
    """Bobbing up and down by up to a tenth of its height."""
    up = 0.1 * h * k
    move = [_key(0, [0.0, 0.0], EASE), _key(d / 2, [0.0, up], EASE), _key(d, [0.0, 0.0])]
    return {"bones": {"root": {"translate": move}}}


def _anticipation(h: float, k: float, d: float, template: str, w: float) -> dict:
    """A tremble while the reels slow: quick turns of up to 3 degrees either way, a slight swell."""
    a, n = 3 * k, 8
    turns = [_key(d * i / n, (a if i % 2 else -a) if 0 < i < n else 0.0, EASE) for i in range(n + 1)]
    s = 1 + 0.04 * k
    scale = [_key(0, [1.0, 1.0], EASE), _key(d / 2, [s, s], EASE), _key(d, [1.0, 1.0])]
    return {"bones": {"root": {"rotate": turns, "scale": scale}}}


def _land(h: float, k: float, d: float, template: str, w: float) -> dict:
    """Dropping in from half its height above, squashing as it lands, settling."""
    drop, squash = 0.5 * h * k, 0.2 * k
    move = [_key(0, [0.0, drop], EASE_IN), _key(0.6 * d, [0.0, 0.0])]
    scale = [
        _key(0, [1.0, 1.0]),
        _key(0.6 * d, [1.0, 1.0], EASE_OUT),
        _key(0.75 * d, [1 + squash, 1 - squash], EASE),
        _key(d, [1.0, 1.0]),
    ]
    return {"bones": {"root": {"translate": move, "scale": scale}}}


def _hops(h: float, k: float, d: float, hops: int) -> list[dict]:
    """`hops` jumps in the first 85 % of `d`, each lower than the one before."""
    keys, step = [_key(0, [0.0, 0.0], EASE_OUT)], 0.85 * d / hops
    for i in range(hops):
        up = 0.15 * h * k * (0.4 ** (i / max(1, hops - 1))) if hops > 1 else 0.15 * h * k
        keys += [_key(i * step + step / 2, [0.0, up], EASE_IN), _key((i + 1) * step, [0.0, 0.0], EASE_OUT)]
    keys[-1]["curve"] = "linear"
    return keys


def _win(h: float, k: float, d: float, template: str, w: float) -> dict:
    """Two hops, a pulse, and a flash of the additive glow over it."""
    pulse = 1 + 0.12 * k
    move = [
        _key(0, [0.0, 0.0], EASE_OUT),
        _key(0.25 * d, [0.0, 0.15 * h * k], EASE_IN),
        _key(0.5 * d, [0.0, 0.0], EASE_OUT),
        _key(0.7 * d, [0.0, 0.06 * h * k], EASE_IN),
        _key(0.85 * d, [0.0, 0.0]),
    ]
    scale = [_key(0, [1.0, 1.0], EASE_OUT), _key(0.25 * d, [pulse, pulse], EASE), _key(0.6 * d, [1.0, 1.0])]
    glow = [_key(0, CLEAR, EASE_OUT), _key(0.25 * d, [1.0, 1.0, 1.0, 0.6 * k], EASE), _key(d, CLEAR)]
    return {"bones": {"root": {"translate": move, "scale": scale}}, "slots": {"glow": {"color": glow}}}


def _big_win(h: float, k: float, d: float, template: str, w: float) -> dict:
    """Four hops, two pulses, and the glow flashing twice, brighter."""
    pulse = 1 + 0.2 * k
    scale = [_key(0, [1.0, 1.0], EASE_OUT)]
    glow = [_key(0, CLEAR, EASE_OUT)]
    for i in range(2):
        t0 = i * d / 2
        scale += [_key(t0 + d / 8, [pulse, pulse], EASE), _key(t0 + d / 4, [1.0, 1.0], EASE_OUT)]
        glow += [_key(t0 + d / 8, [1.0, 1.0, 1.0, 0.9 * k], EASE), _key(t0 + d / 4, [1.0, 1.0, 1.0, 0.1 * k], EASE_OUT)]
    scale.append(_key(d, [1.0, 1.0]))
    glow.append(_key(d, CLEAR))
    bones = {"root": {"translate": _hops(h, k, d, 4), "scale": scale}}
    return {"bones": bones, "slots": {"glow": {"color": glow}}}


def _dim(h: float, k: float, d: float, template: str, w: float) -> dict:
    """A losing symbol: it darkens and stays dark (to half its brightness at full intensity)."""
    g = 1 - 0.5 * k
    return {"slots": {"body": {"color": [_key(0, WHITE, EASE_OUT), _key(d, [g, g, g, 1.0])]}}}


def _transform(h: float, k: float, d: float, template: str, w: float) -> dict:
    """A wild expanding: it turns edge-on (scaled to nothing across), flashes, and turns back."""
    scale = [_key(0, [1.0, 1.0], EASE_IN), _key(d / 2, [0.02, 1 + 0.1 * k], EASE_OUT), _key(d, [1.0, 1.0])]
    glow = [_key(0, CLEAR, EASE), _key(d / 2, [1.0, 1.0, 1.0, 0.8 * k], EASE), _key(d, CLEAR)]
    return {"bones": {"root": {"scale": scale}}, "slots": {"glow": {"color": glow}}}


def shine_band(w: float, h: float) -> tuple[int, int, float]:
    """The shine's band for a w x h symbol: its width and height (px; it reaches across the symbol's diagonal
    leaning SHINE_TILT degrees) and the x its bone starts at, the band wholly left of the symbol."""
    band, tall = max(4, round(w / 5)), round(math.hypot(w, h) * 1.1)
    lean = h / 2 * math.tan(math.radians(SHINE_TILT))
    return band, tall, -(w / 2 + band / 2 + lean)


def _shine(h: float, k: float, d: float, template: str, w: float) -> dict:
    """The band sweeps from left of the symbol to right of it in 80 % of `d`, seen only while it crosses."""
    travel = -2 * shine_band(w, h)[2]
    move = [_key(0, [0.0, 0.0], EASE), _key(0.8 * d, [travel, 0.0])]
    a = 0.9 * k
    seen = [_key(0, CLEAR), _key(0.1 * d, [1.0, 1.0, 1.0, a]), _key(0.7 * d, [1.0, 1.0, 1.0, a]), _key(0.8 * d, CLEAR)]
    return {"bones": {"shine": {"translate": move}}, "slots": {"shine": {"color": seen}}}


BUILDERS = {
    "idle": _idle,
    "float": _float,
    "anticipation": _anticipation,
    "land": _land,
    "win": _win,
    "big_win": _big_win,
    "dim": _dim,
    "transform": _transform,
    "shine": _shine,
}


def drift(w: float, scroll_scale: float, k: float = 1.0) -> float:
    """How far (px) a background layer sways either way in `ambient`: up to 2 % of the width, by its scroll scale."""
    return 0.02 * w * scroll_scale * k


def ambient(scales: list[float], w: float, k: float, d: float) -> dict:
    """A background's slow camera sway (SP3): every layer `layer_<i>` from its left to its right and back by its
    `drift`, eased, so near layers move more than far ones (parallax); it ends where it begins."""
    bones = {}
    for i, s in enumerate(scales):
        a = round(drift(w, s, k), 2)
        bones[f"layer_{i}"] = {"translate": [_key(0, [-a, 0.0], EASE), _key(d / 2, [a, 0.0], EASE), _key(d, [-a, 0.0])]}
    return {"bones": bones}


BACKGROUND = {"ambient": ambient}  # SP3's clips; `sway` (meshes) and `flicker` (a light layer) to come


def background_clip(name: str, scales: list[float], w: float, k: float = 0.5, duration=None, loop=None) -> dict:
    """The background clip `name` for layers of these scroll scales in a picture `w` px wide."""
    d0, l0 = DEFAULTS[name]
    d = duration or d0
    return {"duration": d, "loop": l0 if loop is None else bool(loop), **BACKGROUND[name](scales, w, k, d)}


def staggered(made: dict, pieces: int) -> dict:
    """A clip made for the root and the `body`/`glow` slots, spread over a stack's pieces: piece i plays it on its
    bone `piece_<i>` and slots `body_<i>`, `glow_<i>`, STAGGER * i s after the first; the clip as much longer."""

    def later(keys: list[dict], dt: float) -> list[dict]:
        return [k | {"time": round(k["time"] + dt, 4)} for k in keys]

    out = {"duration": round(made["duration"] + STAGGER * (pieces - 1), 4), "loop": made["loop"]}
    for i in range(pieces):
        for timeline, keys in made.get("bones", {}).get("root", {}).items():
            out.setdefault("bones", {}).setdefault(f"piece_{i}", {})[timeline] = later(keys, STAGGER * i)
        for slot, timelines in made.get("slots", {}).items():
            out.setdefault("slots", {})[f"{slot}_{i}"] = {"color": later(timelines["color"], STAGGER * i)}
    return out


def clip(
    name: str,
    height: float,
    intensity: float = 0.5,
    duration: float | None = None,
    loop=None,
    template="single",
    width: float | None = None,
) -> dict:
    """The animation `name` for a symbol `height` px tall and `width` wide (as tall: square; research 20's
    defaults unless given)."""
    d0, l0 = DEFAULTS[name]
    d = duration or d0
    body = BUILDERS[name](height, intensity, d, template, height if width is None else width)
    return {"duration": d, "loop": l0 if loop is None else bool(loop), **body}
