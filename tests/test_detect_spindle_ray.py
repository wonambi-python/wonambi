"""Ray V3 numerical and API checks without private recording fixtures.

These regressions do not replace the pending identical-input MATLAB check.
"""
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from wonambi import ChanTime
from wonambi.detect import DetectSpindle
from wonambi.detect.spindle import (
    RAY_REFERENCE_COMMIT, _ray_envelope, _ray_normalize, _ray_selection,
    _ray_threshold, detect_Ray2015,
)


def signal():
    sf = 128
    time = np.arange(120 * sf) / sf
    rng = np.random.RandomState(902)
    raw = 3 * rng.normal(size=len(time)) + 10 * np.sin(2 * np.pi * 2 * time)
    for center in np.arange(10, 120, 10):
        raw += (45 * np.exp(-((time - center) / .25) ** 2) *
                np.sin(2 * np.pi * 13.5 * time))
    return raw, sf, time


def data(raw, sf, time):
    obj = ChanTime()
    obj.s_freq = sf
    obj.data = np.empty(1, dtype=object)
    obj.data[0] = np.asarray(raw).reshape(-1, len(time))
    obj.axis['time'] = np.empty(1, dtype=object)
    obj.axis['time'][0] = time
    obj.axis['chan'] = np.empty(1, dtype=object)
    obj.axis['chan'][0] = np.array(['C' + str(i) for i in
                                    range(len(obj.data[0]))])
    return obj


