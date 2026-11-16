#!/usr/bin/env python3
"""Follow this private desktop's viewer size; only read the host X server."""
import os,subprocess,re,shlex,time,json,pathlib
BASE=pathlib.Path(__file__).resolve().parent
host=os.environ.copy();host['DISPLAY']=os.environ.get('RESOLVE_VIEWER_DISPLAY',':0');host['XAUTHORITY']=os.environ.get('RESOLVE_VIEWER_XAUTHORITY',host.get('XAUTHORITY','/home/dist/.Xauthority'))
iso=host.copy();iso.update(DISPLAY=':91',XAUTHORITY='/run/user/1000/resolve-isolated/Xauthority')
def run(args,env):return subprocess.run(args,env=env,capture_output=True,text=True,check=True).stdout
last=None;pending=None;since=0;missing=0;owned=None
while True:
 try:
  tree=run(['xwininfo','-root','-tree'],host)
  ids=re.findall(r'(0x[0-9a-f]+) "[^\n"]*:91 - TigerVNC"',tree)
  if not ids:
   missing+=1
   if missing>=15:break
   time.sleep(1);continue
  missing=0
  info=run(['xwininfo','-id',ids[0]],host)
  w=int(re.search(r'Width: (\d+)',info)[1]);h=int(re.search(r'Height: (\d+)',info)[1])
  size=(min(8192,max(1280,w//8*8)),min(4320,max(800,h)))
  if size!=pending:pending=size;since=time.monotonic()
  if size!=last and time.monotonic()-since>=1:
   modes=run(['xrandr'],iso)
   current=re.search(r'current (\d+) x (\d+)',modes)
   if tuple(map(int,current.groups()))!=size:
    timing=run(['cvt',str(size[0]),str(size[1]),'60'],host)
    line=next(x for x in timing.splitlines() if x.startswith('Modeline'))
    fields=shlex.split(line);name='Resolve_'+str(size[0])+'x'+str(size[1])
    if name not in modes:
     run(['xrandr','--newmode',name]+fields[2:],iso)
     run(['xrandr','--addmode','XWAYLAND0',name],iso)
    run(['xrandr','--output','XWAYLAND0','--mode',name],iso)
    if owned and owned!=name:
     subprocess.run(['xrandr','--delmode','XWAYLAND0',owned],env=iso,capture_output=True)
     subprocess.run(['xrandr','--rmmode',owned],env=iso,capture_output=True)
    owned=name
   last=size
   (BASE/'display-size.json').write_text(json.dumps({'width':size[0],'height':size[1]})+'\n')
   print('Resolve desktop follows viewer:',size,flush=True)
 except (subprocess.CalledProcessError,ValueError,IndexError,TypeError) as e:print(type(e).__name__,str(e)[:150],flush=True)
 time.sleep(.5)
