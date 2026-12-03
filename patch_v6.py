# v6 front-end (client requests 1 Dec 2026). Runs in place on template_v4.html after patch_v5_notrees.py.
#  1. No new trees anywhere: buttons, hidden tree-plan panel, tree layers, legend rows and code paths removed
#     (the data no longer carries street / site trees either, see heat_priority.py).
#  2. Map 01: client weights (LST 35, Places 15, Movement 15, Missing shade 10, Land cover 25) and one more step,
#     "Land cover" (Sentinel-2 Feb 2026, 10 m), with its own layer, legend, click-card row and checks.
#  3. Map 02: walkers stay as moving points at every zoom (no walking figures), and the movement classes get
#     clearly different colours (High vs Very High).
import re
P = r'C:\GIS\Madinah_Map\web_v6\template_v4.html'
s = open(P, encoding='utf-8').read()
def R(a, b, n=1):
    global s
    assert s.count(a) == n, 'count %d: %s' % (s.count(a), a[:90]); s = s.replace(a, b)
def RX(pat, b):
    global s
    s2, k = re.subn(pat, b, s, count=1, flags=re.S); assert k == 1, 'regex: ' + pat[:80]; s = s2

# ---------- 1. no new trees ----------
R('<button data-t="tree" style="display:none">🌳 New trees <i>OFF</i></button>', '')
RX(r'    <div style="display:none"><h3>Tree plan</h3>.*?<div class="card method" id="eff"></div></div>\n', '')
R('  <div class="seg mopt" id="opt2" style="display:none"><button data-o="tree" class="on">🌳 New trees</button><button data-o="none">Off</button></div>\n', '')
R("  countUp($('nT'),P.tot_tree);", "  ")
R("  $('nTs').textContent=`${fmt(P.site_tree)} at sites + ${fmt(P.street.n)} street`;\n", "")
RX(r"  const TI=P\.tiers\|\|\{\},TL=.*?\$\('eff'\)\.innerHTML=.*?</table>`;\n", "")
R("  ['opt','opt2'].forEach(id=>$(id).querySelectorAll('button').forEach(b=>b.onclick=()=>{shadeOpt=b.dataset.o;syncShadeUI();applyShade()}));\n", "")
R("$('optTop').querySelectorAll('button').forEach(b=>b.onclick=()=>{if(b.dataset.t==='etree'){etOn=!etOn;applyET();return}shadeOpt=shadeOpt==='tree'?'none':'tree';syncShadeUI();applyShade()});",
  "$('optTop').querySelectorAll('button').forEach(b=>b.onclick=()=>{etOn=!etOn;applyET()});")
RX(r"function syncShadeUI\(\)\{.*?\n(?=function applyShade)", "function syncShadeUI(){}\n")
RX(r"function applyShade\(\)\{.*?\n(?=function allOff1)", "function applyShade(){}\n")
R("const tOn=shadeOpt==='tree'||shadeOpt==='both',cats=", "const cats=")
RX(r"\$\{tOn\?`<div class=\"lg\">.*?New tree hotspot \(zoom in\)</div>`:''\}", "")
RX(r"  map1\.addSource\('stree',[^\n]*\n", "")
RX(r"  map1\.addLayer\(\{id:'streeheat'[^\n]*\n", "")
RX(r"  map1\.addLayer\(\{id:'stree',[^\n]*\n", "")
RX(r"  map1\.addLayer\(\{id:'tree',[^\n]*\n", "")
R("map2.addSource('stree2',{type:'geojson',data:EMPTY});bindTrees(map2,'stree2',14.3);", "")
RX(r"    map2\.addLayer\(\{id:'stree2'[^\n]*\n", "")
R("vis('stree2',show.stree2);", "")
R("const ST=(()=>{const o=D.stree.o,p=D.stree.p,", "const ST=(()=>{const o=[0,0],p=[],")
R("const TI=(P.tiers||{})[p.c]||{},pct=", "const pct=")
RX(r"  const ps=P\.site&&P\.site\[p\.id\],pl=[^\n]*\n", "")
R("const planById=new Map(P.top.filter(", "const planById=new Map((P.top||[]).filter(")
R("Route prefers cooler streets lined with proposed trees", "Route prefers cooler streets")
RX(r"  \$\('m1'\)\.innerHTML=`.*?`;\n", "")
# hidden route panel (Map 02, removed from view in v4): no proposed-tree wording left in the page
R("        <li>🌳 shade stops: walker rests under proposed trees</li></ul></div>", "        </ul></div>")
R("tree:{i:'🌳',l:'proposed shade tree',c:'#15803d'}", "tree:{i:'🌳',l:'tree',c:'#15803d'}")
RX(r"    <div class=\"note\">🌳 shade stop = a proposed tree from Map 01.*?</div>`;", "    `;")

