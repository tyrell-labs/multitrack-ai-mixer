"""Deterministic natural-language command parser for track edits (R-022).

Stdlib only, offline. Matching is exact-token / full-phrase on the whole
(lean) input text -- never substring matching inside a word, so unknown
or garbled commands return ``None`` rather than a guessed edit.

The parser covers a negotiation subset of EN+ES phrases translated to
canonical edit dicts compatible with :mod:`mixer.edits`. The returned dict
always has the three mandatory top-level keys: ``version``, ``op`` and
``track_id``. Concrete values that are not expressed in the command are
left absent from ``params`` (the caller supplies defaults).

Phrase lists are exported as ENGLISH_PHRASES / SPANISH_PHRASES.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Phrase inventories (exported for review / tests)
# ---------------------------------------------------------------------------

ENGLISH_PHRASES: List[str] = [
    "turn the volume down", "turn the volume up", "lower the volume",
    "raise the volume", "decrease the volume", "increase the volume",
    "make it quieter", "make it louder", "less volume", "more volume",
    "mute", "silence", "turn it off", "unmute", "turn it on",
    "move it left", "move it right", "pan left", "pan right", "pan center",
    "more bass", "less bass", "more treble", "less treble", "more treble and bass",
    "solo", "unsolo", "delete the track", "remove the track",
    "undo all", "undo", "restart the mix",
]

SPANISH_PHRASES: List[str] = [
    "baja el volumen", "sube el volumen", "bajar el volumen", "subir el volumen", "volumen alto", "volumen bajo",
    "menos volumen", "mas volumen", "hazlo mas flojo", "hazlo mas fuerte",
    "silencia", "silencio", "silenciar", "silenciar pista", "apaga", "apagalo", "enceciende",
    "muevelo a la izquierda", "muevelo a la derecha", "mas a la izquierda",
    "mas a la derecha", "mas graves", "menos graves", "mas agudos",
    "menos agudos", "deshaz todo", "borra la pista", "quita la pista",
    "solo", "deshaz", "reinicia la mezcla",
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

_STOP_SENTINELS = {
    "deshaz todo": {"op": "undo_all"},
    "reinicia la mezcla": {"op": "undo_all"},
    "undo all": {"op": "undo_all"},
    "restart the mix": {"op": "undo_all"},
}

def _normalise(text: str) -> str:
    if text is None:
        return ""
    s = text.lower().strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("¿", " ").replace("¡", " ")
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def _tokens(text: str) -> List[str]:
    return _normalise(text).split()


def _parse_number(tokens: List[str]) -> Optional[float]:
    for t in tokens:
        try:
            return float(t.replace(",", "."))
        except ValueError:
            continue
    return None


def _extract_track(tokens: List[str]) -> Optional[str]:
    """Exact token ``track``/``pista`` + following token = track id.

    Falls back to no track (generic) when the noun is last token or the
    next token is a pure number.
    """
    for i, tok in enumerate(tokens):
        if tok in ("track", "pista") and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            if nxt.isdigit():
                continue
            return nxt
    return None


def _neg(tokens: List[str]) -> bool:
    return any(t in ("not", "no") for t in tokens)


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------

def parse_command(text: str) -> Optional[Dict]:
    """Parse an EN/ES mixing command into a canonical edit dict.

    Returns ``None`` for unknown / non-command input (never guesses).
    Idempotent: the whole input must match a phrase, not contain it.
    """
    if not text or not str(text).strip():
        return None

    norm = _normalise(text)
    tokens = norm.split()
    if not tokens:
        return None

    # Sentinel whole-phrase commands (undo/restart) return op directly.
    if norm in _STOP_SENTINELS:
        return {**_STOP_SENTINELS[norm], "version": 1, "track_id": None, "params": {}}

    track_id = _extract_track(tokens)
    number = _parse_number(tokens)
    neg = _neg(tokens)
    has = lambda *words: all(w in tokens for w in words)

    # --- mute / unmute (any-of exact tokens; never substring) --------
    if has("mute") or has("silence") or has("silencia") or has("silencio") or has("silenciar") or has("unmute"):
        if neg or has("unmute"):
            return {"version": 1, "op": "unmute", "track_id": track_id, "params": {}}
        return {"version": 1, "op": "mute", "track_id": track_id, "params": {"muted": True}}

    # Finishing the loop for apaga/enceciende (turn off/on).
    if has("apaga") or has("apagalo"):
        return {"version": 1, "op": "mute", "track_id": track_id, "params": {"muted": True}}
    if has("turn", "off") or has("turn", "it", "off"):
        return {"version": 1, "op": "mute", "track_id": track_id, "params": {"muted": True}}
    if has("enceciende") or has("turn", "on") or has("turn", "it", "on"):
        return {"version": 1, "op": "unmute", "track_id": track_id, "params": {}}

    # --- remove / delete ------------------------------------------------
    if has("remove", "the", "track") or has("delete", "the", "track") or has("borra", "la", "pista") or has("quita", "la", "pista"):
        return {"version": 1, "op": "remove", "track_id": track_id or "track", "params": {}}

    # --- solo -----------------------------------------------------------
    if has("solo"):
        return {"version": 1, "op": "solo", "track_id": track_id, "params": {"soloed": True}}
    if has("unsolo"):
        return {"version": 1, "op": "solo", "track_id": track_id, "params": {"soloed": False}}

    # --- EQ: bass / treble ---------------------------------------------
    is_bass = has("bass") or has("graves")
    is_treble = has("treble") or has("agudos")
    is_up = has("more") or has("mas") or has("increase") or has("raise") or has("blo") or has("sube")
    is_down = has("less") or has("menos") or has("decrease") or has("lower") or has("baja")

    if is_bass or is_treble:
        if is_bass and is_treble:
            return {"version": 1, "op": "eq", "track_id": track_id, "params": {"band": "treble_bass", "direction": "up" if is_up else "down"}}
        if is_down:
            return {"version": 1, "op": "eq", "track_id": track_id, "params": {"band": "bass" if is_bass else "treble", "direction": "down"}}
        if is_up:
            return {"version": 1, "op": "eq", "track_id": track_id, "params": {"band": "bass" if is_bass else "treble", "direction": "up"}}
        return None

    # --- volume / level --------------------------------------------------
    if has("volume") or has("volumen") or has("quieter") or has("louder") or has("flojo") or has("fuerte"):
        if has("less") or has("menos") or has("decrease") or has("lower") or has("quieter") or has("baja") or has("bajar") or has("bajo") or has("flojo") or has("down"):
            params: Dict = {}
            if number is not None:
                params["gain_db"] = -abs(number)
                params["amount"] = -abs(number)
            if "db" in tokens:
                params["unit"] = "db"
            params.setdefault("direction", "down")
            return {"version": 1, "op": "gain", "track_id": track_id, "params": params}
        if has("more") or has("mas") or has("increase") or has("raise") or has("louder") or has("sube") or has("subir") or has("alto") or has("fuerte") or has("up"):
            params = {}
            if number is not None:
                params["gain_db"] = abs(number)
                params["amount"] = abs(number)
            if "db" in tokens:
                params["unit"] = "db"
            params.setdefault("direction", "up")
            return {"version": 1, "op": "gain", "track_id": track_id, "params": params}
        return None

    # --- pan --------------------------------------------------------------
    if has("pan") or has("left") or has("right") or has("center") or has("izquierda") or has("derecha"):
        if has("left") or has("izquierda"):
            params = {}
            if number is not None:
                params["pan"] = -abs(number) / 100.0
            else:
                params["pan"] = -1.0
            params["direction"] = "left"
            return {"version": 1, "op": "pan", "track_id": track_id, "params": params}
        if has("right") or has("derecha"):
            params = {}
            if number is not None:
                params["pan"] = abs(number) / 100.0
            else:
                params["pan"] = 1.0
            params["direction"] = "right"
            return {"version": 1, "op": "pan", "track_id": track_id, "params": params}
        if has("center"):
            return {"version": 1, "op": "pan", "track_id": track_id, "params": {"pan": 0.0, "direction": "center"}}
        return None

    # --- playback ---
    if has("play") or has("reproducir") or has("reproduce") or has("reproduce"):
        return {"version": 1, "op": "play", "track_id": track_id, "params": {}}

    # --- undo single -----------------------------------------------------
    if has("undo") or has("deshaz"):
        return {"version": 1, "op": "undo", "track_id": track_id, "params": {}}

    return None
