// HTML autocontenido del modo lector (paso 2 de G-B): envuelve el SVG de exportSvg
// (notation-svg.mjs, el mismo layout que la vista) en una página sin servidor —
// SVG inline, CSS inline y un script inline de zoom/arrastrar; sin fetch, sin
// importmap y sin referencias externas, para abrirse como file://. Lógica pura.
import {esc} from './notation-svg.mjs';

const CSS = `body{margin:0;font-family:system-ui,sans-serif;background:#f6f8fa;color:#1f2328}
header{display:flex;gap:12px;align-items:baseline;padding:12px 16px;flex-wrap:wrap}
h1{font-size:18px;margin:0}
.spec{color:#57606a;font-size:13px}
.toolbar{margin-left:auto;display:flex;gap:8px}
button{font:inherit;font-size:13px;padding:4px 10px;border:1px solid #57606a;border-radius:6px;background:#fff;color:inherit;cursor:pointer}
#viewport{overflow:hidden;height:calc(100vh - 60px);cursor:grab;touch-action:none}
#viewport:active{cursor:grabbing}
#stage{transform-origin:0 0;width:max-content}
#stage svg{display:block}`;

// Zoom con la rueda (centrado en el puntero), arrastre para desplazar,
// doble clic o «Restablecer» para volver a ver el diagrama entero.
const SCRIPT = `(function(){
var vp=document.getElementById('viewport'),stage=document.getElementById('stage');
var tx=0,ty=0,scale=1;
function fit(){var svg=stage.querySelector('svg');if(!svg)return;
  var w=Number(svg.getAttribute('width'))||svg.viewBox&&svg.viewBox.baseVal.width||0;
  var h=Number(svg.getAttribute('height'))||svg.viewBox&&svg.viewBox.baseVal.height||0;
  scale=w&&h?Math.min(vp.clientWidth/w,vp.clientHeight/h):1;tx=8;ty=8;apply();}
function apply(){stage.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')';}
function zoomAt(x,y,f){var ns=Math.min(8,Math.max(0.05,scale*f));var k=ns/scale;
  tx=x-(x-tx)*k;ty=y-(y-ty)*k;scale=ns;apply();}
vp.addEventListener('wheel',function(e){e.preventDefault();var r=vp.getBoundingClientRect();
  zoomAt(e.clientX-r.left,e.clientY-r.top,e.deltaY<0?1.15:1/1.15);},{passive:false});
var drag=null;
vp.addEventListener('pointerdown',function(e){drag={x:e.clientX,y:e.clientY,tx:tx,ty:ty};vp.setPointerCapture(e.pointerId);});
vp.addEventListener('pointermove',function(e){if(!drag)return;tx=drag.tx+(e.clientX-drag.x);ty=drag.ty+(e.clientY-drag.y);apply();});
vp.addEventListener('pointerup',function(){drag=null;});
vp.addEventListener('dblclick',fit);
document.querySelectorAll('[data-action]').forEach(function(b){b.addEventListener('click',function(){
  var a=b.getAttribute('data-action');
  if(a==='in')zoomAt(vp.clientWidth/2,vp.clientHeight/2,1.25);
  else if(a==='out')zoomAt(vp.clientWidth/2,vp.clientHeight/2,1/1.25);
  else if(a==='reset')fit();});});
fit();
})();`;

// Un SVG de exportSvg -> una página HTML autocontenida (string).
export function exportHtml(svg, {title = null, spec = null} = {}) {
  const name = title || spec || 'Notación';
  return '<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
    + `<title>${esc(name)}</title>\n<style>\n${CSS}\n</style>\n</head>\n<body>\n`
    + `<header><h1>${esc(name)}</h1>${spec ? `<span class="spec">${esc(spec)}</span>` : ''}`
    + '<nav class="toolbar" aria-label="Zoom">'
    + '<button type="button" data-testid="notation-zoom-out" data-action="out" aria-label="Alejar">−</button>'
    + '<button type="button" data-testid="notation-zoom-in" data-action="in" aria-label="Acercar">+</button>'
    + '<button type="button" data-testid="notation-zoom-reset" data-action="reset">Restablecer</button></nav></header>\n'
    + `<main id="viewport"><div id="stage">${svg}</div></main>\n`
    + `<script>\n${SCRIPT}\n</script>\n</body>\n</html>\n`;
}
