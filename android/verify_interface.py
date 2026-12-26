"""Capture and verify the current native Android interface, without claiming speech tests."""
import json, re, subprocess, time
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path("android-ui-captures")
OUT.mkdir(exist_ok=True)
MODES = ("Escritura", "Conversación", "Discurso", "Reunión")
CONTROLS = ("Iniciar / traducir", "Pausar", "Reanudar", "Detener", "Reproducir traducción")
LANGUAGES = 5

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

def match(nodes, label):
    label = label.casefold()
    return next((n for n in nodes if label in ((n.get("text") or "").casefold(), (n.get("content-desc") or "").casefold())), None)

def find(label):
    """Locate a control, scrolling down when the screen is shorter than the panel."""
    for attempt in range(6):
        nodes = tree()
        node = match(nodes, label)
        if node is not None:
            return node
        adb("shell", "input", "swipe", "540", "1700", "540", "900", "400")
        time.sleep(0.5)
    raise AssertionError("Missing " + label + "; " + str([(n.get("text"), n.get("content-desc")) for n in nodes]))

def tap(node):
    a, b, c, d = map(int, re.findall(r"\d+", node.get("bounds", "")))
    adb("shell", "input", "tap", str((a + c) // 2), str((b + d) // 2))
    time.sleep(0.8)

def top():
    adb("shell", "input", "swipe", "540", "900", "540", "2000", "300")
    time.sleep(0.5)

def capture(filename):
    img = adb("exec-out", "screencap", "-p", binary=True)
    assert img.startswith(b"\x89PNG\r\n\x1a\n"), "Not a PNG"
    (OUT / filename).write_bytes(img)

report = {"android_api": adb("shell", "getprop", "ro.build.version.sdk").strip(), "screens": [], "scope": "native interface only; no audio or translation validation"}
try:
    assert report["android_api"] == "36", report
    time.sleep(3)
    find("DeltaX Translator")
    start = find("Comenzar")
    capture("01-bienvenida.png")
    report["screens"].append({"name": "welcome"})
    tap(start)
    current = MODES[0]
    for index, mode in enumerate(MODES):
        top()
        if mode != current:
            tap(find(current))
            tap(find(mode))
            current = mode
        assert match(tree(), mode) is not None, "Mode not selected: " + mode
        assert (match(tree(), "Subir texto") is not None) == (mode == "Discurso"), "Prepared text only belongs to Discurso"
        capture(f"{index + 2:02d}-{mode.lower()}.png")
        for control in CONTROLS:
            find(control)
        report["screens"].append({"name": mode, "controls": list(CONTROLS)})
    # The selectors show flags; they are identified by their accessible description.
    for description in ("Idioma original", "Idioma de traducción"):
        top()
        tap(find(description))
        options = [n for n in tree() if n.get("class") == "android.widget.CheckedTextView"]
        assert len(options) == LANGUAGES, (description, len(options))
        adb("shell", "input", "keyevent", "BACK")
        time.sleep(0.8)
    report["languages"] = LANGUAGES
    report["result"] = "pass"
finally:
    capture("99-final.png")
    (OUT / "interface-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
