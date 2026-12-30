"""Real positive controls: break the shipped file, run it through the browser audit, see whether the audit notices."""
import subprocess, json, pathlib
s=pathlib.Path('../../delivery-3/speedster.html').read_text()
def rep(a,b,n=1):
    assert s.count(a)>=1,(a,s.count(a)); return s.replace(a,b,n)
i=s.index("function scheduleSingleEvent"); 
M={
 'sound 2 frames late': rep("let when = originCtxTime + evStart;","let when = originCtxTime + evStart + 2/24;"),
 'envelope held constant': rep("gainParam.linearRampToValueAtTime(sorted[k].left","void (0, sorted[k].left"),
 'unescaped < and > in the data': rep(".replace(/</g, '\\\\u003c')","").replace(".replace(/>/g, '\\\\u003e')","",1),
 'policy tag removed': rep("""'<meta http-equiv="Content-Security-Policy" content="' + csp + '">',""",""),
 'timestamp in the export': rep("""'<html lang="en">',""","""'<html lang="en">','<!-- '+performance.now()+' -->',"""),
 'nested symbols pruned': rep("queue.push(sid);",""),
 'renderer changed in the export only': rep("body +\n","body.replace('ctx.save();','ctx.save();ctx.translate(20,0);') +\n"),
 '2.2 frame-match sound code': s[:i]+s[i:].replace("if (evEnd <= fromSec + 1e-6) return false;","return false;",1),
}
M['envelope held constant']=M['envelope held constant'].replace("gainParam.linearRampToValueAtTime(sorted[k].left","void (0, sorted[k].left")
def run(txt,name):
    p=pathlib.Path('/tmp/mut'); p.mkdir(exist_ok=True); f=p/'speedster.html'; f.write_text(txt)
    r=subprocess.run(['python3','audit_r3.py',str(f),'/tmp/mut/out'],capture_output=True,text=True,timeout=200)
    l=[x for x in r.stdout.splitlines() if x.startswith('{')]
    return json.loads(l[-1]) if l else {'crash':r.stderr.strip().splitlines()[-1][:160] if r.stderr else '?'}
KEYS=['byte_identical','no_unused_symbol','keeps_nested_symbol','has_policy','round_trip_identical','player_hit','title_as_typed','sound_start_err_frames','starts','fetch','frames_differ_from_renderFrameToCanvas']
base=run(s,'base')
for n,t in M.items():
    r=run(t,n); d=['crash: '+r['crash']] if 'crash' in r else [f"{k}: {str(r.get(k))[:40]}" for k in KEYS if r.get(k)!=base.get(k)]
    if 'fade_early_late' in r and r['fade_early_late'][1]>0.6*max(r['fade_early_late'][0],.001): d.append('no fade '+str(r['fade_early_late']))
    print(('CAUGHT ' if d else 'MISSED ')+n+' | '+'; '.join(d))
