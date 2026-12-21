import os, subprocess, time, re, xml.etree.ElementTree as ET
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True,stderr=subprocess.DEVNULL)
def tree():
    adb("shell","uiautomator","dump","/sdcard/functional.xml")
    return ET.fromstring(adb("shell","cat","/sdcard/functional.xml"))
def tap_node(n):
    a,b,c,d=map(int,re.findall(r"\d+",n.get("bounds")))
    adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(.6)
def tap(label):
    for _ in range(4):
        for n in tree().iter("node"):
            if (n.get("text") or "").casefold()==label.casefold():
                tap_node(n); return
        adb("shell","input","swipe","350","850","350","350","400")
    raise AssertionError("Missing control: "+label)
def wait_text(pattern,timeout=90):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if any(re.search(pattern,n.get("text") or "",re.I) for n in tree().iter("node")): return
        time.sleep(2)
    raise AssertionError("Expected output not found: "+pattern)
key=os.environ["OPENAI_API_KEY"]
assert re.fullmatch(r"[A-Za-z0-9_-]+",key)
tap("Texto original o discurso preparado")
adb("shell","input","text","Necesitamos%sagua.")
adb("shell","input","keyevent","4")
tap("Iniciar / traducir")
tap("Clave API")
adb("shell","input","text",key)
tap("Continuar")
adb("shell","rm","-f","/sdcard/functional.xml")
adb("shell","input","swipe","350","350","350","850","400")
wait_text(r"we need water")
print("PASS actual Android ES-EN text: We need water.",flush=True)
tap("Reproducir traducción")
time.sleep(1)
adb("shell","input","swipe","350","350","350","850","400")
wait_text(r"^Completado$")
print("PASS playback controller completed; audible output not independently measured",flush=True)
