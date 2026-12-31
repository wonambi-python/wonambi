"""Small EDF reader tests that do not need the external test dataset."""
from datetime import datetime
from pathlib import Path
from unittest.mock import call, patch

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


@mark.parametrize('indices', [[0, 1, 2, 3], [1, 2]])
def test_edf_reads_adjacent_channels_together(recording, indices):
    dataset, samples = recording
    names = [dataset.header['chan_name'][i] for i in indices]
    with dataset.filename.open('rb') as f:
        with patch.object(Path, 'open', return_value=f), \
                patch.object(f, 'seek', wraps=f.seek) as seek, \
                patch.object(f, 'read', wraps=f.read) as read:
            result = dataset.read_data(chan=names, begsam=3, endsam=9)

    assert_array_equal(result.data[0], samples[indices, 3:9])
    # Three records overlap the request. Do not fetch unselected channels.
    assert seek.call_count <= 3
    assert read.call_args_list == [call(len(indices) * 4 * 2)] * 3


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
