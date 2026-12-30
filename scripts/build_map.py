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

COLORS = {"facilities": "#2C6E63", "protected_areas": "#8A5A2B",
          "events": "#9A3B33", "activities": "#235C8A"}
LABELS = {"facilities": "Facilities", "protected_areas": "Protected",
          "events": "Events", "activities": "Activities", "treks": "Treks"}
DIFF_COLORS = {"EASY": "#2F7D5B", "MODERATE": "#B87A2A", "HARD": "#A33F32", "EXPEDITION": "#5C3B72"}
ORDER = ["treks", "activities", "protected_areas", "events", "facilities"]

raw = []
for feat in gj["features"]:
    p = feat["properties"]
    al = [x for x in point_aliases.get(p["point_key"], []) if x[0] > 0]
    raw.append({
        "lat": feat["geometry"]["coordinates"][1], "lon": feat["geometry"]["coordinates"][0],
        "label": p["primary_label"], "layer": p["atlas_layer"], "kind": "place",
        "ids": [p["atlas_ids"]], "district": p["district"],
        "precision": p["coordinates_precision"], "inherited": p["inherited_from"],
        "confidence": p["atlas_confidence"], "mentions": sum(n for n, _ in al),
        "sources": p["book_sources"], "aliases": {name: n for n, name in al},
        "trivia": {("|".join([t["book"], str(t["page"]), t["quote"]])): t for t in p["trivia"]},
    })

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
    top = aliases[0][1].title() if aliases else c["label"]
    places.append({
        "lat": c["lat"], "lon": c["lon"], "label": c["label"], "display": top,
        "layer": c["layer"], "kind": "place", "ids": ";".join(dict.fromkeys(c["ids"])),
        "district": c["district"], "precision": c["precision"],
        "inherited": c["inherited"], "confidence": c["confidence"],
        "mentions": c["mentions"], "sources": c["sources"],
        "book_aliases": [k for n, k in aliases][:5],
        "trivia": sorted(c["trivia"].values(), key=lambda t: -t["score"])[:6],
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
    "Khirsu pine & oak forest trails": "Khirsu trails",
    "Gaurikund - Kedarnath trek": "Gaurikund–Kedarnath",
    "Abbott Mount nature walks": "Abbott Mount",
}
treks = []
for r in sorted(treks_raw, key=lambda x: (int(x["difficulty_rank"]), x["trek_name"])):
    short = SHORT_TREKS.get(r["trek_name"]) or re.split(r"\s+[-&/]\s+|\s+&\s+", r["trek_name"])[0]
    treks.append({
        "kind": "trek", "display": r["trek_name"], "short": short, "label": r["trek_name"],
        "difficulty": r["difficulty"], "rank": int(r["difficulty_rank"]),
        "lat": float(r["latitude"]) if r["latitude"] else None,
        "lon": float(r["longitude"]) if r["longitude"] else None,
        "duration": r["duration"], "distance": r["distance"], "basis": r["geotag_basis"],
        "district": r["district"], "ids": r["atlas_ids"], "mentions": int(r["book_mentions"]),
        "evidence": r["evidence"], "book_aliases": [], "trivia": r.get("trivia", []),
    })

payload = {
    "points": places, "treks": treks, "boundary": boundaries,
    "colors": COLORS, "labels": LABELS, "order": ORDER, "diffColors": DIFF_COLORS,
    "blanks": blanks,
    "blankTreks": [{"name": r["trek_name"], "difficulty": r["difficulty"],
                    "duration": r["duration"]} for r in treks_blank],
    "unmatched": [{"name": r["candidate_name"], "mentions": r["corpus_mentions"]}
                  for r in unmatched[:120]],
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
body{margin:0;background:var(--paper);color:var(--ink);font:13.5px/1.45 var(--sans);-webkit-font-smoothing:antialiased}
header{display:flex;justify-content:space-between;align-items:baseline;gap:14px;flex-wrap:wrap;padding:10px 18px;background:var(--paper-hi);border-bottom:1px solid var(--rule)}
header h1{margin:0;font:500 20px/1.2 var(--serif);letter-spacing:-.01em}
header .sub{font:400 10.5px/1.4 var(--mono);color:var(--ink-3)}
#layout{display:flex;height:calc(100vh - 48px);min-height:560px}
#side{width:296px;flex:0 0 296px;overflow:auto;padding:12px 14px 20px;background:var(--paper-hi);border-right:1px solid var(--rule)}
#stage{flex:1 1 auto;min-width:0;position:relative;overflow:hidden;background:var(--map)}
svg{display:block;width:100%;height:100%;touch-action:none;cursor:grab}
svg.dragging{cursor:grabbing}
h2{font:600 10px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);margin:0 0 8px}
.sec{margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid var(--rule-hi)}
#chips{display:flex;flex-wrap:wrap;gap:5px}
.chip{display:inline-flex;align-items:center;gap:5px;padding:4px 8px;border:1px solid var(--rule);border-radius:2px;background:var(--paper);color:var(--ink-3);font:500 11.5px/1 var(--sans);cursor:pointer;user-select:none}
.chip.on{background:#fff;color:var(--ink);border-color:var(--ink-2)}
.chip i{display:inline-block;width:8px;height:8px;border-radius:50%;opacity:.35}
.chip.on i{opacity:1}
.chip.tri i{width:0;height:0;border-radius:0;border-left:5px solid transparent;border-right:5px solid transparent;border-bottom:9px solid var(--ink)}
.filters{display:flex;flex-direction:column;gap:6px}
input[type=text],select{width:100%;padding:6px 8px;border:1px solid var(--rule);border-radius:2px;background:#fff;color:var(--ink);font:inherit;font-size:12px}
input[type=text]:focus,select:focus{outline:none;border-color:var(--ink)}
.chk{display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--ink-2);cursor:pointer}
#shown{font:10.5px/1.3 var(--mono);color:var(--ink-3)}
#tabs{display:flex;gap:0;border-bottom:1px solid var(--rule);margin-bottom:6px}
#tabs button{flex:1;padding:6px 4px;border:none;border-bottom:2px solid transparent;background:none;color:var(--ink-3);font:600 11px/1 var(--sans);cursor:pointer}
#tabs button.on{color:var(--ink);border-bottom-color:var(--ink)}
#tablist{max-height:290px;overflow:auto}
#tablist button{display:block;width:100%;text-align:left;padding:6px 4px;border:none;border-bottom:1px solid var(--rule-hi);background:none;color:var(--ink);font:inherit;font-size:12px;cursor:pointer}
#tablist button:hover{background:#fff}
#tablist button .m{font:400 10px/1 var(--mono);color:var(--ink-3);float:right;margin-left:5px}
.badge{display:inline-block;padding:1px 5px;border-radius:2px;color:#fff;font:600 9.5px/1.4 var(--sans);margin-right:6px;vertical-align:1px}
.footnote{font:10.5px/1.4 var(--sans);color:var(--ink-3)}
.legend{position:absolute;left:12px;top:12px;z-index:6;background:var(--paper-hi);border:1px solid var(--rule);border-radius:2px;padding:7px 10px;box-shadow:0 2px 8px #17231d0d}
.legend b{display:block;font:600 9.5px/1.4 var(--sans);letter-spacing:.1em;color:var(--ink-3);margin-bottom:4px}
.legend .row{display:flex;flex-wrap:wrap;gap:4px 12px;font:11px/1.5 var(--sans);color:var(--ink-2)}
.legend i.tri{display:inline-block;width:0;height:0;border-left:5px solid transparent;border-right:5px solid transparent;border-bottom:9px solid;margin-right:5px;vertical-align:-1px}
#zoom{position:absolute;top:12px;right:12px;display:flex;flex-direction:column;gap:4px;z-index:6}
#zoom button{width:30px;height:30px;border:1px solid var(--rule);background:var(--paper-hi);color:var(--ink);border-radius:2px;font-size:15px;cursor:pointer}
#zoom button:hover{background:#fff}
#zlabel{font:10px/1 var(--mono);color:var(--ink-3);text-align:center}
#tip{position:absolute;pointer-events:none;display:none;z-index:20;max-width:300px;padding:10px 12px;background:var(--ink);color:var(--paper-hi);border:1px solid #3d4b42;border-radius:3px;box-shadow:0 6px 20px #17231d33;font:12.5px/1.45 var(--sans)}
#tip .tname{font:500 16px/1.25 var(--serif);color:#fff;margin-bottom:3px}
#tip .tsub{font-size:11.5px;color:#b9c4bc}
#tip .tmeta{font:11px/1.5 var(--mono);color:#b9c4bc;margin-top:5px;border-top:1px solid #3d4b42;padding-top:5px}
#tip .ttag{display:inline-block;margin-top:5px;padding:1px 6px;border:1px solid #5b6b61;font:600 10px/1.4 var(--sans);color:#fff;border-radius:2px}
#detail{position:absolute;left:12px;bottom:12px;max-width:390px;max-height:64vh;overflow:auto;background:var(--paper-hi);border:1px solid var(--ink);border-radius:2px;padding:13px 15px;box-shadow:0 4px 16px #17231d22;display:none;z-index:15}
#detail h3{margin:0 0 4px;font:500 19px/1.2 var(--serif)}
#detail .pid{font:10.5px/1.4 var(--mono);color:var(--ink-3);margin-bottom:8px}
#detail button{float:right;border:none;background:none;cursor:pointer;color:var(--ink-3);font-size:18px;line-height:1}
#detail .dragbar{display:flex;justify-content:space-between;align-items:center;cursor:move;user-select:none;padding:0 0 7px;margin-bottom:8px;border-bottom:1px solid var(--rule);font:500 9.5px/1 var(--mono);letter-spacing:.08em;color:var(--ink-3)}
#detail .dragbar span:last-child{font-size:10px;letter-spacing:0}
#detail .kv{font:11.5px/1.6 var(--mono);color:var(--ink-2);border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:7px 0;margin:8px 0}
#detail .q{border-left:2px solid var(--rule);padding-left:9px;margin:9px 0;font-size:12.5px;line-height:1.5;color:var(--ink-2)}
#detail .q cite{display:block;font:400 10.5px/1.4 var(--mono);color:var(--ink-3);font-style:normal;margin-top:4px}
.foot{position:absolute;right:12px;bottom:10px;font:9.5px/1.4 var(--mono);color:var(--ink-3);text-align:right;z-index:3}
.maplabel{font:500 6.6px/1 var(--serif);fill:#17231D;paint-order:stroke;stroke:#F7F8F4;stroke-width:2.3px;stroke-linejoin:round;cursor:pointer}
.treklabel{font:600 5.9px/1 var(--sans);paint-order:stroke;stroke:#F7F8F4;stroke-width:2.1px;stroke-linejoin:round;cursor:pointer}
@media(max-width:840px){#layout{display:block;height:auto}#side{width:100%;flex:none;border-right:none;border-bottom:1px solid var(--rule);max-height:42vh}#stage{height:70vh;min-height:440px}}
</style></head><body>
<header><h1>Kumaon Books — Geotagged Places, Treks &amp; Trivia</h1>
<span class="sub" id="stamp"></span></header>
<div id="layout">
<aside id="side">
<div class="sec"><h2>Layers</h2><div id="chips"></div></div>
<div class="sec"><h2>Filter</h2><div class="filters">
<input id="q" type="text" placeholder="Search place, trek, trivia or ID">
<select id="district"><option value="">All districts</option></select>
<label class="chk"><input type="checkbox" id="labelsOn" checked style="width:auto"> Floating labels</label>
<div id="shown"></div></div></div>
<div class="sec" style="border:none;margin-bottom:0;padding-bottom:0">
<div id="tabs"><button data-tab="treks" class="on">Treks</button><button data-tab="places">Places</button><button data-tab="blanks">Blanks</button></div>
<div id="tablist"></div>
</div>
<div class="footnote" style="margin-top:10px">Verified atlas coordinates only. Where a trek point is a base or area centroid, the card says so.</div>
</aside>
<div id="stage">
<svg id="map" viewBox="20 20 400 355" role="img" aria-label="Uttarakhand places and treks map">
<g id="viewport"><g id="base"></g></g><g id="pts"></g><g id="lbl"></g></svg>
<div class="legend" id="legend"><b>TREK DIFFICULTY</b><div class="row" id="diffkey"></div></div>
<div id="zoom"><button id="zin" title="Zoom in">+</button><button id="zout" title="Zoom out">&minus;</button><button id="zreset" title="Reset view">&#8634;</button><div id="zlabel">1.0&times;</div></div>
<div id="tip"></div><div id="detail"></div>
<div class="foot">Geometry &copy; OpenStreetMap contributors (ODbL)<br>Geotags &amp; research: Uttarakhand Atlas (CC BY 4.0)</div>
</div></div>
<script>
const DATA = __PAYLOAD__;
const X0=77.5,X1=81.5,Y0=27.0,Y1=31.5,W=470,H=580,PAD=26,VX=20,VY=20,VW=400,VH=355;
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
const chips=document.getElementById('chips');
DATA.order.forEach(k=>{
 const col=k==='treks'?'var(--ink)':DATA.colors[k];
 const b=document.createElement('button');b.className='chip on'+(k==='treks'?' tri':'');b.dataset.layer=k;
 b.innerHTML='<i style="background:'+col+'"></i>'+DATA.labels[k];
 b.onclick=()=>{shown[k]=!shown[k];b.classList.toggle('on',shown[k]);apply()};
 chips.appendChild(b);
});
const diffRank={EASY:1,MODERATE:2,HARD:3,EXPEDITION:4};
document.getElementById('diffkey').innerHTML=Object.entries(DATA.diffColors).map(([k,c])=>
 '<span><i class="tri" style="border-bottom-color:'+c+'"></i>R'+diffRank[k]+' '+k+'</span>').join('');
const districts=[...new Set(all.map(p=>p.district).filter(Boolean))].sort();
districts.forEach(d=>document.getElementById('district').insertAdjacentHTML('beforeend','<option>'+esc(d)+'</option>'));
const ptsLayer=document.getElementById('pts'),lblLayer=document.getElementById('lbl'),nodes=[];
DATA.points.forEach(p=>{
 const r=2+Math.min(2.4,Math.sqrt(p.mentions)*.23);
 const c=el('circle',{r:r,fill:DATA.colors[p.layer]||'#17231D','fill-opacity':.9,stroke:'#fff','stroke-width':.5,style:'cursor:pointer'});
 bind(c,p);ptsLayer.appendChild(c);
 nodes.push({c,p,shape:'circle',r:r,text:[p.display,p.label,p.ids,p.district,p.book_aliases.join(' '),p.trivia.map(t=>t.quote).join(' ')].join(' ').toLowerCase()});
});
DATA.treks.forEach(t=>{
 if(t.lat==null)return;
 const c=el('polygon',{fill:DATA.diffColors[t.difficulty]||'#17231D','fill-opacity':.95,stroke:'#fff','stroke-width':.55,'stroke-linejoin':'round',style:'cursor:pointer'});
 bind(c,t);ptsLayer.appendChild(c);
 nodes.push({c,p:t,shape:'poly',text:[t.display,t.difficulty,t.duration,t.district,t.evidence,t.trivia.map(x=>x.quote).join(' ')].join(' ').toLowerCase()});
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
 let h='<div class="dragbar" id="dragbar"><span>&#8942;&#8942; DRAG TO MOVE</span><button id="closeD" aria-label="Close">&times;</button></div><h3>'+esc(p.display)+'</h3><div class="pid">'+esc(p.label)+' · '+esc(p.ids)+'</div>';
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
// Make the clicked detail card movable within the map stage.
let detDrag=null;
document.getElementById('detail').addEventListener('pointerdown',e=>{
 const bar=e.target.closest('#dragbar');if(!bar||e.target.id==='closeD')return;
 const d=document.getElementById('detail'),r=stage.getBoundingClientRect();
 const curL=d.offsetLeft,curT=d.offsetTop;
 d.style.bottom='auto';d.style.left=curL+'px';d.style.top=curT+'px';
 detDrag={dx:e.clientX-r.left-curL,dy:e.clientY-r.top-curT};
 d.setPointerCapture(e.pointerId);e.preventDefault();
});
document.getElementById('detail').addEventListener('pointermove',e=>{
 if(!detDrag)return;
 const d=document.getElementById('detail'),r=stage.getBoundingClientRect();
 d.style.left=Math.max(6,Math.min(r.width-d.offsetWidth-6,e.clientX-r.left-detDrag.dx))+'px';
 d.style.top=Math.max(6,Math.min(r.height-d.offsetHeight-6,e.clientY-r.top-detDrag.dy))+'px';
});
document.getElementById('detail').addEventListener('pointerup',()=>detDrag=null);
document.getElementById('detail').addEventListener('pointercancel',()=>detDrag=null);
// Overlay points and labels stay a constant screen size across zoom levels.
let z=1,tx=0,ty=0,visible=[];
const sx=p=>tx+z*px(p.lon), sy=p=>ty+z*py(p.lat);
function renderLabels(){
 lblLayer.innerHTML='';
 if(!document.getElementById('labelsOn').checked)return;
 const occupied=[],cands=visible.map(o=>o.p).sort((a,b)=>
   (a.kind==='trek'?0:1)-(b.kind==='trek'?0:1) || b.mentions-a.mentions);
 let placed=0;
 for(const p of cands){
  if(placed>=48)break;
  if(p.kind==='place'&&(!p.book_aliases.length||p.mentions<5))continue;
  const cx=sx(p),cy=sy(p);
  if(cx<VX+4||cx>VX+VW-4||cy<VY+6||cy>VY+VH-4)continue;
  const raw=p.short||p.display,text=raw.length>24?raw.slice(0,22)+'…':raw;
  const w=text.length*(p.kind==='trek'?3.2:3.6),box=[cx-w/2-2,cy-8,cx+w/2+2,cy+2];
  if(occupied.some(b=>!(box[2]<b[0]||box[0]>b[2]||box[3]<b[1]||box[1]>b[3])))continue;
  occupied.push(box);
  const t=el('text',{x:cx,y:cy-6.5,'text-anchor':'middle',class:p.kind==='trek'?'treklabel':'maplabel'});
  if(p.kind==='trek')t.setAttribute('fill',DATA.diffColors[p.difficulty]);
  t.textContent=text;bind(t,p);lblLayer.appendChild(t);placed++;
 }
}
function xform(){
 document.getElementById('viewport').setAttribute('transform','translate('+tx+' '+ty+') scale('+z+')');
 document.getElementById('zlabel').textContent=z.toFixed(1)+'×';
 nodes.forEach(o=>{
  const x=sx(o.p),y=sy(o.p);
  if(o.shape==='circle'){o.c.setAttribute('cx',x);o.c.setAttribute('cy',y)}
  else o.c.setAttribute('points',x+','+(y-4.4)+' '+(x-4)+','+(y+3.2)+' '+(x+4)+','+(y+3.2));
 });
 renderLabels();
}
let tab='treks';
function renderTab(){
 const box=document.getElementById('tablist');
 if(tab==='treks'){
  const tr=visible.filter(o=>o.p.kind==='trek').map(o=>o.p).sort((a,b)=>a.rank-b.rank||b.mentions-a.mentions);
  box.innerHTML=tr.length?tr.map(p=>'<button data-id="'+esc(p.display)+'" data-k="trek"><span class="badge" style="background:'+DATA.diffColors[p.difficulty]+'">R'+p.rank+'</span>'+esc(p.display)+'<span class="m">'+esc(p.duration.slice(0,18))+'</span></button>').join(''):'<div class="footnote">No treks match the filter.</div>';
 } else if(tab==='places'){
  const pl=visible.filter(o=>o.p.kind==='place').map(o=>o.p);
  box.innerHTML=pl.slice(0,60).map(p=>'<button data-id="'+esc(p.display)+'" data-k="place">'+esc(p.display)+'<span class="m">'+p.mentions+' · '+p.trivia.length+'</span></button>').join('')||'<div class="footnote">No places match the filter.</div>';
 } else {
  let h='<div class="footnote" style="padding:4px 0"><b>Atlas blanks ('+DATA.blanks.length+')</b></div>';
  DATA.blanks.slice(0,30).forEach(b=>{h+='<div class="footnote" style="padding:3px 0;border-bottom:1px solid var(--rule-hi)">'+esc(b.label)+' <span style="color:var(--ink-3)">('+esc(DATA.labels[b.layer]||b.layer)+', '+esc(b.reason)+')</span></div>'});
  h+='<div class="footnote" style="padding:6px 0"><b>Treks without atlas coordinates ('+DATA.blankTreks.length+')</b></div>';
  DATA.blankTreks.forEach(t=>{h+='<div class="footnote" style="padding:3px 0;border-bottom:1px solid var(--rule-hi)">'+esc(t.name)+' ('+esc(t.difficulty)+')</div>'});
  h+='<div class="footnote" style="padding:6px 0"><b>Historical names without coordinates ('+DATA.unmatched.length+')</b></div>';
  DATA.unmatched.slice(0,30).forEach(u=>{h+='<div class="footnote" style="padding:3px 0;border-bottom:1px solid var(--rule-hi)">'+esc(u.name)+' · '+u.mentions+'</div>'});
  box.innerHTML=h;
 }
 box.querySelectorAll('button').forEach(b=>b.onclick=()=>{const o=nodes.find(o=>o.p.display===b.dataset.id&&o.p.kind===b.dataset.k);if(o)showDetail(o.p)});
}
document.getElementById('tabs').querySelectorAll('button').forEach(b=>b.onclick=()=>{
 tab=b.dataset.tab;document.getElementById('tabs').querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));renderTab();
});
function apply(){
 const q=document.getElementById('q').value.trim().toLowerCase(),d=document.getElementById('district').value;
 visible=[];
 nodes.forEach(o=>{
  const k=o.p.kind==='trek'?'treks':o.p.layer;
  const ok=shown[k]&&(!d||o.p.district===d)&&(!q||o.text.includes(q));
  o.c.setAttribute('display',ok?'':'none');if(ok)visible.push(o);
 });
 document.getElementById('shown').textContent=visible.length+' of '+nodes.length+' features shown';
 document.getElementById('legend').style.display=shown.treks?'':'none';
 xform();renderTab();
}
document.getElementById('q').addEventListener('input',apply);
document.getElementById('district').addEventListener('change',apply);
document.getElementById('labelsOn').addEventListener('change',apply);
apply();
const vp=document.getElementById('viewport'),svg=document.getElementById('map');
let drag=null;
function zoom(f,wx,wy){const nz=Math.max(1,Math.min(8,z*f)),k=nz/z;tx=wx-(wx-tx)*k;ty=wy-(wy-ty)*k;z=nz;xform();hideTip()}
svg.addEventListener('wheel',e=>{e.preventDefault();const r=svg.getBoundingClientRect();
 zoom(e.deltaY<0?1.25:1/1.25,VX+(e.clientX-r.left)*VW/r.width,VY+(e.clientY-r.top)*VH/r.height)},{passive:false});
svg.addEventListener('pointerdown',e=>{if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,tx,ty};svg.classList.add('dragging');svg.setPointerCapture(e.pointerId)});
svg.addEventListener('pointermove',e=>{if(!drag)return;const r=svg.getBoundingClientRect();
 tx=drag.tx+(e.clientX-drag.x)*VW/r.width;ty=drag.ty+(e.clientY-drag.y)*VH/r.height;xform();hideTip()});
svg.addEventListener('pointerup',()=>{drag=null;svg.classList.remove('dragging')});
document.getElementById('zin').onclick=()=>zoom(1.4,VX+VW/2,VY+VH/2);
document.getElementById('zout').onclick=()=>zoom(1/1.4,VX+VW/2,VY+VH/2);
document.getElementById('zreset').onclick=()=>{z=1;tx=0;ty=0;xform();hideTip()};
</script></body></html>
""".replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))

out = os.path.join(GEO, "kumaon-geotag-map.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("wrote", out, os.path.getsize(out), "bytes; places:", len(places), "treks:", len(treks))