# ---------- 2. Map 01: client weights + Land cover step ----------
LCC_SW = "linear-gradient(90deg,#006400 0 33%,#fa0000 33% 66%,#b4b4b4 66%)"
R("  {k:'prio',n:'=',t:'Cooling priority',d:'All four combined → where cooling is needed first',",
  "  {k:'lcc',n:'5',t:'Land cover',d:'Vegetation, built-up, open land (Sentinel-2, 10 m)',w:P.weights.lcc,sw:'%s'},\n"
  "  {k:'prio',n:'=',t:'Cooling priority',d:'All five combined → where cooling is needed first'," % LCC_SW)
R("['sens','walk','shade','prio','pmi'].forEach(k=>map1.getLayer('ly-'+k)",
  "['sens','walk','shade','lcc','prio','pmi'].forEach(k=>map1.getLayer('ly-'+k)")
R(":k==='shade'?['interpolate',['linear'],['zoom'],9,1,16,0.95]:", ":k==='lcc'?0.6:k==='shade'?['interpolate',['linear'],['zoom'],9,1,16,0.95]:")
R("  else if(x){const st=STEPS.find(z=>z.k===x);",
  "  else if(x==='lcc')h=`<h4>Land cover (Sentinel-2)</h4>${[['#b4b4b4','Open land (bare, rock, sand) · score 1'],['#fa0000','Built-up · score 1'],['#006400','Vegetation · cut out (already green)']].map(([c,l])=>`<div class=\"lg\"><span class=\"sw\" style=\"background:${c}\"></span>${l}</div>`).join('')}`;\n"
  "  else if(x){const st=STEPS.find(z=>z.k===x);")
# click lookup: land cover score and shares
R("e:L.e?dec(L.e):null,f:L.f?dec(L.f):null,", "e:L.e?dec(L.e):null,f:L.f?dec(L.f):null,l:L.l?dec(L.l):null,b:L.b?dec(L.b):null,q:L.q?dec(L.q):null,o:L.o?dec(L.o):null,")
R("return{h:LK.h_[i],s:LK.s[i]/100,w:LK.w_[i]/100,d:LK.d[i]/100,p:LK.p[i],c:LK.c[i],e:LK.e?LK.e[i]/100:0,f:LK.f?LK.f[i]/100:0}}",
  "return{h:LK.h_[i],s:LK.s[i]/250,w:LK.w_[i]/250,d:LK.d[i]/250,p:LK.p[i],c:LK.c[i],e:LK.e?LK.e[i]/100:0,f:LK.f?LK.f[i]/250:0,l:LK.l?LK.l[i]/250:0,b:LK.b?LK.b[i]/100:0,q:LK.q?LK.q[i]/100:0,o:LK.o?LK.o[i]/100:0}}")
R("['Missing shade',p.d*100,W.shade,'#a8a29e']];", "['Missing shade',p.d*100,W.shade,'#a8a29e'],['Land cover',p.l*100,W.lcc,'#fa0000']];")
R("<div class=\"s\" style=\"margin-top:4px\">Tree canopy within 75 m: <b>${fmt(p.e*100,0)} %</b> (30 % = fully shaded)</div>`}",
  "<div class=\"s\" style=\"margin-top:4px\">Tree canopy within 75 m: <b>${fmt(p.e*100,0)} %</b> (30 % = fully shaded)</div>"
  "<div class=\"s\">Land cover here: built-up <b>${fmt(p.b*100,0)} %</b> · open land <b>${fmt(p.o*100,0)} %</b> · vegetation <b>${fmt(p.q*100,0)} %</b></div>`}")
