"""Published Staresina filter settings and numerical boundary regressions."""
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from scipy.signal import filtfilt, freqz
from wonambi.detect import slowwave


class StaresinaFilterTests(TestCase):
    def test_published_band_and_three_cycle_order_at_recording_rates(self):
        for sf in (100, 128, 256, 512):
            opts = slowwave.DetectSlowWave('Staresina2015')
            raw = np.zeros(20)
            captured = []
            def capture(b, a, values):
                captured.append(b)
                return values.copy()
            with patch.object(slowwave, 'filtfilt', side_effect=capture):
                events = slowwave.detect_Staresina2015(raw, sf,
                                                     np.arange(20)/sf, opts)
            self.assertEqual(events, [])
            b = captured[0]
            self.assertEqual(len(b)-1, round(3*sf/.16))
            np.testing.assert_allclose(b, b[::-1], rtol=0, atol=1e-15)
            _, h = freqz(b, worN=np.array([0., .05, .75, 2.5]), fs=sf)
            self.assertLess(abs(h[0])**2, 1e-4)
            self.assertLess(abs(h[1])**2, 1e-4)
            self.assertAlmostEqual(abs(h[2])**2, 1., delta=.02)
            self.assertLess(abs(h[3])**2, 1e-4)

    def test_two_pass_response_preserves_so_timing_and_rejects_drift(self):
        sf = 32
        time = np.arange(180*sf)/sf
        wanted = 20*np.sin(2*np.pi*.8*time)
        raw = wanted + 40*np.cos(2*np.pi*.05*time) + 5*np.sin(2*np.pi*2.5*time)
        filtered = []
        def capture(b, a, values):
            result = filtfilt(b, a, values)
            filtered.append(result)
            return result
        with patch.object(slowwave, 'filtfilt', side_effect=capture):
            events = slowwave.detect_Staresina2015(
                raw, sf, time, slowwave.DetectSlowWave('Staresina2015'))
        core = slice(40*sf, -40*sf)
        self.assertLess(np.sqrt(np.mean((filtered[0][core]-wanted[core])**2)), .1)
        self.assertTrue(events)
        self.assertTrue(all(.8 <= event['dur'] < 2 for event in events))

    def test_startup_is_not_circularly_moved_to_recording_tail(self):
        sf = 32
        time = np.arange(180*sf)/sf
        raw = np.zeros(len(time)); raw[0] = 100
        filtered = []
        def capture(b, a, values):
            result = filtfilt(b, a, values)
            filtered.append(result)
            return result
        with patch.object(slowwave, 'filtfilt', side_effect=capture):
            slowwave.detect_Staresina2015(raw, sf, time,
                                        slowwave.DetectSlowWave('Staresina2015'))
        np.testing.assert_allclose(filtered[0][-10*sf:], 0., atol=1e-14)

    def test_native_padding_requirement_is_not_silently_shortened(self):
        sf = 32
        time = np.arange(30*sf)/sf
        with self.assertRaisesRegex(ValueError, 'padlen'):
            slowwave.detect_Staresina2015(np.zeros(len(time)), sf, time,
                                        slowwave.DetectSlowWave('Staresina2015'))
