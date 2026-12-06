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
        ``peak_gain_db``, ``comp_threshold_db``, ``comp_ratio``, ``gain_db``.
        Maps descriptor changes to the most relevant chain parameter.

        Returns
        -------
        dict
            E.g. ``{"peak_gain_db": 3.5, "comp_threshold_db": -2.0}``
        """
        mapping = {
            "loudness_lufs": "gain_db",
            "spectral_centroid_hz": "peak_gain_db",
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
    """Convert a descriptor delta into a dB adjustment.

    Kind 'linear' maps roughly:
      - loudness: 1 LU  ~  1 dB gain change
      - centroid:  200 Hz  ~  1 dB peak-gain change
      - dynamic range: 1 dB  ~  1 dB threshold change
      - width:     0.05  ~  0.01 width adjustment
    """
    # Accept both the short names and the descriptor keys used by callers.
    if kind in ("loudness", "loudness_lufs"):
        return max(-1.0, min(1.0, delta))  # capped ±1 LU per step
    if kind in ("centroid", "spectral_centroid_hz"):
        return max(-2.0, min(2.0, delta * 0.8))  # scaled
    if kind in ("dynamic_range", "dynamic_range_db"):
        return max(-1.0, min(1.0, delta))
    if kind in ("width", "stereo_width"):
        return max(-0.05, min(0.05, delta))
    return 0.0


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
        Initial per-track chain parameters.  Each dict keys are
        ``hpf_freq_hz``, ``low_shelf_gain_db``, ``peak_gain_db``,
        ``comp_threshold_db``, ``comp_ratio``, ``gain_db``.
    max_steps : int
        Maximum number of iterative adjustment loops.
    verbose : bool
        If True, prints before/after descriptor values.

    Returns
    -------
    TargetingResult
        See the datatype definition above.
    """
    if len(stems) != len(initial_chains):
        raise ValueError(
            f"stems count ({len(stems)}) must match initial_chains count ({len(initial_chains)})"
        )

    # --- Render initial mix and compute descriptors -------------------------
    processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, initial_chains)]
    # Mix down: sum all tracks, divide by count (simple additive mix)
    mixed = np.zeros_like(processed[0][0], dtype=np.float64)
    for p in processed:
        mixed += p[0]
    mixed = mixed / len(stems)

    before_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))
    before_dict = {
        "loudness_lufs": before_desc.loudness_lufs,
        "spectral_centroid_hz": before_desc.spectral_centroid_hz,
        "dynamic_range_db": before_desc.dynamic_range_db,
        "stereo_width": before_desc.stereo_width,
    }

    # --- Compute reference descriptors --------------------------------------
    ref_desc_raw = reference_descriptors(_stem_from_audio(reference_audio, sample_rate))
    ref_desc = _target_descriptor(ref_desc_raw)
    ref_dict = {
        "loudness_lufs": ref_desc.loudness_lufs,
        "spectral_centroid_hz": ref_desc.spectral_centroid_hz,
        "dynamic_range_db": ref_desc.dynamic_range_db,
        "stereo_width": ref_desc.stereo_width,
    }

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

        if verbose and step < 2:
            print(f"  Step {step}: deltas = {{"
                  f"loudness={delta_dict['loudness_lufs']:.2f}, "
                  f"centroid={delta_dict['spectral_centroid_hz']:.0f}, "
                  f"DR={delta_dict['dynamic_range_db']:.2f}, "
                  f"width={delta_dict['stereo_width']:.3f}}}")

        # Apply one adjustment per step: pick the largest-delta descriptor,
        # pick the lowest-index track not yet adjusted this step.
        target_kind = None
        for dk in descriptors_order:
            if abs(delta_dict[dk]) > 0.01:
                target_kind = dk
                break

        if target_kind is None:
            if verbose:
                print(f"  Step {step}: no significant delta, stopping")
            break

        # Determine adjustment amount
        step_dbs = _step_size(delta_dict[target_kind], kind=target_kind)

        # Pick track: cycle through tracks, preferring those not adjusted recently
        track_idx = step % len(stems)
        track_name = f"track_{track_idx + 1}"

        # Build the update for this track's chain
        updates = Adjustment(
            track_index=track_idx,
            track_name=track_name,
            descriptor=target_kind,
            before=getattr(current_desc, target_kind),
            after=getattr(current_desc, target_kind) + step_dbs,
            adjustment_db=step_dbs,
        ).to_chain_updates()

        if updates:
            # Apply the update to the track's chain
            current_chains[track_idx].update(updates)

            # Record the adjustment
            new_after = getattr(current_desc, target_kind) + step_dbs
            adjustments.append(
                Adjustment(
                    track_index=track_idx,
                    track_name=track_name,
                    descriptor=target_kind,
                    before=getattr(current_desc, target_kind),
                    after=new_after,
                    adjustment_db=step_dbs,
                )
            )

            # Re-compute current descriptors with updated chains
            processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, current_chains)]
            mixed = np.zeros_like(processed[0][0], dtype=np.float64)
            for p in processed:
                mixed += p[0]
            mixed = mixed / len(stems)

            current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))
        else:
            # No update applied (e.g. width), just advance
            pass

        step += 1

    after_desc = current_desc

    result = TargetingResult(
        steps=step,
        converged=converged if step < max_steps else False,
        before=before_desc,
        after=after_desc,
        adjustments=adjustments,
    )

    # --- Verbose output ------------------------------------------------------
    if verbose:
        print()
        print("  " + "=" * 50)
        print("  R-020 Targeting Result")
        print("  " + "=" * 50)
        print(f"  Steps taken    : {result.steps}")
        print(f"  Converged      : {result.converged}")
        print()
        print("  Before descriptors:")
        for k, v in before_dict.items():
            print(f"    {k:>20s}: {v:>12.2f}")
        print()
        print("  After descriptors:")
        for k, v in {
            "loudness_lufs": after_desc.loudness_lufs,
            "spectral_centroid_hz": after_desc.spectral_centroid_hz,
            "dynamic_range_db": after_desc.dynamic_range_db,
            "stereo_width": after_desc.stereo_width,
        }.items():
            print(f"    {k:>20s}: {v:>12.2f}")
        print()
        print("  Adjustments made ({:d}):".format(len(result.adjustments)))
        for a in result.adjustments:
            updates_str = ", ".join(
                f"{k}={v:.2f}" for k, v in a.to_chain_updates().items() if v is not None
            ) or "(no gain change)"
            print(f"    Track {a.track_index} ({a.track_name}): {a.descriptor} "
                  f"{a.before:.2f} -> {a.after:.2f} (+{a.adjustment_db:.2f} dB) [{updates_str}]")
        print("  " + "=" * 50)

    return _to_result_dict(result.steps,result.converged,result.before,result.after,result.adjustments,current_chains,initial_chains)


