"""Mexe no app da TV numa TV simulada (AVD tv, x86) pelo adb. Antes: servidor de laboratorio na porta 8099, `adb reverse tcp:8099 tcp:8099` e o APK
feito com ABI=x86 SERVIDOR=http://127.0.0.1:8099. Uso: python3 toca.py on:1 s:12 k:DPAD_DOWN,DPAD_CENTER txt:celeste f:foto log:1
on = abre do zero, s = espera, k = teclas, txt = digita, f = foto em /tmp/tv_<nome>.png, log = o que o app escreveu.
controle.py faz um controle USB de mentira: python3 controle.py "USB Gamepad" +3000 A +1000 SELECT+START > pad.json; adb push; adb shell hid pad.json"""
import subprocess,sys,time,os
A=os.path.expanduser('~/android-sdk/platform-tools/adb')
def sh(*a): return subprocess.run([A,*a],capture_output=True).stdout
for x in sys.argv[1:]:
    c,_,v=x.partition(':')
    if c=='k': sh('shell','input','keyevent',*v.split(','))
    elif c=='s': time.sleep(float(v))
    elif c=='txt': sh('shell','input','text',v)
    elif c=='f': open('/tmp/tv_%s.png'%v,'wb').write(sh('exec-out','screencap','-p')); print('/tmp/tv_%s.png'%v)
    elif c=='on': sh('shell','am','force-stop','br.picocluster.tv'); sh('logcat','-c'); print(sh('shell','am','start','-W','-n','br.picocluster.tv/br.picocluster.app.MainActivity').decode()[-160:])
    elif c=='log': print('\n'.join(l for l in sh('logcat','-d','-v','brief').decode(errors='replace').splitlines() if any(k in l for k in ('AndroidRuntime','PicoTV','picocluster','Pico','DEBUG'))and 'ActivityTaskM' not in l)[-3500:])