R("${bar('Missing shade',p.d,'#a8a29e')}`}", "${bar('Missing shade',p.d,'#a8a29e')}${bar('Land cover',p.l,'#fa0000')}`}")
R("${bar('Missing shade',p.sh,'#a8a29e')}", "${bar('Missing shade',p.sh,'#a8a29e')}${bar('Land cover',p.lc,'#fa0000')}")
# "Why these numbers?": weights + land cover source + checks against the land cover
R("    <tr><td>Priority ${W.heat} / ${W.places} / ${W.walking} / ${W.shade}</td><td>Heat first, then where people stay, walk, and lack shade (planning weights)</td></tr>",
  "    <tr><td>Weights ${W.heat} / ${W.lcc} / ${W.places} / ${W.walking} / ${W.shade}</td><td>Surface temperature, land cover, places people use, pedestrian movement, missing shade (largest weight first). Temperature + land cover = 60 %, so hot open land counts even where few people walk today</td></tr>\n"
  "    <tr><td>Land cover</td><td>Sentinel-2, February 2026, 10 m, Random Forest (98.3 % cross-validated accuracy): vegetation, built-up, open land</td></tr>\n"
  "    <tr><td>Already green: cut out</td><td>Existing tree canopy (${fmt(S.green_cut.canopy_km2,1)} km²) and Sentinel-2 vegetation (${fmt(S.green_cut.veg_km2,1)} km²), together ${fmt(S.green_cut.total_km2,1)} km², are cut from the priority in the same way, so green areas are never counted twice. The rest scores 1 for land cover (built-up = open land)</td></tr>\n"
  "    <tr><td>Check: heat map</td><td>The coolest heat classes are ${fmt(D.lulc.cool_veg,0)} % vegetation, the hottest ${fmt(D.lulc.hot_veg,0)} %: the temperature map agrees with the land cover</td></tr>\n"
  "    <tr><td>Check: priority</td><td>Critical + Very High areas are ${fmt(D.lulc.hv_built,0)} % built-up and ${fmt(D.lulc.hv_veg,1)} % vegetation</td></tr>")

# click card: green cover nearby includes Sentinel-2 vegetation
R("Tree canopy within 75 m: <b>${fmt(p.e*100,0)} %</b> (30 % = fully shaded)", "Green cover within 75 m (trees + vegetation): <b>${fmt(p.e*100,0)} %</b> (30 % = fully shaded)")
R("{k:'shade',n:'4',t:'Missing shade',d:'Little existing tree canopy nearby',", "{k:'shade',n:'4',t:'Missing shade',d:'Little tree canopy or vegetation nearby',")
# click card: the cut covers trees and vegetation
R("<tr><td>🌲 Cut: existing canopy ${fmt(p.f*100,0)} % of this spot</td>", "<tr><td>🌳 Cut: already green (trees + vegetation) ${fmt(p.f*100,0)} % of this spot</td>")

# ---------- cell-exact click lookups (v6) ----------
# Map 01: the lookup grid is the 30 m grid of the priority layer; only cells inside the heat map are stored
# (bit mask "m" + values in mask order). They are expanded here to full arrays, 255 = outside.
R("const LK=(()=>{const L=D.look,dec=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0));return{",
  "const LK=(()=>{const L=D.look,raw=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0)),N=L.shape[0]*L.shape[1],"
  "IX=L.m?(()=>{const M=raw(L.m),ix=[];for(let i=0;i<N;i++)if(M[i>>3]&(128>>(i&7)))ix.push(i);return Int32Array.from(ix)})():null,"
  "dec=b=>{const v=raw(b);if(!IX)return v;const o=new Uint8Array(N).fill(255);for(let k=0;k<IX.length;k++)o[IX[k]]=v[k];return o};return{")
