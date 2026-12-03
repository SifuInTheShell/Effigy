"""Research 20's slot clips for a symbol rig (SP1: `idle`, `land`, `win`; SP2 adds the rest), procedural on the root
bone and the additive `glow` slot, from an intensity (0-1), a duration and loop. Names and default lengths: research
20 §10 (decided 2026-12-03). A looping clip ends where it begins."""

EASE = [0.42, 0.0, 0.58, 1.0]  # in and out
EASE_IN = [0.55, 0.0, 1.0, 0.45]  # falling
EASE_OUT = [0.0, 0.55, 0.45, 1.0]  # rising, settling
DEFAULTS = {"idle": (2.0, True), "land": (0.4, False), "win": (1.0, False)}


def _key(t: float, value, curve="linear") -> dict:
    return {"time": round(t, 4), "value": value, "curve": curve}


def _idle(h: float, k: float, d: float) -> dict:
    """Breathing: the symbol swells by up to 6 % and back."""
    a = 1 + 0.06 * k
    scale = [_key(0, [1.0, 1.0], EASE), _key(d / 2, [a, a], EASE), _key(d, [1.0, 1.0])]
    return {"bones": {"root": {"scale": scale}}}


def _land(h: float, k: float, d: float) -> dict:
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


def _win(h: float, k: float, d: float) -> dict:
    """Two hops, a pulse, and a flash of the additive glow over it."""
    up, pulse = 0.15 * h * k, 1 + 0.12 * k
    move = [
        _key(0, [0.0, 0.0], EASE_OUT),
        _key(0.25 * d, [0.0, up], EASE_IN),
        _key(0.5 * d, [0.0, 0.0], EASE_OUT),
        _key(0.7 * d, [0.0, 0.4 * up], EASE_IN),
        _key(0.85 * d, [0.0, 0.0]),
    ]
    scale = [_key(0, [1.0, 1.0], EASE_OUT), _key(0.25 * d, [pulse, pulse], EASE), _key(0.6 * d, [1.0, 1.0])]
    glow = [_key(0, [1.0, 1.0, 1.0, 0.0], EASE_OUT), _key(0.25 * d, [1.0, 1.0, 1.0, 0.6 * k], EASE)]
    glow.append(_key(d, [1.0, 1.0, 1.0, 0.0]))
    return {"bones": {"root": {"translate": move, "scale": scale}}, "slots": {"glow": {"color": glow}}}


BUILDERS = {"idle": _idle, "land": _land, "win": _win}


def clip(name: str, height: float, intensity: float = 0.5, duration: float | None = None, loop=None) -> dict:
    """The animation `name` for a symbol `height` px tall (research 20's defaults unless given)."""
    d0, l0 = DEFAULTS[name]
    d = duration or d0
    return {"duration": d, "loop": l0 if loop is None else bool(loop), **BUILDERS[name](height, intensity, d)}
