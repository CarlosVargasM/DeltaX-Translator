import subprocess, time, xml.etree.ElementTree as ET, re
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True)
def nodes():
    adb("shell","uiautomator","dump","/sdcard/task11.xml")
    return list(ET.fromstring(adb("shell","cat","/sdcard/task11.xml")).iter("node"))
def inspect():
    seen=set()
    for _ in range(8):
        ns=nodes()
        seen.update((n.get("text") or "").casefold() for n in ns)
        size=re.findall(r"\d+",ns[1].get("bounds"))
        w,h=map(int,size[-2:])
        adb("shell","input","swipe",str(w//2),str(int(h*.8)),str(w//2),str(int(h*.25)),"450")
        time.sleep(.5)
    required={"texto original o discurso preparado","traducción","iniciar / traducir","pausar","reanudar","detener","reproducir traducción"}
    assert required <= seen, required-seen
    print("PASS reachable operational controls",flush=True)
for size in ("320x640","1080x1920"):
    adb("shell","wm","size",size)
    adb("shell","am","force-stop","com.deltax.translator")
    adb("shell","am","start","-W","-n","com.deltax.translator/.RestartActivity")
    subprocess.check_call(["python3","android/tests/restart_ui_entry.py"])
    inspect()
    print("PASS screen size",size,flush=True)
adb("shell","wm","size","reset")