# Map 02: movement class and percentile of the exact 30 m cell of the colour image (same class array as the colours)
R("const MG=D.mgrid?(()=>{const b=atob(D.mgrid.v),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return{...D.mgrid,u}})():null;",
  "const MG=D.mgrid?(()=>{const g=D.mgrid,raw=b=>Uint8Array.from(atob(b),c=>c.charCodeAt(0)),M=raw(g.m),V=raw(g.v),K=raw(g.k),N=g.w*g.h,v=new Uint8Array(N),k=new Uint8Array(N);"
  "let j=0;for(let i=0;i<N;i++)if(M[i>>3]&(128>>(i&7))){v[i]=V[j];k[i]=K[j];j++}return{...g,v,k}})():null;")
R("function mvAt(lon,lat){if(!MG)return 0;const c=Math.floor((lon-MG.x0)/MG.dx),r=Math.floor((MG.y1-lat)/MG.dy);if(c<0||r<0||c>=MG.w||r>=MG.h)return 0;const v=MG.u[r*MG.w+c];return v?(v-1)/254:0}",
  "function mvIdx(lon,lat){if(!MG)return -1;const x=lon*20037508.34/180,y=Math.log(Math.tan((90+lat)*Math.PI/360))*6378137,c=Math.floor((x-MG.gt[0])/MG.gt[1]),r=Math.floor((y-MG.gt[2])/MG.gt[3]);return(c<0||r<0||c>=MG.w||r>=MG.h)?-1:r*MG.w+c}\n"
  "function mvAt(lon,lat){const i=mvIdx(lon,lat);return i<0?0:MG.v[i]/100}\n"
  "function mvClsAt(lon,lat){const i=mvIdx(lon,lat);return i<0?0:MG.k[i]}")
R("const mv=mvAt(e.lngLat.lng,e.lngLat.lat),mc=mvCls(mv),", "const mv=mvAt(e.lngLat.lng,e.lngLat.lat),mc=mvClsAt(e.lngLat.lng,e.lngLat.lat),")
# Map 02 colour layer drawn cell by cell (no blending between cells)
R("id:'pmi2',type:'raster',source:'pmi2',paint:{'raster-opacity':['interpolate',['linear'],['zoom'],10,0.85,14,0.7,16.5,0.4],'raster-fade-duration':0}}",
  "id:'pmi2',type:'raster',source:'pmi2',paint:{'raster-opacity':['interpolate',['linear'],['zoom'],10,0.85,14,0.7,16.5,0.4],'raster-resampling':'nearest','raster-fade-duration':0}}")

# ---------- 3. Map 02 ----------
# walkers: the same moving points at every zoom, no walking figures
R("map2.addLayer({id:'heads',type:'circle',source:'heads',maxzoom:14.6,paint:{'circle-radius':['interpolate',['linear'],['zoom'],11,1.8,16,4.5],",
  "map2.addLayer({id:'heads',type:'circle',source:'heads',paint:{'circle-radius':['interpolate',['linear'],['zoom'],11,1.8,16,4.5,19,6],")
R("map2.addLayer({id:'heads-fig',type:'symbol',source:'heads',minzoom:14.5,", "map2.addLayer({id:'heads-fig',type:'symbol',source:'heads',minzoom:24,")
# movement classes: one clear colour per class (gold -> deep indigo), High and Very High well apart
R("const PMI_COL={1:'#ffd166',2:'#ec6a4c',3:'#a3307e',4:'#5b2a86',5:'#2a2350'};",
  "const PMI_COL={1:'#ffd166',2:'#f4895f',3:'#d6456b',4:'#9a2f9e',5:'#2b1660'};")
R("linear-gradient(90deg,#ffd166,#ec6a4c 25%,#a3307e 45%,#5b2a86 70%,#2a2350)",
  "linear-gradient(90deg,#ffd166 0 20%,#f4895f 20% 40%,#d6456b 40% 60%,#9a2f9e 60% 80%,#2b1660 80%)", n=2)
