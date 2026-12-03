"""Read the existing recipe generator's saved final ARB; no EPICS or RF I/O."""
from pathlib import Path
import re

import numpy as np

from ..tools.config import positive


def reconstruct(parameters, sample_count=8192, *, session_data_root=None):
    """Embed one generated period, without resampling or rerunning the fitter.

    SessionDataWriter saves the same WaveformPlan passed to WaveformStager.
    Missing products are errors: scalar recipe PVs cannot reconstruct this ARB.
    """
    snapshot = parameters.get('_WAVEFORM_SNAPSHOT')
    if snapshot is not None:
        normalized = np.asarray(snapshot['normalized_samples'], dtype=float)
        if normalized.ndim != 1 or normalized.size != int(sample_count) or not np.all(np.isfinite(normalized)) or np.any(np.abs(normalized) > 1):
            raise ValueError('Captured waveform must contain sample_count finite normalized samples')
        confirmed = bool(snapshot.get('load_confirmed', False))
        if confirmed:
            period = positive(snapshot['period_s'], 'WaveGen period_s')
            low, high = float(snapshot['vlow_v']), float(snapshot['vhigh_v'])
        else:
            # Readbacks may still describe the previous load in an inline burn.
            # Render the staged array using this burn's captured recipe settings.
            period = positive(parameters.get('FM_PERIOD_S'), 'recipe FM_PERIOD_S')
            low, high = float(parameters['VLOW_V']), float(parameters['VHIGH_V'])
        if not np.isfinite(low) or not np.isfinite(high) or high <= low:
            raise ValueError('Invalid captured voltage bounds')
        repeats = positive(parameters.get('FM_REPEATS'), 'FM_REPEATS')
        if not repeats.is_integer():
            raise ValueError('FM_REPEATS must be an integer')
        values = (high + low) / 2 + normalized * ((high - low) / 2)
        return {'sample_interval_s': period / normalized.size, 'units': 'V',
                'values': values.tolist(), 'normalized_samples': normalized.tolist(),
                'period_s': period, 'repeats': int(repeats),
                'source': snapshot['source'],
                'representation': 'generated_arb_period' if confirmed else 'staged_arb_period',
                'load_confirmed': confirmed, 'load_status': snapshot.get('load_status', 'unconfirmed'),
                'waveform_id': int(snapshot['waveform_id']),
                'waveform_stage_id': int(snapshot['stage_id']),
                'prepared_waveform_id': int(snapshot['prepared_id'])}
    session_id = parameters.get('SESSION_ID')
    if not isinstance(session_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', session_id) or session_id in {'.', '..'}:
        raise ValueError('No usable generated waveform: ' + parameters.get('_WAVEFORM_CAPTURE_ERROR', 'WaveGen capture is not configured') + '; recipe SESSION_ID is missing or invalid')
    if session_data_root is None:
        raise ValueError('Configure burn_logging.session_data_root for recipe waveform products')
    path = Path(session_data_root) / session_id / 'waveform_data.npz'
    count = int(sample_count)
    if not 2 <= count <= 100000:
        raise ValueError('sample_count out of range')
    with np.load(path, allow_pickle=False) as product:
        normalized = np.asarray(product['normalized_samples'], dtype=float)
        values = np.asarray(product['physical_voltage_v'], dtype=float)
        for array in (normalized, values):
            if array.ndim != 1 or array.size != count or not np.all(np.isfinite(array)):
                raise ValueError('Generated waveform must have sample_count finite samples')
        if np.any(np.abs(normalized) > 1.0):
            raise ValueError('Generated normalized waveform exceeds [-1, 1]')
        period = positive(parameters.get('FM_PERIOD_S'), 'FM_PERIOD_S')
        if 'period_s' in product:
            saved_period = np.asarray(product['period_s'])
            if saved_period.shape != (1,):
                raise ValueError('Saved period_s must contain one value')
            saved_period = positive(saved_period[0], 'saved period_s')
            if not np.isclose(period, saved_period, rtol=1e-6, atol=0):
                raise ValueError('Sequencer period differs from the generated waveform period')
            period = saved_period
    repeats = positive(parameters.get('FM_REPEATS'), 'FM_REPEATS')
    if not repeats.is_integer():
        raise ValueError('FM_REPEATS must be an integer')
    return {'sample_interval_s': period / count, 'units': 'V',
            'values': values.tolist(), 'normalized_samples': normalized.tolist(),
            'period_s': period, 'repeats': int(repeats),
            'source': str(path), 'representation': 'generated_arb_period'}
