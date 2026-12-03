"""Read an existing generated ARB from IOC memory; never write any PV."""
import numpy as np

from ..tools.config import positive

METADATA = ('waveform_id', 'stage_id', 'ready', 'prepared_id', 'period_s', 'vlow_v', 'vhigh_v')


async def capture(read, pvs, sample_count):
    async def metadata():
        return {name: float(await read(pvs[name])) for name in METADATA}

    before = await metadata()
    values = np.asarray(await read(pvs['samples']), dtype=np.float32)
    after = await metadata()
    if not all(np.isfinite(v) for v in (*before.values(), *after.values())):
        raise ValueError('Nonfinite WaveGen metadata')
    if before['stage_id'] != after['stage_id']:
        raise ValueError('Staged waveform changed during capture')
    if after['stage_id'] < 1:
        raise ValueError('No generated waveform has been staged')
    # Inline sequences enter RUNNING before LOAD_CMD and never set a prepared
    # ID. Preserve their generated samples even before hardware load completes.
    # Positive prepared IDs still have to match before claiming a loaded ARB.
    confirmed = (before == after and after['ready'] == 1
                 and after['waveform_id'] >= 1
                 and (after['prepared_id'] == 0
                      or after['waveform_id'] == after['prepared_id']))
    if confirmed:
        status = 'loaded'
    elif before != after:
        status = 'load_metadata_changing'
    elif after['ready'] != 1 or after['waveform_id'] < 1:
        status = 'staged_not_loaded'
    else:
        status = 'prepared_id_mismatch'
    if values.ndim != 1 or values.size != sample_count or not np.all(np.isfinite(values)) or np.any(np.abs(values) > 1):
        raise ValueError('WaveGen samples must be finite normalized samples matching sample_count')
    period = positive(after['period_s'], 'WaveGen period_s')
    low, high = after['vlow_v'], after['vhigh_v']
    if not np.isfinite(low) or not np.isfinite(high) or high <= low:
        raise ValueError('Invalid WaveGen voltage readbacks')
    return {**after, 'period_s': period, 'normalized_samples': values.tolist(),
            'source': pvs['samples'], 'load_confirmed': confirmed, 'load_status': status}
