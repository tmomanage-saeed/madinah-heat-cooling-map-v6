# Map 02: every street in Madinah + walkers on all of them.
# Basis
#  - Streets: OpenStreetMap roads (Geofabrik extract) inside the Madinah city boundary. Motorways and motorway links
#    are left out because pedestrians are not allowed on them; every other road and footway is kept.
#  - Movement on each street = the v5 movement rank (movement_v5.py: destinations within an 800 m walk, on streets)
#    read at the street. More movement -> more walkers; none where no destination is within 800 m.
#  - Walkers: random walks of 300-900 m along the street network. Start points are drawn in proportion to
#    street length x PMI, so busy areas get many walkers and quiet areas few. Speed 1.1 m/s (same as the model).
# Output keys in madinah_data_v4.json:
#   streets = {"o":[39.3,24.2], "l":[[pmi%, x1,y1, x2,y2, ...], ...]}   (coords in 1e-5 deg from o)
#   swalk   = [{"p":[x1,y1,...], "t":[s0,s1,...]}, ...]                 (same format as ctrips)
import os, json, math, random
import numpy as np
from osgeo import gdal, ogr, osr
from scipy.ndimage import gaussian_filter, map_coordinates
gdal.UseExceptions(); ogr.UseExceptions()
random.seed(7); np.random.seed(7)
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
GDB = os.path.join(ROOT, "Madinah_City.gdb"); OUT = os.path.join(H, "madinah_data_v4.json")
ROADS = os.path.join(ROOT, "geofabrik_unzip", "gis_osm_roads_free_1.shp")
N_WALK, SPEED, PIX = 7000, 1.1, 30.0
SKIP = ("motorway", "motorway_link")
UTM = osr.SpatialReference(); UTM.ImportFromEPSG(32637); UTM.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
WGS = osr.SpatialReference(); WGS.ImportFromEPSG(4326); WGS.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
to_wgs = osr.CoordinateTransformation(UTM, WGS); to_utm = osr.CoordinateTransformation(WGS, UTM)

# boundary + smoothed PMI grid (UTM, 30 m)
ds = ogr.Open(GDB); _bf = ds.GetLayerByName("Madinah_City_Boundary").GetNextFeature(); bnd = _bf.GetGeometryRef().Clone()
bnd.AssignSpatialReference(UTM) if bnd.GetSpatialReference() is None else None
if not bnd.GetSpatialReference().IsSame(UTM): bnd.TransformTo(UTM)
x0, x1, y0, y1 = bnd.GetEnvelope()
x0 = math.floor(x0 / PIX) * PIX - PIX; y1 = math.ceil(y1 / PIX) * PIX + PIX
NX = int(math.ceil((x1 - x0) / PIX)) + 2; NY = int(math.ceil((y1 - y0) / PIX)) + 2
r = gdal.GetDriverByName("MEM").Create("", NX, NY, 1, gdal.GDT_Float32); r.SetGeoTransform((x0, PIX, 0, y1, 0, -PIX)); r.SetProjection(UTM.ExportToWkt())
pmi = np.load(os.path.join(H, "movement_rank_30m.npy")); assert pmi.shape == (NY, NX)   # v5 movement rank
def pmi_at(xs, ys):
    return map_coordinates(pmi, [(y1 - np.asarray(ys)) / PIX - 0.5, (np.asarray(xs) - x0) / PIX - 0.5], order=1, mode="nearest")

# streets clipped to the boundary (UTM), simplified 2 m
src = ogr.Open(ROADS); lay = src.GetLayer(0); ct = osr.CoordinateTransformation(lay.GetSpatialRef(), UTM)
parts = []
for f in lay:
    if (f.GetField("fclass") or "") in SKIP: continue
    g = f.GetGeometryRef()
    if g is None: continue
    g = g.Clone(); g.Transform(ct)
    if not g.Intersects(bnd): continue
    gi = g if bnd.Contains(g) else g.Intersection(bnd)
    for k in range(max(gi.GetGeometryCount(), 1)):
        pt = gi.GetGeometryRef(k) if gi.GetGeometryCount() else gi
        if pt is None or pt.GetGeometryType() not in (ogr.wkbLineString, ogr.wkbLineString25D): continue
        pt = pt.SimplifyPreserveTopology(2.0)
        P = np.array(pt.GetPoints())[:, :2]
        if len(P) >= 2: parts.append(P)
seg_len = lambda P: float(np.hypot(*np.diff(P, axis=0).T).sum())
km = sum(seg_len(P) for P in parts) / 1000
print("street parts", len(parts), "length km", round(km))

