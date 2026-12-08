from pytest import approx, raises

from wonambi import Dataset
from wonambi.detect.spindle import DetectSpindle

from .paths import psg_file

d = Dataset(psg_file)
data = d.read_data(chan=('EEG Fpz-Cz', 'EEG Pz-Oz'), begtime=35790, endtime=35820)


def test_detect_spindle_Moelle2011():
    detsp = DetectSpindle()
    assert repr(detsp) == 'detsp_Moelle2011_12-15Hz_00.5-03.0s'

    sp = detsp(data)
    assert len(sp.events) == 4


def test_detect_spindle_Nir2011():
    detsp = DetectSpindle(method='Nir2011')

    sp = detsp(data)
    assert len(sp.events) == 4


def test_detect_spindle_Wamsley2012():
    detsp = DetectSpindle(method='Wamsley2012')

    sp = detsp(data)
    assert len(sp.events) == 4


def test_detect_spindle_Ferrarelli2007():
    detsp = DetectSpindle(method='Ferrarelli2007')

    sp = detsp(data)
    assert len(sp.events) == 0


def test_detect_Martin2013():
    detsp = DetectSpindle(method='Martin2013')
    
    sp = detsp(data)
    assert len(sp.events) == 3


def test_detect_Ray2015():
    detsp = DetectSpindle(method='Ray2015')

    sp = detsp(data)

    # Ray now follows author V3 rather than the previous moving-window method;
    # the old fixed count is not a reference for the updated algorithm.
    for values in sp.det_values:
        assert values['normalization'] == 'per_stage_period_sample_sd'
        assert values['det_value_lo'] == 2.3
        assert values['included_samples'] == len(data.axis['time'][0])
    for event in sp.events:
        assert detsp.duration[0] < event['dur'] < detsp.duration[1]
        assert event['start'] <= event['peak_time'] <= event['end']


def test_detect_Lacourse2018():
    detsp = DetectSpindle(method='Lacourse2018')

    sp = detsp(data)
    assert len(sp.events) == 8

def test_detect_spindle_FASST():
    detsp = DetectSpindle(method='FASST')

    sp = detsp(data)
    assert len(sp.events) == 6

def test_detect_spindle_FASST2():
    detsp = DetectSpindle(method='FASST2')

    sp = detsp(data)
    assert len(sp.events) == 8

def test_detect_spindle_UCSD():
    detsp = DetectSpindle(method='UCSD')

    sp = detsp(data)
    assert len(sp.events) == 9

def test_detect_spindle_Concordia():
    detsp = DetectSpindle(method='Concordia')

    sp = detsp(data)
    assert (len(sp.events)) == 3

def test_detect_spindle_unknownmethod():
    with raises(ValueError):
        detsp = DetectSpindle(method='xxx')

def test_merge_close():
    detsp = DetectSpindle(method='Nir2011')

    sp = detsp(data)
    assert len(sp.events) == 4

def test_detect_spindle_to_data():
    detsp = DetectSpindle()
    sp = detsp(data)

    sp_data = sp.to_data('count')
    assert sp_data(0)[0] == 2

    sp_freq = sp.to_data('peak_freq')
    assert approx(sp_freq(0)[0]) == 14.151831564532694