# ---------- order by weight everywhere: LST 35, Land cover 25, Places 15, Walk 15, Missing shade 10 ----------
a = s.index("const STEPS=[\n") + len("const STEPS=[\n"); b = s.index("];", a)
_by = {re.search(r"\{k:'(\w+)'", l).group(1): l.rstrip().rstrip(',') for l in s[a:b].split("\n") if l.strip()}
_order = ['heat', 'lcc', 'sens', 'walk', 'shade', 'prio']
# client (1 Dec 2026): Layer by layer shown as Land cover -> Places -> Walk -> LST -> Missing shade -> Cooling priority
_order = ['lcc', 'sens', 'walk', 'heat', 'shade', 'prio']
assert sorted(_by) == sorted(_order), _by.keys()
s = s[:a] + ",\n".join(re.sub(r"n:'[^']*'", "n:'%s'" % ('=' if k == 'prio' else i + 1), _by[k], count=1) for i, k in enumerate(_order)) + s[b:]
# click card calculation table
R("['Missing shade',p.d*100,W.shade,'#a8a29e'],['Land cover',p.l*100,W.lcc,'#fa0000']];", "['Missing shade',p.d*100,W.shade,'#a8a29e']];")
R("['Land surface temp.',(p.h-1)/6*100,W.heat,HEAT_COL[p.h]],", "['Land surface temp.',(p.h-1)/6*100,W.heat,HEAT_COL[p.h]],['Land cover',p.l*100,W.lcc,'#fa0000'],")
# priority card bars
R("${bar('Missing shade',p.d,'#a8a29e')}${bar('Land cover',p.l,'#fa0000')}`}", "${bar('Missing shade',p.d,'#a8a29e')}`}")
R("${bar('Land surface temp.',(p.h-1)/6,HEAT_COL[p.h])}${bar('Places people use',p.s,'#22d3ee')}",
  "${bar('Land surface temp.',(p.h-1)/6,HEAT_COL[p.h])}${bar('Land cover',p.l,'#fa0000')}${bar('Places people use',p.s,'#22d3ee')}")
# place popup bars
R("${bar('Missing shade',p.sh,'#a8a29e')}${bar('Land cover',p.lc,'#fa0000')}", "${bar('Missing shade',p.sh,'#a8a29e')}")
R("${bar('Places people use',p.s,'#22d3ee')}${bar('People walking',p.p,'#f59e0b')}",
  "${bar('Land cover',p.lc,'#fa0000')}${bar('Places people use',p.s,'#22d3ee')}${bar('People walking',p.p,'#f59e0b')}")

# ---------- click card: the formula with this cell's own numbers (client: CP = 0.35T + 0.25L + 0.15P + 0.15M + 0.10S) ----------
R("V=[['Land surface temp.',(p.h-1)/6*100,W.heat,HEAT_COL[p.h]],['Land cover',p.l*100,W.lcc,'#fa0000'],['Places people use',p.s*100,W.places,'#22d3ee'],['People walking here',p.w*100,W.walking,'#ec6a4c'],['Missing shade',p.d*100,W.shade,'#a8a29e']];",
  "V=[['T · Land surface temp.',(p.h-1)/6*100,W.heat,HEAT_COL[p.h]],['L · Land cover',p.l*100,W.lcc,'#fa0000'],['P · Places people use',p.s*100,W.places,'#22d3ee'],['M · Pedestrian movement',p.w*100,W.walking,'#ec6a4c'],['S · Missing shade',p.d*100,W.shade,'#a8a29e']];")
R("<td>× ${w} %</td>", "<td>× ${(w/100).toFixed(2)}</td>")
R("<tr><td>Sum</td><td></td><td>100 %</td>", "<tr><td>Sum</td><td></td><td></td>")
R("<tr class=\"tot\"><td>Priority score</td>", "<tr class=\"tot\"><td>CP (cooling priority)</td>")
R("<div class=\"s\">More urgent than <b>${Math.min(99,pct)} %</b></div>\n   ${bar('Land surface temp.',(p.h-1)/6,HEAT_COL[p.h])}${bar('Land cover',p.l,'#fa0000')}${bar('Places people use',p.s,'#22d3ee')}${bar('People walking here',p.w,'#ec6a4c')}${bar('Missing shade',p.d,'#a8a29e')}`}",
  "\n   <div class=\"s\" style=\"margin-top:6px\"><b>CP = 0.35T + 0.25L + 0.15P + 0.15M + 0.10S</b></div>${calcTable(p)}`}")

