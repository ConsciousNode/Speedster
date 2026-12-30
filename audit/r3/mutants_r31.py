"""Break 3.1's own fixes, one at a time, and see whether Neon's suites 16/18 and my audit_r31.py notice."""
import pathlib,subprocess,shutil,json
root=pathlib.Path(__file__).resolve().parents[2]/'delivery-3.1'; s=(root/'speedster.html').read_text()
def rep(a,b):
    assert s.count(a)==1,(a,s.count(a)); return s.replace(a,b)
M={'clip restarts at every keyframe':rep('firstFrame = prevKf.frame;','break;'),
 'clip ignores the gap':rep('          } else {\n            break;\n          }\n        }\n      }\n    }\n    return Math.max(0, frame - firstFrame);','          }\n        }\n      }\n    }\n    return Math.max(0, frame - firstFrame);'),
 'pictures from anywhere pass':s.replace("!/^data:image\\//i.test(bmp.dataUrl.trim())","false"),
 'failed export can be saved':rep('if (saveBtn) saveBtn.disabled = !exportValid;','').replace('if (!exportValid || !cachedHtml) {','if (false) {'),
 'Space always pauses':rep('if (tag === "BUTTON" ||','if (tag === "NOPE" ||')}
for n,t in M.items():
    assert t!=s,n
    d=pathlib.Path('/tmp/m31'); shutil.rmtree(d,ignore_errors=True); shutil.copytree(root,d); (d/'speedster.html').write_text(t)
    a=subprocess.run(['node','16-r3-export-core-and-controls.js'],cwd=d/'tests',capture_output=True,text=True)
    c=subprocess.run(['python3','18-r31-fixes-browser.py'],cwd=d/'tests',capture_output=True,text=True)
    why=[l for l in (a.stderr+c.stderr).splitlines() if 'Assert' in l][:1]
    m=subprocess.run(['python3','audit_r31.py',str(d/'speedster.html')],capture_output=True,text=True)
    try:
        r=json.loads(m.stdout); mine=bool(r['stage_vs_written_rule_wrong'] or r['stage_vs_player_differ'] or r['files_from_failed'] or any(v=='opened' and 'svg' not in k for k,v in r['pictures'].items()))
    except Exception: mine='stopped'
    print(f"{n} | Neon: {'CAUGHT' if a.returncode or c.returncode else 'MISSED'} | mine: {mine} | {why[0][:130] if why else ''}")
