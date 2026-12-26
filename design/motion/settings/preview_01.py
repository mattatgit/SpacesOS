from PIL import Image
import base64,io,json
def url(f):
 a=Image.open(f+'.png').convert('RGBA')
 a.thumbnail((360,360),Image.Resampling.LANCZOS)
 buf=io.BytesIO();a.save(buf,format='PNG')
 return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
data=[url('settings')]+[url('pose%02d'%i) for i in range(1,12)]
open('Hover.html','w').write("""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>SpacesOS · Settings</title>
<style>body{background:#252931;color:#f5f5f6;font:16px system-ui;text-align:center;margin:9vh auto;max-width:840px}main{display:flex;justify-content:center;gap:4vw}section{width:43%;max-width:360px}img{width:100%;display:block;margin:auto}p{color:#c4c8d1}button{background:#3e4450;border:0;border-radius:12px;color:white;padding:12px 18px;font:inherit;cursor:pointer}button[aria-pressed=true]{background:#2255ce}#target{outline-offset:6px}h1{font-weight:500;letter-spacing:-1px}</style>
<h1>Settings</h1><p>Hover over the model, hold it on touch, or hold Space.</p>
<main><section>Original<img id="original"></section><section id="target" tabindex="0">Blender model<img id="model"></section></main>
<p>Dock height at 150% · review sizes</p><div><button aria-pressed="true">Detail</button> <button>56</button> <button>64</button> <button>80</button></div>
<p>60 ms intent · 170 ms travel · 130 ms return</p>
<script>const src="""+json.dumps(data)+""";
const frames=src.map(u=>{const im=new Image();im.src=u;return im});
const target=document.querySelector('#target'),model=document.querySelector('#model');
document.querySelector('#original').src=src[0];model.src=src[1];
let t=0,to=0,raf=0,last=0,delay;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
function tick(now){t=Math.max(0,Math.min(1,t+(now-last)/(to?170:-130)));last=now;
model.src=src[1+Math.round(10*t)];raf=t===to?0:requestAnimationFrame(tick)}
function move(v){to=v;if(reduced.matches){cancelAnimationFrame(raf);raf=0;t=v;model.src=src[1+10*v];return}
if(!raf&&t!==to){last=performance.now();raf=requestAnimationFrame(tick)}}
function enter(){clearTimeout(delay);delay=setTimeout(()=>move(1),t?0:60)}
function exit(){clearTimeout(delay);move(0)}
target.onpointerenter=enter;target.onpointerleave=exit;target.onpointercancel=exit;
target.onpointerup=e=>{if(e.pointerType==='touch')exit()};
onkeydown=e=>{if(e.code==='Space'&&!e.repeat){e.preventDefault();enter()}};onkeyup=e=>{if(e.code==='Space')exit()};onblur=exit;
document.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{document.querySelectorAll('button').forEach(a=>a.setAttribute('aria-pressed',a===b));document.querySelectorAll('img').forEach(a=>a.style.width=i?[0,54,54,72][i]/devicePixelRatio+'px':'100%')})
</script>""")
