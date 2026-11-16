#!/usr/bin/env python3
"""Check runtime lifetime with a named sleep client; never opens Resolve/projects."""
import importlib.util,json,os,subprocess,sys,time
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('resolve_lifecycle',BASE/'runtime_lifecycle.py');life=importlib.util.module_from_spec(spec);spec.loader.exec_module(life)
C='davincibox-docker';report={'actual_resolve_launched':False,'projects_opened':False}
def run(args,**kw):return subprocess.run(args,text=True,capture_output=True,timeout=40,**kw)
def stopped():
 end=time.monotonic()+30
 while time.monotonic()<end:
  if not life.state(C)['Running']:break
  time.sleep(.5)
 else:raise AssertionError('Runtime did not stop')
 for p in ['/tmp/.X11-unix/X91','/tmp/.X91-lock',str(life.RUNTIME/'resolve-isolated')]:
  for _ in range(10):
   if not Path(p).exists():break
   time.sleep(.1)
  assert not Path(p).exists(),p
 for unit in ['resolve-isolated-viewer','resolve-isolated-resize']:
  assert run(['systemctl','--user','is-active','--quiet',unit]).returncode!=0,unit

def start(env=None):
 r=run([sys.executable,str(BASE/'start-display.py')],env=env);assert r.returncode==0,r.stderr
 assert life.state(C)['Running'];return json.loads(r.stdout)

assert not life.state(C)['Running'],'Start from a stopped idle runtime'
print('A: start stopped container; protect active client; clean up after exit',flush=True)
a=start();assert a['accelerated']
for unit in ['resolve-isolated-viewer','resolve-isolated-resize']:
 r=run(['systemd-run','--user','--collect','--unit='+unit,'--property=WorkingDirectory=/home/dist','/usr/bin/sleep','60']);assert r.returncode==0,r.stderr
r=run(['docker','exec','-d','-u','dist',C,'bash','-c','exec -a /opt/resolve/bin/resolve sleep 8']);assert r.returncode==0,r.stderr
for _ in range(20):
 if life.resolve_pids(C):break
 time.sleep(.1)
assert life.resolve_pids(C)
time.sleep(2)
r=run([sys.executable,str(BASE/'runtime_lifecycle.py'),'stop']);assert r.returncode==2,r.stdout+r.stderr
assert life.state(C)['Running'],'Active client was stopped'
stopped()
report['client_exit']={'restart_from_stopped':True,'gpu_accelerated':True,'active_client_stop_refused':True,'container_stopped_automatically':True,'viewer_and_resize_stopped':True,'private_sockets_removed':True}
print('A passed',flush=True)
print('B: failed launcher cleanup and nonzero exit status',flush=True)
env=os.environ.copy();env.update(RESOLVE_OPEN_VIEWER='0',RESOLVE_GPU='invalid-lifecycle-test')
r=run(['/home/dist/.local/bin/davinci-resolve-isolated'],env=env);assert r.returncode!=0
assert 'invalid RESOLVE_GPU' in r.stderr,r.stderr
stopped();report['failed_launch']={'nonzero_status_preserved':True,'container_stopped_by_exit_trap':True,'private_sockets_removed':True}
print('B passed',flush=True)
print('C: unused display timeout; closed MCP/viewer connections stay closed',flush=True)
env=os.environ.copy();env['RESOLVE_ISOLATED_STARTUP_TIMEOUT']='5'
start(env);stopped()
generation=life.state(C)['StartedAt']
env=os.environ.copy();env['RESOLVE_GPU']='amd'
r=run(['/home/dist/.local/bin/davinci-resolve-mcp'],env=env,input='');assert r.returncode!=0
r2=run([sys.executable,str(BASE/'launch-desktop.py'),'--viewer-only']);assert r2.returncode==0,r2.stderr
assert not life.state(C)['Running'] and life.state(C)['StartedAt']==generation
report['idle_and_reconnect']={'unused_display_stopped_automatically':True,'mcp_connection_did_not_start_container':True,'viewer_only_did_not_start_container':True}
report['final_state']=life.state(C)
Path(__file__).with_name('verification.json').write_text(json.dumps(report,indent=2)+'\n')
print('C passed; runtime stopped',flush=True)