# ---------- click card in the formula's own pattern: CP = 0.35T + ... with this cell's values ----------
R("function priorityCard(p){", """function cpFormula(p){const W=P.weights,L='TLPMS',v=[(p.h-1)/6*100,p.l*100,p.s*100,p.w*100,p.d*100],w=[W.heat,W.lcc,W.places,W.walking,W.shade].map(x=>x/100),
  pt=v.map((x,i)=>x*w[i]),sum=pt.reduce((a,b)=>a+b,0),cut=sum*p.f,f1=x=>fmt(x,1),f0=x=>fmt(x,0),ln='font-size:12.5px;margin-top:3px;white-space:nowrap';
  return`<div style="${ln};margin-top:8px"><b>CP = ${w.map((x,i)=>x.toFixed(2)+L[i]).join(' + ')}</b></div>
   <div style="${ln}">CP = ${w.map((x,i)=>x.toFixed(2)+'×'+f0(v[i])).join(' + ')}</div>
   <div style="${ln}">CP = ${pt.map(f1).join(' + ')} = <b>${f1(sum)}</b></div>
   ${p.f>0.005?`<div style="${ln}">Already green ${f0(p.f*100)} % of this spot: CP = ${f1(sum)} − ${f1(cut)} = <b>${f1(sum-cut)}</b></div>`:''}
   <div class="s" style="margin-top:5px">T temperature · L land cover · P places people use · M pedestrian movement · S missing shade (each 0–100)</div>
   <div class="s">Green cover within 75 m (trees + vegetation): <b>${f0(p.e*100)} %</b> · land cover here: built-up <b>${f0(p.b*100)} %</b>, open land <b>${f0(p.o*100)} %</b>, vegetation <b>${f0(p.q*100)} %</b></div>`}
function priorityCard(p){""")
R("\n   <div class=\"s\" style=\"margin-top:6px\"><b>CP = 0.35T + 0.25L + 0.15P + 0.15M + 0.10S</b></div>${calcTable(p)}`}", "\n   ${cpFormula(p)}`}")

# formula card: wide enough that each CP line fits on one line
R("new maplibregl.Popup({maxWidth:'330px'}).setLngLat(e.lngLat).setHTML(`<div class=\"pp\">${p&&p.c>=1?priorityCard(p)", "new maplibregl.Popup({maxWidth:'400px'}).setLngLat(e.lngLat).setHTML(`<div class=\"pp\">${p&&p.c>=1?priorityCard(p)")
R("axWidth:'330px'}).setLngLat(s.c).setHTML(`<div class=\"pp\"><div class=\"s\" style=\"margin-bottom:4px\"><b>${s.t}</b></div>${priorityCard(p)}", "axWidth:'400px'}).setLngLat(s.c).setHTML(`<div class=\"pp\"><div class=\"s\" style=\"margin-bottom:4px\"><b>${s.t}</b></div>${priorityCard(p)}")

# client: card back to the earlier style (bars); the "More urgent than" line becomes one CP line with the cell's result
R("function cpFormula(p){", "function cpValue(p){const W=P.weights,v=[(p.h-1)/6,p.l,p.s,p.w,p.d],w=[W.heat,W.lcc,W.places,W.walking,W.shade];return v.reduce((a,x,i)=>a+x*w[i],0)*(1-p.f)}\nfunction cpFormula(p){")
R("\n   ${cpFormula(p)}`}", "<div class=\"s\">CP = 0.35T + 0.25L + 0.15P + 0.15M + 0.10S = <b>${fmt(cpValue(p),1)}</b></div>\n   ${bar('Land surface temp.',(p.h-1)/6,HEAT_COL[p.h])}${bar('Land cover',p.l,'#fa0000')}${bar('Places people use',p.s,'#22d3ee')}${bar('People walking here',p.w,'#ec6a4c')}${bar('Missing shade',p.d,'#a8a29e')}`}")
R("new maplibregl.Popup({maxWidth:'400px'}).setLngLat(e.lngLat)", "new maplibregl.Popup({maxWidth:'330px'}).setLngLat(e.lngLat)")
R("axWidth:'400px'}).setLngLat(s.c)", "axWidth:'330px'}).setLngLat(s.c)")

