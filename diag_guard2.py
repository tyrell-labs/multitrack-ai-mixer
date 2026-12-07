import numpy as np, os, tempfile, sys
sys.path.insert(0, ".")
from mixer.synth import generate_session
from mixer.loader import load_stem
from mixer import guard
from mixer.enhance import restore_track

SR=22050
sys.path.insert(0,"tests")
from test_enhance import degrade
