# v5 front-end: destination-based movement (movement_v5.py) on Map 02.
#  - click popup: movement class from the 90 m rank grid + the destinations within a 10-minute walk (800 m)
#  - point layers: OSM + Overture mosques, malls, bus / rail stops, and a new "Shops, hotels & services" layer
# Runs in place on template_v4.html after patch_v4.py, patch_v4_existing.py, patch_v4_map2clean.py.
import re
P = r'C:\GIS\Madinah_Map\web_v6\template_v4.html'
s = open(P, encoding='utf-8').read()
def R(a, b):
    global s
    assert s.count(a) == 1, 'count %d: %s' % (s.count(a), a[:90]); s = s.replace(a, b)

# shops category colour + combined point source (OSM sites + Overture extras)
R("const PI={Mosque:'🕌',School:'🏫',Bus:'🚌',Mall:'🛍',Park:'🌳'};", "const PI={Mosque:'🕌',School:'🏫',Bus:'🚌',Mall:'🛍',Park:'🌳',Shop:'🛒'};")
R("let map2=null,", """// all destinations: OSM sites + Overture places (movement_v5.py)
const SHOP_C=CAT.Shop.c;
const SITES_ALL={type:'FeatureCollection',features:D.sites.features.map(f=>({type:'Feature',properties:{cat:f.properties.cat,name:f.properties.name||'',t:f.properties.t||'',src:f.properties.src||'OpenStreetMap'},geometry:f.geometry}))};
// movement rank grid (90 m, lon/lat): 0 = no movement, 1..255 = rank
const MG=D.mgrid?(()=>{const b=atob(D.mgrid.v),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return{...D.mgrid,u}})():null;
function mvAt(lon,lat){if(!MG)return 0;const c=Math.floor((lon-MG.x0)/MG.dx),r=Math.floor((MG.y1-lat)/MG.dy);if(c<0||r<0||c>=MG.w||r>=MG.h)return 0;const v=MG.u[r*MG.w+c];return v?(v-1)/254:0}
const mvCls=v=>v<=0?0:v<0.40?1:v<0.65?2:v<0.85?3:v<0.95?4:5;
function nearby(lon,lat,R){const o={};const kx=101200,ky=110900;for(const f of SITES_ALL.features){const c=f.geometry.coordinates,dx=(c[0]-lon)*kx,dy=(c[1]-lat)*ky;if(dx*dx+dy*dy<=R*R)o[f.properties.cat]=(o[f.properties.cat]||0)+1}return o}
let map2=null,""")
for lay in ("sites2h", "sites2", "sites2t"):
    R("map2.addLayer({id:'%s',type:'%s',source:'sites'," % (lay, 'symbol' if lay == 'sites2t' else 'circle'),
      "map2.addLayer({id:'%s',type:'%s',source:'sitesAll'," % (lay, 'symbol' if lay == 'sites2t' else 'circle'))
R("const SCOL=['match',['get','cat'],'Mosque',CAT.Mosque.c,'Bus',CAT.Bus.c,CAT.Mall.c];",
  "map2.addSource('sitesAll',{type:'geojson',data:SITES_ALL});const SCOL=['match',['get','cat'],'Mosque',CAT.Mosque.c,'Bus',CAT.Bus.c,'Shop',SHOP_C,CAT.Mall.c];")
R("show={str:true,sites2:false,sM:false,sB:false,sL:false,", "show={str:true,sites2:false,sM:false,sB:false,sL:false,sS:false,")
R("['sM','Mosques'],['sB','Bus stations / stops'],['sL','Shopping malls']];",
  "['sM','Mosques'],['sB','Bus / rail stations & stops'],['sL','Shopping malls'],['sS','Shops, hotels & services']];")