# client (2 Dec 2026): Map 02 walkers become walking people when zoomed in (points stay at small scale).
# 8-frame walk cycle (legs, knees, arm swing, body bob), the frame is set by the distance walked (one cycle = 1.3 m,
# two steps), so legs move in step with the ground speed; each figure faces the way it walks on screen (map bearing
# included). Gold = walking to the Haram, cyan = walking in the city (same colours as the points).
RX(r"function addPedIcons\(m\)\{.*?\n(?=function exploreCool)", r"""function addPedIcons(m){const W=40,H=64,N=8,c='#fff7d6',glow='#ffd166';
  [0,1].forEach(d=>{for(let k=0;k<N;k++){const cv=document.createElement('canvas');cv.width=W;cv.height=H;const x=cv.getContext('2d');
    if(d){x.translate(W,0);x.scale(-1,1)}
    const ph=2*Math.PI*k/N,s=Math.sin(ph),c0=Math.cos(ph),hx=19,hy=36+1.4*Math.abs(s),sx=hx+1.6,sy=hy-15;
    x.lineCap='round';x.lineJoin='round';x.shadowColor=glow;x.shadowBlur=6;
    const leg=(g,al)=>{const a=0.5*g*s,bend=g*c0>0?0.75*Math.abs(c0):0.08,kx=hx+12*Math.sin(a),ky=hy+12*Math.cos(a),fx=kx+12*Math.sin(a-bend),fy=ky+12*Math.cos(a-bend);
      x.globalAlpha=al;x.strokeStyle=c;x.lineWidth=4.2;x.beginPath();x.moveTo(hx,hy);x.lineTo(kx,ky);x.lineTo(fx,fy);x.lineTo(fx+3.2,fy);x.stroke()};
    const arm=(g,al)=>{const b=-0.45*g*s,ex=sx+8*Math.sin(b),ey=sy+8*Math.cos(b),wx=ex+7*Math.sin(b+0.55),wy=ey+7*Math.cos(b+0.55);
      x.globalAlpha=al;x.strokeStyle=c;x.lineWidth=3.4;x.beginPath();x.moveTo(sx,sy);x.lineTo(ex,ey);x.lineTo(wx,wy);x.stroke()};
    leg(-1,0.55);arm(-1,0.55);
    x.globalAlpha=1;x.strokeStyle=c;x.lineWidth=5;x.beginPath();x.moveTo(hx,hy);x.lineTo(sx,sy-1);x.stroke();
    x.fillStyle=c;x.beginPath();x.arc(sx+1,sy-7,5.2,0,7);x.fill();
    leg(1,1);arm(1,1);
    m.addImage(`w${d}${k}`,{width:W,height:H,data:x.getImageData(0,0,W,H).data},{pixelRatio:2})}})}
""")
R("map2.addLayer({id:'heads',type:'circle',source:'heads',paint:{'circle-radius':['interpolate',['linear'],['zoom'],11,1.8,16,4.5,19,6],'circle-color':['match',['get','h'],1,'#cffafe','#fff7d6'],'circle-blur':0.3}});",
  "map2.addLayer({id:'heads',type:'circle',source:'heads',maxzoom:16.3,paint:{'circle-radius':['interpolate',['linear'],['zoom'],11,1.8,16,4.5,19,6],'circle-color':['match',['get','h'],1,'#cffafe','#fff7d6'],'circle-blur':0.3,'circle-opacity':['interpolate',['linear'],['zoom'],15.6,1,16.2,0]}});")
R("map2.addLayer({id:'heads-fig',type:'symbol',source:'heads',minzoom:24,layout:{'icon-image':['match',['get','g'],0,'ped0','ped1'],'icon-size':['interpolate',['linear'],['zoom'],14.5,0.45,18,0.9],'icon-allow-overlap':true,'icon-anchor':'bottom'}});",
  "map2.addLayer({id:'heads-fig',type:'symbol',source:'heads',minzoom:15.6,layout:{'icon-image':['concat','w',['to-string',['get','d']],['to-string',['get','k']]],'icon-size':['interpolate',['linear'],['zoom'],15.6,0.5,18,0.9,20,1.3],'icon-allow-overlap':true,'icon-ignore-placement':true,'icon-anchor':'bottom','icon-rotation-alignment':'viewport','icon-pitch-alignment':'viewport'},paint:{'icon-opacity':['interpolate',['linear'],['zoom'],15.6,0,16.2,1]}});")
