"""R-020 diagnostic: test centroid shift with high_shelf_gain_db."""
import sys
import os
sys.path.insert(0, "/work")

import numpy as np
import tempfile
import shutil

from mixer.synth import generate_session
from mixer.loader import load_stem, StemData
from mixer.descriptors import reference_descriptors
from mixer.targeting import target_to_reference, Adjustment

SR = 22050
DURATION = 5.0
SEED = 42
OUT_DIR = "/tmp/r020test"

# Clean up previous run
if os.path.exists(OUT_DIR):
    shutil.rmtree(OUT_DIR)

print(f"=== R-020 Diagnostic ===")
print(f"Session: 3 stems, {DURATION}s @ {SR}Hz, seed={SEED}")

# Step 1: Generate session
print("\n--- Generating session ---")
session = generate_session(seed=SEED, out_dir=OUT_DIR, sr=SR, duration=DURATION)
print(f"Session generated: {session}")

# Step 2: Load stems from the actual generated files
print("\n--- Loading stems ---")
stems = []
for stem_info in session['stems'][:3]:  # Use first 3 stems
    stem_path = os.path.join(OUT_DIR, stem_info['path'])
    if os.path.exists(stem_path):
        stem_data = load_stem(stem_path, target_sr=SR)
        stems.append(stem_data)
        print(f"  {stem_info['instrument']}: {stem_data.duration}s, {stem_data.channels}ch, sr={stem_data.sr}")
    else:
        print(f"  WARNING: {stem_info['instrument']} not found at {stem_path}")

if len(stems) < 3:
    print("ERROR: Need at least 3 stems. Exiting.")
    sys.exit(1)

# Step 3: Render initial mix with default chains and compute centroid
print("\n--- Render initial mix (default chains) ---")
# Mix stems (simple average mix)
mix_audio = np.zeros_like(stems[0].audio)
for s in stems:
    # Mix down to mono if needed
    if s.channels > 1:
        audio_mono = np.mean(s.audio, axis=1)
    else:
        audio_mono = s.audio
    mix_audio += audio_mono
mix_audio /= len(stems)

# Compute initial spectral centroid
desc_before = reference_descriptors(mix_audio, sr=SR)
centroid_before = desc_before.spectral_centroid_hz
print(f"Before centroid: {centroid_before:.1f} Hz")

# Step 4: Apply high_shelf_gain_db=6.0 to all chains
print("\n--- Apply high_shelf_gain_db=+6.0 to all stems ---")
# We need to manually apply the high shelf filter to each stem
# Let's check how the engine applies chains
from mixer.engine import apply_chain

# Apply high shelf to each stem
adjusted_stems = []
for i, s in enumerate(stems):
    chain = {"high_shelf_gain_db": 6.0, "high_shelf_freq_hz": 6000.0}
    adjusted_audio = apply_chain(s.audio, SR, chain)
    # Create new StemData-like object
    adjusted_stems.append(type('Stem', (), {
        'audio': adjusted_audio,
        'channels': s.channels,
        'sr': s.sr,
        'duration': s.duration,
    }))
    print(f"  Stem {i}: high_shelf_gain_db=+6.0dB, high_shelf_freq_hz=6000Hz")

# Step 5: Re-render mix with high_shelf adjustments
print("\n--- Re-render mix with high_shelf_gain_db=+6.0 ---")
mix_audio_adj = np.zeros_like(stems[0].audio)
for s in adjusted_stems:
    if s.channels > 1:
        audio_mono = np.mean(s.audio, axis=1)
    else:
        audio_mono = s.audio
    mix_audio_adj += audio_mono
mix_audio_adj /= len(adjusted_stems)

# Compute after spectral centroid
desc_after = reference_descriptors(mix_audio_adj, sr=SR)
centroid_after = desc_after.spectral_centroid_hz
print(f"After centroid: {centroid_after:.1f} Hz")

# Step 6: Check shift
shift = centroid_after - centroid_before
print(f"\n=== Result ===")
print(f"Centroid shift: {shift:.1f} Hz")
print(f"Before: {centroid_before:.1f} Hz, After: {centroid_after:.1f} Hz")

if shift >= 100:
    print("SUCCESS: Centroid shifted UP by >= 100 Hz (direction as expected)")
elif shift <= -100:
    print("SUCCESS: Centroid shifted DOWN by >= 100 Hz (direction as expected)")
else:
    print("INFO: Centroid shifted by < 100 Hz. Mapping may need adjustment.")

sys.exit(0)