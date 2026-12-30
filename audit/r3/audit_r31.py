"""Round 3.1 audit (Kehai). Things Neon's suite 18 doesn't cover, in real Chrome from file://.
Usage: python3 audit_r31.py path/to/speedster.html"""
import sys, json, pathlib, re, struct, zlib, base64
from playwright.sync_api import sync_playwright
src=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path('/tmp/r31b'); out.mkdir(exist_ok=True); R={}
# A clip with 5 colours. Expected frame is worked out here, in Python, from the written rule, never from the product.
PAL=[[220,40,40],[40,190,60],[40,100,230],[230,190,30],[180,50,220]]
MAKE=r"""(PAL)=>{const C=SpeedsterCore,A=SpeedsterApp,d=C.createDocument({stageWidth:6400,stageHeight:4800,fps:24});d.grid.visible=false;d.mainTimeline.totalFrames=30;
 const box=(w,h)=>[[{type:'line',x0:0,y0:0,x1:w,y1:0},{type:'line',x0:w,y0:0,x1:w,y1:h},{type:'line',x0:w,y0:h,x1:0,y1:h},{type:'line',x0:0,y0:h,x1:0,y1:0}]];
 const s=C.createSymbol(d,'Five','clip');s.timeline.totalFrames=5;const sl=s.timeline.layers[0];
 for(let f=0;f<5;f++){const k=f?C.insertBlankKeyframe(s.timeline,sl.id,f):sl.keyframes[0];k.objects=[{id:'o'+f,paths:box(1200,1200),fill:{type:'solid',color:C.rgba(...PAL[f],255)},stroke:null,matrix:C.identityMatrix()}];k.isBlank=false;}
 const at=(x,y)=>{const m=C.identityMatrix();m.tx=x;m.ty=y;return m};
 // A: motion tween from frame 3 to 11 (not a multiple of 5, or a restart would hide), carried by a real Insert Keyframe, then held
 const L=d.mainTimeline.layers[0];const k3=C.insertBlankKeyframe(d.mainTimeline,L.id,3);k3.instances=[C.createSymbolInstance(d,s.id,at(200,200))];k3.isBlank=false;
 const k11=C.insertKeyframe(d.mainTimeline,L.id,11);k11.instances[0].matrix.tx=3000;k3.tween={type:'motion',ease:0,rotate:'none',rotations:0};
 // B: a clip holding a clip, inside a clip that itself loops every 7 frames
 const o=C.createSymbol(d,'Outer','clip');o.timeline.totalFrames=7;const ok=C.insertBlankKeyframe(o.timeline,o.timeline.layers[0].id,2);ok.instances=[C.createSymbolInstance(d,s.id,at(0,0))];ok.isBlank=false;
 const L2=C.createLayer(d,'B','normal',null);d.mainTimeline.layers.push(L2);const b4=C.insertBlankKeyframe(d.mainTimeline,L2.id,4);b4.instances=[C.createSymbolInstance(d,o.id,at(200,2400))];b4.isBlank=false;
 // C: swapped for a different instance of the same clip on frame 8 (new id, so it starts again)
 const L3=C.createLayer(d,'C','normal',null);d.mainTimeline.layers.push(L3);L3.keyframes[0].instances=[C.createSymbolInstance(d,s.id,at(4600,2400))];L3.keyframes[0].isBlank=false;
 const c8=C.insertBlankKeyframe(d.mainTimeline,L3.id,8);c8.instances=[C.createSymbolInstance(d,s.id,at(4600,2400))];c8.isBlank=false;
 // D: leaves on frame 4, comes back on frame 8 with the same id (8 is not a multiple of 5 either)
 const L4=C.createLayer(d,'D','normal',null);d.mainTimeline.layers.push(L4);const di=C.createSymbolInstance(d,s.id,at(2400,2400));L4.keyframes[0].instances=[di];L4.keyframes[0].isBlank=false;
 C.insertBlankKeyframe(d.mainTimeline,L4.id,4);const d8=C.insertBlankKeyframe(d.mainTimeline,L4.id,8);d8.instances=[JSON.parse(JSON.stringify(di))];d8.isBlank=false;
 A.loadDoc(d);const st=A.getState();st.zoom=1;st.panX=20;st.panY=20;st.onionEnabled=false;st.doc.grid.visible=false;
 const html=A.buildExportHtml({title:'x',author:'',loop:false}),cv=document.getElementById('stage-canvas'),g=cv.getContext('2d'),fr=[];
 for(let f=0;f<30;f++){st.currentFrame=f;A.renderStage();const i=g.getImageData(20,20,320,240).data;const px=(x,y)=>[...i.slice((y*320+x)*4,(y*320+x)*4+3)];
  // A moves, so look along its row for the first coloured pixel, 30 px in
  let ax=-1;for(let x=0;x<320;x++){const p=px(x,40);if(p.join()!='255,255,255'){ax=x;break}}
  let h=2166136261;for(let k=0;k<i.length;k++){h^=i[k];h=Math.imul(h,16777619)}
  fr.push({a:ax<0?null:px(ax+30,40),ax,b:px(40,150),c:px(260,150),d:px(150,150),h:h>>>0});}
 return {html,fr}}"""
