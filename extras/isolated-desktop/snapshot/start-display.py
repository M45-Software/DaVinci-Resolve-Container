#!/usr/bin/env python3
"""Idempotent GPU desktop for Resolve. Never sends input to the host X server."""
import os,pathlib,secrets,subprocess,time,json,argparse
from runtime_lifecycle import runtime_lock,ensure_container,ensure_watcher,reserve_launch
BASE=pathlib.Path(__file__).resolve().parent
RUNTIME=pathlib.Path('/run/user/1000/resolve-isolated')
CONTAINER=os.environ.get('RESOLVE_CONTAINER','davincibox-docker')
DISPLAY=':91';AUTH=RUNTIME/'Xauthority'
size=json.loads((BASE/'display-size.json').read_text()) if (BASE/'display-size.json').exists() else {'width':3840,'height':2068}
def docker(args,env=None,detach=False):
 cmd=['docker','exec']+(['-d'] if detach else [])+['-u','dist']
 for k,v in (env or {}).items():cmd+=['-e',k+'='+str(v)]
 return subprocess.run(cmd+[CONTAINER]+args,text=True,capture_output=True,check=True)
def alive(exe,predicate):
 for p in pathlib.Path('/proc').iterdir():
  if not p.name.isdigit():continue
  try:
   argv=p.joinpath('cmdline').read_bytes().split(b'\0');argv=[x.decode() for x in argv if x]
   if argv and pathlib.Path(argv[0]).name==exe and predicate(argv,p):return int(p.name)
  except (OSError,UnicodeError):pass
 return None
def waitfile(p):
 for _ in range(100):
  if p.exists():return
  time.sleep(.1)
 raise RuntimeError('Display service did not start: '+str(p))
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--launch',action='store_true')
parser.add_argument('--launcher-pid',type=int)
options=parser.parse_args()
with runtime_lock():
 current=ensure_container(CONTAINER)
 if options.launch:reserve_launch(options.launcher_pid or os.getppid())
 ensure_watcher(current,CONTAINER)
 RUNTIME.chmod(0o700)
 weston=alive('weston',lambda a,p:'--socket=resolve-isolated' in a)
 if not weston:
  docker(['weston','--backend=headless','--renderer=gl','--width='+str(size['width']),'--height='+str(size['height']),'--socket=resolve-isolated','--idle-time=0','--no-config','--log='+str(BASE/'weston.log')],{'XDG_RUNTIME_DIR':RUNTIME},True)
 waitfile(RUNTIME/'resolve-isolated')
 xwayland=alive('Xwayland',lambda a,p:':91' in a)
 if not xwayland:
  if pathlib.Path('/tmp/.X11-unix/X91').exists():raise RuntimeError('Display :91 already exists but is not our Xwayland')
  AUTH.touch(mode=0o600,exist_ok=True);AUTH.chmod(0o600)
  subprocess.run(['xauth','-f',str(AUTH)],input='add :91 . '+secrets.token_hex(16)+'\n',text=True,capture_output=True,check=True)
  records=subprocess.run(['xauth','-f',str(AUTH),'nlist'],capture_output=True,text=True,check=True).stdout
  subprocess.run(['xauth','-f',str(AUTH),'nmerge','-'],input='\n'.join('ffff'+r[4:] for r in records.splitlines())+'\n',text=True,capture_output=True,check=True)
  docker(['sh','-c',f'exec Xwayland :91 -geometry {size["width"]}x{size["height"]} -noreset -nolisten tcp -auth "$1" > "$2" 2>&1','resolve-isolated',str(AUTH),str(BASE/'xwayland.log')],{'XDG_RUNTIME_DIR':RUNTIME,'WAYLAND_DISPLAY':'resolve-isolated'},True)
 waitfile(pathlib.Path('/tmp/.X11-unix/X91'))
 env={'DISPLAY':DISPLAY,'XAUTHORITY':AUTH}
 for _ in range(100):
  try:
   info=docker(['glxinfo','-B'],env).stdout;break
  except subprocess.CalledProcessError:time.sleep(.1)
 else:raise RuntimeError('Private display does not accept authenticated clients')
 assert 'Accelerated: yes' in info and 'llvmpipe' not in info,info
 (BASE/'graphics-verification.txt').write_text(info.rstrip()+'\n')
 if not alive('openbox',lambda a,p:b'DISPLAY=:91\0' in p.joinpath('environ').read_bytes()):
  docker(['sh','-c','exec openbox --sm-disable > "$1" 2>&1','resolve-isolated',str(BASE/'openbox.log')],env,True)
 passwd=RUNTIME/'vnc-passwd'
 if not passwd.exists():
  docker(['x11vnc','-storepasswd',secrets.token_hex(4),str(passwd)]);passwd.chmod(0o600)
 if not alive('x11vnc',lambda a,p:'5909' in a):
  docker(['x11vnc','-display',DISPLAY,'-auth',str(AUTH),'-localhost','-listen','127.0.0.1','-rfbport','5909','-rfbauth',str(passwd),'-forever','-shared','-noxdamage','-wait','5','-defer','1','-nowait_bog','-o',str(BASE/'vnc.log')],env,True)
 print(json.dumps({'display':DISPLAY,'authentication_file':str(AUTH),'viewer':'127.0.0.1:5909','accelerated':True}))
