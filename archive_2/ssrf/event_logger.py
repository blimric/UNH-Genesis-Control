"""Burn boundaries and embedded waveform products; no EPICS writes or RF control."""
import copy
from functools import partial
from dataclasses import dataclass,asdict
from pathlib import Path
import uuid
from ..tools.writers import JSONLWriter,utc_now
from .waveform_reconstruction import reconstruct

TERMINAL={'COMPLETE':'completed','FAILED':'failed','CLEANUP_FAILED':'cleanup_failed','ABORTED':'aborted'}


class BurnLogger:
    def __init__(self,directory,sample_count=8192,reconstruction=None,*,session_data_root=None):
        self.writer=JSONLWriter(directory,'ssrf_burns')
        self.sample_count=sample_count
        self.reconstruction=reconstruction or partial(reconstruct,session_data_root=session_data_root)
        self.active=None;self.last_state=None

    def start(self,parameters,session_id=None):
        if self.active is not None:return self.active['burn_id']
        captured=copy.deepcopy(parameters)
        # Always persist the attempted burn even if reconstruction fails.
        waveform=None;error=None
        try:waveform=self.reconstruction({**captured,'SESSION_ID':session_id},self.sample_count)
        except Exception as exc:error=str(exc)
        captured.pop('_WAVEFORM_SNAPSHOT',None)
        captured.pop('_WAVEFORM_CAPTURE_ERROR',None)
        self.active={'burn_id':uuid.uuid4().hex,'session_id':session_id,
                     'started_utc':utc_now(),'parameters':captured,'waveform':waveform}
        if error:self.active['waveform_error']=error
        self.writer.append({**self.active,'event':'burn_started','outcome':'in_progress'})
        return self.active['burn_id']

    def finish(self,outcome,reason='',*,final_parameters=None):
        if self.active is None:return
        if final_parameters:
            snapshot=final_parameters.get('_WAVEFORM_SNAPSHOT')
            waveform=self.active.get('waveform')
            if snapshot is not None and waveform is not None:
                # A later burn may already have staged its next waveform. Never
                # substitute it for the samples frozen at this burn's start.
                if (snapshot['stage_id']==waveform.get('waveform_stage_id')
                        and snapshot['normalized_samples']==waveform.get('normalized_samples')):
                    if snapshot.get('load_confirmed') and not waveform.get('load_confirmed'):
                        try:
                            self.active['waveform']=self.reconstruction({
                                **self.active['parameters'],'_WAVEFORM_SNAPSHOT':snapshot,
                            },self.sample_count)
                        except Exception as exc:
                            self.active['waveform_capture_warning']=str(exc)
                else:
                    self.active['waveform_capture_warning']='Later capture belongs to a different staged waveform; retained start samples'
            elif final_parameters.get('_WAVEFORM_CAPTURE_ERROR'):
                self.active['waveform_capture_warning']=final_parameters['_WAVEFORM_CAPTURE_ERROR']
        record={**self.active,'event':'burn_finished','ended_utc':utc_now(),'outcome':outcome,'reason':reason}
        self.writer.append(record)
        self.active=None

    def transition(self,state,parameters,session_id=None,reason=''):
        if state==self.last_state:return
        self.last_state=state
        if state=='RUNNING':self.start(parameters,session_id)
        elif state in TERMINAL:self.finish(TERMINAL[state],reason,final_parameters=parameters)
        elif state is None:self.finish('interrupted','Sequencer connection lost')

    def close(self):
        try:self.finish('interrupted','Recorder stopped before terminal event')
        finally:self.writer.close()


# Preserve the existing recipe/fitter event API in this folder too.
from .recipe_events import EventRecord, JsonlEventLogger, read_jsonl