def colour(f): return PAL[f%5]
W=[255,255,255]
PNG=lambda: b'\x89PNG\r\n\x1a\n'+b''.join(struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)) for t,d in [(b'IHDR',struct.pack('>IIBBBBB',2,2,8,2,0,0,0)),(b'IDAT',zlib.compress(b'\0'+b'\xff\0\0'*2+b'\0'+b'\0\xff\0'*2)),(b'IEND',b'')])
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    cx=b.new_context(viewport={'width':1280,'height':800},accept_downloads=True); pg=cx.new_page(); errs=[];net=[];con=[]
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m:con.append(m.text) if m.type=='error' else None)
    cx.on('request',lambda r:net.append(r.url) if r.url.startswith('http') else None)
    pg.goto(src.as_uri()); pg.wait_for_function('window.SpeedsterApp'); pg.wait_for_timeout(500)
    dis=lambda:pg.evaluate("document.querySelectorAll('.modal-backdrop').forEach(e=>e.remove())"); dis()
    r=pg.evaluate(MAKE,PAL); bad=[]
    for f,x in enumerate(r['fr']):
        ea=None if f<3 else colour(f-3)
        inner=(f-4)%7; eb=W if f<4 or inner<2 else colour(inner-2)
        ec=colour(f if f<8 else f-8)
        ed=colour(f) if f<4 else W if f<8 else colour(f-8)
        for n,e in (('a',ea),('b',eb),('c',ec),('d',ed)):
            if x[n]!=e: bad.append([f,n,x[n],e])
    R['stage_vs_written_rule_wrong']=bad[:6]; R['tween_moves']=[r['fr'][3]['ax'],r['fr'][7]['ax'],r['fr'][11]['ax']]
    ex=out/'clip.html'; ex.write_text(r['html'])
    q=cx.new_page(); q.set_viewport_size({'width':344,'height':356}); q.goto(ex.as_uri()); q.wait_for_function('window.SpeedsterPlayer&&SpeedsterPlayer.isReady()')
    ph=q.evaluate("""()=>{const c=document.getElementById('stage-canvas'),g=c.getContext('2d'),o=[];for(let f=0;f<30;f++){SpeedsterPlayer.seekFrame(f);const i=g.getImageData(0,0,c.width,c.height).data;let h=2166136261;for(let k=0;k<i.length;k++){h^=i[k];h=Math.imul(h,16777619)}o.push(h>>>0)}return {o,w:c.width,h:c.height}}""")
    R['player_canvas']=[ph['w'],ph['h']]; R['stage_vs_player_differ']=[f for f in range(30) if ph['o'][f]!=r['fr'][f]['h']]
    # and while really playing, not seeking
    q.evaluate("SpeedsterPlayer.seekFrame(0)"); q.click('#play-overlay-btn')
    live=q.evaluate("""()=>new Promise(d=>{const c=document.getElementById('stage-canvas'),g=c.getContext('2d'),o=[];(function t(){const s=SpeedsterPlayer.getState(),i=g.getImageData(0,0,c.width,c.height).data;let h=2166136261;for(let k=0;k<i.length;k++){h^=i[k];h=Math.imul(h,16777619)}o.push([s.frame,h>>>0]);if(!s.playing)d(o);else requestAnimationFrame(t)})()})""")
    R['live_frames_seen']=len({a for a,_ in live}); R['live_wrong']=len([1 for f,h in live if h!=r['fr'][f]['h']]); q.close()
    # hostile pictures, JSON and HTML, several spellings
    doc=pg.evaluate("SpeedsterCore.serializeDocument(SpeedsterApp.getDoc())"); base=pg.evaluate("SpeedsterApp.getDoc().library.bitmaps.length"); rej={}
    for u in ['http://tracker.invalid/a.png','//tracker.invalid/a.png','HTTPS://tracker.invalid/a.png',' data:text/html,<img src=http://tracker.invalid/a.png>','data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"><image href="http://tracker.invalid/a.png" width="9" height="9"/></svg>']:
        for kind in ('json','html'):
            j=json.loads(doc); j['library']['bitmaps'].append({'id':'bmX','name':'x','folderId':None,'width':9,'height':9,'dataUrl':u})
            j['mainTimeline']['layers'][0]['keyframes'][0]['objects'].append({'id':'zz','paths':[[{'type':'line','x0':0,'y0':0,'x1':3000,'y1':0},{'type':'line','x0':3000,'y0':0,'x1':3000,'y1':3000},{'type':'line','x0':3000,'y0':3000,'x1':0,'y1':0}]],'fill':{'type':'bitmap','bitmapId':'bmX','matrix':{'a':65536,'b':0,'c':0,'d':65536,'tx':0,'ty':0}},'stroke':None,'matrix':{'a':65536,'b':0,'c':0,'d':65536,'tx':0,'ty':0}}); j['mainTimeline']['layers'][0]['keyframes'][0]['isBlank']=False
            f=out/('bad.'+kind)
            if kind=='json': f.write_text(json.dumps(j))
            else: f.write_text(re.sub(r'(<script id="speedster-data" type="application/json">\n)(.*?)(\n</script>)',lambda m:m.group(1)+json.dumps({**json.loads(m.group(2)),'doc':j}).replace('<','\\u003c')+m.group(3),r['html'],count=1,flags=re.S))
            pg.set_input_files('input[accept=".json,.html,.htm"]',str(f)); pg.wait_for_timeout(250)
            opened=pg.evaluate("SpeedsterApp.getDoc().library.bitmaps.some(b=>b.id==='bmX')"); rej[kind+' '+u[:26]]=('opened' if opened else 'refused: '+pg.inner_text('#status-msg')[:110])
    R['pictures']=rej; R['requests']=net[:3]
    # honest media still gets in past the new policy
    dis(); pg.evaluate("SpeedsterApp.loadDoc(SpeedsterCore.createDocument({fps:24}))"); (out/'ok.png').write_bytes(PNG())
    R['file_inputs']=pg.evaluate("[...document.querySelectorAll('input[type=file]')].map(e=>e.accept)")
    for acc in R['file_inputs']:
        if 'png' in acc or 'image' in acc:
            pg.set_input_files(f'input[accept="{acc}"]',str(out/'ok.png')); pg.wait_for_timeout(500); R['png_imported']=pg.evaluate("SpeedsterApp.getDoc().library.bitmaps.length"); break
    R['png_url_starts']=pg.evaluate("(SpeedsterApp.getDoc().library.bitmaps[0]||{dataUrl:''}).dataUrl.slice(0,15)")
    # failed export: nothing saved, then mended, then saved
    dis(); pg.evaluate("SpeedsterApp.getDoc().stageWidth=1000.5; SpeedsterApp.openShareModal()"); pg.wait_for_timeout(200)
    R['panel']=pg.inner_text('#share-size-val')[:90]; dl=[]; pg.on('download',lambda d:dl.append(d))
    R['save_disabled']=pg.evaluate("document.querySelector('#share-save-btn').disabled"); pg.evaluate("document.querySelector('#share-save-btn').click()"); pg.wait_for_timeout(500); R['files_from_failed']=len(dl)
    dis(); pg.evaluate("SpeedsterApp.getDoc().stageWidth=11000; SpeedsterApp.openShareModal()"); pg.wait_for_timeout(200); pg.click('#share-save-btn'); pg.wait_for_timeout(600); R['files_after_mend']=len(dl)
    if dl: dl[0].save_as(out/'mended.html'); R['mended_bytes']=(out/'mended.html').stat().st_size
    R['page_errors']=errs[:3]; R['console_errors']=con[:4]; b.close()
print(json.dumps(R,indent=1,ensure_ascii=False))
