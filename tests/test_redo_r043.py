"""R-043 redo tests (small slice).

Tiny in-memory fixtures only: 8 samples @ 8000 Hz, no files, no network.
"""
import numpy as np

from mixer.edits import EditManager, gain_edit

SR = 8000


def _manager():
    base = np.zeros((8, 2))
    base[:, 0] = np.arange(8, dtype=np.float64) / 8.0
    base[:, 1] = np.full(8, 0.25)
    mgr = EditManager(sample_rate=SR)
    mgr.add_track("vox", base)
    return mgr, base


def test_edit_undo_redo_restores_exact_prior_state():
    mgr, base = _manager()
    edit = gain_edit("vox", 6.0)
    mgr.apply_edit(edit)
    after_edit = mgr.tracks["vox"].current_audio.copy()
    assert not np.allclose(after_edit, base)

    assert mgr.undo("vox") is True
    assert np.allclose(mgr.tracks["vox"].current_audio, base)
    assert mgr.tracks["vox"].edits == []

    assert mgr.redo("vox") is True
    assert mgr.tracks["vox"].edits == [edit]
    assert np.allclose(mgr.tracks["vox"].current_audio, after_edit)


def test_new_edit_clears_redo():
    mgr, _ = _manager()
    edit_a = gain_edit("vox", 3.0)
    edit_b = gain_edit("vox", 3.0)
    edit_c = gain_edit("vox", -6.0)
    mgr.apply_edit(edit_a)
    mgr.apply_edit(edit_b)
    assert mgr.undo("vox") is True  # undo B; redo would restore B
    assert mgr.tracks["vox"].edits == [edit_a]

    mgr.apply_edit(edit_c)  # new edit must clear redo stack
    assert mgr.redo("vox") is False
    # State is A then C (B is gone, not resurrected)
    assert mgr.tracks["vox"].edits == [edit_a, edit_c]
    assert mgr.redo() is False  # no-arg form also a no-op


def test_undo_all_clears_redo():
    mgr, base = _manager()
    mgr.apply_edit(gain_edit("vox", 6.0))
    assert mgr.undo("vox") is True
    assert mgr.tracks["vox"]._redo_stack  # redo available before undo_all

    mgr.undo_all("vox")
    assert mgr.tracks["vox"]._redo_stack == []
    assert mgr.redo("vox") is False
    assert mgr.tracks["vox"].edits == []
    assert np.allclose(mgr.tracks["vox"].current_audio, base)