class RayV3Tests(TestCase):
    def test_existing_method_name_has_updated_defaults(self):
        opts = DetectSpindle('Ray2015')
        self.assertEqual(opts.duration, (.5, 3))
        self.assertEqual(opts.det_thresh, 2.3)
        self.assertEqual(opts.sel_thresh, .1)
        self.assertEqual(opts.cdemod, dict(freq=13.5, bandwidth=5, order=4))
        self.assertFalse(hasattr(opts, 'det_butter'))
        self.assertFalse(hasattr(opts, 'zscore'))

    def test_carrier_power_and_as_written_bandwidth(self):
        sf = 128
        time = np.arange(60 * sf) / sf
        opts = DetectSpindle('Ray2015')
        center = _ray_envelope(10 * np.cos(2*np.pi*13.5*time), sf,
                               opts.cdemod)
        off_center = _ray_envelope(10 * np.cos(2*np.pi*17.5*time), sf,
                                   opts.cdemod)
        np.testing.assert_allclose(center[1280:-1280], 25, rtol=2e-5,
                                   atol=1e-4)
        self.assertLess(off_center[1280:-1280].mean(), .03)

    def test_masked_samples_do_not_change_period_baseline(self):
        values = np.array([2., 4., 6., 100000., 100., 120., 140.])
        included = np.array([1, 1, 1, 0, 1, 1, 1], dtype=bool)
        z = _ray_normalize(values, [(0, 4), (4, 7)], included)
        np.testing.assert_allclose(z[[0, 1, 2, 4, 5, 6]], [0, 0, 1, 0, 0, 1])
        self.assertTrue(np.isnan(z[3]))

    def test_constant_and_single_sample_periods(self):
        z = _ray_normalize(np.ones(5), [(0, 4), (4, 5)],
                           np.ones(5, dtype=bool))
        self.assertTrue(np.isnan(z).all())

    def test_threshold_extension_strict_duration_and_duplicate_marker(self):
        z = np.zeros(30)
        z[5:15] = .4
        z[9] = 3
        self.assertEqual(_ray_threshold(z, 10, (.5, 2), 2.3, .1, .1, .25),
                         [(5, 15)])
        self.assertEqual(_ray_threshold(z, 10, (1, 2), 2.3, .1, .1, .25), [])
        self.assertEqual(_ray_threshold(z, 10, (.5, 1), 2.3, .1, .1, .25), [])
        self.assertEqual(_ray_threshold(z, 10, (.5, 2), 2.3, .1, .1, .25,
                                        initial_event_start=5), [])

    def test_peak_height_must_exceed_the_reference_threshold(self):
        for peak,expected in [(np.nextafter(2.3,0),[]),(2.3,[]),
                              (np.nextafter(2.3,np.inf),[(5,15)])]:
            z=np.zeros(30);z[5:15]=.4;z[9]=peak
            with self.subTest(peak=peak):
                self.assertEqual(_ray_threshold(z,10,(.5,2),2.3,.1,.1,.25),expected)

    def test_native_boundaries_may_span_masked_samples(self):
        z = np.zeros(30)
        z[5:15] = .4
        z[9] = 3
        z[11] = np.nan
        self.assertEqual(_ray_threshold(z, 10, (.5, 2), 2.3, .1, .1, .25),
                         [(5, 15)])

    def test_class_uses_original_signal_and_native_time_convention(self):
        raw, sf, time = signal()
        raw += 10
        obj = data(raw, sf, time + 500)
        with patch('wonambi.detect.spindle._ray_envelope',
                   wraps=_ray_envelope) as filtering:
            detected = DetectSpindle('Ray2015')(obj)
        np.testing.assert_array_equal(filtering.call_args[0][0], raw)
        self.assertGreater(len(detected.events), 3)
        for event in detected.events:
            self.assertAlmostEqual(event['end'] - event['start'] + 1/sf,
                                   event['dur'])
            self.assertLessEqual(event['start'], event['peak_time'])
            self.assertLessEqual(event['peak_time'], event['end'])
            self.assertGreater(event['dur'], .5)
            self.assertLess(event['dur'], 3)

    def test_synthetic_intervals_match_frozen_python_reference(self):
        # These are Python regression values, not MATLAB-certified boundaries.
        raw, sf, time = signal()
        for center in (.1, 119.9):
            raw += (45 * np.exp(-((time-center)/.25)**2) *
                    np.sin(2*np.pi*13.5*time))
        expected = [[1241, 1321], [2521, 2603], [3800, 3881], [5079, 5162],
                    [6358, 6440], [7640, 7721], [8921, 9001], [10201, 10281],
                    [11481, 11560], [12761, 12839], [14040, 14120]]
        found = DetectSpindle('Ray2015')(
            data(raw, sf, time), initial_event_start=0)
        actual = [(round(e['start']*sf), round((e['start']+e['dur'])*sf))
                  for e in found.events]
        np.testing.assert_array_equal(actual, expected)

    def test_channel_specific_masks_and_included_density(self):
        raw, sf, time = signal()
        obj = data(np.vstack([raw, raw]), sf, time)
        included = np.ones(len(raw), dtype=bool)
        included[:30*sf] = False
        detected = DetectSpindle('Ray2015')(
            obj, included={'C0': included, 'C1': np.zeros(len(raw), bool)},
            stage_periods=[(0, 60*sf), (60*sf, len(raw))])
        self.assertGreater(len(detected.events), 0)
        self.assertEqual({e['chan'] for e in detected.events}, {'C0'})
        self.assertEqual(detected.det_values[0]['included_samples'], 90*sf)
        self.assertEqual(detected.det_values[1]['included_samples'], 0)
        self.assertAlmostEqual(detected.density[0], len(detected.events)/3)
        self.assertEqual(detected.density[1], 0)
        self.assertEqual(detected.det_values[0]['reference_commit'],
                         RAY_REFERENCE_COMMIT)

    def test_stage_selection_and_empty_periods(self):
        raw, sf, time = signal()
        opts = DetectSpindle('Ray2015')
        events, values, density = detect_Ray2015(
            raw, sf, time, opts, stage_periods=[])
        self.assertEqual(events, [])
        self.assertEqual(values['included_samples'], 0)
        self.assertEqual(density, 0)

    def test_selection_validation_and_no_input_mask_mutation(self):
        for periods in [[(0, 10), (9, 20)], [(20, 30), (0, 10)],
                        [(-1, 20)], [(0, 21)], [(1.5, 2.5)], [1, 2]]:
            with self.subTest(periods=periods), self.assertRaises(ValueError):
                _ray_selection(20, periods, None)
        for mask in [np.ones(20), np.ones(19, dtype=bool)]:
            with self.assertRaises(ValueError):
                _ray_selection(20, None, mask)
        original = np.ones(20, dtype=bool)
        _, mask = _ray_selection(20, [(5, 10)], original)
        self.assertTrue(original.all())
        self.assertEqual(mask.sum(), 5)

    def test_discontinuous_times_are_not_filtered_as_a_continuous_trace(self):
        raw, sf, time = signal()
        time[1000:] += 5
        with self.assertRaisesRegex(ValueError, 'continuous sample times'):
            DetectSpindle('Ray2015')(data(raw, sf, time))

    def test_raw_nan_filter_convention_and_infinite_input(self):
        raw, sf, time = signal()
        raw[500] = np.nan
        settings = DetectSpindle('Ray2015').cdemod
        actual = _ray_envelope(raw, sf, settings)
        raw[500] = 0
        np.testing.assert_array_equal(actual, _ray_envelope(raw, sf, settings))
        raw[500] = np.inf
        with self.assertRaises(ValueError):
            DetectSpindle('Ray2015')(data(raw, sf, time))

    def test_ray_only_arguments_and_missing_channel_masks(self):
        raw, sf, time = signal()
        obj = data(raw, sf, time)
        with self.assertRaises(ValueError):
            DetectSpindle('Moelle2011')(obj, included=np.ones(len(raw), bool))
        with self.assertRaises(ValueError):
            DetectSpindle('Ray2015')(obj, included={})

    def test_short_recording_checks_filter_padding(self):
        with self.assertRaisesRegex(ValueError, 'padding'):
            _ray_envelope(np.ones(12), 128, DetectSpindle('Ray2015').cdemod)
