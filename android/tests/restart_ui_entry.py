import re, subprocess, time, xml.etree.ElementTree as ET
def adb(*args):
    return subprocess.check_output(["adb", *args], text=True)
for attempt in range(15):
    adb("shell","uiautomator","dump","/sdcard/deltax-ui.xml")
    root=ET.fromstring(adb("shell","cat","/sdcard/deltax-ui.xml"))
    nodes=list(root.iter("node"))
    labels=[n.get("text") for n in nodes if n.get("text")]
    print("Entry UI:", labels, flush=True)
    own=[n for n in nodes if n.get("package")=="com.deltax.translator"]
    if any((n.get("text") or "").casefold()=="escritura" for n in own):
        break
    button=next((n for n in own if (n.get("text") or "").casefold()=="comenzar"),None)
    if button is not None:
        a,b,c,d=map(int,re.findall(r"\d+",button.get("bounds")))
        adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(2)
else:
    print(adb("shell","dumpsys","activity","activities"))
    print(adb("logcat","-d","-s","AndroidRuntime:E"))
    raise AssertionError("Operational screen not reached")
