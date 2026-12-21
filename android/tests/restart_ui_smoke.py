import subprocess, re, time, xml.etree.ElementTree as ET
def adb(*args):
    return subprocess.check_output(["adb",*args],text=True)
def tree():
    adb("shell","uiautomator","dump","/sdcard/deltax-ui.xml")
    return ET.fromstring(adb("shell","cat","/sdcard/deltax-ui.xml"))
def tap(label):
    node=next(n for n in tree().iter("node") if (n.get("text") or "").casefold()==label.casefold())
    a,b,c,d=map(int,re.findall(r"\d+",node.get("bounds")))
    adb("shell","input","tap",str((a+c)//2),str((b+d)//2))
    time.sleep(1)
current="Escritura"
for mode in ["Conversación","Discurso","Reunión","Escritura"]:
    tap(current)
    tap(mode)
    labels=[n.get("text") for n in tree().iter("node")]
    print("UI labels:", labels, flush=True)
    assert mode in labels, mode
    if mode=="Discurso":
        assert "subir texto" in [(x or "").casefold() for x in labels], labels
        tap("En vivo")
        tap("Escribir o pegar texto")
        assert any(n.get("text")=="Escribir o pegar texto" for n in tree().iter("node"))
    print("PASS mode:",mode)
    current=mode

# Verify unsupported language pair is rejected before any API request.
tap("Inglés")
tap("Español")
def scroll_down():
    adb("shell","input","swipe","350","850","350","350","400")
    time.sleep(1)
try:
    tap("Iniciar / traducir")
except StopIteration:
    scroll_down()
    tap("Iniciar / traducir")
assert any("Combinación no validada" in (n.get("text") or "") for n in tree().iter("node")), "Unsupported pair was not rejected"
print("PASS unsupported pair")
