# -*- coding: utf-8 -*-
"""
Madinah Cooling Map v6: cooling priority on the real surface-heat map (no circles, no 1 km cells).

Inputs
  Madinah_City.gdb : Heat_Zones_Madinah (land surface temperature classes, 30 m pixels),
                     Madinah_City_Boundary, Mosques, Schools, Bus_Stations, Shopping_Malls, Parks,
                     Pedestrian_Movement_Hex (250 m PMI), Trees_OSM
  Madinah_Analysis.gdb : Proposed_Site_Trees (trees at mosques, schools, parks ...; kept from v3)
  geofabrik_unzip : OSM roads, buildings, landuse
  ../web/madinah_data.json : v3 web data (sites, walking network, Map 02 layers are reused)

Method (30 m analysis grid, same pixel size as the heat data)
  v6 Cooling priority = 35 % Surface heat + 25 % Land cover + 15 % Places people use + 15 % Pedestrian movement
                        + 10 % Missing shade   (client methodology, 1 Dec 2026)
    Surface heat       : heat class 35-40 C = 0 ... 65-70 C = 1
    Places people use  : 300 m kernel, OSM + Overture places (mosque/school 3, bus/mall 2.5, park 1.5, shop 1, Nabawi 10)
    People walking     : destination-based movement surface (movement_v5.py), rank 0-1
    Land cover         : Sentinel-2 Feb 2026 10 m classes (../maps/lulc_madinah.tif): built-up 1, open land 1,
                         vegetation = its measured surface heat / that of built-up + open land (lower score)
    Missing tree shade : 1 - tree canopy (Meta/WRI) / OSM green share within ~75 m (30 % = fully shaded)
  The share of each 30 m cell already green (existing tree canopy or Sentinel-2 vegetation) is cut from the priority;
  on the rest of the cell the land cover score is 1 (built-up = open land), so vegetation is not counted twice.
  Classes by share of street length: Critical = top 5 %, Very High 85-95 %, High 65-85 %, Moderate 40-65 %, Low < 40 %.
  Check: land cover of every heat and priority class (stored as d["lulc"]). No new trees are planned or shown.
RUN: "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" -I heat_priority.py
"""
import os, json, math, base64, datetime
import numpy as np
from osgeo import ogr, osr, gdal
from scipy.spatial import cKDTree
from scipy.signal import fftconvolve
from scipy.ndimage import uniform_filter
from matplotlib.path import Path as MPath

ogr.UseExceptions(); gdal.UseExceptions()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GDB = os.path.join(ROOT, "Madinah_City.gdb")
AGDB = os.path.join(ROOT, "Madinah_Analysis.gdb")
GF = os.path.join(ROOT, "geofabrik_unzip")
V3 = os.path.join(ROOT, "web", "madinah_data.json")
OUT = os.path.join(HERE, "madinah_data_v4.json")
def log(m): print(m, flush=True)
def gf(n): return os.path.join(GF, f"gis_osm_{n}_free_1.shp")

# ---------------- settings ----------------
PIX = 30.0
# v6 weights (client methodology, 1 Dec 2026): LST 35 %, Land cover 25 %, Places people use 15 %,
# Pedestrian movement 15 %, Missing shade 10 %. Temperature + land cover = 60 % so hot open land is found
# even where few people are today; missing shade is kept low so vegetation is not counted twice.
W_HEAT, W_LCC, W_SENS, W_PED, W_SHADE = 0.35, 0.25, 0.15, 0.15, 0.10
LULC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "maps", "lulc_madinah.tif")   # 1 Vegetation, 2 Built-up, 3 Other, 0 NoData
SENS_W = {"Mosques": 3.0, "Schools": 3.0, "Bus_Stations": 2.5, "Shopping_Malls": 2.5}
PARK_W, NABAWI_W, SENS_R = 1.5, 10.0, 300.0
GREEN_FULL, GREEN_WIN = 0.30, 5          # 5 px x 30 m = 150 m window (about 75 m around the spot): the shade people actually walk in
BRK_PCT = [40, 65, 85, 95]
TREE_M2, TREE_SP = 53.0, 8.0             # mean measured crown (Meta/WRI 1 m canopy height), ~8 m across
SP_CLS = {5: 8.0, 4: 10.0, 3: 12.0, 2: 16.0, 1: 24.0, 0: 24.0}
PIECE = 50.0
ST_OFF, HARAM_EXIST_M = 2.5, 420
HARAM = (39.6111, 24.4672)
HW = {"motorway": 12, "motorway_link": 6, "trunk": 12, "trunk_link": 6, "primary": 10, "primary_link": 5,
      "secondary": 8, "secondary_link": 5, "tertiary": 6, "tertiary_link": 4, "residential": 4,
      "unclassified": 4, "living_street": 3, "service": 3}
