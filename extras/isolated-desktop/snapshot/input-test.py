import os,ctypes,subprocess,time,json
from pathlib import Path
x=ctypes.CDLL('libX11.so.6');z=ctypes.CDLL('libXtst.so.6')
x.XOpenDisplay.argtypes=[ctypes.c_char_p];x.XOpenDisplay.restype=ctypes.c_void_p
host=x.XOpenDisplay(b':0');os.environ['XAUTHORITY']='/run/user/1000/resolve-isolated/Xauthority';iso=x.XOpenDisplay(b':91');assert host and iso
x.XDefaultRootWindow.argtypes=[ctypes.c_void_p];x.XDefaultRootWindow.restype=ctypes.c_ulong
x.XGetInputFocus.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_int)]
x.XQueryPointer.argtypes=[ctypes.c_void_p,ctypes.c_ulong]+[ctypes.c_void_p]*7
x.XFlush.argtypes=[ctypes.c_void_p]
def state(d):
 f=ctypes.c_ulong();r=ctypes.c_int();x.XGetInputFocus(d,ctypes.byref(f),ctypes.byref(r))
 vals=[ctypes.c_ulong(),ctypes.c_ulong(),ctypes.c_int(),ctypes.c_int(),ctypes.c_int(),ctypes.c_int(),ctypes.c_uint()]
 x.XQueryPointer(d,x.XDefaultRootWindow(d),*[ctypes.byref(v) for v in vals]);return {'focus':hex(f.value),'pointer':[vals[2].value,vals[3].value]}
before=state(host)
env=os.environ.copy();env['DISPLAY']=':91'
p=subprocess.Popen(['xmessage','-geometry','500x180+100+100','-buttons','OK:0','Isolated mouse test'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
z.XTestFakeMotionEvent.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_ulong]
z.XTestFakeButtonEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint,ctypes.c_int,ctypes.c_ulong]
z.XTestFakeMotionEvent(iso,-1,115,288,0);x.XFlush(iso);time.sleep(.15)
z.XTestFakeButtonEvent(iso,1,True,0);x.XFlush(iso);time.sleep(.15);z.XTestFakeButtonEvent(iso,1,False,0);x.XFlush(iso);time.sleep(.5)
after=state(host);print(json.dumps({'host_before':before,'host_after':after,'host_unchanged':before==after,'button_closed_test_window':p.poll()==0,'isolated':state(iso)}))
if p.poll() is None:p.terminate()
