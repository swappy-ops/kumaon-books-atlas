"""Generate a self-contained paper-dossier map of geotagged places and book trivia."""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")

gj = json.load(open(os.path.join(GEO, "geotagged-points.geojson"), encoding="utf-8"))
boundaries = json.load(open(os.path.join(GEO, "atlas", "boundaries.json"), encoding="utf-8"))
summary = json.load(open(os.path.join(GEO, "summary.json"), encoding="utf-8"))
blanks = json.load(open(os.path.join(GEO, "gazetteer.json"), encoding="utf-8"))["blank_entities"]
with open(os.path.join(GEO, "place-mentions.csv"), encoding="utf-8-sig") as f:
    mentions = list(csv.DictReader(f))
with open(os.path.join(GEO, "unmatched-geography.csv"), encoding="utf-8-sig") as f:
    unmatched = list(csv.DictReader(f))

point_aliases = {}
for r in mentions:
    pk = r["canonical_point_key"]
    point_aliases.setdefault(pk, []).append((int(r["page_mentions"]), r["matched_name"]))
for pk in point_aliases:
    point_aliases[pk].sort(reverse=True)

COLORS = {
    "facilities": "#2C6E63",
    "protected_areas": "#8A5A2B",
    "events": "#9A3B33",
    "activities": "#235C8A",
    "safari_zones": "#6A5A8C",
}
LABELS = {
    "facilities": "Facilities", "protected_areas": "Protected areas",
    "events": "Events", "activities": "Activities", "safari_zones": "Safari zones",
}
ORDER = list(COLORS)

raw = []
for feat in gj["features"]:
    p = feat["properties"]
    al = [x for x in point_aliases.get(p["point_key"], []) if x[0] > 0]
    raw.append({
        "lat": feat["geometry"]["coordinates"][1],
        "lon": feat["geometry"]["coordinates"][0],
        "label": p["primary_label"], "layer": p["atlas_layer"],
        "ids": [p["atlas_ids"]], "district": p["district"],
        "precision": p["coordinates_precision"], "inherited": p["inherited_from"],
        "confidence": p["atlas_confidence"],
        "mentions": sum(n for n, _ in al),
        "sources": p["book_sources"], "aliases": {name: n for n, name in al},
        "trivia": {("|".join([t["book"], str(t["page"]), t["quote"]])): t for t in p["trivia"]},
    })

# Merge atlas points within ~55 m into one marker so near-duplicate coordinates
# (e.g. Almora activity and event points 4 m apart) show one name and one count.
clusters = []
for item in sorted(raw, key=lambda x: -x["mentions"]):
    host = next((c for c in clusters if abs(c["lat"] - item["lat"]) < 0.0005
                 and abs(c["lon"] - item["lon"]) < 0.0005), None)
    if host is None:
        clusters.append(item)
        continue
    host["ids"] += item["ids"]
    for k, n in item["aliases"].items():
        host["aliases"][k] = max(host["aliases"].get(k, 0), n)
    host["mentions"] += item["mentions"]
    for k, t in item["trivia"].items():
        if k not in host["trivia"] or t["score"] > host["trivia"][k]["score"]:
            host["trivia"][k] = t

points = []
for c in clusters:
    aliases = sorted(((n, k) for k, n in c["aliases"].items()), reverse=True)
    trivia = sorted(c["trivia"].values(), key=lambda t: -t["score"])[:6]
    top = aliases[0][1].title() if aliases else c["label"]
    points.append({
        "lat": c["lat"], "lon": c["lon"], "label": c["label"], "display": top,
        "layer": c["layer"], "ids": ";".join(dict.fromkeys(c["ids"])),
        "district": c["district"], "precision": c["precision"],
        "inherited": c["inherited"], "confidence": c["confidence"],
        "mentions": c["mentions"], "sources": c["sources"],
        "book_aliases": [k for n, k in aliases][:5],
        "trivia": trivia,
    })
points.sort(key=lambda p: -p["mentions"])

payload = {
    "points": points, "boundary": boundaries,
    "colors": COLORS, "labels": LABELS, "order": ORDER,
    "blanks": blanks, "unmatched": [
        {"name": r["candidate_name"], "type": r["feature_type"],
         "mentions": r["corpus_mentions"], "context": r["example_context"][:260]}
        for r in unmatched[:120]
    ],
    "summary": summary,
}

html = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kumaon Books — Geotagged Places &amp; Trivia</title>
<style>
:root{--paper:#E7E9E3;--paper-hi:#F1F3EE;--ink:#17231D;--ink-2:#4A574F;--ink-3:#667268;--rule:#C6CAC1;--rule-hi:#D9DDD4;
--serif:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;--sans:'Segoe UI',system-ui,-apple-system,sans-serif;--mono:'Consolas','IBM Plex Mono',monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.55 var(--sans);-webkit-font-smoothing:antialiased}
header{display:flex;justify-content:space-between;align-items:baseline;gap:18px;flex-wrap:wrap;padding:14px 22px;background:var(--paper-hi);border-bottom:1px solid var(--rule)}
header h1{margin:0;font:500 23px/1.2 var(--serif);letter-spacing:-.01em}
header .sub{font:400 11.5px/1.4 var(--mono);color:var(--ink-3);letter-spacing:.04em}
#layout{display:flex;height:calc(100vh - 62px);min-height:560px}
#side{width:360px;flex:0 0 360px;overflow:auto;padding:16px 18px 26px;background:var(--paper-hi);border-right:1px solid var(--rule)}
#stage{flex:1 1 auto;min-width:0;position:relative;overflow:hidden;background:var(--paper)}
svg{display:block;width:100%;height:100%;touch-action:none;cursor:grab}
svg.dragging{cursor:grabbing}
h2{font:600 11px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);margin:0 0 10px;padding-bottom:6px;border-bottom:1px solid var(--rule)}
.sec{margin-bottom:18px}
.stat{display:flex;justify-content:space-between;align-items:center;padding:4px 7px;border-radius:2px;font-size:13px}
.stat label{display:flex;align-items:center;cursor:pointer}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:8px;border:1px solid #fff}
.stat .n{font:500 12px/1 var(--mono);color:var(--ink-3)}
input[type=text],select{width:100%;padding:7px 9px;border:1px solid var(--rule);border-radius:2px;background:#fff;color:var(--ink);font:inherit;font-size:13px}
input[type=text]:focus,select:focus{outline:none;border-color:var(--ink)}
label.fld{display:block;font-size:11.5px;color:var(--ink-3);margin:8px 0 3px}
#list{max-height:270px;overflow:auto;border-top:1px solid var(--rule-hi);margin-top:10px}
#list button{display:block;width:100%;text-align:left;padding:7px 5px;border:none;border-bottom:1px solid var(--rule-hi);background:none;color:var(--ink);font:inherit;font-size:12.5px;cursor:pointer}
#list button:hover{background:#fff}
#list button .m{font:400 11px/1 var(--mono);color:var(--ink-3);float:right;margin-left:6px}
#note{font-size:11.5px;color:var(--ink-3);margin-top:6px}
details{background:var(--paper);border:1px solid var(--rule-hi);border-radius:2px;padding:6px 9px;margin-bottom:5px}
summary{cursor:pointer;font-size:12px;font-weight:600}
ul{list-style:none;margin:6px 0 0;padding:0;font-size:11.5px;max-height:180px;overflow:auto;color:var(--ink-2)}
li{padding:3px 0;border-bottom:1px solid var(--rule-hi)}
li code{font:11px/1 var(--mono);color:var(--ink-3);margin-right:5px}
.tag{display:inline-block;padding:1px 6px;border:1px solid var(--rule);background:var(--paper-hi);font:500 10px/1.4 var(--mono);color:var(--ink-2);margin-left:5px}
#zoom{position:absolute;top:12px;right:12px;display:flex;flex-direction:column;gap:4px;z-index:4}
#zoom button{width:30px;height:30px;border:1px solid var(--rule);background:var(--paper-hi);color:var(--ink);border-radius:2px;font-size:16px;cursor:pointer}
#zoom button:hover{background:#fff}
#tip{position:absolute;pointer-events:none;display:none;z-index:5;max-width:260px;padding:7px 9px;background:var(--ink);color:var(--paper-hi);font-size:12px;line-height:1.4;border-radius:2px}
#detail{position:absolute;left:14px;bottom:14px;max-width:390px;max-height:66vh;overflow:auto;background:var(--paper-hi);border:1px solid var(--ink);border-radius:2px;padding:13px 15px;box-shadow:0 3px 12px #17231d18;display:none;z-index:4}
#detail h3{margin:0 0 4px;font:500 20px/1.2 var(--serif)}
#detail .pid{font:11px/1.4 var(--mono);color:var(--ink-3);margin-bottom:8px}
#detail button{float:right;border:none;background:none;cursor:pointer;color:var(--ink-3);font-size:18px;line-height:1}
#detail .kv{font:11.5px/1.6 var(--mono);color:var(--ink-2);border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:7px 0;margin:8px 0}
#detail .q{border-left:2px solid var(--rule);padding-left:9px;margin:9px 0;font-size:12.5px;line-height:1.5;color:var(--ink-2)}
#detail .q cite{display:block;font:400 10.5px/1.4 var(--mono);color:var(--ink-3);font-style:normal;margin-top:4px}
.foot{position:absolute;right:12px;bottom:10px;font:10.5px/1.4 var(--mono);color:var(--ink-3);text-align:right;z-index:3}
@media(max-width:820px){#layout{display:block;height:auto}#side{width:100%;flex:none;border-right:none;border-bottom:1px solid var(--rule);max-height:44vh}#stage{height:68vh;min-height:420px}}
</style></head><body>
<header><h1>Kumaon Books — Geotagged Places &amp; Trivia</h1>
<span class="sub" id="stamp"></span></header>
<div id="layout">
<aside id="side">
<div class="sec"><h2>Atlas layers / verified points</h2><div id="stats"></div>
<p id="note">Every point position comes from the verified Uttarakhand Atlas bundle. Blank coordinates are never filled.</p></div>
<div class="sec"><h2>Filter</h2>
<label class="fld" for="q">Search place, alias, trivia or ID</label><input id="q" type="text" placeholder="e.g. Almora, Corbett, Kasar Devi, man-eater">
<label class="fld" for="district">District</label><select id="district"><option value="">All districts</option></select>
<div id="shown" style="font-size:11.5px;color:var(--ink-3);margin-top:6px"></div>
<div id="list"></div></div>
<div class="sec"><h2>Deliberately blank atlas entities</h2><div id="blanks"></div></div>
<div class="sec"><h2>Historical places without atlas coordinates</h2><div id="unmatched"></div></div>
</aside>
<div id="stage">
<svg id="map" viewBox="0 0 470 580" role="img" aria-label="Uttarakhand geotagged places map">
<g id="viewport"><g id="base"></g><g id="pts"></g></g></svg>
<div id="zoom"><button id="zin" title="Zoom in">+</button><button id="zout" title="Zoom out">&minus;</button><button id="zreset" title="Reset view">&#8634;</button></div>
<div id="tip"></div><div id="detail"></div>
<div class="foot">Geometry &copy; OpenStreetMap contributors (ODbL)<br>Geotags &amp; research: Uttarakhand Atlas (CC BY 4.0)</div>
</div></div>
<script>
const DATA = __PAYLOAD__;
const X0=77.5,X1=81.5,Y0=27.0,Y1=31.5,W=470,H=580,PAD=26;
const px=l=>PAD+(l-X0)/(X1-X0)*(W-2*PAD), py=t=>PAD+(Y1-t)/(Y1-Y0)*(H-2*PAD);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const NS='http://www.w3.org/2000/svg';
const el=(tag,attrs)=>{const e=document.createElementNS(NS,tag);for(const k in attrs)e.setAttribute(k,attrs[k]);return e};
document.getElementById('stamp').textContent=DATA.summary.atlas_verified_points+' verified geotags · '+DATA.summary.trivia_excerpts+' trivia excerpts · '+DATA.summary.corpus_pages_scanned+' book pages';
const base=document.getElementById('base');
base.appendChild(el('rect',{x:px(X0),y:py(Y1),width:px(X1)-px(X0),height:py(Y0)-py(Y1),fill:'none',stroke:'#C6CAC1','stroke-width':.7,'stroke-dasharray':'3 3'}));
for(let lo=78;lo<=81;lo++){
 base.appendChild(el('line',{x1:px(lo),y1:py(Y1),x2:px(lo),y2:py(Y0),stroke:'#D9DDD4','stroke-width':.5}));
 const t=el('text',{x:px(lo),y:py(Y0)+11,'font-size':7,fill:'#667268','text-anchor':'middle'});t.textContent=lo+'E';base.appendChild(t);
}
for(let la=28;la<=31;la++){
 base.appendChild(el('line',{x1:px(X0),y1:py(la),x2:px(X1),y2:py(la),stroke:'#D9DDD4','stroke-width':.5}));
 const t=el('text',{x:px(X0)-3,y:py(la)+2,'font-size':7,fill:'#667268','text-anchor':'end'});t.textContent=la+'N';base.appendChild(t);
}
const G=DATA.boundary;
base.appendChild(el('path',{d:G.state.path,fill:'#FAFBF8','fill-rule':'evenodd',stroke:'#17231D','stroke-width':1.4,'stroke-linejoin':'round'}));
G.districts.forEach(d=>{
 const p=el('path',{d:d.path,fill:'none',stroke:'#9BA59B','stroke-width':.65,'stroke-linejoin':'round'});
 const t=el('title');t.textContent=d.name+' district';p.appendChild(t);base.appendChild(p);
});
const shown={}; DATA.order.forEach(k=>shown[k]=true);
const statBox=document.getElementById('stats');
DATA.order.forEach(k=>{
 const n=DATA.points.filter(p=>p.layer===k).length;
 statBox.insertAdjacentHTML('beforeend','<div class="stat"><label><input type="checkbox" data-layer="'+k+'" checked style="width:auto"><i class="dot" style="background:'+DATA.colors[k]+'"></i>'+DATA.labels[k]+'</label><span class="n">'+n+'</span></div>');
});
statBox.querySelectorAll('input[data-layer]').forEach(cb=>cb.addEventListener('change',()=>{shown[cb.dataset.layer]=cb.checked;apply()}));
const districts=[...new Set(DATA.points.map(p=>p.district).filter(Boolean))].sort();
districts.forEach(d=>document.getElementById('district').insertAdjacentHTML('beforeend','<option>'+esc(d)+'</option>'));
const ptsLayer=document.getElementById('pts'),nodes=[];
DATA.points.forEach((p,i)=>{
 const cx=px(p.lon),cy=py(p.lat),r=2.3+Math.min(2.8,Math.sqrt(p.mentions)*.28);
 const c=el('circle',{cx:cx,cy:cy,r:r,fill:DATA.colors[p.layer]||'#17231D','fill-opacity':.88,stroke:'#FAFBF8','stroke-width':.55,style:'cursor:pointer'});
 c.addEventListener('mousemove',e=>showTip(e,p));c.addEventListener('mouseleave',hideTip);
 c.addEventListener('click',e=>{e.stopPropagation();showDetail(p)});
 ptsLayer.appendChild(c);
 nodes.push({c,p,text:[p.display,p.label,p.ids,p.district,p.book_aliases.join(' '),p.trivia.map(t=>t.quote).join(' ')].join(' ').toLowerCase()});
});
const tip=document.getElementById('tip'),stage=document.getElementById('stage');
function showTip(e,p){
 tip.innerHTML='<b>'+esc(p.display)+'</b><br>'+esc(p.label)+' · '+esc(p.district)+' · '+esc(DATA.labels[p.layer]||p.layer)+'<br>'+p.lat+', '+p.lon+' · '+p.mentions+' book mentions'+(p.book_aliases.length>1?'<br>In books: '+esc(p.book_aliases.join(', ')):'');
 tip.style.display='block';const r=stage.getBoundingClientRect();
 tip.style.left=Math.min(e.clientX-r.left+12,r.width-275)+'px';
 tip.style.top=Math.max(6,Math.min(e.clientY-r.top+12,r.height-85))+'px';
}
function hideTip(){tip.style.display='none'}
function showDetail(p){
 let h='<button id="closeD" aria-label="Close">&times;</button><h3>'+esc(p.display)+'</h3><div class="pid">'+esc(p.label)+' · '+esc(p.ids)+'</div>';
 h+='<div class="kv">'+esc(DATA.labels[p.layer]||p.layer)+' · '+esc(p.district||'')+'<br>WGS84 '+p.lat+', '+p.lon+' ('+esc(p.precision)+(p.inherited?' ← '+esc(p.inherited):'')+')<br>'+p.mentions+' page mentions in '+p.sources+' books · '+p.trivia.length+' trivia excerpts'+(p.candidates>1?' · representative of '+p.candidates+' candidate points':'')+'</div>';
 if(p.book_aliases.length) h+='<div style="font-size:11.5px;color:var(--ink-3)">Matched in books: '+esc(p.book_aliases.join(', '))+'</div>';
 p.trivia.forEach(t=>{h+='<div class="q">“'+esc(t.quote)+'”<cite>'+esc(t.book)+' · page '+t.page+'</cite></div>'});
 document.getElementById('detail').innerHTML=h;document.getElementById('detail').style.display='block';
 document.getElementById('closeD').onclick=()=>document.getElementById('detail').style.display='none';
}
const listBox=document.getElementById('list');
function renderList(items){
 listBox.innerHTML=items.slice(0,80).map(p=>'<button data-i="'+nodes.indexOf(p)+'">'+esc(p.label)+'<span class="m">'+p.mentions+' · '+p.trivia.length+'</span></button>').join('');
 listBox.querySelectorAll('button').forEach(b=>b.onclick=()=>{const o=nodes[+b.dataset.i];showDetail(o.p)});
}
function apply(){
 const q=document.getElementById('q').value.trim().toLowerCase(),d=document.getElementById('district').value;
 let n=0,shownNodes=[];
 nodes.forEach(o=>{
  const ok=shown[o.p.layer]&&(!d||o.p.district===d)&&(!q||o.text.includes(q));
  o.c.setAttribute('display',ok?'':'none');if(ok){n++;shownNodes.push(o)}
 });
 shownNodes.sort((a,b)=>b.p.trivia.length-a.p.trivia.length||b.p.mentions-a.p.mentions);
 document.getElementById('shown').textContent=n+' of '+DATA.points.length+' verified geotags shown';
 renderList(shownNodes.map(o=>o.p));
}
document.getElementById('q').addEventListener('input',apply);
document.getElementById('district').addEventListener('change',apply);
const byLayer={};DATA.blanks.forEach(b=>{byLayer[b.layer]=(byLayer[b.layer]||0)+1});
document.getElementById('blanks').innerHTML=Object.entries(byLayer).map(([k,v])=>'<div class="stat"><span>'+esc(DATA.labels[k]||k)+'</span><span class="n">'+v+' '+esc((DATA.blanks.find(b=>b.layer===k)||{}).reason)+'</span></div>').join('');
document.getElementById('unmatched').insertAdjacentHTML('beforeend','<details><summary>'+DATA.unmatched.length+' named places, rivers, peaks &amp; regions <span class="tag">blank coords</span></summary><ul>'+
 DATA.unmatched.map(u=>'<li><b>'+esc(u.name)+'</b> <span style="color:var(--ink-3)">('+esc(u.type)+')</span> · '+u.mentions+' mentions</li>').join('')+'</ul></details>');
apply();
const vp=document.getElementById('viewport'),svg=document.getElementById('map');
let z=1,tx=0,ty=0,drag=null;
function xform(){vp.setAttribute('transform','translate('+tx+' '+ty+') scale('+z+')')}
function zoom(f,cx,cy){const nz=Math.max(1,Math.min(12,z*f)),k=nz/z;tx=cx-(cx-tx)*k;ty=cy-(cy-ty)*k;z=nz;xform()}
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();zoom(e.deltaY<0?1.2:1/1.2,(e.clientX-r.left)*W/r.width,(e.clientY-r.top)*H/r.height)},{passive:false});
svg.addEventListener('pointerdown',e=>{if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,tx,ty};svg.classList.add('dragging');svg.setPointerCapture(e.pointerId)});
svg.addEventListener('pointermove',e=>{if(!drag)return;const r=svg.getBoundingClientRect();tx=drag.tx+(e.clientX-drag.x)*W/r.width;ty=drag.ty+(e.clientY-drag.y)*H/r.height;xform()});
svg.addEventListener('pointerup',()=>{drag=null;svg.classList.remove('dragging')});
document.getElementById('zin').onclick=()=>zoom(1.35,W/2,H/2);
document.getElementById('zout').onclick=()=>zoom(1/1.35,W/2,H/2);
document.getElementById('zreset').onclick=()=>{z=1;tx=0;ty=0;xform()};
</script></body></html>
""".replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))

out = os.path.join(GEO, "kumaon-geotag-map.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("wrote", out, os.path.getsize(out), "bytes")