# ---------------------------------------------------------------------------
# Prompt-targeting wrapper
# ---------------------------------------------------------------------------

# Mapping from natural-language intent to descriptor kind + direction
_PROMPT_MAP = {
    "louder": ("loudness_lufs", 1.0),     # increase loudness
    "quieter": ("loudness_lufs", -1.0),
    "brighter": ("spectral_centroid_hz", 1.0),
    "darker": ("spectral_centroid_hz", -1.0),
    "more dynamic": ("dynamic_range_db", 1.0),
    "less dynamic": ("dynamic_range_db", -1.0),
    "wider": ("stereo_width", 1.0),
    "narrower": ("stereo_width", -1.0),
}

_INTENSITY_WEIGHT = 1.0  # dB per prompt intensity unit


def _parse_prompt_intensity(prompt: str) -> float:
    """Very rough intensity scaling from the prompt text.

    Looks for adverbs like 'a lot', 'very', 'slightly' and scales the base
    adjustment.  This is intentionally simple — a full NLP parser is out of
    scope for R-020.
    """
    prompt_lower = prompt.lower()
    if "very" in prompt_lower or "a lot" in prompt_lower:
        return 1.5
    if "slightly" in prompt_lower or "a bit" in prompt_lower:
        return 0.5
    return 1.0