FOOT = ("footway", "pedestrian", "path", "steps")
GREEN_FC = ('park', 'grass', 'forest', 'orchard', 'recreation_ground', 'meadow', 'allotments', 'nature_reserve', 'scrub')
LBL = {5: "Critical", 4: "Very High", 3: "High", 2: "Moderate", 1: "Low", 0: "Outside"}

UTM = osr.SpatialReference(); UTM.ImportFromEPSG(32637); UTM.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
WGS = osr.SpatialReference(); WGS.ImportFromEPSG(4326); WGS.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
to_utm = osr.CoordinateTransformation(WGS, UTM); to_wgs = osr.CoordinateTransformation(UTM, WGS)

# ---------------- grid ----------------
gds = ogr.Open(GDB)
bnd_l = gds.GetLayerByName("Madinah_City_Boundary")
_bf = bnd_l.GetNextFeature(); bnd = _bf.GetGeometryRef().Clone()
x0, x1, y0, y1 = bnd.GetEnvelope()
x0 = math.floor(x0 / PIX) * PIX - PIX; y1 = math.ceil(y1 / PIX) * PIX + PIX
NX = int(math.ceil((x1 - x0) / PIX)) + 2; NY = int(math.ceil((y1 - y0) / PIX)) + 2
GT = (x0, PIX, 0, y1, 0, -PIX)
log(f"Grid {NX} x {NY} at {PIX:.0f} m")

def mem_raster(dtype=gdal.GDT_Float32):
    r = gdal.GetDriverByName("MEM").Create("", NX, NY, 1, dtype)
    r.SetGeoTransform(GT); r.SetProjection(UTM.ExportToWkt()); return r

def to_utm_layer(src, layer=None, where=None):
    """Copy a layer into memory in UTM 37N, limited to the grid extent."""
    opts = gdal.VectorTranslateOptions(format="Memory", dstSRS="EPSG:32637", layers=[layer] if layer else None,
                                       where=where, spatFilter=None, geometryType="PROMOTE_TO_MULTI")
    ds = gdal.VectorTranslate("", src, options=opts)
    return ds

def rasterize(ds, attr=None, burn=1, all_touched=False, dtype=gdal.GDT_Float32):
    r = mem_raster(dtype)
    o = ["ALL_TOUCHED=TRUE"] if all_touched else []
    if attr: o.append(f"ATTRIBUTE={attr}")
    gdal.RasterizeLayer(r, [1], ds.GetLayer(0), burn_values=[] if attr else [burn], options=o)
    return r.GetRasterBand(1).ReadAsArray().astype(np.float32)

def px(x, y):
    c = ((np.asarray(x) - x0) / PIX).astype(int); r = ((y1 - np.asarray(y)) / PIX).astype(int)
    return np.clip(r, 0, NY - 1), np.clip(c, 0, NX - 1)

mask = rasterize(to_utm_layer(GDB, "Madinah_City_Boundary")) > 0
heat = rasterize(to_utm_layer(GDB, "Heat_Zones_Madinah"), attr="gridcode")
inside = mask & (heat > 0)
log(f"Boundary {mask.sum() * PIX * PIX / 1e6:.0f} km2, with heat data {inside.sum() * PIX * PIX / 1e6:.0f} km2")
H = np.where(heat > 0, (heat - 1) / 6.0, 0)

def norm(v, m, pct=99):
    pos = v[m & (v > 0)]
    hi = np.percentile(pos, pct) if len(pos) else 1
    return np.clip(v / hi, 0, 1)

