"""Self-tests for the audio pipeline.

Run with ``python -m aeaudio.selftest``.  These are the tests that catch the
failures a listening test would catch late: a filter that blows up, a
normaliser that clips, a WAV writer that mislabels its header, a generator
that is not deterministic, or a quality gate that cannot detect the defect it
claims to.

Standard library only, like the rest of the pack.
"""

from __future__ import annotations

import os
import tempfile
import unittest

from . import dsp, spectral, wavio, voices
from .catalogue import CATEGORY_MIX, EVENTS, all_sounds, batch_sounds
from .build import postprocess, render
from .dsp import SR
from .verify import analyse


class DspTests(unittest.TestCase):
    def test_db_roundtrip(self):
        for db in (-60.0, -12.0, -3.0, 0.0):
            self.assertAlmostEqual(dsp.lin_to_db(dsp.db_to_lin(db)), db, 9)

    def test_sine_rms(self):
        n = 4096
        b = dsp.sine(n, 441.0, amp=0.5)
        # RMS of a sine is amplitude / sqrt(2), allowing for a non-integer
        # number of cycles in the window
        self.assertAlmostEqual(dsp.rms(b), 0.5 / 2 ** 0.5, 2)

    def test_sine_sweep_ends_at_target(self):
        b = dsp.sine_sweep(2048, 200.0, 800.0)
        self.assertLess(dsp.peak(b), 1.01)
        # zero crossings should roughly triple as the pitch quadruples
        z = spectral.zero_crossing_rate(b)
        est = z * SR / 2.0
        self.assertGreater(est, 200.0)
        self.assertLess(est, 800.0)

    def test_fade_reaches_zero(self):
        b = dsp.sine(2048, 300.0, amp=1.0)
        dsp.fade(b, 0.01, 0.01)
        self.assertLess(abs(b[0]), 1e-6)
        self.assertLess(abs(b[-1]), 1e-6)

    def test_normalize_peak(self):
        b = dsp.sine(4096, 300.0, amp=0.01)
        dsp.normalize_peak(b, -6.0)
        self.assertAlmostEqual(dsp.lin_to_db(dsp.peak(b)), -6.0, 2)

    def test_modal_is_stable(self):
        b = dsp.modal(8192, ((300.0, 0.05, 1.0), (1200.0, 0.02, 0.5)),
                      dsp.Rng(1), detune=0.01)
        self.assertEqual(len(b), 8192)
        p = dsp.peak(b)
        self.assertLess(p, 2.0)
        self.assertGreater(p, 0.01)

    def test_biquad_lowpass_reduces_high_band(self):
        rng = dsp.Rng(3)
        b = dsp.white(8192, rng)
        before = spectral.band_energy_db(b, SR, 4000.0, 12000.0)
        dsp.biquad(b, "lp", 800.0, 0.707)
        after = spectral.band_energy_db(b, SR, 4000.0, 12000.0)
        self.assertLess(after, before - 10.0)

    def test_wrap_tail_folds_energy(self):
        loop = 1000
        src = dsp.zeros(1500)
        src[1200] = 1.0          # a single impulse beyond the loop point
        out = dsp.wrap_tail([src], loop)
        self.assertEqual(len(out[0]), loop)
        self.assertAlmostEqual(out[0][200], 1.0, 6)
        self.assertAlmostEqual(sum(out[0]), 1.0, 6)


class WavTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="aeaudio_test_")

    def _path(self, name):
        return os.path.join(self.dir, name)

    def test_roundtrip(self):
        b = dsp.sine(4410, 440.0, amp=0.5)
        p = self._path("tone.wav")
        wavio.write_wav(p, [b], SR, dither_seed=1)
        info = wavio.parse_wav(p)
        self.assertEqual(info["frames"], 4410)
        self.assertEqual(info["fmt"]["channels"], 1)
        self.assertEqual(info["fmt"]["bits"], 16)
        self.assertEqual(info["fmt"]["sample_rate"], SR)
        self.assertAlmostEqual(info["duration"], 0.1, 6)
        back, sr = wavio.read_mono(p)
        self.assertEqual(sr, SR)
        err = max(abs(back[i] - b[i]) for i in range(len(b)))
        self.assertLess(err, 2.0 / 32768.0)

    def test_stereo_roundtrip(self):
        a = dsp.sine(1000, 300.0)
        b = dsp.sine(1000, 500.0)
        p = self._path("st.wav")
        wavio.write_wav(p, [a, b], SR, dither_seed=2)
        info = wavio.parse_wav(p)
        self.assertEqual(info["fmt"]["channels"], 2)
        self.assertEqual(info["frames"], 1000)

    def test_rejects_rubbish(self):
        p = self._path("bad.wav")
        with open(p, "wb") as fh:
            fh.write(b"not a wave file at all, not even close")
        with self.assertRaises(ValueError):
            wavio.parse_wav(p)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="aeaudio_gate_")

    def test_detects_clipping(self):
        b = dsp.sine(4410, 300.0, amp=1.6)
        for i in range(len(b)):
            b[i] = max(-1.0, min(1.0, b[i]))
        p = os.path.join(self.dir, "clip.wav")
        wavio.write_wav(p, [b], SR, dither_seed=1)
        a = analyse(p)
        self.assertGreater(a["clipped"], 0)
        self.assertGreaterEqual(a["peak_dbfs"], -0.01)

    def test_detects_seam(self):
        n = 4410
        b = dsp.sine(n, 300.0, amp=0.5)
        # a step right at the end, so the wrap point is discontinuous
        for i in range(n - 50, n):
            b[i] += 0.4
        p = os.path.join(self.dir, "seam.wav")
        wavio.write_wav(p, [b], SR, dither_seed=1)
        info = analyse(p)
        self.assertGreater(info["seam"]["seam_score"], 1.0)
        self.assertGreater(info["seam"]["wrap_d2"], 0.3)

    def test_clean_loop_has_low_seam(self):
        n = 4410
        b = dsp.sine(n, 300.0, amp=0.5)   # exactly 30 cycles in 0.1 s
        p = os.path.join(self.dir, "loop.wav")
        wavio.write_wav(p, [b], SR, dither_seed=1)
        info = analyse(p)
        self.assertLess(info["seam"]["seam_score"], 1.0)
        self.assertLess(info["seam"]["wrap_d2"], 0.05)

    def test_detects_dc(self):
        b = dsp.zeros(4410)
        for i in range(len(b)):
            b[i] = 0.3
        p = os.path.join(self.dir, "dc.wav")
        wavio.write_wav(p, [b], SR, dither_seed=1)
        info = analyse(p)
        self.assertGreater(abs(info["dc"]), 0.25)


class CatalogueTests(unittest.TestCase):
    def test_ids_unique(self):
        sounds = all_sounds()
        ids = [s.id for s in sounds]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_event_known(self):
        for s in all_sounds():
            self.assertIn(s.event, EVENTS, s.id)

    def test_category_known(self):
        for s in all_sounds():
            self.assertIn(s.category, CATEGORY_MIX, s.id)

    def test_channel_layout(self):
        for s in all_sounds():
            if s.category == "music":
                self.assertEqual(s.channels, 2, s.id)
            else:
                self.assertEqual(s.channels, 1, s.id)

    def test_loops_are_declared(self):
        for s in all_sounds():
            if s.category in ("music", "ambience"):
                self.assertTrue(s.loop, s.id)
                self.assertEqual(s.loop_mode, "forward", s.id)
            else:
                self.assertFalse(s.loop, s.id)

    def test_batches_cover_the_pack(self):
        covered = set()
        for name in ("impacts", "projectiles", "weapons", "footsteps",
                     "battle", "ui", "loops"):
            covered |= {s.id for s in batch_sounds(name)}
        self.assertEqual(covered, {s.id for s in all_sounds()})

    def test_event_selector_consistency(self):
        for s in all_sounds():
            meta = EVENTS[s.event]
            if meta["selector"] == "none":
                self.assertEqual(s.selector_value, "none", s.id)
            else:
                self.assertNotEqual(s.selector_value, "none", s.id)


class DeterminismTests(unittest.TestCase):
    def test_same_seed_same_audio(self):
        sound = [s for s in all_sounds() if s.id == "sword_impact_medieval_01"][0]
        a = render(sound, dsp.Rng(dsp.seed_from(sound.id)))
        b = render(sound, dsp.Rng(dsp.seed_from(sound.id)))
        self.assertEqual(len(a[0]), len(b[0]))
        self.assertEqual(a[0], b[0])

    def test_different_seed_differs(self):
        sound = [s for s in all_sounds() if s.id == "club_impact_stone_01"][0]
        a = render(sound, dsp.Rng(1))
        b = render(sound, dsp.Rng(2))
        self.assertNotEqual(list(a[0]), list(b[0]))

    def test_variants_differ(self):
        sounds = [s for s in all_sounds()
                  if s.event == "combat.melee_hit" and s.era == "stone"]
        blocks = [render(s, dsp.Rng(dsp.seed_from(s.id)))[0] for s in sounds]
        self.assertNotEqual(list(blocks[0]), list(blocks[1]))
        self.assertNotEqual(list(blocks[1]), list(blocks[2]))


class PostProcessTests(unittest.TestCase):
    def test_never_exceeds_headroom(self):
        sound = [s for s in all_sounds() if s.id == "gunfire"][:0]
        sound = [s for s in all_sounds() if s.event == "combat.gunshot"][0]
        block = render(sound, dsp.Rng(9))
        postprocess(sound, block)
        self.assertLessEqual(dsp.block_peak(block), dsp.db_to_lin(-0.29))
        self.assertGreaterEqual(block[0].__len__(), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
