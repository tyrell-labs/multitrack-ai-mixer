"""mixer — phase-1 analysis core (R-012/R-014/R-015/R-016).

Spec: docs/phase1-contract.md. See docs/ARCHETYPES.md for the
non-generalisation disclaimer that applies to the detector.
"""
from .loader import (
    InvalidAudioFileError, LoaderError, MixerError, StemData,
    UnsupportedFormatError, load_stem, resample,
)
from .synth import generate_session, INSTRUMENTS
from .detect import detect_instrument
from .descriptors import reference_descriptors

__version__ = "0.1.1"
__all__ = [
    "StemData", "load_stem", "resample", "UnsupportedFormatError", "LoaderError",
    "MixerError", "InvalidAudioFileError", "generate_session", "INSTRUMENTS",
    "detect_instrument", "reference_descriptors",
]
