"""Capture and verify the native Android 16 interface, without claiming speech tests."""
import json, re, subprocess, time
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path("android-ui-captures")
OUT.mkdir(exist_ok=True)
def adb(*args, binary=False):
    return subprocess.check_output(["adb", *args], text=not binary, stderr=subprocess.STDOUT)
def tree():
    for _ in range(12):
        try:
            adb("shell", "uiautomator", "dump", "/sdcard/deltax-ui.xml")
            return list(ET.fromstring(adb("shell", "cat", "/sdcard/deltax-ui.xml")).iter("node"))
        except (subprocess.CalledProcessError, ET.ParseError):
            time.sleep(2)
    raise RuntimeError("Unable to inspect the visible native Android window")
def bounds(n):
    return list(map(int,re.findall(r"\d+",n.get("bounds",""))))
def find(ns, label):
    for n in ns:
        if n.get("text","") == label or n.get("content-desc","") == label: return n
    raise AssertionError("Missing "+label+"; "+str([(n.get("text"),n.get("content-desc")) for n in ns]))
def tap(label):
    n=find(tree(),label)
    a,b,c,d=bounds(n)
    adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(0.8)
def capture(filename):
    img=adb("exec-out","screencap","-p",binary=True)
    assert img.startswith(b"\x89PNG\r\n\x1a\n"),"Not a PNG"
    (OUT/filename).write_bytes(img)
def safe_bottom():
    display=adb("shell","dumpsys","window","displays")
    frames=[]
    for line in display.splitlines():
        if "statusBars" not in line: continue
        match=re.search(r"(?:mFrame|frame)=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]",line)
        if match:
            a,b,c,d=map(int,match.groups())
            if b==0 and d>0: frames.append(d)
    density=int(re.findall(r"\d+",adb("shell","wm","density"))[-1])
    return max(frames) if frames else round(24*density/160), round(80*density/160)
report={"android_api":adb("shell","getprop","ro.build.version.sdk").strip(),"screens":[],"scope":"native interface only; no audio or translation validation"}
try:
    assert report["android_api"]=="36", report
    time.sleep(3)
    ns=tree()
    y,padding=safe_bottom()
    controls=[find(ns,x) for x in ("ES","EN","Runasimi","Náhuat","Kreyòl ayisyen")]
    assert all(bounds(n)[1]>=y+padding for n in controls), [bounds(n) for n in controls]
    assert [n.get("text","") for n in controls]==["ES","EN","🇵🇪","🇸🇻","🇭🇹"]
    assert not any(n.get("text","") in ("QU","NA","HT","Idioma de interfaz","Interface language") for n in ns)
    capture("01-bienvenida.png")
    report["screens"].append({"name":"welcome","safe_area":True,"minimum_extra_top_dp":80,"header_removed":True,"buttons":[n.get("text") for n in controls]})
    tap("Comenzar  →")
    for index,(mode,filename) in enumerate([("Discurso","02-discurso.png"),("Conversación","03-conversacion.png"),("Reunión","04-reunion.png")]):
        if index: tap(mode)
        ns=tree()
        find(ns,mode)
        find(ns,{"Discurso":"Iniciar discurso","Conversación":"Iniciar conversación","Reunión":"Iniciar reunión"}[mode])
        find(ns,"Probar voz"); find(ns,"Volumen")
        auto=find(ns,"Reproducir automáticamente")
        assert auto.get("checked")=="true", "Automatic playback must start enabled"
        voice=next(n for n in ns if n.get("text","").startswith("Voz de salida"))
        assert voice.get("clickable")=="true"
        assert not any(n.get("text","") in ("ES","EN","QU","NA","HT") for n in ns)
        assert not any("en-AU-language" in n.get("text","") for n in ns)
        spinners=[n for n in ns if n.get("class")=="android.widget.Spinner"]
        assert len(spinners)==1,len(spinners)
        assert find(ns,mode).get("selected")=="true", "Mode not selected: "+mode
        if mode=="Discurso":
            find(ns,"Lo que se escucha"); find(ns,"Traducción"); find(ns,"Dispositivo de salida")
            assert any("Español → English" in n.get("text","") for n in ns)
            assert not any(n.get("text","")=="Intervenciones" for n in ns)
        elif mode=="Conversación":
            find(ns,"Español"); find(ns,"English"); find(ns,"Dispositivo de salida")
            assert any("Español ↔ English" in n.get("text","") for n in ns)
            assert not any(n.get("text","")=="Lo que se escucha" for n in ns)
        else:
            find(ns,"Intervenciones"); find(ns,"Hora"); find(ns,"Original / Traducción")
            assert any(n.get("text","").startswith("Dispositivo de reunión") for n in ns)
            assert not any(n.get("text","")=="Lo que se escucha" for n in ns)
        capture(filename)
        report["screens"].append({"name":mode,"distinct_layout":True,"voice_control":True,"auto_playback_switch":True,"single_translation_selector":True,"selected":True})
    report["result"]="pass"
finally:
    (OUT/"interface-results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
