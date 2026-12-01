# Map 02 colour layer: Pedestrian Movement Index as a smooth 30 m surface (no hexagons, no circles).
# The 250 m PMI grid is rasterised at 30 m and smoothed (Gaussian, sigma 120 m) so the colour follows
# the built-up area instead of cell edges. Added to madinah_data_v4.json as layers["pmi"].
import os, json, math, base64
import numpy as np
from osgeo import gdal, ogr, osr
from scipy.ndimage import gaussian_filter
gdal.UseExceptions(); ogr.UseExceptions()
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
GDB = os.path.join(ROOT, "Madinah_City.gdb"); OUT = os.path.join(H, "madinah_data_v4.json")
PIX = 30.0
UTM = osr.SpatialReference(); UTM.ImportFromEPSG(32637)
ds = ogr.Open(GDB); f = ds.GetLayerByName("Madinah_City_Boundary").GetNextFeature(); g = f.GetGeometryRef()
x0, x1, y0, y1 = g.GetEnvelope()
x0 = math.floor(x0 / PIX) * PIX - PIX; y1 = math.ceil(y1 / PIX) * PIX + PIX
NX = int(math.ceil((x1 - x0) / PIX)) + 2; NY = int(math.ceil((y1 - y0) / PIX)) + 2
GT = (x0, PIX, 0, y1, 0, -PIX)
def mem():
    r = gdal.GetDriverByName("MEM").Create("", NX, NY, 1, gdal.GDT_Float32); r.SetGeoTransform(GT); r.SetProjection(UTM.ExportToWkt()); return r
def ras(layer, attr=None):
    v = gdal.VectorTranslate("", GDB, options=gdal.VectorTranslateOptions(format="Memory", dstSRS="EPSG:32637", layers=[layer]))
    r = mem(); gdal.RasterizeLayer(r, [1], v.GetLayer(0), burn_values=[] if attr else [1], options=[f"ATTRIBUTE={attr}"] if attr else [])
    return r.GetRasterBand(1).ReadAsArray()
mask = ras("Madinah_City_Boundary") > 0
# v5: movement rank from movement_v5.py (destinations within an 800 m walk, on streets); light 30 m smoothing for display
R = np.load(os.path.join(H, "movement_rank_30m.npy")); assert R.shape == mask.shape
# v6: no smoothing; every 30 m cell is drawn with its own movement rank (the value Map 01 uses)
v = np.where(R > 0, np.clip(R, 0.001, 1), 0)
valid = mask & (R > 0)
# PMI colours (Very Low -> Very High) as a continuous ramp
# colours reversed on client request (Very Low = gold, Very High = deep purple); opacity still rises with movement
# v6: one clear colour per class, changing at the class breaks (rank 0.40 / 0.65 / 0.85 / 0.95) so that
# High (#9a2f9e) and Very High (#2b1660) are easy to tell apart (client request 1 Dec 2026)
# class of every cell, computed once and used for both the colour and the click popup (breaks = movement_v5.py classes)
BRK = [0.40, 0.65, 0.85, 0.95]
PAL = {1: "#ffd166", 2: "#f4895f", 3: "#d6456b", 4: "#9a2f9e", 5: "#2b1660"}
stops = [(0.0, "#ffd166", 0), (0.06, "#ffd166", 160), (0.40, "#ffd166", 175), (0.65, "#ffd166", 190), (0.85, "#ffd166", 215), (1.0, "#ffd166", 245)]   # opacity only
rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
xs = [s[0] for s in stops]
src = mem(); src.GetRasterBand(1).WriteArray(np.where(valid, v, -1).astype(np.float32))
w = gdal.Warp("", src, format="MEM", dstSRS="EPSG:3857", resampleAlg="near", xRes=PIX, yRes=PIX, srcNodata=-1, dstNodata=-1)
a = w.GetRasterBand(1).ReadAsArray(); gt = w.GetGeoTransform()
out = np.zeros(a.shape + (4,), np.uint8)
K = np.where(a > 0, np.digitize(a, BRK) + 1, 0).astype(np.uint8)
for k_, h_ in PAL.items(): out[K == k_, :3] = rgb(h_)
out[..., 3] = np.where(a >= 0, np.interp(a, xs, [s[2] for s in stops]), 0)
m = gdal.GetDriverByName("MEM").Create("", a.shape[1], a.shape[0], 4, gdal.GDT_Byte)
for i in range(4): m.GetRasterBand(i + 1).WriteArray(out[..., i])
gdal.GetDriverByName("PNG").CreateCopy("/vsimem/p.png", m, options=["ZLEVEL=9"])
fh = gdal.VSIFOpenL("/vsimem/p.png", "rb"); gdal.VSIFSeekL(fh, 0, 2); n = gdal.VSIFTellL(fh); gdal.VSIFSeekL(fh, 0, 0); b = gdal.VSIFReadL(1, n, fh); gdal.VSIFCloseL(fh)
merc = osr.SpatialReference(); merc.ImportFromEPSG(3857); merc.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
wgs = osr.SpatialReference(); wgs.ImportFromEPSG(4326); wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
t = osr.CoordinateTransformation(merc, wgs); h_, w_ = a.shape
xa, xb, ya, yb = gt[0], gt[0] + w_ * gt[1], gt[3], gt[3] + h_ * gt[5]
co = [[round(p[0], 9), round(p[1], 9)] for p in (t.TransformPoint(xa, ya), t.TransformPoint(xb, ya), t.TransformPoint(xb, yb), t.TransformPoint(xa, yb))]
d = json.load(open(OUT, encoding="utf-8"))
d["layers"]["pmi"] = {"img": "data:image/png;base64," + base64.b64encode(b).decode(), "co": co}
# v5 extras: Overture points, hotspot numbers
mv = json.load(open(os.path.join(H, "movement_v5.json"), encoding="utf-8"))
d["places_v5"] = mv["extra"]
d["stats"]["hot_km2"] = mv["hot_km2"]; d["stats"]["hot_n"] = mv["hot_n"]; d["stats"]["move_none_km2"] = mv["none_km2"]
# click grid (v6): the same 30 m EPSG:3857 cells as the colour image, stored for cells with movement only
_m = a > 0
pct = np.clip(np.floor(a[_m] * 100), 0, 100).astype(np.uint8)          # "busier than x %" of the places with movement
d["mgrid"] = {"gt": [gt[0], gt[1], gt[3], gt[5]], "w": int(a.shape[1]), "h": int(a.shape[0]),
              "m": base64.b64encode(np.packbits(_m.ravel()).tobytes()).decode(),
              "v": base64.b64encode(pct.tobytes()).decode(), "k": base64.b64encode(K[_m].tobytes()).decode()}
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("pmi layer", round(len(b) / 1e3), "KB", "valid km2", round(valid.sum() * PIX * PIX / 1e6))
