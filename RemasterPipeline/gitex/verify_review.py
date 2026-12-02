"""Replay a recorded robot snapshot and two actual player images in an isolated viewer.

The recorded WebSocket snapshot exercises the control-room message and click handlers.
VideoFrame objects stand in for two decoded atlas frames to test the inset independently
of encoder cadence. This regression check makes no robot or gateway connection.
"""
import argparse
import functools
import http.server
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
args = argparse.ArgumentParser(description=__doc__)
args.add_argument('--history', type=Path, default=ROOT/'Staging/gitex-data/history.json')
args.add_argument('--out', type=Path, default=ROOT/'Captures/gitex/frozen-review')
args.add_argument('--live', action='store_true', help='Verify the live loopback staging receiver in read-only viewer mode.')
args = args.parse_args()
if args.live:
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,
            args=['--autoplay-policy=no-user-gesture-required'])
        page = browser.new_page(viewport={'width':1440,'height':900})
        # Observe successful draw calls on the live inset. Never replace, fabricate or advance a frame.
        page.add_init_script("""window.reviewPaints=[];const draw=CanvasRenderingContext2D.prototype.drawImage;
          CanvasRenderingContext2D.prototype.drawImage=function(source,...rest) {
            const result=draw.call(this,source,...rest);
            if(this.canvas.id==='evidenceLiveFrame' && source instanceof VideoFrame)
              window.reviewPaints.push({timestamp:source.timestamp,decodedWidth:source.displayWidth,decodedHeight:source.displayHeight});
            return result;
          };""")
        page.goto('http://127.0.0.1:8700/?view=1')
        page.locator('#evidence button').first.wait_for(timeout=480000)
        page.locator('#evidence button').first.click()
        page.wait_for_function('document.querySelector("#evidenceLiveState").textContent.startsWith("Live")',timeout=30000)
        stored = page.locator('#frozenImage').get_attribute('src')
        metadata = page.locator('#evidenceCaptureTime').text_content()
        live1 = page.locator('#evidenceLiveState').text_content()
        seq1 = page.evaluate("window.reviewPaints.length")
        page.wait_for_function('txt=>{const s=document.querySelector("#evidenceLiveState").textContent;return s.startsWith("Live")&&s!==txt;}',arg=live1)
        assert page.locator('#evidenceCaptureTime').text_content()==metadata
        assert page.locator('#frozenImage').get_attribute('src')==stored
        page.wait_for_function('n=>window.reviewPaints.length>=n+3',arg=seq1)
        seen = page.evaluate('window.reviewPaints.slice(-3)')
        assert len(set(f['timestamp'] for f in seen))>1, seen
        page.locator('#lightbox').screenshot(path=args.out/'receiver-frozen-and-live.png')
        (args.out/'receiver-verification.json').write_text(json.dumps(
            {'surface':'Staging gateway / read-only Chromium receiver','frozenRecord':metadata,'storedSource':stored,
             'firstLiveStatus':live1,'secondLiveStatus':page.locator('#evidenceLiveState').text_content(),
             'observedDecodedFrames':seen,'recordRemainedFixed':True},indent=2)+'\n')
        browser.close()
    raise SystemExit(0)
shots = [json.loads(s) if isinstance(s,str) else s for s in json.loads(args.history.read_text())['snapshots']]
shot = next(s for s in reversed(shots) if s.get('sim'))
snapshot = args.history.parent/'snapshots'/Path(shot['url']).name
args.out.mkdir(parents=True, exist_ok=True)
handler = functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT/'LiveOpsStaging/web')
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True)
        page = browser.new_page(viewport={'width':1440,'height':900})
        sockets=[]
        page.route_web_socket('**/ws*', lambda ws: sockets.append(ws))
        page.route('**'+shot['url'], lambda route: route.fulfill(path=snapshot))
        folder = ROOT/'Captures/gitex/03-solar/final'
        def serve_probe(route):
            filename = route.request.url.rsplit('/probe-',1)[-1]
            route.fulfill(path=folder/filename)
        page.route('**/probe-*.png',serve_probe)
        page.goto('http://127.0.0.1:%d/?view=1' % server.server_port)
        page.wait_for_timeout(150)
        ws=sockets[0]
        ws.send(json.dumps({'t':'welcome','role':'viewer','robot':True}))
        ws.send(json.dumps(shot))
        page.locator('#evidence button').first.click()
        page.wait_for_function('document.querySelector("#frozenImage").naturalWidth > 0')
        frozen = page.locator('#evidenceCaptureTime').text_content()
        assert shot['sim']['run'] in frozen and ('%.2f s at capture' % shot['sim']['simTime']) in frozen
        src = page.locator('#frozenImage').get_attribute('src')
        pump = """async ({label,time}) => {
          const {store} = await import('/js/net.js');
          const bitmap = await createImageBitmap(await (await fetch('/probe-'+label+'.png')).blob());
          if (store.frame) store.frame.close();
          store.frame = new VideoFrame(bitmap,{timestamp:time*1e6}); bitmap.close();
          store.frameAt=performance.now();store.frameSeq++;store.connected=true;store.robot=true;
          store.state={simTime:time,site:'gitex-03',assets:[]};
          store.site={id:'gitex-03',name:'Solar PV'};
        }"""
        page.evaluate(pump,{'label':'locked','time':51})
        page.wait_for_function('document.querySelector("#evidenceLiveState").textContent.includes("51.0 s")')
        before = page.locator('#evidenceLiveFrame').evaluate('c=>c.toDataURL()')
        page.evaluate(pump,{'label':'lateral','time':72})
        page.wait_for_function('document.querySelector("#evidenceLiveState").textContent.includes("72.0 s")')
        assert before != page.locator('#evidenceLiveFrame').evaluate('c=>c.toDataURL()')
        assert page.locator('#evidenceCaptureTime').text_content()==frozen and page.locator('#frozenImage').get_attribute('src')==src
        page.locator('#lightbox').screenshot(path=args.out/'frozen-and-live.png')
        page.evaluate("async()=>{const {store}=await import('/js/net.js');store.connected=false}")
        page.wait_for_function('document.querySelector("#evidenceLiveFrame").hidden')
        assert page.locator('#evidenceCaptureTime').text_content()==frozen
        page.keyboard.press('Escape')
        assert page.locator('#lightbox').is_hidden()
        result={'test':'Isolated receiver UI replay with recorded gateway snapshot and two player frames','snapshot':shot['id'],
                'frozenRecord':frozen,'recordRemainedFixed':True,'insetPixelsChanged':True,
                'insetStateTimesSeconds':[51,72],'offlineHidStalePixels':True,'escapeClosedDialog':True}
        (args.out/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
        browser.close()
finally:
    server.shutdown()
