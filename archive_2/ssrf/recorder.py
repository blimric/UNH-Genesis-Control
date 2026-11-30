"""Periodic ssRF snapshots plus execution-triggered embedded-waveform burn log."""
from functools import partial
from pathlib import Path
from ..tools.runtime import record
from .event_logger import BurnLogger

async def run(config, *, ready=lambda: None):
    root=Path(config['burn_logging'].get('session_data_root') or 'archive/sessions/ssrf').expanduser()
    if not root.is_absolute():root=Path(config['data_root'])/root
    await record(config,ready=ready,burn_factory=partial(BurnLogger,session_data_root=root))
