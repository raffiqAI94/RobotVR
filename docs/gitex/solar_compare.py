import json, pathlib, sys
from playwright.sync_api import sync_playwright
from PIL import Image,ImageChops,ImageDraw,ImageFont
import numpy as np
root=pathlib.Path.cwd()
kit=root/'docs/gitex/references'
if not (kit/'COMPARE.html').exists():
    kit=root.parent/'GITEX_Build_Kit'
take=sys.argv[1]
out=root/'Captures/gitex/03-solar'/take
landmarks=json.loads(sys.argv[2])
note=sys.argv[3]
original=Image.open(kit/'scenes/03_solar_pv_plant.png').convert('RGB')
actual=Image.open(out/'locked.png').convert('RGB')
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--disable-dev-shm-usage','--allow-file-access-from-files'])
 page=browser.new_page(viewport={'width':1260,'height':1050})
 page.goto((kit/'COMPARE.html').as_uri())
 page.select_option('#scene','03')
 page.set_input_files('#frame',str(out/'locked.png'))
 page.wait_for_function('document.getElementById("actual").naturalWidth===1024')
 for mode in ('swipe','overlay','difference','actual'):page.select_option('#mode',mode)
 page.fill('#note',note)
 for i,(x,y) in enumerate(landmarks):
  page.select_option('#mark',str(i))
  page.locator('#stage').evaluate('(e, p)=>{const r=e.getBoundingClientRect();e.dispatchEvent(new MouseEvent("click",{bubbles:true,clientX:r.left+r.width*p[0]/1024,clientY:r.top+r.height*p[1]/511}));}',[x,y])
 with page.expect_download() as dl:page.click('#save')
 dl.value.save_as(str(out/'comparator.json'))
 browser.close()
boxes=[('glass',(258,212,324,303)),('gravel',(540,419,690,499)),('sky',(490,58,630,85)),('cabin',(756,217,774,241))]
def rgb(im,box):return np.median(np.asarray(im.crop(box)).reshape(-1,3),axis=0).astype(int).tolist()
json.dump({k:{'box':b,'source':rgb(original,b),'player':rgb(actual,b)} for k,b in boxes},open(out/'surface-samples.json','w'),indent=2)
w,h=original.size
sheet=Image.new('RGB',(2*w+4,h+39),(21,28,33))
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
draw=ImageDraw.Draw(sheet)
draw.text((12,6),'Scene 03   /   original composition',font=font,fill='white')
draw.text((w+16,6),'Scene 03   /   Unity standalone player   /   '+take,font=font,fill='white')
sheet.paste(original,(0,39));sheet.paste(actual,(w+4,39));sheet.save(out/'comparison.jpg',quality=95)
