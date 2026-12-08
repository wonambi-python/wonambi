from pytest import approx

from wonambi import Dataset
from wonambi.detect.slowwave import DetectSlowWave

from .paths import psg_file

d = Dataset(psg_file)
data = d.read_data(chan=('EEG Fpz-Cz', 'EEG Pz-Oz'), begtime=27930, endtime=27960)


def test_detect_slowwave_Massimini2004():
    detsw = DetectSlowWave()
    detsw.invert = True
    assert repr(detsw) == 'detsw_Massimini2004_0.10-4.00Hz'

    sw = detsw(data)
    assert len(sw.events) == 1


def test_detect_slowwave_AASM_Massimini2004():
    detsw = DetectSlowWave(method='AASM/Massimini2004')
    detsw.invert = True
    assert repr(detsw) == 'detsw_AASM/Massimini2004_0.10-4.00Hz'

    sw = detsw(data)
    assert len(sw.events) == 15

def test_detect_slowwave_Ngo2015():
    detsw = DetectSlowWave(method='Ngo2015')
    detsw.invert = True
    assert repr(detsw) == 'detsw_Ngo2015_0.50-1.20Hz'

    sw = detsw(data)
    assert len(sw.events) == 0
    
def test_detect_slowwave_Staresina2015():
    detsw = DetectSlowWave(method='Staresina2015')
    detsw.invert = True
    assert repr(detsw) == 'detsw_Staresina2015_0.50-1.25Hz'

    # Three cycles at 0.16 Hz require more context than the old 30 s input.
    so_data = d.read_data(chan=('EEG Fpz-Cz', 'EEG Pz-Oz'),
                          begtime=27930, endtime=28050)
    sw = detsw(so_data)
    assert sw.events
    assert all(0.8 <= event['dur'] < 2 for event in sw.events)

def test_detect_slowwave_to_data():
    detsw = DetectSlowWave()
    detsw.invert = True
    sw = detsw(data)

    sw_data = sw.to_data('count')
    assert sw_data(0)[1] == 1

    sw_ptp = sw.to_data('ptp')
    assert approx(sw_ptp(0)[1]) == 63.0