R("const c=[show.sM&&'Mosque',show.sB&&'Bus',show.sL&&'Mall']", "const c=[show.sM&&'Mosque',show.sB&&'Bus',show.sL&&'Mall',show.sS&&'Shop']")
R("Bus station / stop</div>`:''}${show.sL?", "Bus / rail station &amp; stop</div>`:''}${show.sL?")
R("Shopping mall</div>`:''}", "Shopping mall</div>`:''}${show.sS?`<div class=\"lg\"><span class=\"sw c\" style=\"background:${SHOP_C};border:1.5px solid #fff\"></span>Shop, hotel &amp; service</div>`:''}")
# click on a point (all sources)
R("const on={Mosque:show.sM,Bus:show.sB,Mall:show.sL};let best=null,bd=14;for(const f of D.sites.features){",
  "const on={Mosque:show.sM,Bus:show.sB,Mall:show.sL,Shop:show.sS};let best=null,bd=14;for(const f of SITES_ALL.features){")
R("nm={Mosque:'Mosque',Bus:'Bus station / stop',Mall:'Shopping mall'}[k];", "nm={Mosque:'Mosque',Bus:'Bus / rail station or stop',Mall:'Shopping mall',Shop:best.properties.t||'Shop / service'}[k];")
R("""<div class="s" style="color:${CAT[k].c}">${nm}</div></div>`).addTo(map2);return}}""",
  """<div class="s" style="color:${(CAT[k]||{c:SHOP_C}).c}">${nm}</div><div class="s">Source: ${best.properties.src}</div></div>`).addTo(map2);return}}""")
# click anywhere: movement class + destinations within a 10-minute walk
a = s.index("const p=hexAt(e.lngLat.lng,e.lngLat.lat);"); b = s.index(".addTo(map2)});", a) + len(".addTo(map2)});")
s = s[:a] + """const mv=mvAt(e.lngLat.lng,e.lngLat.lat),mc=mvCls(mv),nb=nearby(e.lngLat.lng,e.lngLat.lat,800),
        NL=[['Mosque','🕌','mosque'],['School','🏫','school'],['Bus','🚌','bus / rail stop'],['Mall','🛍','mall'],['Park','🌳','park'],['Shop','🛒','shop / hotel / service']],
        lst=NL.filter(([k])=>nb[k]).map(([k,i,l])=>`<div style="display:flex;justify-content:space-between"><span>${i} ${l}${nb[k]>1&&!l.includes('/')?'s':''}</span><b>${nb[k]}</b></div>`).join('');
      new maplibregl.Popup({maxWidth:'300px'}).setLngLat(e.lngLat).setHTML(`<div class="pp">${mc?`<h5>Pedestrian movement: <span style="color:${PMI_COL[mc]}">${PMI_LBL[mc]}</span></h5><div class="s">Busier than ${Math.round(mv*100)} % of the places with movement</div>`:'<h5>No pedestrian movement</h5><div class="s">No mosque, school, bus stop, mall, park or shop within a 10-minute walk</div>'}
        ${lst?`<div style="margin-top:8px;font-size:12px"><b>Within a 10-minute walk (800 m)</b>${lst}</div>`:''}</div>`).addTo(map2)});""" + s[b:]
# hidden method note: current method
R("<div class=\"formula\">PMI = 35% Walkability + 45% Destinations + 20% Built</div>",
  "<div class=\"formula\">Movement = destinations within an 800 m walk × (0.5 + 0.5 × street density)</div>")
# data credits: Overture Maps places (CDLA-Permissive-2.0) are now used
R('<span>Open data · OpenStreetMap · Meta/WRI tree canopy</span>', '<span>Open data · OpenStreetMap · Overture Maps · Meta/WRI tree canopy</span>')

