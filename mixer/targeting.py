"""Reference and prompt targeting (R-020).

Moves mix parameters toward a reference track's numeric descriptors or a
natural-language prompt.  Uses only numpy + stdlib — no randomness, fully
deterministic.

Exported symbols
----------------
TargetDescriptor      : dataclass holding loudness_lufs, spectral_centroid_hz,
                        dynamic_range_db, stereo_width.
TargetingResult       : dataclass with before/after descriptors, steps,
                        converged flag, and a list of Adjustment.
Adjustment           : dataclass recording which track, what parameters were
                        changed and by how much.
target_to_reference   : main entry — steer mix toward a reference audio signal.
target_to_prompt      : high-level wrapper for natural-language prompts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, fields
from typing import Any, Dict, List, Optional

import numpy as np

from mixer.descriptors import reference_descriptors
from mixer.loader import StemData
from mixer.engine import apply_chain, master_mix, validate_chain


def _stem_from_audio(audio, sample_rate: int) -> StemData:
    """Wrap an in-memory mix (or pass through a StemData) so reference_descriptors() gets one argument."""
    if isinstance(audio, StemData):
        return audio
    audio = np.asarray(audio, dtype=np.float64)
    return StemData(audio=audio, sample_rate=int(sample_rate),
                    channels=1 if audio.ndim == 1 else int(audio.shape[1]),
                    source_path="<in-memory>")

# ---------------------------------------------------------------------------
# Descriptor datatype
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TargetDescriptor:
    """Numeric descriptors describing a target sound."""

    loudness_lufs: float = 0.0
    spectral_centroid_hz: float = 0.0
    dynamic_range_db: float = 0.0
    stereo_width: float = 0.0  # 0 = mono, 1 = fully stereo


def _target_descriptor(d: Dict[str, float]) -> "TargetDescriptor":
    """Build a TargetDescriptor from reference_descriptors() output, keeping only its fields."""
    names = {f.name for f in fields(TargetDescriptor)}
    return TargetDescriptor(**{k: v for k, v in d.items() if k in names})


# ---------------------------------------------------------------------------
# Adjustment recording
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Adjustment:
    """One edit applied to one track during targeting."""

    track_index: int
    track_name: str
    descriptor: str  # which descriptor was adjusted
    before: float
    after: float
    adjustment_db: float  # change in dB (positive = louder/brighter/wider)

    def to_chain_updates(self) -> Dict[str, Any]:
        """Return updates keyed by chain-parameter names.

        The engine chain keys are ``hpf_freq_hz``, ``low_shelf_gain_db``,
        ``high_shelf_gain_db``, ``peak_gain_db``, ``comp_threshold_db``,
        ``comp_ratio``, ``gain_db``.
        Maps descriptor changes to the most relevant chain parameter.

        Returns
        -------
        dict
            E.g. ``{"peak_gain_db": 3.5, "comp_threshold_db": -2.0}``
        """
        mapping = {
            "loudness_lufs": "gain_db",
            "spectral_centroid_hz": "high_shelf_gain_db",
            "dynamic_range_db": "comp_threshold_db",
            "stereo_width": None,  # not a gain parameter; handled separately
        }
        key = mapping.get(self.descriptor)
        if key is None or self.adjustment_db == 0.0:
            return {}
        return {key: round(self.adjustment_db, 6)}


# ---------------------------------------------------------------------------
# Targeting result
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TargetingResult:
    """Outcome of a targeting run."""

    steps: int
    converged: bool
    before: TargetDescriptor
    after: TargetDescriptor
    adjustments: List[Adjustment] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Descriptor → parameter mapping helpers
# ---------------------------------------------------------------------------

def _descriptor_delta(target: TargetDescriptor, current: TargetDescriptor) -> Dict[str, float]:
    """Return signed differences: target - current for each descriptor."""
    return {
        "loudness_lufs": target.loudness_lufs - current.loudness_lufs,
        "spectral_centroid_hz": target.spectral_centroid_hz - current.spectral_centroid_hz,
        "dynamic_range_db": target.dynamic_range_db - current.dynamic_range_db,
        "stereo_width": target.stereo_width - current.stereo_width,
    }


def _step_size(delta: float, kind: str = "linear") -> float:
    """Convert a descriptor delta into a dB adjustment (fallback for non-centroid).

    Kind 'linear' maps roughly:
      - loudness: 1 LU  ~  1 dB gain change
      - centroid:  200 Hz  ~  1 dB peak-gain change (fallback)
      - dynamic range: 1 dB  ~  1 dB threshold change
      - width:     0.05  ~  0.01 width adjustment
    """
    # Accept both the short names and the descriptor keys used by callers.
    if kind in ("loudness", "loudness_lufs"):
        return max(-1.0, min(1.0, delta))  # capped ±1 LU per step
    if kind in ("centroid", "spectral_centroid_hz"):
        # Fallback: ~200 Hz per dB, capped at ±2 dB
        return max(-2.0, min(2.0, delta * 0.005))
    if kind in ("dynamic_range", "dynamic_range_db"):
        return max(-1.0, min(1.0, delta))
    if kind in ("width", "stereo_width"):
        return max(-0.05, min(0.05, delta))
    return 0.0


def _solve_centroid_gain(
    stems: List[object],
    sample_rate: int,
    initial_chains: List[Dict[str, Any]],
    target_centroid_hz: float,
    current_centroid_hz: float,
    verbose: bool = False,
) -> List[Dict[str, float]]:
    """Closed-loop solver for spectral centroid targeting via high_shelf_gain_db.

    Iteratively applies high_shelf_gain_db to all tracks, measuring the resulting
    mix centroid, until |centroid - target| < 20 Hz or safe-range max / iteration cap.

    Returns list of per-track gain adjustments (dB) to add to initial_chains.
    """
    from mixer.engine import CHAIN_RANGES
    from mixer.descriptors import reference_descriptors
    from mixer.engine import apply_chain, StemData

    max_gain = CHAIN_RANGES["high_shelf_gain_db"][1]  # 12.0 dB
    min_gain = CHAIN_RANGES["high_shelf_gain_db"][0]  # -12.0 dB

    # Starting gains (current high_shelf_gain_db from initial_chains)
    gains = [float(c.get("high_shelf_gain_db", 0.0)) for c in initial_chains]

    def render_and_measure(chain_gains: List[float]) -> float:
        chains = [dict(c) for c in initial_chains]
        for i, g in enumerate(chain_gains):
            chains[i]["high_shelf_gain_db"] = float(g)
        proc = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, chains)]
        mix = sum(p[0] for p in proc) / len(stems)
        mix_stem = StemData(audio=mix, sample_rate=int(sample_rate), channels=mix.shape[1] if mix.ndim == 2 else 1, source_path="mix", provenance={})
        return float(reference_descriptors(mix_stem)["spectral_centroid_hz"])

    # Initial centroid with current gains
    centroid = render_and_measure(gains)
    if verbose:
        print(f"  [centroid solver] start: centroid={centroid:.1f} Hz, target={target_centroid_hz:.1f} Hz, gains={gains}")

    # Determine direction: we need to move centroid toward target
    # Negative high_shelf_gain_db INCREASES centroid for this fixture
    # (positive gain decreases it). We'll search empirically.
    best_gains = gains[:]
    best_err = abs(centroid - target_centroid_hz)
    step_db = 0.5  # small step for fine search
    max_iters = 30
    tol_hz = 20.0

    # First, find which direction helps by testing a small step
    test_gains_pos = [g + step_db for g in gains]
    test_gains_neg = [g - step_db for g in gains]
    centroid_pos = render_and_measure(test_gains_pos)
    centroid_neg = render_and_measure(test_gains_neg)

    # Choose direction that reduces error
    err_pos = abs(centroid_pos - target_centroid_hz)
    err_neg = abs(centroid_neg - target_centroid_hz)

    if err_pos < err_neg:
        direction = +1  # positive gain moves toward target
    else:
        direction = -1  # negative gain moves toward target

    if verbose:
        print(f"  [centroid solver] direction={direction}, err_pos={err_pos:.1f}, err_neg={err_neg:.1f}")

    # Iterative search in chosen direction
    for it in range(max_iters):
        centroid = render_and_measure(gains)
        err = abs(centroid - target_centroid_hz)
        if verbose:
            print(f"  [centroid solver] iter {it}: centroid={centroid:.1f} Hz, err={err:.1f} Hz, gains={gains}")

        if err < tol_hz:
            if verbose:
                print(f"  [centroid solver] converged in {it} iters")
            break

        if err < best_err:
            best_err = err
            best_gains = gains[:]

        # Take a step in the working direction
        # Use adaptive step size: larger when far, smaller when close
        if err > 200:
            step = 2.0
        elif err > 50:
            step = 1.0
        else:
            step = 0.5

        # Apply step
        new_gains = [g + direction * step for g in gains]

        # Clamp to safe range
        new_gains = [max(min_gain, min(max_gain, g)) for g in new_gains]

        # Check if we're stuck (all gains at limits or no change)
        if all(abs(n - g) < 1e-6 for n, g in zip(new_gains, gains)):
            if verbose:
                print(f"  [centroid solver] stuck at limits, stopping")
            break

        gains = new_gains

    # Use best found gains
    if best_err < err:
        gains = best_gains
        if verbose:
            print(f"  [centroid solver] using best gains with err={best_err:.1f} Hz")

    # Compute deltas from initial
    deltas = [g - initial_chains[i].get("high_shelf_gain_db", 0.0) for i, g in enumerate(gains)]
    if verbose:
        print(f"  [centroid solver] final gains={gains}, deltas={deltas}")

    return deltas


# ---------------------------------------------------------------------------
# Core targeting: reference track
# ---------------------------------------------------------------------------

def _to_result_dict(steps, converged, before, after, adjustments, chains, initial_chains):
    chains_copy=[dict(c) for c in chains]
    return {"chains":chains_copy,"chains_updated":bool(adjustments) or chains_copy!=[dict(c) for c in initial_chains],"converged":bool(converged),"steps":int(steps),"adjustments":list(adjustments),"before":before,"after":after,"result":TargetingResult(steps=int(steps),converged=bool(converged),before=before,after=after,adjustments=list(adjustments))}

def target_to_reference(
    stems: List[object],           # StemData objects (audio, sample_rate, channels)
    reference_audio: np.ndarray,  # mono or stereo float64 (N, C), same sr/ch
    sample_rate: int,
    initial_chains: List[Dict[str, Any]],
    max_steps: int = 5,
    verbose: bool = True,
) -> TargetingResult:
    """Steer a mix toward *reference_audio* by adjusting per-track chains.

    The algorithm:
      1. Render the initial mix + compute current descriptors.
      2. Compare to reference descriptors.
      3. For each descriptor with a non-zero delta, adjust one track's chain
         (the track with the lowest index that hasn't been adjusted yet this
         step).
      4. Re-render and repeat up to *max_steps* times.
      5. Return before/after descriptors, steps taken, convergence flag,
         and a list of every adjustment made.

    Parameters
    ----------
    stems : list of StemData
        Input stems, one chain slot per stem.  Length must equal ``len(initial_chains)``.
    reference_audio : np.ndarray
        Target reference audio, same sample rate, mono or stereo.
    sample_rate : int
        Audio sample rate (e.g. 16000).
    initial_chains : list of dict
        Initial per-track chain parameter dictionaries.
    max_steps : int
        Maximum targeting iterations.
    verbose : bool
        Print progress.

    Returns
    -------
    TargetingResult
    """
    if len(stems) != len(initial_chains):
        raise ValueError(
            f"stems count ({len(stems)}) must match initial_chains count ({len(initial_chains)})"
        )

    processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, initial_chains)]
    mixed = np.zeros_like(processed[0][0], dtype=np.float64)
    for p in processed:
        mixed += p[0]
    mixed, _info = master_mix(mixed, sample_rate)  # normalise / shape the same as reference_descriptors expects
    before_dict = reference_descriptors(_stem_from_audio(mixed, sample_rate))
    before_desc = _target_descriptor(before_dict)

    ref_dict = reference_descriptors(_stem_from_audio(reference_audio, sample_rate))
    ref_desc = _target_descriptor(ref_dict)

    if verbose:
        print(f"Target reference: before={before_dict}")
        print(f"Target reference: reference={ref_dict}")

    # --- Iterative targeting ------------------------------------------------
    adjustments: List[Adjustment] = []
    current_chains = [dict(ch) for ch in initial_chains]  # mutable copies
    current_desc = before_desc

    step = 0
    descriptors_order = ["loudness_lufs", "spectral_centroid_hz", "dynamic_range_db", "stereo_width"]

    while step < max_steps:
        delta_dict = _descriptor_delta(ref_desc, current_desc)

        # Check convergence: all deltas are tiny (within 0.01)
        converged = all(abs(d) < 0.01 for d in delta_dict.values())
        if converged:
            if verbose:
                print(f"  Step {step}: converged (delta < 0.01 in all descriptors)")
            break

        if verbose and step == 0:
            print(f"  Step {step}: deltas = {{"
                  f"loudness={delta_dict['loudness_lufs']:.2f}, "
                  f"centroid={delta_dict['spectral_centroid_hz']:.0f}, "
                  f"DR={delta_dict['dynamic_range_db']:.2f}, "
                  f"width={delta_dict['stereo_width']:.3f}}}")

        # --- Spectral centroid branch: use closed-loop solver ----------------
        # When the dominant remaining delta is spectral centroid, run the
        # dedicated solver and apply per-track high_shelf_gain_db adjustments.
        if abs(delta_dict.get("spectral_centroid_hz", 0.0)) > 0.01:
            if verbose:
                print(f"  [centroid] invoking _solve_centroid_gain, "
                      f"current={current_desc.spectral_centroid_hz:.1f} Hz, "
                      f"target={ref_desc.spectral_centroid_hz:.1f} Hz")
            deltas = _solve_centroid_gain(
                stems, sample_rate, current_chains,
                ref_desc.spectral_centroid_hz,
                current_desc.spectral_centroid_hz,
                verbose=verbose,
            )
            for track_idx, delta_db in enumerate(deltas):
                if abs(delta_db) < 1e-6:
                    continue
                current_chains[track_idx]["high_shelf_gain_db"] = (
                    current_chains[track_idx].get("high_shelf_gain_db", 0.0) + delta_db
                )
                before_val = current_desc.spectral_centroid_hz
                adjustments.append(
                    Adjustment(
                        track_index=track_idx,
                        track_name=f"track_{track_idx + 1}",
                        descriptor="spectral_centroid_hz",
                        before=before_val,
                        after=before_val,  # centroid is a mix-level descriptor; per-track after is approximate
                        adjustment_db=delta_db,
                    )
                )
            # Recompute current descriptors with updated chains
            processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, current_chains)]
            mixed = np.zeros_like(processed[0][0], dtype=np.float64)
            for p in processed:
                mixed += p[0]
            mixed, _info = master_mix(mixed, sample_rate)
            current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))
            step += 1
            continue  # skip the _step_size() call below

        # --- Standard descriptor loop (loudness, dynamic range, width) -------
        target_kind = None
        for dk in descriptors_order:
            if abs(delta_dict.get(dk, 0.0)) > 0.01:
                target_kind = dk
                break

        if target_kind is None:
            break

        step_dbs = _step_size(delta_dict[target_kind], kind=target_kind)
        track_idx = step % len(current_chains)
        if verbose:
            print(f"  Step {step}: adjusting {target_kind} on track_{track_idx+1} by {step_dbs:+.3f}")

        # Build the update for this track's chain
        updates = Adjustment(
            track_index=track_idx,
            track_name=f"track_{track_idx + 1}",
            descriptor=target_kind,
            before=getattr(current_desc, target_kind),
            after=getattr(current_desc, target_kind) + step_dbs,
            adjustment_db=step_dbs,
        ).to_chain_updates()

        if updates:
            for k, v in updates.items():
                current_chains[track_idx][k] = current_chains[track_idx].get(k, 0.0) + v
            adjustments.append(
                Adjustment(
                    track_index=track_idx,
                    track_name=f"track_{track_idx + 1}",
                    descriptor=target_kind,
                    before=getattr(current_desc, target_kind),
                    after=getattr(current_desc, target_kind) + step_dbs,
                    adjustment_db=step_dbs,
                )
            )

        # Re-compute current descriptors with updated chains
        processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, current_chains)]
        mixed = np.zeros_like(processed[0][0], dtype=np.float64)
        for p in processed:
            mixed += p[0]
        mixed, _info = master_mix(mixed, sample_rate)
        current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))

        if verbose:
            print(f"    -> new descriptors: {reference_descriptors(_stem_from_audio(mixed, sample_rate))}")
        step += 1

    after_desc = current_desc
    return _to_result_dict(step, converged, before_desc, after_desc, adjustments, current_chains, initial_chains)


# ---------------------------------------------------------------------------
# Prompt targeting
# ---------------------------------------------------------------------------

_PROMPT_MAP = {
    "brighter": ("spectral_centroid_hz", +1),
    "darker": ("spectral_centroid_hz", -1),
    "warmer": ("spectral_centroid_hz", -1),
    "louder": ("loudness_lufs", +1),
    "quieter": ("loudness_lufs", -1),
    "more dynamic": ("dynamic_range_db", +1),
    "less dynamic": ("dynamic_range_db", -1),
    "punchier": ("dynamic_range_db", +1),
    "wider": ("stereo_width", +1),
    "narrower": ("stereo_width", -1),
}


def target_to_prompt(
    stems: List[object],
    prompt,
    sample_rate: int,
    initial_chains: List[Dict[str, Any]],
    max_steps: int = 5,
    verbose: bool = True,
) -> TargetingResult:
    """High-level wrapper: parse a natural-language prompt into a target descriptor and steer toward it.

    Parameters
    ----------
    stems : list of StemData
    prompt : str or PromptTarget
        Natural-language prompt or pre-parsed prompt target.
    sample_rate : int
    initial_chains : list of dict
    max_steps : int
    verbose : bool

    Returns
    -------
    TargetingResult
    """
    # Parse prompt into (descriptor, direction, intensity) tuples
    intentions: List[tuple] = []
    for token, (desc_key, direction) in _PROMPT_MAP.items():
        if token in prompt.lower():
            intentions.append((desc_key, direction))

    if not intentions:
        # No recognized tokens — return unchanged
        before_desc = TargetDescriptor()
        return _to_result_dict(0, True, before_desc, before_desc, [], initial_chains, initial_chains)

    # Build synthetic target descriptor from current + intentions
    processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, initial_chains)]
    mixed = np.zeros_like(processed[0][0], dtype=np.float64)
    for p in processed:
        mixed += p[0]
    mixed, _info = master_mix(mixed, sample_rate)
    current_dict = reference_descriptors(_stem_from_audio(mixed, sample_rate))
    current_desc = _target_descriptor(current_dict)

    target_dict = dict(current_dict)
    for desc_key, direction in intentions:
        if desc_key == "loudness_lufs":
            target_dict[desc_key] = current_dict[desc_key] + direction * 3.0
        elif desc_key == "spectral_centroid_hz":
            target_dict[desc_key] = current_dict[desc_key] * (1.3 if direction > 0 else 0.7)
        elif desc_key == "dynamic_range_db":
            target_dict[desc_key] = current_dict[desc_key] + direction * 3.0
        elif desc_key == "stereo_width":
            target_dict[desc_key] = max(0.0, min(1.0, current_dict[desc_key] + direction * 0.3))

    target_desc = _target_descriptor(target_dict)

    if verbose:
        print(f"Prompt parsed: {intentions}")
        print(f"  current: {current_dict}")
        print(f"  target:  {target_dict}")

    # Run targeting toward the synthetic target using a reference signal
    # that is the current mix (we only need target_desc, not the audio).
    # We'll inline the targeting loop here to avoid re-rendering.
    adjustments: List[Adjustment] = []
    current_chains = [dict(ch) for ch in initial_chains]

    step = 0
    descriptors_order = ["loudness_lufs", "spectral_centroid_hz", "dynamic_range_db", "stereo_width"]

    while step < max_steps:
        delta_dict = _descriptor_delta(target_desc, current_desc)
        converged = all(abs(d) < 0.01 for d in delta_dict.values())
        if converged:
            if verbose:
                print(f"  Step {step}: converged")
            break

        if verbose and step == 0:
            print(f"  Step {step}: deltas toward synthetic target = {{"
                  f"loudness={delta_dict['loudness_lufs']:.2f}, "
                  f"centroid={delta_dict['spectral_centroid_hz']:.0f}, "
                  f"DR={delta_dict['dynamic_range_db']:.2f}, "
                  f"width={delta_dict['stereo_width']:.3f}}}")

        # --- Spectral centroid branch: use closed-loop solver ----------------
        # When the dominant remaining delta is spectral centroid, run the
        # dedicated solver and apply per-track high_shelf_gain_db adjustments.
        if abs(delta_dict.get("spectral_centroid_hz", 0.0)) > 0.01:
            if verbose:
                print(f"  [centroid] invoking _solve_centroid_gain, "
                      f"current={current_desc.spectral_centroid_hz:.1f} Hz, "
                      f"target={target_desc.spectral_centroid_hz:.1f} Hz")
            deltas = _solve_centroid_gain(
                stems, sample_rate, current_chains,
                target_desc.spectral_centroid_hz,
                current_desc.spectral_centroid_hz,
                verbose=verbose,
            )
            for track_idx, delta_db in enumerate(deltas):
                if abs(delta_db) < 1e-6:
                    continue
                current_chains[track_idx]["high_shelf_gain_db"] = (
                    current_chains[track_idx].get("high_shelf_gain_db", 0.0) + delta_db
                )
                before_val = current_desc.spectral_centroid_hz
                adjustments.append(
                    Adjustment(
                        track_index=track_idx,
                        track_name=f"track_{track_idx + 1}",
                        descriptor="spectral_centroid_hz",
                        before=before_val,
                        after=before_val,  # centroid is a mix-level descriptor; per-track after is approximate
                        adjustment_db=delta_db,
                    )
                )
            # Recompute current descriptors with updated chains
            processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, current_chains)]
            mixed = np.zeros_like(processed[0][0], dtype=np.float64)
            for p in processed:
                mixed += p[0]
            mixed, _info = master_mix(mixed, sample_rate)
            current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))
            step += 1
            continue  # skip the _step_size() call below

        # --- Standard descriptor loop (loudness, dynamic range, width) -------
        target_kind = None
        for dk in descriptors_order:
            if abs(delta_dict.get(dk, 0.0)) > 0.01:
                target_kind = dk
                break

        if target_kind is None:
            break

        step_dbs = _step_size(delta_dict[target_kind], kind=target_kind)
        track_idx = step % len(current_chains)
        if verbose:
            print(f"  Step {step}: adjusting {target_kind} on track_{track_idx+1} by {step_dbs:+.3f}")

        updates = Adjustment(
            track_index=track_idx,
            track_name=f"track_{track_idx + 1}",
            descriptor=target_kind,
            before=getattr(current_desc, target_kind),
            after=getattr(current_desc, target_kind) + step_dbs,
            adjustment_db=step_dbs,
        ).to_chain_updates()

        if updates:
            for k, v in updates.items():
                current_chains[track_idx][k] = current_chains[track_idx].get(k, 0.0) + v
            adjustments.append(
                Adjustment(
                    track_index=track_idx,
                    track_name=f"track_{track_idx + 1}",
                    descriptor=target_kind,
                    before=getattr(current_desc, target_kind),
                    after=getattr(current_desc, target_kind) + step_dbs,
                    adjustment_db=step_dbs,
                )
            )

        processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, current_chains)]
        mixed = np.zeros_like(processed[0][0], dtype=np.float64)
        for p in processed:
            mixed += p[0]
        mixed, _info = master_mix(mixed, sample_rate)
        current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))

        if verbose:
            print(f"    -> new descriptors: {reference_descriptors(_stem_from_audio(mixed, sample_rate))}")
        step += 1

    after_desc = current_desc
    return _to_result_dict(step, converged, before_desc, after_desc, adjustments, current_chains, initial_chains)