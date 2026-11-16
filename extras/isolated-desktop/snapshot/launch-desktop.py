#!/usr/bin/env python3
import os,pathlib,subprocess,sys
BASE=pathlib.Path(__file__).resolve().parent
B=pathlib.Path('/home/dist/.local/bin')
from runtime_lifecycle import resolve_pids,lease
container=os.environ.get('RESOLVE_CONTAINER','davincibox-docker')
running=resolve_pids(container)
if '--viewer-only' in sys.argv and not running and not lease():
 print('Resolve is closed; use the main Isolated Desktop icon to launch it.',file=sys.stderr)
 sys.exit(0)
prepare=[sys.executable,str(BASE/'start-display.py')]
if not running and '--viewer-only' not in sys.argv:prepare+=['--launch','--launcher-pid',str(os.getpid())]
subprocess.run(prepare,check=True,stdout=subprocess.DEVNULL)
def active(unit):return subprocess.run(['systemctl','--user','is-active','--quiet',unit]).returncode==0
def start(unit,args,variables):
 if active(unit):return
 subprocess.run(['systemctl','--user','reset-failed',unit],capture_output=True)
 cmd=['systemd-run','--user','--unit='+unit,'--collect']
 for k,v in variables.items():cmd+=['--setenv='+k+'='+v]
 cmd+=['--property=StandardOutput=append:'+str(BASE/(unit+'.log')),'--property=StandardError=append:'+str(BASE/(unit+'.log'))]+args
 subprocess.run(cmd,check=True)
display=os.environ.get('DISPLAY',':0');auth=os.environ.get('XAUTHORITY','/home/dist/.Xauthority')
assert display!=':91','Run the viewer launcher from the host desktop'
start('resolve-isolated-viewer',[str(B/'davinci-resolve-view')],{'DISPLAY':display,'XAUTHORITY':auth,'RESOLVE_CONTAINER':container})
start('resolve-isolated-resize',[sys.executable,str(BASE/'resize-viewer.py')],{'RESOLVE_VIEWER_DISPLAY':display,'RESOLVE_VIEWER_XAUTHORITY':auth,'RESOLVE_CONTAINER':container})
running=resolve_pids(container)
if not running and '--viewer-only' not in sys.argv:
 start('resolve-isolated-app',[str(B/'davinci-resolve-isolated')],{'RESOLVE_OPEN_VIEWER':'0','RESOLVE_DISPLAY_PROFILE':'isolated','RESOLVE_GPU':'amd','RESOLVE_CONTAINER':container})

# A user-invoked launcher should reveal an existing viewer; automation uses :91.
try:
 import re,time,ctypes
 for _ in range(10):
  tree=subprocess.run(['xwininfo','-root','-tree'],capture_output=True,text=True).stdout
  found=re.search(r'(0x[0-9a-f]+) "[^\n"]*:91 - TigerVNC"',tree)
  if found:break
  time.sleep(.1)
 if found:
  x=ctypes.CDLL('libX11.so.6');x.XOpenDisplay.argtypes=[ctypes.c_char_p];x.XOpenDisplay.restype=ctypes.c_void_p;d=x.XOpenDisplay(display.encode())
  x.XDefaultRootWindow.argtypes=[ctypes.c_void_p];x.XDefaultRootWindow.restype=ctypes.c_ulong
  x.XInternAtom.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_int];x.XInternAtom.restype=ctypes.c_ulong
  class Data(ctypes.Union):_fields_=[('l',ctypes.c_long*5),('b',ctypes.c_char*20)]
  class Event(ctypes.Structure):_fields_=[('type',ctypes.c_int),('serial',ctypes.c_ulong),('send',ctypes.c_int),('display',ctypes.c_void_p),('window',ctypes.c_ulong),('atom',ctypes.c_ulong),('format',ctypes.c_int),('data',Data)]
  e=Event();e.type=33;e.display=d;e.window=int(found[1],16);e.atom=x.XInternAtom(d,b'_NET_ACTIVE_WINDOW',0);e.format=32;e.data.l[0]=1
  x.XSendEvent.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_int,ctypes.c_long,ctypes.c_void_p];x.XSendEvent(d,x.XDefaultRootWindow(d),False,(1<<20)|(1<<19),ctypes.byref(e))
  x.XFlush.argtypes=[ctypes.c_void_p];x.XFlush(d)
except (OSError,ValueError):pass
