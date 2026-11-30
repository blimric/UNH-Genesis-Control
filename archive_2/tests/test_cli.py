"""GUI integration uses fake recorders/processes; never starts a desktop or IOC."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest


def test_foreground_gui_opens_after_recorder_readiness(module,monkeypatch,tmp_path):
    cli=module('tools.cli');events=[]
    cfg={'output':tmp_path/'cryo','data_root':str(tmp_path)}
    monkeypatch.setattr(cli,'load',lambda *args:cfg)
    monkeypatch.setattr(cli,'active',lambda *args:None)
    monkeypatch.setattr(cli,'open_gui',lambda config:events.append('gui'))
    async def run(config,*,ready):
        events.append('recorder_ready');ready();events.append('recording')
    monkeypatch.setattr(cli.importlib,'import_module',lambda name:SimpleNamespace(run=run))
    assert cli.main(['cryo','run'])==0
    assert events==['recorder_ready','gui','recording']


def test_foreground_headless_does_not_launch_gui(module,monkeypatch,tmp_path):
    cli=module('tools.cli');gui=Mock()
    monkeypatch.setattr(cli,'load',lambda *args:{'output':tmp_path})
    monkeypatch.setattr(cli,'active',lambda *args:None)
    monkeypatch.setattr(cli,'open_gui',gui)
    async def run(config,*,ready):ready()
    monkeypatch.setattr(cli.importlib,'import_module',lambda name:SimpleNamespace(run=run))
    assert cli.main(['cryo','run','--no-gui'])==0
    gui.assert_not_called()


@pytest.mark.parametrize('arguments,expected', [
    (['all','start'],1),(['cryo','start'],1),(['all','start','--no-gui'],0),
    (['all','status'],0),(['all','stop'],0),(['cryo','list'],0),
])
def test_managed_commands_open_one_shared_gui(module,monkeypatch,arguments,expected):
    cli=module('tools.cli');gui=Mock();executed=[]
    monkeypatch.setattr(cli,'execute',lambda name,*args,**kwargs:executed.append(name) or 0)
    monkeypatch.setattr(cli,'load',lambda *args:{})
    monkeypatch.setattr(cli,'open_gui',gui)
    assert cli.main(arguments)==0
    assert gui.call_count==expected
    assert executed==list(cli.SUBSYSTEMS) if arguments[0]=='all' else executed==['cryo']


def test_failed_group_start_does_not_open_gui(module,monkeypatch):
    cli=module('tools.cli');gui=Mock()
    monkeypatch.setattr(cli,'execute',lambda *args,**kwargs:1)
    monkeypatch.setattr(cli,'open_gui',gui)
    assert cli.main(['all','start'])==1
    gui.assert_not_called()


def test_managed_child_is_headless(module,monkeypatch,tmp_path):
    cli=module('tools.cli')
    cfg={'output':tmp_path/'cryo','settings_path':'/settings.yaml','data_root':str(tmp_path)}
    states=iter([None,{'pid':123}]);spawn=Mock(return_value=SimpleNamespace(poll=lambda:None,pid=123))
    monkeypatch.setattr(cli,'load',lambda *args:cfg)
    monkeypatch.setattr(cli,'active',lambda *args:next(states))
    monkeypatch.setattr(cli.subprocess,'Popen',spawn)
    assert cli.execute('cryo','start')==0
    command=spawn.call_args.args[0]
    assert command[-1]=='--no-gui'
    assert command[3:5]==['cryo','run']


def test_gui_failure_does_not_stop_recording(module,monkeypatch,tmp_path,capsys):
    cli=module('tools.cli');recording=[]
    monkeypatch.setattr(cli,'load',lambda *args:{'output':tmp_path/'cryo'})
    monkeypatch.setattr(cli,'active',lambda *args:None)
    monkeypatch.setattr(cli.subprocess,'run',lambda *args,**kwargs:SimpleNamespace(returncode=1,stderr='Phoebus not installed'))
    async def run(config,*,ready):ready();recording.append(True)
    monkeypatch.setattr(cli.importlib,'import_module',lambda name:SimpleNamespace(run=run))
    assert cli.main(['cryo','run'])==0
    assert recording==[True]
    assert 'Recording continues' in capsys.readouterr().err


def test_gui_process_uses_existing_launcher_and_keeps_logs(module,monkeypatch,tmp_path):
    cli=module('tools.cli');spawn=Mock()
    monkeypatch.setattr(cli.subprocess,'run',lambda *args,**kwargs:SimpleNamespace(returncode=0))
    monkeypatch.setattr(cli.subprocess,'Popen',spawn)
    cli.open_gui({'output':tmp_path/'cryo'})
    assert spawn.call_args.args[0]==['bash',str(cli.ROOT/'gui/open_archive.sh')]
    assert spawn.call_args.kwargs['start_new_session'] is True
    assert (tmp_path/'archive_gui.log').is_file()
