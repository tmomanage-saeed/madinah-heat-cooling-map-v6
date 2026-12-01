# v5, client request 30 Nov 2026: Map 01 no longer shows the proposed new trees.
# Removed from Map 01: "New trees" buttons, tree layers and legend rows, Tree plan and Expected cooling sections,
# the two tree KPIs, the trees line in the map title, and the tree plan in the click cards.
# Existing trees (measured canopy) stay. The tree numbers are still computed by heat_priority.py but not shown.
# Runs in place on template_v4.html after patch_v5_movement.py.
import re
P = r'C:\GIS\Madinah_Map\web_v6\template_v4.html'
s = open(P, encoding='utf-8').read()
def R(a, b):
    global s
    assert s.count(a) == 1, 'count %d: %s' % (s.count(a), a[:90]); s = s.replace(a, b)
def RX(pat, b):
    global s
    s2, n = re.subn(pat, b, s, count=1, flags=re.S); assert n == 1, 'regex: ' + pat[:80]; s = s2

# panel: new-trees button, Tree plan + Expected cooling sections (DOM kept hidden so the scripts still run)
R('<button data-t="tree" class="on">🌳 New trees <i>ON</i></button>', '<button data-t="tree" style="display:none">🌳 New trees <i>OFF</i></button>')
R('<h3>Tree plan</h3>\n    <div class="card">', '<div style="display:none"><h3>Tree plan</h3>\n    <div class="card">')
R('<h3>Expected cooling effect</h3>\n    <div class="card method" id="eff"></div>', '<h3>Expected cooling effect</h3>\n    <div class="card method" id="eff"></div></div>')
# map: new-trees switch hidden; existing trees and "All layers off" move up
R('<div class="seg mopt" id="opt2">', '<div class="seg mopt" id="opt2" style="display:none">')
R('.mopt3{top:62px!important}.mopt4{top:110px!important}', '.mopt3{top:14px!important}.mopt4{top:62px!important}')
# KPIs: no tree numbers; map title line
R("""    {v:fmt(P.tot_tree),l:'New shade trees',k:'#22c55e'},
    {v:'↓ '+fmt(Math.abs(P.air_dT),2),u:'°C',l:'Cooler air in High+ areas',k:'#38bdf8'}]);""", "]);")
R("$('mtsub').textContent=`${fmt(P.tot_tree)} new shade trees · up to ${fmt(Math.abs(P.air_dT),2)} °C cooler`;",
  "$('mtsub').textContent='Where cooling is needed first';")
R("d:'All four combined → where trees go first'", "d:'All four combined → where cooling is needed first'")
# click cards: no tree plan
RX(r"\n   <div style=\"margin-top:8px;padding-top:8px;border-top:1px solid var\(--line\);font-size:12px\"><b>🌳 Tree plan here</b>.*?</div>`\}", "`}")
RX(r"\$\{pl\?`<div class=\"act\"><span>🌳 <b>\$\{pl\.trees\}</b> trees at this site</span></div>.*?`:''\}\n", "\n")
# "Why these numbers?": tree rows out
R("""    <tr><td>Tree size 53 m²</td><td>Average of 40,800 real trees in Madinah</td></tr>
    <tr><td>Tree every 8–24 m</td><td>More trees where priority is higher</td></tr>
    <tr><td>−0.33 °C per +10 % trees</td><td>WRI research</td></tr></table>`;""", "</table>`;")
# PNG legend and toasts
R(".concat([[TREE,'Shade tree']])", "")
R("toast(shadeOpt==='none'?'Trees hidden':", "if(shadeOpt!=='none')toast(")
s = s.replace("if(shadeOpt!=='none')toast(`${t?", "if(shadeOpt!=='none')toast(`${t?", 1)
open(P, 'w', encoding='utf-8').write(s)
print('ok no trees')
