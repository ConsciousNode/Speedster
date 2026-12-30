"""Round 3 audit (Kehai). My own document, made with the real Share panel, opened from file:// in real Chrome.
Usage: python3 audit_r3.py path/to/speedster.html [outdir]   -> prints one JSON line of checks."""
import sys, json, re, pathlib, hashlib
from playwright.sync_api import sync_playwright
src = pathlib.Path(sys.argv[1]).resolve()
out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else '/tmp/r3audit').resolve(); out.mkdir(parents=True, exist_ok=True)
R = {}
MAKE = r"""() => {
  const C = window.SpeedsterCore, d = C.createDocument({fps:24});
  const box=(x,y,w,h)=>[[{type:'line',x0:x,y0:y,x1:x+w,y1:y},{type:'line',x0:x+w,y0:y,x1:x+w,y1:y+h},{type:'line',x0:x+w,y0:y+h,x1:x,y1:y+h},{type:'line',x0:x,y0:y+h,x1:x,y1:y}]];
  const obj=(id,x,y,w,h,c)=>({id,paths:box(x,y,w,h),fill:{type:'solid',color:C.rgba(...c)},stroke:null,matrix:C.identityMatrix()});
  d.mainTimeline.totalFrames=48;
  // a clip whose four frames are four positions
  const s=C.createSymbol(d,'Stepper','clip'); s.timeline.totalFrames=4;
  for(let f=0;f<4;f++){const k=f?C.insertBlankKeyframe(s.timeline,s.timeline.layers[0].id,f):s.timeline.layers[0].keyframes[0];
    k.objects=[obj('s'+f,f*1200,0,1000,1000,[220-f*50,40,f*60,255])];C.recomputeKeyframeBlank(k);}
  // an unused symbol and one only used inside another
  C.createSymbol(d,'NeverUsed','graphic');
  const inner=C.createSymbol(d,'OnlyInside','graphic'); inner.timeline.layers[0].keyframes[0].objects=[obj('in',0,0,700,700,[0,160,90,255])];
  const outer=C.createSymbol(d,'Outer','graphic'); outer.timeline.layers[0].keyframes[0].instances=[C.createSymbolInstance(d,inner.id,C.identityMatrix())];
  const L=d.mainTimeline.layers[0];
  const m0=C.identityMatrix(); m0.tx=8000; m0.ty=6000;
  L.keyframes[0].instances=[C.createSymbolInstance(d,outer.id,m0)]; C.recomputeKeyframeBlank(L.keyframes[0]);
  // the clip arrives on frame 5 (not a multiple of 4)
  const k5=C.insertBlankKeyframe(d.mainTimeline,L.id,5); const m=C.identityMatrix(); m.tx=2000;m.ty=2000;
  k5.instances=[C.createSymbolInstance(d,s.id,m)]; C.recomputeKeyframeBlank(k5);
  // one second stereo tone, a fade, on frame 7
  const sr=22050,n=sr,p=new Float32Array(n*2); for(let i=0;i<n;i++){p[2*i]=p[2*i+1]=0.6*Math.sin(i*2*Math.PI*330/sr);}
  const wav=C.encodeWavPcm16(p,sr,2), dec=C.decodeWavPcm16(wav);
  const snd=C.addLibrarySound(d,{name:'tone.wav',sampleRate:sr,channels:2,lengthSamples:n*2,format:'wav',pcmBase64:C.bytesToBase64(wav),peaks:[]});
  const L2=C.createLayer(d,'Sound </script><script>window.hit=1</script>','normal',null); d.mainTimeline.layers.push(L2);
  const k7=C.insertBlankKeyframe(d.mainTimeline,L2.id,7); k7.sound={soundId:snd.id,sync:'event',envelope:[{t:0,left:1,right:1},{t:1,left:0,right:0}]};
  return C.serializeDocument(d);
}"""
REC = r"""(() => { const o=AudioNode.prototype.connect; window.__an=[]; window.__starts=[];
  AudioNode.prototype.connect=function(t,...a){ if(t instanceof AudioDestinationNode && !(t.context instanceof OfflineAudioContext)){const an=t.context.createAnalyser();an.fftSize=1024;o.call(this,an);window.__an.push(an);} return o.call(this,t,...a);};
  const s=AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start=function(w,f,d){window.__starts.push({w,f,d,now:this.context.currentTime});return s.call(this,w,f,d);};
  window.__rms=()=>{const an=window.__an[window.__an.length-1]; if(!an) return 0; const b=new Float32Array(1024);an.getFloatTimeDomainData(b);let q=0;for(const v of b)q+=v*v;return Math.sqrt(q/1024);}; })()"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    cx = b.new_context(viewport={'width':1280,'height':800}, accept_downloads=True); pg = cx.new_page()
    errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(src.as_uri()); pg.wait_for_function('window.SpeedsterCore'); pg.wait_for_timeout(600)
    doc = pg.evaluate(MAKE); (out/'doc.json').write_text(doc)
    def load(path):
        pg.set_input_files('input[accept=".json,.html,.htm"]', str(path)); pg.wait_for_timeout(500)
    def dismiss():
        pg.evaluate("document.querySelectorAll('.modal-backdrop').forEach(e=>e.remove())")
    def share(name, title='T', loop=False):
        dismiss(); pg.get_by_role('button', name='Share', exact=True).first.click(); pg.fill('#share-title', title)
        if loop: pg.check('#share-end-loop')
        with pg.expect_download() as dl: pg.click('#share-save-btn')
        f=out/name; dl.value.save_as(f); R.setdefault('download_name', dl.value.suggested_filename); return f
    dismiss(); load(out/'doc.json')
    hostile='</script><script>window.hit=1</script><!-- 🐟'
    a=share('a.html', hostile); a2=share('a2.html', hostile)
    R['byte_identical']= a.read_bytes()==a2.read_bytes()
    t=a.read_text()
    R['no_unused_symbol']='NeverUsed' not in t; R['keeps_nested_symbol']='OnlyInside' in t
    R['has_policy']='Content-Security-Policy' in t
    load(a); a3=share('a3.html', hostile); R['round_trip_identical']= a3.read_bytes()==a.read_bytes()
    R['studio_hit']=pg.evaluate('window.hit===1')
    # a hostile picture address in a file somebody sends you
    net=[]; pg.on('request', lambda r: net.append(r.url) if r.url.startswith('http') else None)
    def bad(html):
        def f(mm):
            j=json.loads(mm.group(2)); dd=j['doc']; dd['library']['bitmaps'].append({'id':'bmX','name':'x','folderId':None,'width':10,'height':10,'dataUrl':'http://tracker.invalid/seen.png'})
            dd['mainTimeline']['layers'][0]['keyframes'][0]['objects'].append({'id':'zz','paths':[[{'type':'line','x0':0,'y0':0,'x1':3000,'y1':0},{'type':'line','x0':3000,'y0':0,'x1':3000,'y1':3000},{'type':'line','x0':3000,'y0':3000,'x1':0,'y1':0}]],'fill':{'type':'bitmap','bitmapId':'bmX','matrix':{'a':65536,'b':0,'c':0,'d':65536,'tx':0,'ty':0}},'stroke':None,'matrix':{'a':65536,'b':0,'c':0,'d':65536,'tx':0,'ty':0}})
            return mm.group(1)+json.dumps(j).replace('<','\\u003c')+mm.group(3)
        return re.sub(r'(<script id="speedster-data" type="application/json">\n)(.*?)(\n</script>)', f, html, count=1, flags=re.S)
    if 'speedster-data' in t and R['round_trip_identical']:
        (out/'hostile-picture.html').write_text(bad(t)); load(out/'hostile-picture.html'); pg.wait_for_timeout(400)
        R['studio_requests_from_sent_file']=net[:3]
    load(out/'doc.json'); small=share('small.html','Small'); loopf=share('loop.html','Loop',True)
    # reference pictures, drawn the way the studio's own stage draws them
    studio=pg.evaluate("""(js)=>{const C=SpeedsterCore,R=SpeedsterRenderer,d=JSON.parse(js),o=[];for(let f=0;f<48;f++){const c=document.createElement('canvas');
      const pick=(i)=>{let h=2166136261;for(let k=0;k<i.data.length;k++){h^=i.data[k];h=Math.imul(h,16777619)}return h>>>0};
      o.push([pick(R.renderFrameToCanvas(c,d,f,{clipClockFrame:f})),pick(R.renderFrameToCanvas(c,d,f))]);}return o}""", doc)
    R['studio_errors']=errs[:3]
    # ---- the player
    def player(f, w=1280,h=800,dpr=1, ctxargs=None):
        c=b.new_context(viewport={'width':w,'height':h}, device_scale_factor=dpr, has_touch=False); q=c.new_page(); q.add_init_script(REC)
        q.errs=[]; q.net=[]; q.on('pageerror', lambda e:q.errs.append(str(e))); q.on('request', lambda r:q.net.append(r.url) if not r.url.startswith(('file:','data:','blob:')) else None)
        q.goto(f.as_uri()); q.wait_for_function("document.querySelector('#play-overlay-btn') && !document.querySelector('#play-overlay-btn').disabled", timeout=8000); return q
    try:
        q=player(a); R['player_hit']=q.evaluate('window.hit===1'); R['title_as_typed']= q.inner_text('#meta-title')==hostile and q.title()==hostile; q.context.close()
    except Exception as e: R['player_hit']='did not open: '+str(e)[:80]; R['title_as_typed']=False
    q=player(small)
    pl=q.evaluate("""()=>{const o=[],P=SpeedsterPlayer,R=SpeedsterRenderer;for(let f=0;f<48;f++){const r=P.renderFrameToRgba(f).data;let h=2166136261;for(let k=0;k<r.length;k++){h^=r[k];h=Math.imul(h,16777619)}o.push(h>>>0)}return o}""")
    R['frames_differ_from_studio_stage']=[f for f in range(48) if pl[f]!=studio[f][0]]
    R['frames_differ_from_renderFrameToCanvas']=[f for f in range(48) if pl[f]!=studio[f][1]]
    q.screenshot(path=str(out/'before.png'))
    q.click('#play-overlay-btn')
    tr=[]
    for i in range(60):
        tr.append(q.evaluate("()=>({rms:__rms(),f:SpeedsterPlayer.getState().frame,t:SpeedsterPlayer.getState().audioTimeSec,on:SpeedsterPlayer.getState().playing})")); q.wait_for_timeout(30)
        if not tr[-1]['on']: break
    st=q.evaluate('__starts'); R['starts']=len(st)
    org=q.evaluate('SpeedsterPlayer.getState().passOriginCtxTime')
    R['sound_start_err_frames']= round(((st[0]['w']-org)-7/24)*24,2) if st else None
    R['sound_len_s']= round(st[0]['d'],3) if st else None
    aud=[(x['t']-7/24,x['rms']) for x in tr if x['rms']>0.004]
    R['fade_early_late']= [round(sum(v for t_,v in aud if .05<t_<.25)/max(1,len([1 for t_,v in aud if .05<t_<.25])),3), round(sum(v for t_,v in aud if .75<t_<.95)/max(1,len([1 for t_,v in aud if .75<t_<.95])),3)]
    q.wait_for_timeout(600); R['ended']=q.evaluate("SpeedsterPlayer.getState().ended && document.querySelector('#play-overlay-btn').textContent=='Play again'")
    q.screenshot(path=str(out/'ended.png'))
    # stall across the sound's first frame, then compare picture with sound
    q.evaluate("__starts.length=0"); q.click('#play-overlay-btn'); q.wait_for_timeout(80)
    q.evaluate("()=>{const t=performance.now();while(performance.now()-t<600);}"); q.wait_for_timeout(60)
    s=q.evaluate("()=>{const s=SpeedsterPlayer.getState();return {n:__starts.length,f:s.frame,a:Math.floor(s.audioTimeSec*24),rms:__rms()}}"); R['stall']=s
    # Space while the Mute button has focus
    q.wait_for_timeout(1700); q.click('#play-overlay-btn'); q.wait_for_timeout(100); q.focus('#ctrl-mute'); q.keyboard.press('Space'); q.wait_for_timeout(80)
    z=q.evaluate("SpeedsterPlayer.getState()"); R['space_on_mute']={'muted':z['muted'],'playing':z['playing']}
    csp=q.evaluate("fetch('https://example.com/').then(()=>'went out').catch(()=>'refused')"); R['fetch']=csp
    R['player_errors']=q.errs; R['player_net']=[u for u in q.net if 'example.com' not in u]; q.context.close()
    # pause: does the picture hold, and does resuming carry on?
    q=player(loopf); q.click('#play-overlay-btn'); q.wait_for_timeout(700); q.keyboard.press('Space'); f1=q.evaluate("SpeedsterPlayer.getState().frame"); q.wait_for_timeout(300); f2=q.evaluate("SpeedsterPlayer.getState().frame"); r=q.evaluate("__rms()"); q.keyboard.press('Space'); q.wait_for_timeout(150); f3=q.evaluate("SpeedsterPlayer.getState().frame"); R['pause']=[f1,f2,f3,round(r,4)]
    q.wait_for_timeout(2300); zz=q.evaluate("({s:SpeedsterPlayer.getState(),n:__starts.length})"); R['loops']= zz['s']['playing'] and zz['n']>=3; q.context.close()
    for (w,h,d) in [(412,892,3.5),(892,412,3.5)]:
        q=player(small,w,h,d); q.screenshot(path=str(out/f'phone-{w}x{h}.png')); q.context.close()
    b.close()
print(json.dumps(R, ensure_ascii=False))
