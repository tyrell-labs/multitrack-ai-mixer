#!/usr/bin/env python3
"""Diagnostic script for R-020 spectral centroid targeting fix."""
import sys
sys.path.insert(0, "/work/.tyrell/wt/fix-r020e")

import numpy as np
from mixer.synth import generate_session
from mixer.descriptors import StemData, reference_descriptors
from mixer.engine import apply_chain

# ── 1. Generate 3-stem 5s @22050Hz session ──────────────────────────────
session = generate_session(seed=42, out_dir="/tmp", sr=22050, duration=5.0)
# Trim to 3 tracks
session.tracks = session.tracks[:3]
print(f"Generated {len(session.tracks)} tracks")

# ── 2. Helper to render a stem's chain and get centroid ────────────────────
def render_centroid(track, chain=None):
    audio = track.audio[:22050*5]  # 5 seconds
    if chain is None:
        rendered, info = apply_chain(audio, session.sample_rate, None)
    else:
        rendered, info = apply_chain(audio, session.sample_rate, chain)
    desc = reference_descriptors(StemData(audio=rendered, sample_rate=session.sample_rate, channels=1, source_path='test', provenance={}))
    return desc["spectral_centroid_hz"]

# ── 3. Get initial centroids with default chains ─────────────────────────
initial_centroids = {}
for i, track in enumerate(session.tracks):
    ic = render_centroid(track)
    initial_centroids[i] = ic
    print(f"Track {i} initial centroid: {ic:.1f} Hz")

# ── 4. Test three filter variants on ALL stems ───────────────────────────
# Variants: (a) peak@1kHz, (b) peak@5kHz, (c) high_shelf@4kHz (if available)

variant_results = {}

# First get default chain structure
default_chain = None
first_track = session.tracks[0]
audio = first_track.audio[:22050*5]
if default_chain is None:
    rendered_def, info_def = apply_chain(audio, session.sample_rate, None)
    # Build a minimal chain based on _DEFAULTS
    from mixer.engine import _DEFAULTS
    default_chain = {
        "hpf_freq_hz": _DEFAULTS["hpf_freq_hz"],
        "low_shelf_freq_hz": _DEFAULTS["low_shelf_freq_hz"],
        "low_shelf_gain_db": _DEFAULTS["low_shelf_gain_db"],
        "peak_freq_hz": _DEFAULTS["peak_freq_hz"],
        "peak_gain_db": _DEFAULTS["peak_gain_db"],
        "peak_q": _DEFAULTS["peak_q"],
        "high_shelf_freq_hz": _DEFAULTS["high_shelf_freq_hz"],
        "high_shelf_gain_db": _DEFAULTS["high_shelf_gain_db"],
    }

variants = [
    {"name": "peak@1kHz", "kind": "peak_gain_db", "value": 3.0, "freq": 1000},
    {"name": "peak@5kHz", "kind": "peak_gain_db", "value": 3.0, "freq": 5000},
]

# Check if high_shelf keys exist
if "high_shelf_gain_db" in _DEFAULTS and "high_shelf_freq_hz" in _DEFAULTS:
    variants.append({
        "name": "high_shelf@4kHz",
        "kind": "high_shelf_gain_db",
        "value": 3.0,
        "freq": 4000,
    })

for var in variants:
    print(f"\n--- Testing {var['name']} ---")
    # Apply variant to ALL stems
    centroids_after = {}
    for i, track in enumerate(session.tracks):
        chain = dict(default_chain)  # copy
        # Set the variant parameter
        if var["kind"] == "peak_gain_db":
            chain["peak_gain_db"] = var["value"]
            chain["peak_freq_hz"] = var["freq"]
        elif var["kind"] == "high_shelf_gain_db":
            chain["high_shelf_gain_db"] = var["value"]
            chain["high_shelf_freq_hz"] = var["freq"]
        
        ca = render_centroid(track, chain)
        centroids_after[i] = ca
        dc = initial_centroids[i]
        delta = ca - dc
        print(f"  Track {i}: centroid before={dc:.1f} Hz, after={ca:.1f} Hz, delta={delta:+.1f} Hz")
    
    # Compute average delta across stems
    avg_delta = np.mean([centroids_after[i] - initial_centroids[i] for i in range(len(session.tracks))])
    print(f"  Average delta across stems: {avg_delta:+.1f} Hz")
    variant_results[var["name"]] = {
        "before": initial_centroids,
        "after": centroids_after,
        "avg_delta": avg_delta,
    }

# ── 5. Summary ─────────────────────────────────────────────────────────────
print("\n=== SUMMARY ===")
for name, r in variant_results.items():
    print(f"{name}: avg_delta = {r['avg_delta']:+.1f} Hz")
    if r["avg_delta"] > 100:
        print(f"  *** {name} MOVES centroid by >100 Hz ***")
    elif r["avg_delta"] > 0:
        print(f"  {name} moves centroid in right direction")
    elif r["avg_delta"] < 0:
        print(f"  {name} moves centroid wrong way")
    else:
        print(f"  {name} no significant change")