# ---------- Map 01: one logic for all people layers + client styling ----------
# Critical colour #A50026 (client) everywhere the Critical class is drawn (map, legend, step swatch, KPI)
assert s.count('#7f1d1d') == 3; s = s.replace('#7f1d1d', '#a50026')
# less transparent: land surface temperature and cooling priority
R("'fill-opacity':['interpolate',['linear'],['zoom'],9,0.72,13,0.55,16,0.32]", "'fill-opacity':['interpolate',['linear'],['zoom'],9,0.9,13,0.8,16,0.62]")
R("'raster-opacity':k==='shade'?", "'raster-opacity':k==='prio'?['interpolate',['linear'],['zoom'],9,0.95,14,0.9,16,0.75]:k==='shade'?")
# step texts follow the v5 data
R("d:'Mosques, schools, bus stops, malls, parks'", "d:'Mosques, schools, bus stops, malls, parks, shops'")
R("Walking corridors · thicker line = more people", "Places within a 10-min walk, on every street")
# "Where people walk": every street of Madinah, brightness = movement (same streets as Map 02)
R("map1.addLayer({id:'corr1',", """if(D.streets){const o=D.streets.o,F=D.streets.l.map(r=>{const c=[];for(let i=1;i<r.length;i+=2)c.push([o[0]+r[i]/1e5,o[1]+r[i+1]/1e5]);return{type:'Feature',properties:{p:r[0]},geometry:{type:'LineString',coordinates:c}}});
    map1.addSource('streets1',{type:'geojson',data:{type:'FeatureCollection',features:F}});
    map1.addLayer({id:'streets1',type:'line',source:'streets1',layout:{visibility:'none','line-join':'round','line-cap':'round'},paint:{'line-color':'#ffffff','line-opacity':['interpolate',['linear'],['get','p'],0,0.22,60,0.5,100,0.7],'line-width':['interpolate',['linear'],['zoom'],10,0.35,13,0.9,16,2.4]}})}
  map1.addLayer({id:'corr1',""")
R("map1.setLayoutProperty('corr1','visibility',layerOn==='walk'?'visible':'none');",
  "map1.setLayoutProperty('corr1','visibility',layerOn==='walk'?'visible':'none');if(map1.getLayer('streets1'))map1.setLayoutProperty('streets1','visibility',layerOn==='walk'?'visible':'none');")
R("<div class=\"lg\"><span class=\"sw l\" style=\"background:#fff7d6\"></span>Busy street (width = people)</div>",
  "<div class=\"lg\"><span class=\"sw l\" style=\"background:#ffffff88;height:1px\"></span>Street (all of Madinah)</div><div class=\"lg\"><span class=\"sw l\" style=\"background:#fff7d6\"></span>Busy street</div>")
# Map 01 places = OSM + Overture (merged in heat_priority.py): shops chip and tab, type + source in the popup
R("const CAT={Mosque:{c:'#2dd4bf',l:'Mosques'},School:{c:'#a78bfa',l:'Schools'},Bus:{c:'#38bdf8',l:'Bus stations / stops'},Mall:{c:'#f472b6',l:'Shopping malls'},Park:{c:'#4ade80',l:'Parks / playgrounds'}};",
  "const CAT={Mosque:{c:'#2dd4bf',l:'Mosques'},School:{c:'#a78bfa',l:'Schools'},Bus:{c:'#38bdf8',l:'Bus / rail stations & stops'},Mall:{c:'#f472b6',l:'Shopping malls'},Park:{c:'#4ade80',l:'Parks / playgrounds'},Shop:{c:'#fbbf24',l:'Shops, hotels & services'}};")
R("['Mall','Malls'],['Park','Parks']];", "['Mall','Malls'],['Park','Parks'],['Shop','Shops']];")
R("<div class=\"s\">${CAT[p.cat].l} · cooling priority <b style=\"color:${CPI_COL[p.c]}\">${CPI_LBL[p.c]}</b></div>",
  "<div class=\"s\">${CAT[p.cat].l} · cooling priority <b style=\"color:${CPI_COL[p.c]}\">${CPI_LBL[p.c]}</b></div><div class=\"s\">${p.t?esc(p.t)+' · ':''}Source: ${p.src||'OpenStreetMap'}</div>")
open(P, 'w', encoding='utf-8').write(s)
print('ok v5 movement')