# walk-cycle frame from distance walked + facing on screen (kept per walker unless clearly reversed, no flicker)
R("const one=(tr,cyc,dst)=>{const s=(clock+tr.off)%(tr.dur+cyc);if(s>tr.dur)return;const f1=posAt(tr,s),f0=posAt(tr,Math.max(0,s-TRAIL));",
  "const br=map2.getBearing()*Math.PI/180,cb=Math.cos(br),sb=Math.sin(br);\n  const one=(tr,cyc,dst)=>{const s=(clock+tr.off)%(tr.dur+cyc);if(s>tr.dur)return;const f1=posAt(tr,s),f0=posAt(tr,Math.max(0,s-TRAIL));")
R("heads.push({type:'Feature',properties:{g:Math.floor(s/0.9)%2,h:tr.h},geometry:{type:'Point',coordinates:h}})};",
  "const hb=interp(tr,posAt(tr,Math.max(0,s-3))),ddx=(h[0]-hb[0])*Math.cos(h[1]*Math.PI/180),ddy=h[1]-hb[1],scx=ddx*cb-ddy*sb,nv=Math.hypot(ddx,ddy);\n    if(nv>0&&Math.abs(scx)>0.3*nv)tr.d=scx<0?1:0;\n    heads.push({type:'Feature',properties:{h:tr.h,d:tr.d||0,k:Math.floor(s*SPEED_MS/1.3*8)%8},geometry:{type:'Point',coordinates:h}})};")

# client: walking figures at real walking speed (the simulation runs SPEED x real time; zoomed in it is slowed to 1x)
R("zf=Math.max(0.1,Math.min(1.6,Math.pow(2,-(z-13)*0.9)))", "zf=z>=15.6?1/SPEED:Math.max(0.1,Math.min(1.6,Math.pow(2,-(z-13)*0.9)))")

# client (3 Dec 2026): Map 02 "Schools" layer (after Mosques, off by default), same behaviour as the other place layers
R("sites2:false,sM:false,sB:false,", "sites2:false,sM:false,sC:false,sB:false,")
R("['sM','Mosques'],['sB','Bus / rail stations & stops']", "['sM','Mosques'],['sC','Schools'],['sB','Bus / rail stations & stops']")
R("const c=[show.sM&&'Mosque',show.sB&&'Bus',", "const c=[show.sM&&'Mosque',show.sC&&'School',show.sB&&'Bus',")
R("const SCOL=['match',['get','cat'],'Mosque',CAT.Mosque.c,'Bus',", "const SCOL=['match',['get','cat'],'Mosque',CAT.Mosque.c,'School',CAT.School.c,'Bus',")
R("const on={Mosque:show.sM,Bus:show.sB,", "const on={Mosque:show.sM,School:show.sC,Bus:show.sB,")
R("nm={Mosque:'Mosque',Bus:'Bus / rail station or stop',", "nm={Mosque:'Mosque',School:'School',Bus:'Bus / rail station or stop',")
R("${show.sB?`<div class=\"lg\"><span class=\"sw c\" style=\"background:${CAT.Bus.c};border:1.5px solid #fff\"></span>Bus / rail station &amp; stop</div>`:''}",
  "${show.sC?`<div class=\"lg\"><span class=\"sw c\" style=\"background:${CAT.School.c};border:1.5px solid #fff\"></span>School</div>`:''}${show.sB?`<div class=\"lg\"><span class=\"sw c\" style=\"background:${CAT.Bus.c};border:1.5px solid #fff\"></span>Bus / rail station &amp; stop</div>`:''}")

# client: "Land cover" is called "Land cover classification" everywhere in the page
_n = s.count("Land cover") + s.count("land cover")
s = s.replace("Land cover classification", "\x00").replace("Land cover", "Land cover classification").replace("land cover", "land cover classification").replace("\x00", "Land cover classification")
print("renamed", _n)

open(P, 'w', encoding='utf-8').write(s)
print('ok v6')
