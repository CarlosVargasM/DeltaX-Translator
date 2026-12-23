import subprocess as s, xml.etree.ElementTree as E, re, time
def adb(*args): return s.check_output(['adb',*args],text=True)
def nodes():
    adb('shell','uiautomator','dump','/sdcard/window.xml')
    return list(E.fromstring(adb('shell','cat','/sdcard/window.xml')).iter('node'))
def tap(predicate):
    for _ in range(5):
        for n in nodes():
            if predicate(n):
                a,b,c,d=map(int,re.findall(r'\d+',n.get('bounds')))
                adb('shell','input','tap',str((a+c)//2),str((b+d)//2))
                time.sleep(1)
                return
        time.sleep(1)
    raise AssertionError('UI control not found')
tap(lambda n:n.get('text')=='Escritura')
tap(lambda n:n.get('text')=='Conversación')
tap(lambda n:n.get('text','').lower()=='iniciar / traducir')
tap(lambda n:n.get('resource-id','').endswith('permission_deny_button'))
assert adb('shell','pidof','com.deltax.translator').strip()
assert 'RECORD_AUDIO: granted=false' in adb('shell','dumpsys','package','com.deltax.translator')
tap(lambda n:n.get('text','').lower()=='iniciar / traducir')
tap(lambda n:n.get('resource-id','').endswith('permission_allow_foreground_only_button'))
assert 'RECORD_AUDIO: granted=true' in adb('shell','dumpsys','package','com.deltax.translator')
assert adb('shell','pidof','com.deltax.translator').strip()
if not any(n.get('text')=='OpenAI' for n in nodes()):
    tap(lambda n:n.get('text','').lower()=='iniciar / traducir')
assert any(n.get('text')=='OpenAI' for n in nodes()), 'Authorized start did not reach credential gate'
print('PASS: denial without crash; grant and authorized start reaches credential gate')