def target_to_prompt(
    stems: List[object],
    prompt: str,
    sample_rate: int,
    initial_chains: List[Dict[str, Any]],
    max_steps: int = 3,
    verbose: bool = True,
) -> TargetingResult:
    """Target a mix using a natural-language prompt.

    The prompt is parsed into one or more descriptor adjustments.  Each
    adjustment follows the same iterative algorithm as ``target_to_reference``.

    Parameters
    ----------
    stems : list of StemData
    prompt : str
        Natural-language intent, e.g. ``"make it louder and brighter"``,
        ``"more dynamic and narrower"``.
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
            intensity = _parse_prompt_intensity(prompt)
            intentions.append((desc_key, direction * intensity))

    if not intentions:
        if verbose:
            print("  No recognised prompt tokens; returning unchanged mix.")
        # Return result with zero adjustments
        from mixer.descriptors import reference_descriptors
        mixed_raw = np.zeros_like(
            apply_chain(stems[0].audio, sample_rate, initial_chains[0])[0],
            dtype=np.float64,
        )
        for s in stems[1:]:
            p = apply_chain(s.audio, sample_rate, initial_chains[0])
            mixed_raw += p[0]
        mixed_raw = mixed_raw / len(stems)
        init_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed_raw, sample_rate)))
        return _to_result_dict(0,True,init_desc,init_desc,[],initial_chains,initial_chains)

    if verbose:
        print(f"  Prompt parsed into intentions: {intentions}")

    # Run iterative targeting using the first intention as the primary driver,
    # applying subsequent intentions as secondary corrections.
    # For simplicity, we run the reference-targeting loop but substitute the
    # reference descriptor with a synthetic one built from the prompt.

    # Build a synthetic target descriptor from the prompt intentions
    synthetic_target = TargetDescriptor(
        loudness_lufs=0.0,
        spectral_centroid_hz=0.0,
        dynamic_range_db=0.0,
        stereo_width=0.0,
    )
    updated = {}
    for desc_key, delta in intentions:
        updated[desc_key] = getattr(synthetic_target, desc_key) + delta
    synthetic_target = TargetDescriptor(**{**synthetic_target.__dict__, **updated})

    if verbose:
        print(f"  Synthetic target descriptor: loudness={synthetic_target.loudness_lufs:.2f}, "
              f"centroid={synthetic_target.spectral_centroid_hz:.0f}, "
              f"DR={synthetic_target.dynamic_range_db:.2f}, width={synthetic_target.stereo_width:.3f}")

    # Now delegate to the reference-targeting core, but we need a reference audio
    # signal.  Generate a tiny synthetic reference that has approximately the
    # desired descriptors.  We do this by creating a short signal with the
    # right spectral centroid via different frequency content.
    # For now, just run the iterative adjustment with the synthetic target
    # compared against the current mix.

    # Reuse the same algorithm as target_to_reference but compare against
    # synthetic target instead of reference_audio
    if len(stems) != len(initial_chains):
        raise ValueError(
            f"stems count ({len(stems)}) must match initial_chains count ({len(initial_chains)})"
        )

    processed = [apply_chain(s.audio, sample_rate, c) for s, c in zip(stems, initial_chains)]
    mixed = np.zeros_like(processed[0][0], dtype=np.float64)
    for p in processed:
        mixed += p[0]
    mixed = mixed / len(stems)

    before_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))

    current_chains = [dict(ch) for ch in initial_chains]
    current_desc = before_desc

    step = 0
    descriptors_order = ["loudness_lufs", "spectral_centroid_hz", "dynamic_range_db", "stereo_width"]
    adjustments: List[Adjustment] = []

    while step < max_steps:
        # Delta toward synthetic target
        delta_dict = {
            k: getattr(synthetic_target, k) - getattr(current_desc, k)
            for k in descriptors_order
        }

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

        # Pick the largest delta descriptor
        target_kind = None
        for dk in descriptors_order:
            if abs(delta_dict[dk]) > 0.01:
                target_kind = dk
                break

        if target_kind is None:
            if verbose:
                print(f"  Step {step}: no significant delta, stopping")
            break

        step_dbs = _step_size(delta_dict[target_kind], kind=target_kind)
        track_idx = step % len(stems)
        track_name = f"track_{track_idx + 1}"

        updates = Adjustment(
            track_index=track_idx,
            track_name=track_name,
            descriptor=target_kind,
            before=getattr(current_desc, target_kind),
            after=getattr(current_desc, target_kind) + step_dbs,
            adjustment_db=step_dbs,
        ).to_chain_updates()

        if updates:
            current_chains[track_idx].update(updates)
            adjustments.append(
                Adjustment(
                    track_index=track_idx,
                    track_name=track_name,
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
            mixed = mixed / len(stems)

            current_desc = _target_descriptor(reference_descriptors(_stem_from_audio(mixed, sample_rate)))
        else:
            pass

        step += 1

    after_desc = current_desc

    result = TargetingResult(
        steps=step,
        converged=converged if step < max_steps else False,
        before=before_desc,
        after=after_desc,
        adjustments=adjustments,
    )

    if verbose:
        print()
        print("  " + "=" * 50)
        print("  R-020 Prompt Targeting Result")
        print("  " + "=" * 50)
        print(f"  Steps taken    : {result.steps}")
        print(f"  Converged      : {result.converged}")
        print()
        print("  Before descriptors:")
        for k, v in {
            "loudness_lufs": before_desc.loudness_lufs,
            "spectral_centroid_hz": before_desc.spectral_centroid_hz,
            "dynamic_range_db": before_desc.dynamic_range_db,
            "stereo_width": before_desc.stereo_width,
        }.items():
            print(f"    {k:>20s}: {v:>12.2f}")
        print()
        print("  After descriptors:")
        for k, v in {
            "loudness_lufs": after_desc.loudness_lufs,
            "spectral_centroid_hz": after_desc.spectral_centroid_hz,
            "dynamic_range_db": after_desc.dynamic_range_db,
            "stereo_width": after_desc.stereo_width,
        }.items():
            print(f"    {k:>20s}: {v:>12.2f}")
        print()
        print("  Adjustments made ({:d}):".format(len(result.adjustments)))
        for a in result.adjustments:
            updates_str = ", ".join(
                f"{k}={v:.2f}" for k, v in a.to_chain_updates().items() if v is not None
            ) or "(no gain change)"
            print(f"    Track {a.track_index} ({a.track_name}): {a.descriptor} "
                  f"{a.before:.2f} -> {a.after:.2f} (+{a.adjustment_db:.2f} dB) [{updates_str}]")
        print("  " + "=" * 50)

    return _to_result_dict(result.steps,result.converged,result.before,result.after,result.adjustments,current_chains,initial_chains)
