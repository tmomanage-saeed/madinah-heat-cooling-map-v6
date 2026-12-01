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
v = np.where(R > 0, np.clip(gaussian_filter(R, 1.0), 0.001, 1), 0)
valid = mask & (R > 0)
# PMI colours (Very Low -> Very High) as a continuous ramp
# colours reversed on client request (Very Low = gold, Very High = deep purple); opacity still rises with movement
# v6: one clear colour per class, changing at the class breaks (rank 0.40 / 0.65 / 0.85 / 0.95) so that
# High (#9a2f9e) and Very High (#2b1660) are easy to tell apart (client request 1 Dec 2026)
stops = [(0.0, "#ffd166", 0), (0.06, "#ffd166", 160), (0.38, "#ffd166", 170), (0.42, "#f4895f", 180), (0.63, "#f4895f", 185),
         (0.67, "#d6456b", 195), (0.83, "#d6456b", 205), (0.87, "#9a2f9e", 220), (0.935, "#9a2f9e", 225), (0.965, "#2b1660", 240), (1.0, "#2b1660", 245)]
rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]
xs = [s[0] for s in stops]
src = mem(); src.GetRasterBand(1).WriteArray(np.where(valid, v, -1).astype(np.float32))
w = gdal.Warp("", src, format="MEM", dstSRS="EPSG:3857", resampleAlg="bilinear", xRes=PIX, yRes=PIX, srcNodata=-1, dstNodata=-1)
a = w.GetRasterBand(1).ReadAsArray(); gt = w.GetGeoTransform()
out = np.zeros(a.shape + (4,), np.uint8)
for ch in range(3): out[..., ch] = np.interp(a, xs, [rgb(s[1])[ch] for s in stops])
out[..., 3] = np.where(a >= 0, np.interp(a, xs, [s[2] for s in stops]), 0)
m = gdal.GetDriverByName("MEM").Create("", a.shape[1], a.shape[0], 4, gdal.GDT_Byte)
for i in range(4): m.GetRasterBand(i + 1).WriteArray(out[..., i])
gdal.GetDriverByName("PNG").CreateCopy("/vsimem/p.png", m, options=["ZLEVEL=9"])
fh = gdal.VSIFOpenL("/vsimem/p.png", "rb"); gdal.VSIFSeekL(fh, 0, 2); n = gdal.VSIFTellL(fh); gdal.VSIFSeekL(fh, 0, 0); b = gdal.VSIFReadL(1, n, fh); gdal.VSIFCloseL(fh)
merc = osr.SpatialReference(); merc.ImportFromEPSG(3857); merc.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
wgs = osr.SpatialReference(); wgs.ImportFromEPSG(4326); wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
t = osr.CoordinateTransformation(merc, wgs); h_, w_ = a.shape
xa, xb, ya, yb = gt[0], gt[0] + w_ * gt[1], gt[3], gt[3] + h_ * gt[5]
co = [[round(p[0], 6), round(p[1], 6)] for p in (t.TransformPoint(xa, ya), t.TransformPoint(xb, ya), t.TransformPoint(xb, yb), t.TransformPoint(xa, yb))]
d = json.load(open(OUT, encoding="utf-8"))
d["layers"]["pmi"] = {"img": "data:image/png;base64," + base64.b64encode(b).decode(), "co": co}
# v5 extras: Overture points, hotspot numbers, and a 90 m lon/lat grid of the movement rank for the click popup
mv = json.load(open(os.path.join(H, "movement_v5.json"), encoding="utf-8"))
d["places_v5"] = mv["extra"]
d["stats"]["hot_km2"] = mv["hot_km2"]; d["stats"]["hot_n"] = mv["hot_n"]; d["stats"]["move_none_km2"] = mv["none_km2"]
rs = mem(); rs.GetRasterBand(1).WriteArray(np.where(mask, R, -1).astype(np.float32))
g9 = gdal.Warp("", rs, format="MEM", dstSRS="EPSG:4326", resampleAlg="max", xRes=0.0009, yRes=0.0009, srcNodata=-1, dstNodata=-1)
a9 = g9.GetRasterBand(1).ReadAsArray(); t9 = g9.GetGeoTransform()
u8 = np.where(a9 > 0, np.clip(np.round(a9 * 254) + 1, 1, 255), 0).astype(np.uint8)
d["mgrid"] = {"x0": t9[0], "y1": t9[3], "dx": t9[1], "dy": -t9[5], "w": int(a9.shape[1]), "h": int(a9.shape[0]), "v": base64.b64encode(u8.tobytes()).decode()}
json.dump(d, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("pmi layer", round(len(b) / 1e3), "KB", "valid km2", round(valid.sum() * PIX * PIX / 1e6))
