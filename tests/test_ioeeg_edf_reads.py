"""Small EDF reader tests that do not need the external test dataset."""
from datetime import datetime

from numpy import arange, array, nan, pad
from numpy.testing import assert_array_equal
from pytest import fixture, mark, raises

from wonambi import Dataset
from wonambi.datatype import Data
from wonambi.ioeeg import write_edf


@fixture
def recording(tmp_path):
    samples = arange(48, dtype=float).reshape(4, 12) - 24
    data = Data(samples, s_freq=4, chan=array(['A', 'B', 'C', 'D']),
                time=arange(12) / 4)
    data.start_time = datetime(2000, 1, 1)
    path = tmp_path / 'small.edf'
    write_edf(data, path, physical_max=32767)
    return Dataset(path), samples


def test_edf_preserves_channel_order_and_padding(recording):
    dataset, samples = recording
    result = dataset.read_data(chan=['D', 'A', 'D'], begsam=-1, endsam=13)
    expected = pad(samples[[3, 0, 3]], ((0, 0), (1, 1)), constant_values=nan)
    assert_array_equal(result.data[0], expected)


@mark.parametrize('channels', [None, ['D'], ['D', 'A']])
def test_edf_rejects_short_reads(recording, channels):
    dataset, samples = recording
    # Leave only one sample of D in the last record. It must not be
    # broadcast to fill the missing samples.
    path = dataset.filename
    path.write_bytes(path.read_bytes()[:-6])
    with raises(ValueError, match='Incomplete EDF data'):
        dataset.read_data(chan=channels, begsam=8, endsam=12)

    result = dataset.read_data(chan=['B', 'C'], begsam=8, endsam=12)
    assert_array_equal(result.data[0], samples[1:3, 8:12])
