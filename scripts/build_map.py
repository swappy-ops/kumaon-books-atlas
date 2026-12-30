"""Generate the self-contained paper-dossier map with floating labels and ranked treks."""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "geo")


def read(name):
    with open(os.path.join(GEO, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


gj = json.load(open(os.path.join(GEO, "geotagged-points.geojson"), encoding="utf-8"))
treks_raw = json.load(open(os.path.join(GEO, "treks.json"), encoding="utf-8"))
treks_blank = read("treks-blank-coordinates.csv")
mentions = read("place-mentions.csv")
boundaries = json.load(open(os.path.join(GEO, "atlas", "boundaries.json"), encoding="utf-8"))
summary = json.load(open(os.path.join(GEO, "summary.json"), encoding="utf-8"))
blanks = json.load(open(os.path.join(GEO, "gazetteer.json"), encoding="utf-8"))["blank_entities"]
unmatched = read("unmatched-geography.csv")

point_aliases = {}
for r in mentions:
    point_aliases.setdefault(r["canonical_point_key"], []).append((int(r["page_mentions"]), r["matched_name"]))
for pk in point_aliases:
    point_aliases[pk].sort(reverse=True)

COLORS = {
    "facilities": "#2C6E63",
    "protected_areas": "#8A5A2B",
    "events": "#9A3B33",
    "activities": "#235C8A",
}
LABELS = {
    "facilities": "Facilities", "protected_areas": "Protected areas",
    "events": "Events", "activities": "Activities", "treks": "Treks (ranked)",
}
DIFF_COLORS = {"EASY": "#2F7D5B", "MODERATE": "#B87A2A", "HARD": "#A33F32", "EXPEDITION": "#5C3B72"}
DIFF_RANK = {"EASY": 1, "MODERATE": 2, "HARD": 3, "EXPEDITION": 4}
ORDER = ["treks", "activities", "protected_areas", "events", "facilities"]

raw = []
for feat in gj["features"]:
    p = feat["properties"]
    al = [x for x in point_aliases.get(p["point_key"], []) if x[0] > 0]
    raw.append({
        "lat": feat["geometry"]["coordinates"][1],
        "lon": feat["geometry"]["coordinates"][0],
        "label": p["primary_label"], "layer": p["atlas_layer"], "kind": "place",
        "ids": [p["atlas_ids"]], "district": p["district"],
        "precision": p["coordinates_precision"], "inherited": p["inherited_from"],
        "confidence": p["atlas_confidence"],
        "mentions": sum(n for n, _ in al),
        "sources": p["book_sources"], "aliases": {name: n for n, name in al},
        "trivia": {("|".join([t["book"], str(t["page"]), t["quote"]])): t for t in p["trivia"]},
    })

# Merge atlas points within ~55 m so near-duplicate coordinates show one label.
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

places = []
for c in clusters:
    aliases = sorted(((n, k) for k, n in c["aliases"].items()), reverse=True)
    trivia = sorted(c["trivia"].values(), key=lambda t: -t["score"])[:6]
    top = aliases[0][1].title() if aliases else c["label"]
    places.append({
        "lat": c["lat"], "lon": c["lon"], "label": c["label"], "display": top,
        "layer": c["layer"], "kind": "place", "ids": ";".join(dict.fromkeys(c["ids"])),
        "district": c["district"], "precision": c["precision"],
        "inherited": c["inherited"], "confidence": c["confidence"],
        "mentions": c["mentions"], "sources": c["sources"],
        "book_aliases": [k for n, k in aliases][:5],
        "trivia": trivia,
    })
places.sort(key=lambda p: -p["mentions"])

SHORT_TREKS = {
    "Gangotri - Gomukh glacier trek": "Gangotri–Gomukh",
    "Chopta - Tungnath - Chandrashila": "Chopta–Tungnath",
    "Lansdowne Tip-n-Top & Tarkeshwar walk": "Lansdowne Tip-n-Top",
    "Nanda Devi Sanctuary / Inner Sanctuary": "Nanda Devi Sanctuary",
    "Nanda Devi East & Panchachuli expeditions": "Nanda Devi East",
    "NIM Uttarkashi mountaineering & expedition base": "NIM Uttarkashi",
    "Kasar Devi & Cranks Ridge walk": "Kasar Devi Ridge",
    "Binsar Zero Point walk": "Binsar Zero Point",
    "Abbott Mount nature walks": "Abbott Mount",
    "Khirsu pine & oak forest trails": "Khirsu trails",
    "Gaurikund - Kedarnath trek": "Gaurikund–Kedarnath",
}
treks = []
for r in sorted(treks_raw, key=lambda x: (int(x["difficulty_rank"]), x["trek_name"])):
    short = SHORT_TREKS.get(r["trek_name"]) or re.split(r"\s+[-&/]\s+|\s+&\s+", r["trek_name"])[0]
    treks.append({
        "kind": "trek", "display": r["trek_name"], "short": short, "label": r["trek_name"],
        "difficulty": r["difficulty"], "rank": int(r["difficulty_rank"]),
        "lat": float(r["latitude"]) if r["latitude"] else None,
        "lon": float(r["longitude"]) if r["longitude"] else None,
        "duration": r["duration"], "distance": r["distance"],
        "basis": r["geotag_basis"], "district": r["district"],
        "ids": r["atlas_ids"], "mentions": int(r["book_mentions"]),
        "evidence": r["evidence"], "book_aliases": [],
        "trivia": r.get("trivia", []),
    })

payload = {
    "points": places, "treks": treks, "boundary": boundaries,
    "colors": COLORS, "labels": LABELS, "order": ORDER,
    "diffColors": DIFF_COLORS, "diffRank": DIFF_RANK,
    "blanks": blanks,
    "blankTreks": [{"name": r["trek_name"], "difficulty": r["difficulty"],
                    "duration": r["duration"], "note": r["region_note"]} for r in treks_blank],
    "unmatched": [{"name": r["candidate_name"], "type": r["feature_type"],
                   "mentions": r["corpus_mentions"]} for r in unmatched[:120]],
    "summary": summary,
}

html = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kumaon Books — Geotagged Places, Treks &amp; Trivia</title>
<style>
:root{--paper:#E7E9E3;--paper-hi:#F1F3EE;--map:#F7F8F4;--ink:#17231D;--ink-2:#4A574F;--ink-3:#667268;--rule:#C6CAC1;--rule-hi:#D9DDD4;
--serif:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;--sans:'Segoe UI',system-ui,-apple-system,sans-serif;--mono:'Consolas','IBM Plex Mono',monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:14px/1.5 var(--sans);-webkit-font-smoothing:antialiased}
header{display:flex;justify-content:space-between;align-items:baseline;gap:18px;flex-wrap:wrap;padding:12px 20px;background:var(--paper-hi);border-bottom:1px solid var(--rule)}
header h1{margin:0;font:500 22px/1.2 var(--serif);letter-spacing:-.01em}
header .sub{font:400 11px/1.4 var(--mono);color:var(--ink-3);letter-spacing:.03em}
#layout{display:flex;height:calc(100vh - 54px);min-height:560px}
#side{width:344px;flex:0 0 344px;overflow:auto;padding:14px 16px 28px;background:var(--paper-hi);border-right:1px solid var(--rule)}
#stage{flex:1 1 auto;min-width:0;position:relative;overflow:hidden;background:var(--map)}
svg{display:block;width:100%;height:100%;touch-action:none;cursor:grab}
svg.dragging{cursor:grabbing}
h2{font:600 10.5px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);margin:0 0 9px;padding-bottom:6px;border-bottom:1px solid var(--rule)}
.sec{margin-bottom:16px}
.stat{display:flex;justify-content:space-between;align-items:center;padding:3px 6px;border-radius:2px;font-size:12.5px}
.stat label{display:flex;align-items:center;cursor:pointer}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:8px;border:1px solid #fff}
.tri{display:inline-block;width:0;height:0;border-left:6px solid transparent;border-right:6px solid transparent;border-bottom:10px solid;vertical-align:-1px;margin-right:7px}
.stat .n{font:500 11px/1 var(--mono);color:var(--ink-3)}
.diffkey{display:grid;grid-template-columns:1fr 1fr;gap:2px 10px;margin:7px 0 0 20px;font:11px/1.5 var(--sans);color:var(--ink-2)}
.diffkey span b{font-weight:600}
input[type=text],select{width:100%;padding:6px 8px;border:1px solid var(--rule);border-radius:2px;background:#fff;color:var(--ink);font:inherit;font-size:12.5px}
input[type=text]:focus,select:focus{outline:none;border-color:var(--ink)}
label.fld{display:block;font-size:11px;color:var(--ink-3);margin:7px 0 3px}
.chk{display:flex;align-items:center;gap:7px;font-size:12px;color:var(--ink-2);margin-top:7px;cursor:pointer}
.list{max-height:200px;overflow:auto;border-top:1px solid var(--rule-hi);margin-top:8px}
.list button{display:block;width:100%;text-align:left;padding:6px 5px;border:none;border-bottom:1px solid var(--rule-hi);background:none;color:var(--ink);font:inherit;font-size:12px;cursor:pointer}
.list button:hover{background:#fff}
.list button .m{font:400 10.5px/1 var(--mono);color:var(--ink-3);float:right;margin-left:6px}
.badge{display:inline-block;padding:1px 5px;border-radius:2px;color:#fff;font:600 9.5px/1.4 var(--sans);letter-spacing:.03em;margin-right:6px;vertical-align:1px}
#note{font-size:11px;color:var(--ink-3);margin-top:6px}
details{background:var(--paper);border:1px solid var(--rule-hi);border-radius:2px;padding:6px 9px;margin-bottom:5px}
summary{cursor:pointer;font-size:11.5px;font-weight:600}
ul{list-style:none;margin:5px 0 0;padding:0;font-size:11px;max-height:160px;overflow:auto;color:var(--ink-2)}
li{padding:3px 0;border-bottom:1px solid var(--rule-hi)}
.tag{display:inline-block;padding:1px 5px;border:1px solid var(--rule);background:var(--paper-hi);font:500 10px/1.4 var(--mono);color:var(--ink-2);margin-left:5px}
#zoom{position:absolute;top:12px;right:12px;display:flex;flex-direction:column;gap:4px;z-index:6}
#zoom button{width:30px;height:30px;border:1px solid var(--rule);background:var(--paper-hi);color:var(--ink);border-radius:2px;font-size:16px;cursor:pointer}
#zoom button:hover{background:#fff}
#tip{position:absolute;pointer-events:none;display:none;z-index:20;max-width:310px;padding:10px 12px;background:var(--ink);color:var(--paper-hi);border:1px solid #3d4b42;border-radius:3px;box-shadow:0 6px 20px #17231d33;font:12.5px/1.45 var(--sans)}
#tip .tname{font:500 16px/1.25 var(--serif);color:#fff;margin-bottom:3px}
#tip .tsub{font-size:11.5px;color:#b9c4bc}
#tip .tmeta{font:11px/1.5 var(--mono);color:#b9c4bc;margin-top:5px;border-top:1px solid #3d4b42;padding-top:5px}
#tip .ttag{display:inline-block;margin-top:5px;padding:1px 6px;border:1px solid #5b6b61;font:600 10px/1.4 var(--sans);color:#fff;border-radius:2px;margin-right:4px}
#detail{position:absolute;left:14px;bottom:14px;max-width:400px;max-height:64vh;overflow:auto;background:var(--paper-hi);border:1px solid var(--ink);border-radius:2px;padding:13px 15px;box-shadow:0 4px 16px #17231d22;display:none;z-index:15}
#detail h3{margin:0 0 4px;font:500 20px/1.2 var(--serif)}
#detail .pid{font:10.5px/1.4 var(--mono);color:var(--ink-3);margin-bottom:8px}
#detail button{float:right;border:none;background:none;cursor:pointer;color:var(--ink-3);font-size:18px;line-height:1}
#detail .kv{font:11.5px/1.6 var(--mono);color:var(--ink-2);border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:7px 0;margin:8px 0}
#detail .q{border-left:2px solid var(--rule);padding-left:9px;margin:9px 0;font-size:12.5px;line-height:1.5;color:var(--ink-2)}
#detail .q cite{display:block;font:400 10.5px/1.4 var(--mono);color:var(--ink-3);font-style:normal;margin-top:4px}
.foot{position:absolute;right:12px;bottom:10px;font:10px/1.4 var(--mono);color:var(--ink-3);text-align:right;z-index:3}
.maplabel{font:500 6.4px/1 var(--serif);fill:#17231D;paint-order:stroke;stroke:#F7F8F4;stroke-width:2.2px;stroke-linejoin:round;cursor:pointer}
.treklabel{font:600 5.6px/1 var(--sans);paint-order:stroke;stroke:#F7F8F4;stroke-width:2px;stroke-linejoin:round;cursor:pointer}
@media(max-width:840px){#layout{display:block;height:auto}#side{width:100%;flex:none;border-right:none;border-bottom:1px solid var(--rule);max-height:44vh}#stage{height:70vh;min-height:440px}}
</style></head><body>
<header><h1>Kumaon Books — Geotagged Places, Treks &amp; Trivia</h1>
<span class="sub" id="stamp"></span></header>
<div id="layout">
<aside id="side">
<div class="sec"><h2>Map layers</h2><div id="stats"></div>
<div class="diffkey" id="diffkey"></div>
<p id="note">Positions come from the verified Uttarakhand Atlas bundle. Blank coordinates are never filled; trek points may be a trailhead or protected-area centroid, stated in each card.</p></div>
<div class="sec"><h2>Filter</h2>
<label class="fld" for="q">Search place, trek, trivia or atlas ID</label><input id="q" type="text" placeholder="e.g. Almora, Pindari, Corbett, man-eater">
<label class="fld" for="district">District</label><select id="district"><option value="">All districts</option></select>
<label class="chk"><input type="checkbox" id="labelsOn" checked style="width:auto"> Floating map labels</label>
<div id="shown" style="font-size:11px;color:var(--ink-3);margin-top:6px"></div></div>
<div class="sec"><h2>Treks ranked by difficulty</h2><div class="list" id="treklist"></div></div>
<div class="sec"><h2>Geotagged places</h2><div class="list" id="placelist"></div></div>
<div class="sec"><h2>Deliberately blank</h2><div id="blanks"></div></div>
</aside>
<div id="stage">
<svg id="map" viewBox="20 20 400 355" role="img" aria-label="Uttarakhand places and treks map">
<g id="viewport"><g id="base"></g><g id="pts"></g><g id="lbl"></g></g></svg>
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
const all=DATA.points.concat(DATA.treks.filter(t=>t.lat!=null));
document.getElementById('stamp').textContent=DATA.points.length+' geotags · '+DATA.treks.length+' ranked treks · '+DATA.summary.trivia_excerpts+' trivia excerpts · '+DATA.summary.corpus_pages_scanned+' pages';
const base=document.getElementById('base');
for(let lo=78;lo<=81;lo++){
 base.appendChild(el('line',{x1:px(lo),y1:22,x2:px(lo),y2:368,stroke:'#D9DDD4','stroke-width':.45}));
 const t=el('text',{x:px(lo),y:362,'font-size':5.4,fill:'#7d887e','text-anchor':'middle'});t.textContent=lo+'E';base.appendChild(t);
}
for(let la=28;la<=31;la++){
 base.appendChild(el('line',{x1:24,y1:py(la),x2:418,y2:py(la),stroke:'#D9DDD4','stroke-width':.45}));
 const t=el('text',{x:26,y:py(la)-2,'font-size':5.4,fill:'#7d887e'});t.textContent=la+'N';base.appendChild(t);
}
const G=DATA.boundary;
base.appendChild(el('path',{d:G.state.path,fill:'#FFFFFF','fill-rule':'evenodd',stroke:'#17231D','stroke-width':1.35,'stroke-linejoin':'round'}));
G.districts.forEach(d=>{
 const p=el('path',{d:d.path,fill:'none',stroke:'#9BA59B','stroke-width':.6,'stroke-linejoin':'round'});
 const t=el('title');t.textContent=d.name+' district';p.appendChild(t);base.appendChild(p);
});
const shown={};DATA.order.forEach(k=>shown[k]=true);
const statBox=document.getElementById('stats');
DATA.order.forEach(k=>{
 const n=k==='treks'?DATA.treks.length:DATA.points.filter(p=>p.layer===k).length;
 const sw=k==='treks'?'<i class="tri" style="border-bottom-color:#17231D"></i>':'<i class="dot" style="background:'+DATA.colors[k]+'"></i>';
 statBox.insertAdjacentHTML('beforeend','<div class="stat"><label><input type="checkbox" data-layer="'+k+'" checked style="width:auto">'+sw+DATA.labels[k]+'</label><span class="n">'+n+'</span></div>');
});
statBox.querySelectorAll('input[data-layer]').forEach(cb=>cb.addEventListener('change',()=>{shown[cb.dataset.layer]=cb.checked;apply()}));
document.getElementById('diffkey').innerHTML=Object.entries(DATA.diffColors).map(([k,c])=>
 '<span><i class="tri" style="border-bottom-color:'+c+'"></i><b>'+k+'</b> ('+DATA.treks.filter(t=>t.difficulty===k).length+')</span>').join('');
const districts=[...new Set(all.map(p=>p.district).filter(Boolean))].sort();
districts.forEach(d=>document.getElementById('district').insertAdjacentHTML('beforeend','<option>'+esc(d)+'</option>'));
const ptsLayer=document.getElementById('pts'),lblLayer=document.getElementById('lbl'),nodes=[];
DATA.points.forEach(p=>{
 const cx=px(p.lon),cy=py(p.lat),r=1.9+Math.min(2.5,Math.sqrt(p.mentions)*.24);
 const c=el('circle',{cx:cx,cy:cy,r:r,fill:DATA.colors[p.layer]||'#17231D','fill-opacity':.9,stroke:'#fff','stroke-width':.5,style:'cursor:pointer'});
 bind(c,p);ptsLayer.appendChild(c);
 nodes.push({c,p,text:[p.display,p.label,p.ids,p.district,p.book_aliases.join(' '),p.trivia.map(t=>t.quote).join(' ')].join(' ').toLowerCase()});
});
DATA.treks.forEach(t=>{
 if(t.lat==null)return;
 const cx=px(t.lon),cy=py(t.lat),col=DATA.diffColors[t.difficulty]||'#17231D';
 const c=el('polygon',{points:cx+','+(cy-4.2)+' '+(cx-3.8)+','+(cy+3.1)+' '+(cx+3.8)+','+(cy+3.1),
  fill:col,'fill-opacity':.95,stroke:'#fff','stroke-width':.55,'stroke-linejoin':'round',style:'cursor:pointer'});
 bind(c,t);ptsLayer.appendChild(c);
 nodes.push({c,p:t,text:[t.display,t.difficulty,t.duration,t.district,t.evidence,t.trivia.map(x=>x.quote).join(' ')].join(' ').toLowerCase()});
});
function bind(node,p){
 node.addEventListener('pointerenter',e=>showTip(e,p));
 node.addEventListener('pointermove',e=>showTip(e,p));
 node.addEventListener('pointerleave',hideTip);
 node.addEventListener('click',e=>{e.stopPropagation();showDetail(p)});
 const t=el('title');t.textContent=p.display+(p.difficulty?' ('+p.difficulty+')':'');node.appendChild(t);
}
const tip=document.getElementById('tip'),stage=document.getElementById('stage');
function showTip(e,p){
 const isTrek=p.kind==='trek',col=isTrek?DATA.diffColors[p.difficulty]:(DATA.colors[p.layer]||'#17231D');
 let h='<div class="tname">'+esc(p.display)+'</div>';
 h+='<div class="tsub">'+esc(isTrek?p.label+' · '+p.duration:p.label+' · '+p.district)+'</div>';
 if(isTrek) h+='<span class="ttag" style="background:'+col+'">'+esc(p.difficulty)+' · RANK '+p.rank+'</span>';
 h+='<div class="tmeta">'+(p.district&&!isTrek?esc(p.district)+' · ':'')+esc(isTrek?DATA.labels.treks:DATA.labels[p.layer]||p.layer)+'<br>'+
  p.lat+', '+p.lon+' · '+p.mentions+' book mentions</div>';
 tip.innerHTML=h;tip.style.display='block';
 const r=stage.getBoundingClientRect(),tw=tip.offsetWidth||280,th=tip.offsetHeight||90;
 let x=e.clientX-r.left+14,y=e.clientY-r.top+14;
 if(x+tw>r.width-8)x=Math.max(8,e.clientX-r.left-tw-14);
 if(y+th>r.height-8)y=Math.max(8,r.height-th-8);
 tip.style.left=x+'px';tip.style.top=y+'px';
}
function hideTip(){tip.style.display='none'}
function showDetail(p){
 const isTrek=p.kind==='trek',col=isTrek?DATA.diffColors[p.difficulty]:(DATA.colors[p.layer]||'#17231D');
 let h='<button id="closeD" aria-label="Close">&times;</button><h3>'+esc(p.display)+'</h3><div class="pid">'+esc(p.label)+' · '+esc(p.ids)+'</div>';
 if(isTrek) h+='<span class="badge" style="background:'+col+'">'+esc(p.difficulty)+' · RANK '+p.rank+'</span>';
 h+='<div class="kv">'+(isTrek?
   'Duration: '+esc(p.duration)+(p.distance?' · '+esc(p.distance):'')+'<br>Geotag basis: '+esc(p.basis)+'<br>District: '+esc(p.district):
   esc(DATA.labels[p.layer]||p.layer)+' · '+esc(p.district||'')+'<br>Coords: '+esc(p.precision)+(p.inherited?' ← '+esc(p.inherited):'')+' · '+esc(p.confidence))+
   '<br>WGS84 '+p.lat+', '+p.lon+' · '+p.mentions+' book mentions</div>';
 if(isTrek&&p.evidence) h+='<div style="font-size:11.5px;color:var(--ink-3)">'+esc(p.evidence)+'</div>';
 if(!isTrek&&p.book_aliases.length) h+='<div style="font-size:11.5px;color:var(--ink-3)">Matched in books: '+esc(p.book_aliases.join(', '))+'</div>';
 p.trivia.forEach(t=>{h+='<div class="q">“'+esc(t.quote)+'”<cite>'+esc(t.book)+' · page '+t.page+'</cite></div>'});
 document.getElementById('detail').innerHTML=h;document.getElementById('detail').style.display='block';
 document.getElementById('closeD').onclick=()=>document.getElementById('detail').style.display='none';
}
// Always-visible floating labels with greedy collision avoidance
const labelNodes=[];
function renderLabels(visible){
 lblLayer.innerHTML='';labelNodes.length=0;
 if(!document.getElementById('labelsOn').checked)return;
 const occupied=[],cands=visible.map(o=>o.p).sort((a,b)=>
   (a.kind==='trek'?0:1)-(b.kind==='trek'?0:1) || b.mentions-a.mentions);
 const limit=44;
 let placed=0;
 for(const p of cands){
  if(placed>=limit)break;
  // Only label places actually named in the books; avoids modern activity titles.
  if(p.kind==='place'&&(!p.book_aliases.length||p.mentions<5))continue;
  const cx=px(p.lon),cy=py(p.lat);
  const raw=p.short||p.display,text=raw.length>24?raw.slice(0,22)+'…':raw;
  const w=text.length*(p.kind==='trek'?3.2:3.6),h=7.5;
  const box=[cx-w/2-2,cy-7,cx+w/2+2,cy+2];
  if(occupied.some(b=>!(box[2]<b[0]||box[0]>b[2]||box[3]<b[1]||box[1]>b[3])))continue;
  occupied.push(box);
  const t=el('text',{x:cx,y:cy-6.5,'text-anchor':'middle',class:p.kind==='trek'?'treklabel':'maplabel'});
  if(p.kind==='trek')t.setAttribute('fill',DATA.diffColors[p.difficulty]);
  t.textContent=text;bind(t,p);lblLayer.appendChild(t);labelNodes.push(t);placed++;
 }
}
const trekList=document.getElementById('treklist'),placeList=document.getElementById('placelist');
function renderLists(visible){
 const tr=visible.filter(o=>o.p.kind==='trek').map(o=>o.p).sort((a,b)=>a.rank-b.rank||b.mentions-a.mentions);
 const pl=visible.filter(o=>o.p.kind==='place').map(o=>o.p);
 trekList.innerHTML=tr.map(p=>'<button data-k="trek" data-id="'+esc(p.display)+'"><span class="badge" style="background:'+DATA.diffColors[p.difficulty]+'">R'+p.rank+'</span>'+esc(p.display)+'<span class="m">'+esc(p.duration.slice(0,20))+'</span></button>').join('');
 placeList.innerHTML=pl.slice(0,50).map(p=>'<button data-k="place" data-id="'+esc(p.display)+'">'+esc(p.display)+'<span class="m">'+p.mentions+' · '+p.trivia.length+'</span></button>').join('');
 document.querySelectorAll('.list button').forEach(b=>b.onclick=()=>{
  const o=nodes.find(o=>o.p.display===b.dataset.id&&o.p.kind===b.dataset.k);if(o)showDetail(o.p);
 });
}
function apply(){
 const q=document.getElementById('q').value.trim().toLowerCase(),d=document.getElementById('district').value;
 let n=0,vis=[];
 nodes.forEach(o=>{
  const k=o.p.kind==='trek'?'treks':o.p.layer;
  const ok=shown[k]&&(!d||o.p.district===d)&&(!q||o.text.includes(q));
  o.c.setAttribute('display',ok?'':'none');if(ok){n++;vis.push(o)}
 });
 document.getElementById('shown').textContent=n+' of '+nodes.length+' mapped features shown';
 renderLabels(vis);renderLists(vis);
}
document.getElementById('q').addEventListener('input',apply);
document.getElementById('district').addEventListener('change',apply);
document.getElementById('labelsOn').addEventListener('change',apply);
const byLayer={};DATA.blanks.forEach(b=>{byLayer[b.layer]=(byLayer[b.layer]||0)+1});
document.getElementById('blanks').innerHTML=
 '<details><summary>Atlas blanks <span class="tag">'+DATA.blanks.length+'</span></summary><ul>'+
 Object.entries(byLayer).map(([k,v])=>'<li>'+esc(DATA.labels[k]||k)+': '+v+' ('+esc((DATA.blanks.find(b=>b.layer===k)||{}).reason)+')</li>').join('')+'</ul></details>'+
 '<details><summary>Blank-coordinate treks <span class="tag">'+DATA.blankTreks.length+'</span></summary><ul>'+
 DATA.blankTreks.map(t=>'<li><b>'+esc(t.name)+'</b> ('+esc(t.difficulty)+') · '+esc(t.duration)+'</li>').join('')+'</ul></details>'+
 '<details><summary>Historical places without atlas coordinates <span class="tag">'+DATA.unmatched.length+'</span></summary><ul>'+
 DATA.unmatched.map(u=>'<li><b>'+esc(u.name)+'</b> · '+u.mentions+' mentions</li>').join('')+'</ul></details>';
apply();
const vp=document.getElementById('viewport'),svg=document.getElementById('map');
let z=1,tx=0,ty=0,drag=null;
function xform(){vp.setAttribute('transform','translate('+tx+' '+ty+') scale('+z+')')}
function zoom(f,cx,cy){const nz=Math.max(1,Math.min(12,z*f)),k=nz/z;tx=cx-(cx-tx)*k;ty=cy-(cy-ty)*k;z=nz;xform();hideTip()}
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();zoom(e.deltaY<0?1.2:1/1.2,(e.clientX-r.left)*400/r.width+20,(e.clientY-r.top)*355/r.height+20)},{passive:false});
svg.addEventListener('pointerdown',e=>{if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,tx,ty};svg.classList.add('dragging');svg.setPointerCapture(e.pointerId)});
svg.addEventListener('pointermove',e=>{if(!drag)return;const r=svg.getBoundingClientRect();tx=drag.tx+(e.clientX-drag.x)*400/r.width;ty=drag.ty+(e.clientY-drag.y)*355/r.height;xform();hideTip()});
svg.addEventListener('pointerup',()=>{drag=null;svg.classList.remove('dragging')});
document.getElementById('zin').onclick=()=>zoom(1.35,220,197);
document.getElementById('zout').onclick=()=>zoom(1/1.35,220,197);
document.getElementById('zreset').onclick=()=>{z=1;tx=0;ty=0;xform();hideTip()};
</script></body></html>
""".replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))

out = os.path.join(GEO, "kumaon-geotag-map.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("wrote", out, os.path.getsize(out), "bytes; places:", len(places), "treks:", len(treks))