# ---------------- places people use ----------------
def kern(r):
    n = int(r // PIX); yy, xx = np.mgrid[-n:n + 1, -n:n + 1] * PIX
    d2 = (xx ** 2 + yy ** 2) / r ** 2
    return np.where(d2 < 1, (1 - d2) ** 2, 0)
pts = np.zeros((NY, NX), np.float32); hx, hy, _ = to_utm.TransformPoint(*HARAM)
nab = 0
for fc, w in SENS_W.items():
    for f in gds.GetLayerByName(fc):
        g = f.GetGeometryRef(); nm = (f.GetField("name") or "")
        ww = w
        if fc == "Mosques" and ("النبوي" in nm or "nabawi" in nm.lower()): ww = NABAWI_W; nab += 1
        r, c = px(g.GetX(), g.GetY()); pts[r, c] += ww
for f in gds.GetLayerByName("Parks"):
    p = f.GetGeometryRef().PointOnSurface(); r, c = px(p.GetX(), p.GetY()); pts[r, c] += PARK_W
# v5: the same Overture Maps places as the movement surface (movement_v5.py), same weights:
# extra mosques and schools 3, parks 1.5, malls 2.5, public transport 2.5, shops / hotels / services 1
OV_W = {"Mosque": 3.0, "School": 3.0, "Park": 1.5, "Mall": 2.5, "Bus": 2.5, "Shop": 1.0}
_mv = json.load(open(os.path.join(HERE, "movement_v5.json"), encoding="utf-8"))["extra"]
for k_, lst_ in _mv.items():
    for lon_, lat_, *_ in lst_:
        x_, y_, _ = to_utm.TransformPoint(lon_, lat_); r, c = px(x_, y_); pts[r, c] += OV_W[k_]
log(f"Places: Overture added {sum(len(v) for v in _mv.values())}")
sens = fftconvolve(pts, kern(SENS_R), mode="same")
hp = np.zeros_like(pts); r, c = px(hx, hy); hp[r, c] = NABAWI_W
sens += fftconvolve(hp, kern(SENS_R * 2), mode="same")
sens[sens < 1e-6] = 0
S = norm(sens, inside)
log(f"Places: Nabawi entries {nab}")

# ---------------- people walking ----------------
# v5: destination-based movement surface (movement_v5.py: OSM + Overture destinations within an 800 m walk, on streets)
pmi = np.load(os.path.join(HERE, "movement_rank_30m.npy"))   # 0 = no movement, 1 = busiest (rank)
assert pmi.shape == (NY, NX), f"movement grid {pmi.shape} != {(NY, NX)}"
Wk = np.where(inside, pmi, 0).astype(np.float32)

# ---------------- missing shade ----------------
# existing tree canopy (Meta/WRI 1 m canopy height, treetops + crowns from existing_trees.py) + OSM parks / green land use
ET = np.load(os.path.join(ROOT, "data", "existing_trees", "existing_trees.npz"))
_ex = np.array([to_utm.TransformPoint(float(a), float(b))[:2] for a, b in zip(ET["lat"] * 0 + ET["lon"], ET["lat"])])
er, ec = px(_ex[:, 0], _ex[:, 1])
can_m2 = np.zeros((NY, NX), np.float32); np.add.at(can_m2, (er, ec), ET["crown"].astype(np.float32))
can_share = uniform_filter(np.clip(can_m2 / (PIX * PIX), 0, 1), GREEN_WIN)       # tree canopy share within ~75 m
green = rasterize(to_utm_layer(gf("landuse_a"), where="fclass IN (%s)" % ",".join(f"'{x}'" for x in GREEN_FC)))
gshare = uniform_filter((green > 0).astype(np.float32), GREEN_WIN)
# 30 % canopy within the neighbourhood = fully shaded (the "30" of the 3-30-300 urban forestry rule, Konijnendijk 2021)
D = 1 - np.clip(np.maximum(can_share, gshare) / GREEN_FULL, 0, 1)
log(f"Existing trees {len(_ex)}; canopy {can_m2[mask].sum() / 1e6:.1f} km2 in boundary")

# ---------------- missing vegetation (v6) ----------------
# Sentinel-2 L2A Feb 2026, Random Forest land cover (Madinah_LULC_Technical_Report.docx): 10 m pixels on the same
# UTM 37N grid, read as the share of each 30 m cell (3 x 3 pixels, exact).
_lu = gdal.Translate("", LULC, format="VRT", projWin=[x0, y1, x0 + NX * PIX, y1 - NY * PIX], width=NX * 3, height=NY * 3)
_la = _lu.GetRasterBand(1).ReadAsArray(); _lu = None
def _sh(v): return (_la == v).reshape(NY, 3, NX, 3).mean(axis=(1, 3)).astype(np.float32)
VEG, BLT, OTH, LVAL = _sh(1), _sh(2), _sh(3), 1 - _sh(0); del _la
vshare = uniform_filter(VEG, GREEN_WIN)                 # vegetation share within ~75 m
# Missing shade (v6): Sentinel-2 vegetation counts as green cover exactly like the existing tree canopy and OSM green
GREEN = np.maximum.reduce([can_share, gshare, vshare])
D = 1 - np.clip(GREEN / GREEN_FULL, 0, 1)
# Land cover score: Built-up = Other (open land) = 1. Vegetation gets a lower score taken from the measurement itself:
# the mean surface heat of pure vegetation cells divided by that of pure built-up / open cells (how much cooler it is).
_pv = inside & (VEG >= 0.9); _pn = inside & (VEG <= 0.1)
VEG_SCORE = round(float(H[_pv].mean() / H[_pn].mean()), 2)
LC = np.clip(BLT + OTH + VEG * VEG_SCORE + (1 - LVAL), 0, 1).astype(np.float32)
LCR = np.ones_like(LC)   # land cover score of the not-green part of each cell (built-up = open land = 1); vegetation is cut below
log(f"Land cover score: built-up 1, open land 1, vegetation {VEG_SCORE} (heat {H[_pv].mean():.3f} vs {H[_pn].mean():.3f}, "
    f"{_pv.sum()} / {_pn.sum()} pure cells)")
log(f"LULC: covers {(LVAL * mask).sum() * PIX * PIX / 1e6:.1f} km2 of the boundary; vegetation {(VEG * mask).sum() * PIX * PIX / 1e6:.1f} km2, "
    f"built-up {(BLT * mask).sum() * PIX * PIX / 1e6:.1f} km2, other {(OTH * mask).sum() * PIX * PIX / 1e6:.1f} km2")

P = np.where(inside, W_HEAT * H + W_LCC * LCR + W_SENS * S + W_PED * Wk + W_SHADE * D, 0).astype(np.float32)
# exclude what is already green, the same way for both sources: the share of each 30 m cell under existing tree
# canopy (Meta/WRI) or Sentinel-2 vegetation is cut from the priority ("Restricted" in a weighted overlay).
FC = np.clip(np.maximum(can_m2 / (PIX * PIX), VEG), 0, 1)
P = (P * (1 - FC)).astype(np.float32)
OPEN = np.where(inside, 1 - FC, 0)          # not-yet-green share of each cell (for areas)

# ---------------- roads ----------------
log("Roads ...")
rds = to_utm_layer(gf("roads"))
bnd_buf = bnd.Buffer(50)
roads = []
for f in rds.GetLayer(0):
    g = f.GetGeometryRef()
    if g is None or not g.Intersects(bnd_buf): continue
    fc = f.GetField("fclass") or "unknown"
    gi = g.Intersection(bnd_buf) if not bnd_buf.Contains(g) else g
    for k in range(max(gi.GetGeometryCount(), 1)):
        part = gi.GetGeometryRef(k) if gi.GetGeometryCount() else gi
        if part is None or part.GetGeometryType() not in (ogr.wkbLineString, ogr.wkbLineString25D): continue
        P_ = np.array(part.GetPoints())[:, :2]
        if len(P_) >= 2: roads.append((fc, P_))
log(f"  road parts {len(roads)}")
rv, rh, jdeg = [], [], {}
for fc, pts_ in roads:
    hw = 0.0 if fc in FOOT else float(HW.get(fc, 3.0))
    wk = fc not in ("motorway", "motorway_link", "trunk", "trunk_link")
    if hw > 0 and wk:
        for q, (x, y) in enumerate(pts_):
            kk = (round(x), round(y)); d0 = jdeg.get(kk, (0, 0.0))
            jdeg[kk] = (d0[0] + (1 if q in (0, len(pts_) - 1) else 2), max(d0[1], hw))
    for (xa, ya), (xb, yb) in zip(pts_[:-1], pts_[1:]):
        n = max(1, int(math.hypot(xb - xa, yb - ya) // 4)); fr = np.arange(n) / n
        rv.append(np.c_[xa + (xb - xa) * fr, ya + (yb - ya) * fr]); rh += [hw] * n
rv = np.vstack(rv); rh = np.array(rh); rtree = cKDTree(rv)
_jxy = np.array([k for k, (d, _) in jdeg.items() if d >= 3], float); jtree = cKDTree(_jxy)

def street_ok(fc):
    return not (fc in FOOT or fc in ("motorway", "motorway_link", "trunk", "trunk_link", "service", "unknown")
                or fc.startswith("track") or fc in ("cycleway", "bridleway"))

# class breaks by share of street length (samples every 10 m)
samp = []
for fc, pts_ in roads:
    if not street_ok(fc): continue
    seg = np.hypot(*np.diff(pts_, axis=0).T); cum = np.r_[0, np.cumsum(seg)]
    if cum[-1] < 1: continue
    d = np.arange(5, cum[-1], 10.0)
    k = np.clip(np.searchsorted(cum, d) - 1, 0, len(seg) - 1); fr = (d - cum[k]) / np.maximum(seg[k], 1e-6)
    samp.append(np.c_[pts_[k, 0] + (pts_[k + 1, 0] - pts_[k, 0]) * fr, pts_[k, 1] + (pts_[k + 1, 1] - pts_[k, 1]) * fr])
samp = np.vstack(samp); sr, sc = px(samp[:, 0], samp[:, 1])
sP = P[sr, sc]; sP = sP[inside[sr, sc]]
brk = np.percentile(sP, BRK_PCT)
C = np.where(inside, np.digitize(P, brk) + 1, 0).astype(np.uint8)
log("Breaks " + ", ".join(f"{b:.3f}" for b in brk) + f"  (street samples {len(sP)})")
for c in range(5, 0, -1): log(f"  {LBL[c]:<10} {OPEN[C == c].sum() * PIX * PIX / 1e6:7.1f} km2 (unshaded)")
log(f"  existing canopy + vegetation excluded {(FC * inside).sum() * PIX * PIX / 1e6:.1f} km2")

# ---------------- check against Sentinel-2 land cover (v6) ----------------
# 1) the heat map: vegetated ground should be cooler; 2) the priority: the top classes should be built-up, not green
CHK = {"heat": {}, "prio": {}}
for k in range(1, 8):
    m = inside & (heat == k)
    if m.sum(): CHK["heat"][str(k)] = {"km2": round(float(m.sum() * PIX * PIX / 1e6), 1), "veg": round(float(VEG[m].mean() * 100), 1),
                                       "built": round(float(BLT[m].mean() * 100), 1), "other": round(float(OTH[m].mean() * 100), 1)}
for c in range(1, 6):
    m = C == c; w = OPEN[m]
    if w.sum(): CHK["prio"][str(c)] = {k: round(float((a[m] * w).sum() / w.sum() * 100), 1) for k, a in (("veg", VEG), ("built", BLT), ("other", OTH))}
_m = inside & np.isfinite(H)
CHK["r_heat_veg"] = round(float(np.corrcoef(H[_m], vshare[_m])[0, 1]), 2)
_hv = C >= 4; CHK["hv_built"] = round(float((BLT[_hv] * OPEN[_hv]).sum() / OPEN[_hv].sum() * 100), 1)
CHK["hv_veg"] = round(float((VEG[_hv] * OPEN[_hv]).sum() / OPEN[_hv].sum() * 100), 1)
_cool = inside & (heat <= 3); CHK["cool_veg"] = round(float(VEG[_cool].mean() * 100), 1)
_hot = inside & (heat >= 6); CHK["hot_veg"] = round(float(VEG[_hot].mean() * 100), 1)
for k, v in CHK["heat"].items(): log(f"  heat class {k}: {v}")
for k, v in CHK["prio"].items(): log(f"  {LBL[int(k)]:<10} land cover {v}")
log(f"  check: Critical+Very High built-up {CHK['hv_built']} %, vegetation {CHK['hv_veg']} %; coolest heat classes {CHK['cool_veg']} % vegetation, "
    f"hottest {CHK['hot_veg']} %; corr heat vs green {CHK['r_heat_veg']}")

# v6: no new trees (client request 1 Dec 2026): the street / site tree plan is not computed or shown.

# ---------------- web layers (EPSG:3857 PNG overlays) ----------------
def warp(arr, resample, res=PIX):
    src = mem_raster(gdal.GDT_Float32); src.GetRasterBand(1).WriteArray(arr.astype(np.float32))   # (setting a band nodata on a MEM source empties the warp output)
    out = gdal.Warp("", src, format="MEM", dstSRS="EPSG:3857", resampleAlg=resample, xRes=res, yRes=res, srcNodata=-1, dstNodata=-1)
    a = out.GetRasterBand(1).ReadAsArray(); gt = out.GetGeoTransform()
    return a, gt
def corners(gt, shape):
    m = osr.SpatialReference(); m.ImportFromEPSG(3857); m.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    t = osr.CoordinateTransformation(m, WGS); h, w = shape
    xs = [gt[0], gt[0] + w * gt[1]]; ys = [gt[3], gt[3] + h * gt[5]]
    c = [t.TransformPoint(xs[0], ys[0]), t.TransformPoint(xs[1], ys[0]), t.TransformPoint(xs[1], ys[1]), t.TransformPoint(xs[0], ys[1])]
    return [[round(p[0], 9), round(p[1], 9)] for p in c]
def hex2rgb(h): h = h.lstrip('#'); return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
def png(rgba):
    h, w, _ = rgba.shape
    m = gdal.GetDriverByName("MEM").Create("", w, h, 4, gdal.GDT_Byte)
    for i in range(4): m.GetRasterBand(i + 1).WriteArray(rgba[:, :, i])
    gdal.GetDriverByName("PNG").CreateCopy("/vsimem/o.png", m, options=["ZLEVEL=9"])
    f = gdal.VSIFOpenL("/vsimem/o.png", "rb"); gdal.VSIFSeekL(f, 0, 2); n = gdal.VSIFTellL(f); gdal.VSIFSeekL(f, 0, 0)
    b = gdal.VSIFReadL(1, n, f); gdal.VSIFCloseL(f); gdal.Unlink("/vsimem/o.png")
    return "data:image/png;base64," + base64.b64encode(b).decode()
def ramp(v, valid, stops):
    v = np.clip(v, 0, 1); out = np.zeros(v.shape + (4,), np.uint8)
    xs = [s[0] for s in stops]
    for ch in range(3): out[..., ch] = np.interp(v, xs, [hex2rgb(s[1])[ch] for s in stops])
    out[..., 3] = np.where(valid, np.interp(v, xs, [s[2] for s in stops]), 0)
    return out

CPI_COL = {1: "#fde68a", 2: "#fbbf24", 3: "#f97316", 4: "#dc2626", 5: "#a50026"}   # Critical = #A50026 (client)
layers = {}
# Missing shade is drawn at 10 m with every existing tree crown cut out (transparent),
# so the area under existing canopy does not show at all in that layer.
FINE = 10.0
cw, gt = warp(np.where(inside, C, -1), "near")
_s10, gtF = warp(np.where(inside, D, -1), "bilinear", FINE)
def canopy_cover(gt, shape):
    """share of each fine 3857 pixel covered by existing crowns (circles of the measured crown area), 4x4 sub-samples"""
    h_, w_ = shape; cov = np.zeros(shape, np.float32)
    mx = np.radians(ET["lon"]) * 6378137.0; my = np.log(np.tan(np.pi / 4 + np.radians(ET["lat"]) / 2)) * 6378137.0
    k = 1 / np.cos(np.radians(ET["lat"]))                      # mercator scale
    rr = np.sqrt(np.maximum(ET["crown"], 4) / np.pi) * k / gt[1]
    cx = (mx - gt[0]) / gt[1]; cy = (my - gt[3]) / gt[5]
    sub = (np.arange(4) + 0.5) / 4
    for oy in range(-2, 3):
        for ox in range(-2, 3):
            pc = np.floor(cx).astype(int) + ox; pr = np.floor(cy).astype(int) + oy
            ok = (pc >= 0) & (pr >= 0) & (pc < w_) & (pr < h_)
            frac = np.zeros(len(cx), np.float32)
            for sy in sub:
                for sx in sub:
                    frac += (((pc + sx - cx) ** 2 + (pr + sy - cy) ** 2) < rr ** 2) / 16.0
            m = ok & (frac > 0)
            np.add.at(cov, (pr[m], pc[m]), frac[m])
    return np.clip(cov, 0, 1)
CUT = canopy_cover(gtF, _s10.shape) >= 0.5
# v6: Sentinel-2 vegetation pixels on the same fine grid (nearest 10 m pixel), cut out of the "missing vegetation" layer
_h, _w = _s10.shape
_v10 = gdal.Warp("", LULC, format="MEM", dstSRS="EPSG:3857", outputBounds=(gtF[0], gtF[3] + gtF[5] * _h, gtF[0] + gtF[1] * _w, gtF[3]),
                 width=_w, height=_h, resampleAlg="near")
L10 = _v10.GetRasterBand(1).ReadAsArray(); _v10 = None
log(f"  fine grid {cw.shape}, crown pixels cut {CUT.sum()} ({CUT.sum() * (FINE * math.cos(math.radians(24.47))) ** 2 / 1e6:.1f} km2)")
rgba = np.zeros(cw.shape + (4,), np.uint8)
for c, col in CPI_COL.items():
    m = cw == c; rgba[m, :3] = hex2rgb(col); rgba[m, 3] = 255
layers["prio"] = {"img": png(rgba), "co": corners(gt, cw.shape)}
for k, arr, stops in [
    ("sens", S, [(0, "#ecfeff", 0), (0.02, "#a5f3fc", 90), (0.3, "#22d3ee", 190), (1, "#0e7490", 240)]),
    ("walk", Wk, [(0, "#fef9c3", 0), (0.05, "#fde68a", 90), (0.4, "#f59e0b", 190), (1, "#b45309", 240)]),
    ("shade", D, [(0, "#e7e5e4", 0), (0.3, "#d6d3d1", 60), (0.7, "#a8a29e", 170), (1, "#57534e", 225)])]:
    if k == "shade":
        a, gt2 = warp(np.where(inside, arr, -1), "near", FINE); im = ramp(a, a >= 0, stops); im[CUT, 3] = 0
        assert a.shape == L10.shape; im[L10 == 1, 3] = 0     # v6: Sentinel-2 vegetation pixels cut out too (already green)
    else:
        a, gt2 = warp(np.where(inside, arr, -1), "near"); im = ramp(a, a >= 0, stops)   # v6: each 30 m cell drawn with its own value
    layers[k] = {"img": png(im), "co": corners(gt2, a.shape)}
# Land cover layer: the 10 m Sentinel-2 classes inside the boundary (vegetation / built-up / open land)
LCC_COL = {1: "#006400", 2: "#fa0000", 3: "#b4b4b4"}   # ESA WorldCover palette (client): tree cover, built-up, bare

_in10, _ = warp(np.where(inside, 1, -1), "near", FINE); assert _in10.shape == L10.shape
im = np.zeros(L10.shape + (4,), np.uint8)
for c_, col in LCC_COL.items():
    m_ = (L10 == c_) & (_in10 > 0); im[m_, :3] = hex2rgb(col); im[m_, 3] = 255   # 40 % transparency is set on the map layer (opacity 0.6)
layers["lcc"] = {"img": png(im), "co": corners(gtF, L10.shape)}
for k, v in layers.items(): log(f"  layer {k}: {len(v['img']) / 1e6:.2f} MB")

# click lookup grid (v6): every 30 m cell, nearest = the cell's own value, on exactly the grid of the "prio" layer,
# so the click card always describes the cell whose colour is under the cursor. Only cells inside the heat map are
# stored (bit mask + values in mask order) to keep the page small.
lk = {}; _msk = None
# the score parts (s, w, d, f, l) and the priority p are stored in 1/250 steps so the click card adds up to the cell's score
for k, arr, sc_ in [("h", heat, 1), ("s", S, 250), ("w", Wk, 250), ("d", D, 250), ("p", P, 250), ("c", C, 1),
                    ("e", GREEN, 100), ("f", FC, 250), ("l", LCR, 250), ("b", BLT, 100), ("q", VEG, 100), ("o", OTH, 100)]:
    a, g = warp(np.where(inside, arr, -1), "near")
    if _msk is None:
        _msk = a >= 0; assert a.shape == cw.shape and tuple(g) == tuple(gt), "lookup grid != prio layer grid"
    b = np.where(a < 0, 255, np.clip(np.round(a * sc_), 0, 254)).astype(np.uint8)
    lk[k] = base64.b64encode(b[_msk].tobytes()).decode()
lk["m"] = base64.b64encode(np.packbits(_msk.ravel()).tobytes()).decode()
lk_gt = [g[0], g[1], g[3], g[5]]; lk_shape = list(a.shape)
log(f"  lookup grid {lk_shape} at 30 m, {int(_msk.sum())} cells, {sum(len(v) for v in lk.values()) / 1e6:.1f} MB")
rank = [round(float(x) * 250) for x in np.percentile(sP, np.arange(0, 101))]

# ---------------- web data ----------------
log("Writing web data ...")
d = json.load(open(V3, encoding="utf-8"))
for k in ("zcpi", "ztree", "zpmi", "umb", "suit"): d.pop(k, None)
heatj = json.load(open(os.path.join(HERE, "heat_zones.json"), encoding="utf-8"))
d["heat"] = heatj
d["layers"] = layers
d["look"] = {"gt": lk_gt, "shape": lk_shape, **lk, "rank": rank}
def pack(xy):
    out = []
    for x, y in xy:
        lon, lat, _ = to_wgs.TransformPoint(float(x), float(y))
        out += [int(round((lon - 39.3) * 1e5)), int(round((lat - 24.2) * 1e5))]
    return {"o": [39.3, 24.2], "p": out}
# v6: no new trees in the data (no street trees, no site trees, no tree plan)
d.pop("stree", None); d["trees_p"] = {"type": "FeatureCollection", "features": []}
# existing trees for the web map: position, height (m), crown (m2)
_e = pack(_ex); d["etree"] = {"o": _e["o"], "p": _e["p"], "h": [int(v) for v in ET["h"]], "c": [int(round(v)) for v in ET["crown"]]}
d["plan"]["existing"] = {"n": int(len(_ex)), "canopy_km2": round(float(can_m2[mask].sum() / 1e6), 1)}
d["plan"] = {"existing": d["plan"]["existing"], "top": [],
             "weights": {"heat": 35, "lcc": 25, "places": 15, "walking": 15, "shade": 10}, "veg_score": VEG_SCORE}
d["lulc"] = CHK
st = d["stats"]
st["cpi_km2"] = {str(c): round(float(OPEN[C == c].sum() * PIX * PIX / 1e6), 1) for c in range(1, 6)}
st["veg_km2"] = round(float((VEG * inside).sum() * PIX * PIX / 1e6), 1)
st["built_km2"] = round(float((BLT * inside).sum() * PIX * PIX / 1e6), 1)
st["canopy_excluded_km2"] = round(float((FC * inside).sum() * PIX * PIX / 1e6), 1)
st["green_cut"] = {"canopy_km2": round(float((np.clip(can_m2 / (PIX * PIX), 0, 1) * inside).sum() * PIX * PIX / 1e6), 1),
                   "veg_km2": round(float((VEG * inside).sum() * PIX * PIX / 1e6), 1),
                   "total_km2": round(float((FC * inside).sum() * PIX * PIX / 1e6), 1)}
st["cpi_counts"] = {str(c): int((C == c).sum()) for c in range(1, 6)}
st["cpi_breaks"] = [round(float(b), 3) for b in brk]
st["heat_km2"] = {str(int(k)): round(float(((heat == k) & mask).sum() * PIX * PIX / 1e6), 1) for k in range(1, 8)}
st["generated"] = datetime.date.today().isoformat()
# v5: the places list = OSM sites + the same Overture places used in the analysis (movement_v5.py), inside the heat map
for f in d["sites"]["features"]: f["properties"]["src"] = "OpenStreetMap"
for k_, lst_ in _mv.items():
    for lon_, lat_, nm_, cat_ in lst_:
        x_, y_, _ = to_utm.TransformPoint(lon_, lat_); r_, c_ = px(x_, y_)
        if not inside[r_, c_]: continue
        d["sites"]["features"].append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon_, lat_]},
            "properties": {"cat": k_, "name": nm_, "t": cat_.replace("_", " "), "src": "Overture Maps", "id": len(d["sites"]["features"])}})
