"""Regenerate screens from adjacent subsystem settings; directory-name independent."""
from pathlib import Path
import importlib.util
import importlib
import xml.etree.ElementTree as E
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('_recording_launcher',ROOT/'run.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
config=importlib.import_module(launcher.load_package()+'.tools.config')


def prop(p,k,v):e=E.SubElement(p,k);e.text=str(v);return e

def display(name,w=1120,h=810,prefix=''):
 r=E.Element('display',version='2.0.0')
 for k,v in dict(name=name,width=w,height=h).items():prop(r,k,v)
 prop(E.SubElement(r,'macros'),'P',prefix)
 return r

def widget(r,kind,name,x,y,w,h,**kw):
 version='2.0.0' if kind in {'label','textupdate','combo','rectangle','embedded'} else '3.0.0'
 e=E.SubElement(r,'widget',type=kind,version=version)
 for k,v in dict(name=name,x=x,y=y,width=w,height=h,**kw).items():prop(e,k,v)
 return e

def label(r,text,x,y,w=1000):return widget(r,'label',text,x,y,w,28,text=text)

def entry(r,name,x,y,w=120):return widget(r,'textentry',name,x,y,w,30,pv_name='ca://$(P):'+name)

def update(r,name,x,y,w=360):return widget(r,'textupdate',name,x,y,w,28,pv_name='ca://$(P):'+name)

def action(r,text,kind,pv_or_file,value,x,y,w=190):
 e=widget(r,'action_button',text,x,y,w,30,text=text)
 a=E.SubElement(E.SubElement(e,'actions'),'action',type=kind)
 if kind=='write_pv':prop(a,'pv_name','ca://$(P):'+pv_or_file);prop(a,'value',value)
 else:prop(a,'file',pv_or_file);prop(a,'target','tab')
 return e

def plot(r,name,x,y,w,h,xpv,ypv,xtitle,ytitle):
 e=widget(r,'xyplot',name,x,y,w,h,title=name,show_toolbar='true')
 axis=E.SubElement(e,'x_axis');prop(axis,'title',xtitle);prop(axis,'autoscale','true');prop(axis,'show_grid','true')
 axis=E.SubElement(E.SubElement(e,'y_axes'),'y_axis');prop(axis,'title',ytitle);prop(axis,'autoscale','true');prop(axis,'show_grid','true')
 trace=E.SubElement(E.SubElement(e,'traces'),'trace')
 for k,v in dict(name=name,x_pv='ca://$(P):'+xpv,y_pv='ca://$(P):'+ypv,axis=0,trace_type=0,line_width=1,point_type=2,point_size=2).items():prop(trace,k,v)

def save(root,name):
 E.indent(root);E.ElementTree(root).write(ROOT/'gui'/name,encoding='UTF-8',xml_declaration=True)

# Keep legacy channel pickers valid for existing bookmarks. The unified screen
# below includes these channel lists directly in editable dropdowns.
for name in config.SUBSYSTEMS:
 cfg=config.load(name)
 rows=28;columns=(len(cfg['pvs'])+rows-1)//rows
 picker=display(name.title()+' channels',columns*400+25,1050,prefix=cfg['control_prefix'])
 label(picker,'Select a channel in the unified archive history view.',20,15,columns*400)
 for j,pv in enumerate(cfg['pvs']):
  col,row=divmod(j,rows)
  action(picker,pv,'write_pv','HistoryPV',pv,15+400*col,60+35*row,390)
 save(picker,name+'_channels.bob')

# The overview is the single operator screen. Legacy filenames embed this
# same model so existing bookmarks no longer lead to separate subsystem UIs.
main=display('Genesis Archive - recording, history and burns',1340,1120)
macros=main.find('macros')
for subsystem in config.SUBSYSTEMS:
 prop(macros,subsystem.upper(),config.load(subsystem)['control_prefix'])


def color(parent,key,rgb):
 prop_color=E.SubElement(parent,key)
 E.SubElement(prop_color,'color',red=str(rgb[0]),green=str(rgb[1]),blue=str(rgb[2]))


def font(parent,size=13,bold=False):
 f=E.SubElement(parent,'font')
 E.SubElement(f,'font',family='Liberation Sans',style='BOLD' if bold else 'REGULAR',size=str(float(size)))


def text(text,x,y,w=600,size=13,bold=False,fg=(35,49,67)):
 e=label(main,text,x,y,w);prop(e,'transparent','true');font(e,size,bold)
 color(e,'foreground_color',fg)
 return e


def panel(x,y,w,h):
 e=widget(main,'rectangle','Panel',x,y,w,h,line_width=1)
 color(e,'background_color',(255,255,255));color(e,'line_color',(215,223,233))


def bind(kind,name,prefix,x,y,w=120,h=28):
 e=widget(main,kind,prefix+' '+name,x,y,w,h,pv_name='ca://$('+prefix+'):'+name)
 font(e,13)
 return e


def load_button(prefix,name,caption,x,y,w=115):
 e=widget(main,'action_button',prefix+' '+caption,x,y,w,28,text=caption);font(e,13)
 a=E.SubElement(E.SubElement(e,'actions'),'action',type='write_pv')
 prop(a,'pv_name','ca://$('+prefix+'):'+name);prop(a,'value','1')
 prop(a,'description',caption)


def bound_plot(prefix,name,x,y,w,h,xpv,ypv,xtitle,ytitle):
 # Existing plot helper uses P; bind each trace explicitly to its recorder.
 plot(main,name,x,y,w,h,xpv,ypv,xtitle,ytitle)
 e=main.findall('widget')[-1]
 for node in e.findall('.//x_pv')+e.findall('.//y_pv'):
  node.text=node.text.replace('$(P)','$('+prefix+')')
 prop(e,'show_legend','false')
 for axis in [e.find('x_axis'),e.find('y_axes/y_axis')]:
  prop(axis,'visible','true')
  f=E.SubElement(axis,'title_font');E.SubElement(f,'font',family='Liberation Sans',style='REGULAR',size='11.0')
  f=E.SubElement(axis,'scale_font');E.SubElement(f,'font',family='Liberation Sans',style='REGULAR',size='10.0')


color(main,'background_color',(241,245,249))
header=widget(main,'rectangle','Header',0,0,1340,60,line_width=0)
color(header,'background_color',(20,45,75))
text('GENESIS  /  ARCHIVE',20,12,570,22,True,(255,255,255))
text('Recording intervals, saved history and burn waveforms',680,17,640,13,False,(220,230,242))
for i,subsystem in enumerate(config.SUBSYSTEMS):
 prefix=subsystem.upper();x=20+330*i
 panel(x,76,310,66)
 text(subsystem.title(),x+12,79,100,14,True)
 text('Save (s)',x+12,108,65,12)
 bind('textentry','SaveInterval',prefix,x+80,106,70)
 text('Effective',x+160,108,65,12)
 bind('textupdate','EffectiveInterval',prefix,x+232,106,65)

for i,subsystem in enumerate(config.SUBSYSTEMS):
 cfg=config.load(subsystem);prefix=subsystem.upper()
 x=20+660*(i%2);y=160+326*(i//2)
 panel(x,y,640,310)
 text(subsystem.title()+' saved history',x+12,y+6,610,15,True)
 selector=bind('combo','HistoryPV',prefix,x+12,y+40,616)
 prop(selector,'items_from_pv','false');prop(selector,'editable','true')
 items=E.SubElement(selector,'items')
 for pv in cfg['pvs']:prop(items,'item',pv)
 text('Hours',x+12,y+76,55,12);bind('textentry','HistoryHours',prefix,x+68,y+74,75)
 text('End: hours ago',x+158,y+76,110,12);bind('textentry','HistoryOffsetHours',prefix,x+274,y+74,75)
 load_button(prefix,'HistoryLoad','Load history',x+509,y+74)
 bind('textupdate','HistoryStatus',prefix,x+12,y+108,616,24)
 bound_plot(prefix,subsystem.title(),x+10,y+137,620,135,'HistoryX','HistoryY',
            'Hours relative to window end','Recorded value')
 # Both endpoints stay visible in the one-screen history view.
 text('UTC',x+12,y+278,35,11)
 bind('textupdate','HistoryStartUTC',prefix,x+48,y+276,267,24)
 bind('textupdate','HistoryEndUTC',prefix,x+331,y+276,294,24)

panel(20,822,1300,270)
text('ssRF saved burn waveform',32,829,440,16,True)
text('Burn index (0 = latest)',500,831,170,12)
bind('textentry','BurnIndex','SSRF',675,829,75)
load_button('SSRF','BurnLoad','Load burn',770,829)
bind('textupdate','BurnStatus','SSRF',905,829,395)
text('Burn ID',32,866,60,12);bind('textupdate','BurnID','SSRF',96,864,450)
text('Started UTC',695,866,95,12);bind('textupdate','BurnStartUTC','SSRF',795,864,505)
bound_plot('SSRF','Saved burn waveform',32,900,1275,182,'BurnX','BurnY',
           'Time within saved waveform (s)','Voltage (V)')
text('History loads on request. All controls change recorder settings or saved-data views.',20,1093,1300,11)
save(main,'overview.bob')
for old_name in (*config.SUBSYSTEMS,'ssrf_burns'):
 alias=display('Genesis Archive',1340,1120)
 widget(alias,'embedded','Unified archive',0,0,1340,1120,file='overview.bob')
 save(alias,old_name+'.bob')


# Both installed CA providers need explicit recorder ports. Recorder input
# addresses point at instruments/simulators; these are its GUI server ports.
addresses=' '.join('127.0.0.1:'+str(config.load(name)['server_port']) for name in config.SUBSYSTEMS)
(ROOT/'gui/phoebus.properties').write_text(
 '# Archive GUI connections, generated from recorder server_port settings.\n'
 'org.phoebus.pv/default=ca\n'
 f'org.phoebus.pv.ca/addr_list={addresses}\n'
 'org.phoebus.pv.ca/auto_addr_list=false\n'
 'org.phoebus.pv.ca/max_array_bytes=1048576\n'
 'org.phoebus.pv.jackie/use_env=false\n'
 f'org.phoebus.pv.jackie/ca_address_list={addresses}\n'
 'org.phoebus.pv.jackie/ca_auto_address_list=false\n'
 'org.phoebus.pv.jackie/ca_auto_array_bytes=false\n'
 'org.phoebus.pv.jackie/ca_max_array_bytes=1048576\n'
)