def to_ll(P):
    out = []
    for x, y in P:
        lon, lat, _ = to_wgs.TransformPoint(float(x), float(y)); out.append((lon, lat))
    return out
O = (39.3, 24.2)
q = lambda lon, lat: (int(round((lon - O[0]) * 1e5)), int(round((lat - O[1]) * 1e5)))

# streets layer
L_out, LL = [], []
for P in parts:
    ll = to_ll(P); LL.append(ll)
    mid = P[len(P) // 2] if len(P) > 2 else P.mean(axis=0)
    pv = int(round(100 * float(pmi_at([mid[0]], [mid[1]])[0])))
    row = [pv]
    for lon, lat in ll: row += q(lon, lat)
    L_out.append(row)

# street network graph (nodes = vertices snapped to 1 m)
key = lambda x, y: (int(round(x)), int(round(y)))
adj, xy = {}, {}
for P in parts:
    for (ax, ay), (bx, by) in zip(P, P[1:]):
        a, b = key(ax, ay), key(bx, by)
        if a == b: continue
        xy[a] = (ax, ay); xy[b] = (bx, by)
        w = math.hypot(bx - ax, by - ay)
        adj.setdefault(a, []).append((b, w)); adj.setdefault(b, []).append((a, w))
nodes = list(adj); NXY = np.array([xy[n] for n in nodes])
# start weight = PMI^1.5 x local edge length (busy streets get more walkers; quiet ones still get a few)
pv = pmi_at(NXY[:, 0], NXY[:, 1])
wl = np.array([sum(w for _, w in adj[n]) for n in nodes])
wt = pv ** 1.5 * wl; wt /= wt.sum()   # zero movement -> no walkers
starts = np.random.choice(len(nodes), N_WALK, p=wt)
walks = []
for si in starts:
    n = nodes[si]; prev = None; path = [xy[n]]; L = 0; target = random.uniform(300, 900)
    while L < target:
        nb = [(m, w) for m, w in adj[n] if m != prev] or adj[n]
        m, w = random.choice(nb); prev, n = n, m; path.append(xy[n]); L += w
        if len(path) > 400: break
    if L < 60: continue
    ll = to_ll(np.array(path)); p, t, acc = [], [0.0], 0.0
    for i, (lon, lat) in enumerate(ll):
        p += q(lon, lat)
        if i: acc += math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) / SPEED; t.append(round(acc, 1))
    walks.append({"p": p, "t": t})
print("walkers", len(walks))
d = json.load(open(OUT, encoding="utf-8"))
d["streets"] = {"o": list(O), "l": L_out}; d["swalk"] = walks
# v3 city walkers: keep only those whose route is mostly where the v5 movement is above zero
def _rk(lon, lat):
    x, y, _ = to_utm.TransformPoint(lon, lat); return float(pmi_at([x], [y])[0])
keep = []
for tr in d.get("ctrips", []):
    p = tr["p"]; pts = [(39.3 + p[k] / 1e5, 24.2 + p[k + 1] / 1e5) for k in range(0, len(p), 2)]
    smp = pts[::max(1, len(pts) // 5)]
    if sum(_rk(a, b) > 0 for a, b in smp) >= 0.6 * len(smp): keep.append(tr)
print("v3 city walkers kept", len(keep), "of", len(d.get("ctrips", [])))
d["ctrips"] = keep
# v3 busy corridors: drop pieces whose middle lies where the v5 movement is zero; recount the corridor length
ckm, cdrop = 0.0, 0
for f in d["corr"]["features"]:
    g = f["geometry"]; parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
    kept = []
    for c in parts:
        m = c[len(c) // 2]
        if _rk(m[0], m[1]) > 0:
            kept.append(c); ckm += sum(math.hypot((b[0] - a[0]) * 101200, (b[1] - a[1]) * 110900) for a, b in zip(c, c[1:])) / 1000
        else: cdrop += 1
    f["geometry"] = {"type": "MultiLineString", "coordinates": kept}
d["corr"]["features"] = [f for f in d["corr"]["features"] if f["geometry"]["coordinates"]]
print("busy corridors: dropped", cdrop, "pieces; kept", round(ckm), "km (was", d["stats"].get("corr_km"), "km)")
d["stats"]["corr_km"] = round(ckm)
d.setdefault("stats", {})["street_km"] = round(km)
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("streets json KB", round(len(json.dumps(L_out, separators=(",", ":"))) / 1e3), "walkers KB", round(len(json.dumps(walks, separators=(",", ":"))) / 1e3))