# site tiers from the new priority at the site location
for f in d["sites"]["features"]:
    lon, lat = f["geometry"]["coordinates"]; x, y, _ = to_utm.TransformPoint(lon, lat); r_, c_ = px(x, y)
    pr = f["properties"]; pr["c"] = int(C[r_, c_]) or 1; pr["h"] = int(heat[r_, c_])
    pr["v"] = round(float(P[r_, c_]), 3); pr["s"] = round(float(S[r_, c_]), 2); pr["p"] = round(float(Wk[r_, c_]), 2); pr["sh"] = round(float(D[r_, c_]), 2); pr["lc"] = round(float(LCR[r_, c_]), 2)
    pr["score"] = round(pr["v"] * 100, 1)       # v5: score = this map's priority at the site (was the v3 CPI score)
# top 40 lists and counts per category from the merged places
_F = d["sites"]["features"]
def _top(sel):
    s_ = sorted((f for f in _F if sel(f["properties"])), key=lambda f: -f["properties"]["score"])[:40]
    return [{"id": f["properties"]["id"], "name": f["properties"]["name"], "cat": f["properties"]["cat"], "score": f["properties"]["score"],
             "c": f["properties"]["c"], "lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]} for f in s_]
d["top"] = {"all": _top(lambda p: True), **{k: _top(lambda p, k=k: p["cat"] == k) for k in ("Mosque", "School", "Bus", "Mall", "Park", "Shop")}}
st["cats"] = {k: {"n": sum(f["properties"]["cat"] == k for f in _F), "hi": sum(f["properties"]["cat"] == k and f["properties"]["c"] >= 4 for f in _F)}
              for k in ("Mosque", "School", "Bus", "Mall", "Park", "Shop")}
log(f"Places list: {len(_F)} ({', '.join(f'{k} {v[chr(110)]}' for k, v in st['cats'].items())})")
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
log(f"{OUT}  {os.path.getsize(OUT) / 1e6:.1f} MB")
