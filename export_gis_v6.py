# -*- coding: utf-8 -*-
"""
Export every layer of the v6 dashboard (index.html) to GIS files with the dashboard's own colours, for ArcGIS Pro.

Source: madinah_data_v4.json (the exact data embedded in the dashboard; nothing is recomputed).
Output: C:\\GIS\\Madinah_Map\\GIS_Export_v6
  Madinah_Cooling_v6.gdb       vector layers (WGS 84, as on the dashboard)
  rasters\\0x_*.tif             the dashboard's raster layers, pixel for pixel (RGBA, Web Mercator), so the colours are identical
  rasters\\values\\*.tif         the 30 m cell values behind the click card (class codes / scores 0-100), with colour tables
  Map01_Cooling_Priority.mapx  ArcGIS Pro map: Map 01 of the dashboard, every layer styled with the dashboard colours
  Map02_Pedestrian_Movement.mapx
Open in ArcGIS Pro: Insert > Import Map > select the .mapx (or drag the .mapx onto the Pro window).
RUN: "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" -I export_gis_v6.py
"""
import os, json, math, base64, shutil, uuid
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions(); ogr.UseExceptions()
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "GIS_Export_v6")
GDB = os.path.join(OUT, "Madinah_Cooling_v6.gdb")
RD = os.path.join(OUT, "rasters"); VD = os.path.join(RD, "values")
def log(m): print(m, flush=True)

D = json.load(open(os.path.join(HERE, "madinah_data_v4.json"), encoding="utf-8"))
if os.path.exists(OUT): shutil.rmtree(OUT)
os.makedirs(VD)

# ---------------- dashboard colours (template_v4.html) ----------------
HEAT_COL = {1: '#5b5ea6', 2: '#6f94c8', 3: '#9ec5e0', 4: '#fdbf86', 5: '#f6936e', 6: '#e35d5c', 7: '#b6244f'}
HEAT_LBL = {h: f"{30 + 5 * h}-{35 + 5 * h} °C" for h in HEAT_COL}
CPI_COL = {1: '#fde68a', 2: '#fbbf24', 3: '#f97316', 4: '#dc2626', 5: '#a50026'}
CPI_LBL = {1: 'Low', 2: 'Moderate', 3: 'High', 4: 'Very High', 5: 'Critical'}
PMI_COL = {1: '#ffd166', 2: '#f4895f', 3: '#d6456b', 4: '#9a2f9e', 5: '#2b1660'}
PMI_LBL = {1: 'Very Low', 2: 'Low', 3: 'Medium', 4: 'High', 5: 'Very High'}
LCC_COL = {1: '#006400', 2: '#fa0000', 3: '#b4b4b4'}
LCC_LBL = {1: 'Vegetation (cut out, already green)', 2: 'Built-up (score 1)', 3: 'Open land: bare, rock, sand (score 1)'}
CAT = {'Mosque': ('#2dd4bf', 'Mosques'), 'School': ('#a78bfa', 'Schools'), 'Bus': ('#38bdf8', 'Bus / rail stations & stops'),
       'Mall': ('#f472b6', 'Shopping malls'), 'Park': ('#4ade80', 'Parks / playgrounds'), 'Shop': ('#fbbf24', 'Shops, hotels & services')}
RAMP = {"sens": [(0, "#ecfeff"), (0.02, "#a5f3fc"), (0.3, "#22d3ee"), (1, "#0e7490")],
        "walk": [(0, "#fef9c3"), (0.05, "#fde68a"), (0.4, "#f59e0b"), (1, "#b45309")],
        "shade": [(0, "#e7e5e4"), (0.3, "#d6d3d1"), (0.7, "#a8a29e"), (1, "#57534e")],
        "prio": [(0, "#fde68a"), (0.25, "#fbbf24"), (0.5, "#f97316"), (0.75, "#dc2626"), (1, "#a50026")],
        "green": [(0, "#f7fcf5"), (1, "#00441b")], "built": [(0, "#fff5f0"), (1, "#fa0000")]}
def rgb(h): h = h.lstrip('#'); return [int(h[i:i + 2], 16) for i in (0, 2, 4)]

WGS = osr.SpatialReference(); WGS.ImportFromEPSG(4326); WGS.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
MER = osr.SpatialReference(); MER.ImportFromEPSG(3857); MER.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
def merc(lon, lat): return lon * 20037508.342789244 / 180, math.log(math.tan((90 + lat) * math.pi / 360)) * 6378137.0

# ---------------- rasters: dashboard images, pixel for pixel ----------------
def img_tif(key, name):
    L = D["layers"][key]; b = base64.b64decode(L["img"].split(",", 1)[1])
    gdal.FileFromMemBuffer("/vsimem/i.png", b)
    (lon0, lat1), (lon1, _), (_, lat0) = L["co"][0], L["co"][1], L["co"][2]
    x0, y1 = merc(lon0, lat1); x1, y0 = merc(lon1, lat0)
    dst = os.path.join(RD, name)
    gdal.Translate(dst, "/vsimem/i.png", format="GTiff", outputSRS="EPSG:3857", outputBounds=[x0, y1, x1, y0],
                   creationOptions=["COMPRESS=DEFLATE", "TILED=YES", "PHOTOMETRIC=RGB", "ALPHA=UNASSOCIATED"])
    gdal.Unlink("/vsimem/i.png")
    ds = gdal.Open(dst, gdal.GA_Update); ds.BuildOverviews("NEAREST", [2, 4, 8, 16]); ds = None
    log(f"  {name}: {gdal.Open(dst).RasterXSize} x {gdal.Open(dst).RasterYSize}")
    return name
log("Rasters (dashboard images)")
RGBA = {"lcc": img_tif("lcc", "01_Land_cover_classification_10m.tif"),
        "sens": img_tif("sens", "02_Places_people_use.tif"),
        "pmi": img_tif("pmi", "03_Where_people_walk_movement.tif"),
        "shade": img_tif("shade", "05_Missing_shade_10m.tif"),
        "prio": img_tif("prio", "06_Cooling_priority.tif")}

# ---------------- rasters: 30 m cell values (the click card) ----------------
LK = D["look"]; H_, W_ = LK["shape"]; N = H_ * W_
MSK = np.unpackbits(np.frombuffer(base64.b64decode(LK["m"]), np.uint8))[:N].astype(bool)
def dec(k):
    o = np.full(N, 255, np.uint8); o[MSK] = np.frombuffer(base64.b64decode(LK[k]), np.uint8); return o.reshape(H_, W_)
GT = (LK["gt"][0], LK["gt"][1], 0, LK["gt"][2], 0, LK["gt"][3])
def ctab(colors, labels=None):
    t = gdal.ColorTable(); rat = None
    for v, c in colors.items(): t.SetColorEntry(int(v), tuple(rgb(c)) + (255,))
    return t
def ramp_cols(stops, n=101):
    xs = [s[0] for s in stops]; cs = np.array([rgb(s[1]) for s in stops])
    return {i: '#%02x%02x%02x' % tuple(int(round(np.interp(i / (n - 1), xs, cs[:, ch]))) for ch in range(3)) for i in range(n)}
def val_tif(name, arr, colors, labels=None, gt=GT, h=H_, w=W_):
    p = os.path.join(VD, name)
    ds = gdal.GetDriverByName("GTiff").Create(p, w, h, 1, gdal.GDT_Byte, ["COMPRESS=DEFLATE", "TILED=YES"])
    ds.SetGeoTransform(gt); ds.SetProjection(MER.ExportToWkt())
    b = ds.GetRasterBand(1); b.SetColorTable(ctab(colors)); b.SetNoDataValue(255); b.WriteArray(arr)
    if labels:
        rat = gdal.RasterAttributeTable(); rat.CreateColumn("Value", gdal.GFT_Integer, gdal.GFU_MinMax)
        rat.CreateColumn("Class", gdal.GFT_String, gdal.GFU_Name)
        for i, (v, l) in enumerate(labels.items()): rat.SetValueAsInt(i, 0, int(v)); rat.SetValueAsString(i, 1, l)
        b.SetDefaultRAT(rat)
    ds.BuildOverviews("NEAREST", [2, 4, 8]); ds = None
    return name
def pct(k, sc):    # stored in 1/sc steps -> 0..100
    a = dec(k).astype(np.float32); return np.where(a == 255, 255, np.clip(np.round(a / sc * 100), 0, 100)).astype(np.uint8)
log("Rasters (30 m cell values)")
VAL = {}
c = dec("c"); c[c == 0] = 255
VAL["prio_c"] = val_tif("Cooling_priority_class.tif", c, CPI_COL, CPI_LBL)
VAL["prio_s"] = val_tif("Cooling_priority_score_0-100.tif", pct("p", 250), ramp_cols(RAMP["prio"]))
h = dec("h"); h[h == 0] = 255
VAL["heat"] = val_tif("Land_surface_temperature_class.tif", h, HEAT_COL, HEAT_LBL)
VAL["sens"] = val_tif("Places_people_use_score_0-100.tif", pct("s", 250), ramp_cols(RAMP["sens"]))
VAL["walk"] = val_tif("Pedestrian_movement_score_0-100.tif", pct("w", 250), ramp_cols(RAMP["walk"]))
VAL["shade"] = val_tif("Missing_shade_score_0-100.tif", pct("d", 250), ramp_cols(RAMP["shade"]))
VAL["green"] = val_tif("Green_cover_nearby_pct.tif", pct("e", 100), ramp_cols(RAMP["green"]))
VAL["veg"] = val_tif("Vegetation_share_pct.tif", pct("q", 100), ramp_cols(RAMP["green"]))
VAL["built"] = val_tif("Built-up_share_pct.tif", pct("b", 100), ramp_cols(RAMP["built"]))
VAL["other"] = val_tif("Open_land_share_pct.tif", pct("o", 100), ramp_cols([(0, "#f5f5f5"), (1, "#7a7a7a")]))
MG = D["mgrid"]; n2 = MG["w"] * MG["h"]
M2 = np.unpackbits(np.frombuffer(base64.b64decode(MG["m"]), np.uint8))[:n2].astype(bool)
def dec2(k):
    o = np.full(n2, 255, np.uint8); o[M2] = np.frombuffer(base64.b64decode(MG[k]), np.uint8); return o.reshape(MG["h"], MG["w"])
GT2 = (MG["gt"][0], MG["gt"][1], 0, MG["gt"][2], 0, MG["gt"][3])
k2 = dec2("k"); k2[k2 == 0] = 255
VAL["pmi_c"] = val_tif("Pedestrian_movement_class.tif", k2, PMI_COL, PMI_LBL, GT2, MG["h"], MG["w"])
log(f"  {len(VAL)} value rasters, grid {W_} x {H_} at {GT[1]:.0f} m")

# ---------------- vectors ----------------
log("Vectors")
drv = ogr.GetDriverByName("OpenFileGDB"); gdb = drv.CreateDataSource(GDB)
FT = {"Point": ogr.wkbPoint, "LineString": ogr.wkbMultiLineString, "MultiLineString": ogr.wkbMultiLineString,
      "Polygon": ogr.wkbMultiPolygon, "MultiPolygon": ogr.wkbMultiPolygon}
def fc(name, gtype, fields, rows, alias=None):
    """rows: (geometry dict or ogr.Geometry, {field: value})"""
    lyr = gdb.CreateLayer(name, WGS, gtype, ["LAYER_ALIAS=" + (alias or name)])
    for f, t in fields:
        fd = ogr.FieldDefn(f, {"i": ogr.OFTInteger, "f": ogr.OFTReal, "s": ogr.OFTString}[t])
        if t == "s": fd.SetWidth(254)
        lyr.CreateField(fd)
    lyr.StartTransaction(); n = 0
    for g, pr in rows:
        ft = ogr.Feature(lyr.GetLayerDefn())
        if isinstance(g, dict): g = ogr.CreateGeometryFromJson(json.dumps(g))
        if gtype == ogr.wkbMultiPolygon: g = ogr.ForceToMultiPolygon(g)
        elif gtype == ogr.wkbMultiLineString: g = ogr.ForceToMultiLineString(g)
        ft.SetGeometry(g)
        for f, t in fields:
            v = pr.get(f)
            if v is not None: ft.SetField(f, (v[:254] if isinstance(v, str) else v))
        lyr.CreateFeature(ft); n += 1
    lyr.CommitTransaction(); log(f"  {name}: {n}")
def gj(k): return [(f["geometry"], f["properties"]) for f in D[k]["features"]]
def line(coords): return {"type": "LineString", "coordinates": coords}
def unpack(o, p): return [[o[0] + p[i] / 1e5, o[1] + p[i + 1] / 1e5] for i in range(0, len(p) - 1, 2)]

fc("Madinah_boundary", ogr.wkbMultiPolygon, [], gj("bnd"), "Madinah boundary (analysis)")
if D.get("adm"): fc("Madinah_admin_boundary", ogr.wkbMultiPolygon, [], gj("adm"), "Madinah boundary")
fc("Masjid_an_Nabawi", ogr.wkbPoint, [("name", "s")], [({"type": "Point", "coordinates": D["haram"]}, {"name": "Masjid an-Nabawi"})])
fc("Land_surface_temperature", ogr.wkbMultiPolygon, [("h", "i"), ("lst_range", "s")],
   [(g, {"h": p["h"], "lst_range": HEAT_LBL[p["h"]]}) for g, p in gj("heat")], "Land surface temperature")
def wbin(p): return 0 if p < 0.4 else 1 if p < 0.7 else 2
fc("Busy_street_corridors", ogr.wkbMultiLineString, [("kind", "s"), ("flow", "f"), ("sym", "s")],
   [(g, {"kind": "Footpath / pedestrian way" if p["k"] == "ped" else "Busy street", "flow": p["p"],
         "sym": ("ped" if p["k"] == "ped" else "street") + str(wbin(p["p"]))}) for g, p in gj("corr")], "Busy street corridors")
so = D["streets"]["o"]
def sbin(p): return min(4, int(p // 20))
fc("All_streets", ogr.wkbMultiLineString, [("busy", "i"), ("sym", "i")],
   [(line(unpack(so, r[1:])), {"busy": r[0], "sym": sbin(r[0])}) for r in D["streets"]["l"]], "All streets of Madinah")
sites = []
for g, p in gj("sites"):
    sites.append((g, {"cat": p.get("cat"), "category": CAT.get(p.get("cat"), ("", p.get("cat")))[1], "name": p.get("name") or "",
                      "type": p.get("t") or "", "source": p.get("src") or "", "priority_class": p.get("c"),
                      "priority": CPI_LBL.get(p.get("c")), "score": p.get("score")}))
fc("Places", ogr.wkbPoint, [("cat", "s"), ("category", "s"), ("name", "s"), ("type", "s"), ("source", "s"), ("priority_class", "i"),
                            ("priority", "s"), ("score", "f")], sites, "Places people use")
fc("Parks", ogr.wkbMultiPolygon, [("name", "s")], gj("parks"), "Parks")
fc("Site_outlines", ogr.wkbMultiPolygon, [("cat", "s")], gj("fp"), "Site outlines")
# existing trees: crown circles of the measured crown area (as drawn on the dashboard: r = sqrt(max(crown, 4) / pi))
E = D["etree"]; ex = unpack(E["o"], E["p"]); rows = []
for (lon, lat), hh, cc in zip(ex, E["h"], E["c"]):
    r = math.sqrt(max(cc, 4) / math.pi); kx = r / (111320 * math.cos(math.radians(lat))); ky = r / 110574
    ring = [[lon + kx * math.cos(a), lat + ky * math.sin(a)] for a in np.linspace(0, 2 * math.pi, 17)]; ring[-1] = ring[0]
    rows.append(({"type": "Polygon", "coordinates": [ring]}, {"height_m": hh, "crown_m2": cc}))
fc("Existing_tree_canopy", ogr.wkbMultiPolygon, [("height_m", "i"), ("crown_m2", "i")], rows, "Existing tree canopy")
fc("Pedestrians_to_Haram", ogr.wkbMultiLineString, [("id", "i")], [(line(t["p"]), {"id": i}) for i, t in enumerate(D["trips"])],
   "Pedestrians walking to the Haram")
cw = [(line(unpack(D["streets"]["o"], t["p"])), {"id": i}) for i, t in enumerate(D["ctrips"] + D.get("swalk", []))]
fc("People_walking_in_city", ogr.wkbMultiLineString, [("id", "i")], [r for r in cw if len(r[0]["coordinates"]) >= 2],
   "People walking across the city")
gdb = None

# ---------------- ArcGIS Pro maps (.mapx, CIM JSON) ----------------
GDBC = "DATABASE=" + GDB
def col(h, a=100): return {"type": "CIMRGBColor", "values": rgb(h) + [a]}
def stroke(h, w, a=100, dash=None):
    s = {"type": "CIMSolidStroke", "enable": True, "capStyle": "Round", "joinStyle": "Round", "lineStyle3D": "Strip",
         "miterLimit": 10, "width": w, "color": col(h, a)}
    if dash: s["effects"] = [{"type": "CIMGeometricEffectDashes", "dashTemplate": dash, "lineDashEnding": "NoConstraint"}]
    return s
def fill(h, a=100): return {"type": "CIMSolidFill", "enable": True, "color": col(h, a)}
def poly_sym(f=None, s=None):
    L = ([s] if s else []) + ([f] if f else [])
    return {"type": "CIMSymbolReference", "symbol": {"type": "CIMPolygonSymbol", "symbolLayers": L, "angleAlignment": "Map"}}
def line_sym(h, w, a=100, dash=None):
    return {"type": "CIMSymbolReference", "symbol": {"type": "CIMLineSymbol", "symbolLayers": [stroke(h, w, a, dash)]}}
def pt_sym(h, size, oh="#0b1016", ow=0.7, a=100, oa=100):
    return {"type": "CIMSymbolReference", "symbol": {"type": "CIMPointSymbol", "symbolLayers": [{
        "type": "CIMVectorMarker", "enable": True, "anchorPointUnits": "Relative", "dominantSizeAxis3D": "Z", "size": size,
        "billboardMode3D": "FaceNearPlane", "frame": {"xmin": -2, "ymin": -2, "xmax": 2, "ymax": 2},
        "markerGraphics": [{"type": "CIMMarkerGraphic", "geometry": {"curveRings": [[[0, 2], {"a": [[0, 2], [0, 0], 0, 1]}]]},
                            "symbol": {"type": "CIMPolygonSymbol", "symbolLayers": [stroke(oh, ow, oa), fill(h, a)], "angleAlignment": "Map"}}],
        "scaleSymbolsProportionally": True, "respectFrame": True}], "haloSize": 1, "scaleX": 1, "angleAlignment": "Display"}}
def simple(sym): return {"type": "CIMSimpleRenderer", "patch": "Default", "symbol": sym}
def unique(field, classes, heading=None):
    """classes: [(value, label, symbol)]"""
    return {"type": "CIMUniqueValueRenderer", "fields": [field], "useDefaultSymbol": False, "defaultLabel": "<all other values>",
            "groups": [{"type": "CIMUniqueValueGroup", "heading": heading or field, "classes": [
                {"type": "CIMUniqueValueClass", "label": l, "patch": "Default", "symbol": s, "visible": True,
                 "values": [{"type": "CIMUniqueValue", "fieldValues": [str(v)]}]} for v, l, s in classes]}],
            "polygonSymbolColorTarget": "Fill"}

class Doc:
    def __init__(self, name): self.name = name; self.defs = []; self.key = name.split()[0].lower()
    def uri(self, n): return f"CIMPATH={self.key}/{n.lower()}_{uuid.uuid4().hex[:8]}.json"
    def base(self, typ, name, vis, transp=0, desc=None, min_scale=0):
        d = {"type": typ, "name": name, "uRI": self.uri(name.replace(' ', '_')), "sourceModifiedTime": {"type": "TimeInstant"},
             "useSourceMetadata": True, "description": desc or name, "layerElevation": {"type": "CIMLayerElevationSurface"},
             "layerType": "Operational", "showLegends": True, "visibility": vis, "displayCacheType": "Permanent",
             "maxDisplayCacheAge": 5, "showPopups": True, "serviceLayerID": -1, "refreshRate": -1,
             "refreshRateUnit": "esriTimeUnitsSeconds", "blendingMode": "Alpha", "allowDrapingOnIntegratedMesh": True}
        if transp: d["transparency"] = transp
        if min_scale: d["minScale"] = min_scale
        self.defs.append(d); return d
    def feature(self, name, dataset, renderer, vis=True, transp=0, where=None, min_scale=0):
        d = self.base("CIMFeatureLayer", name, vis, transp, min_scale=min_scale)
        d.update({"featureTable": {"type": "CIMFeatureTable", "displayField": "OBJECTID", "editable": True,
                                   "dataConnection": {"type": "CIMStandardDataConnection", "workspaceConnectionString": GDBC,
                                                      "workspaceFactory": "FileGDB", "dataset": dataset, "datasetType": "esriDTFeatureClass"},
                                   "studyAreaSpatialRel": "esriSpatialRelUndefined", "searchOrder": "esriSearchOrderSpatial"},
                  "htmlPopupEnabled": True, "selectable": True, "featureCacheType": "Session", "displayFiltersType": "ByScale",
                  "featureBlendingMode": "Alpha", "layerEffectsMode": "Layer", "scaleSymbols": True, "snappable": True,
                  "renderer": renderer})
        if where: d["featureTable"]["definitionExpression"] = where
        return d["uRI"]
    def raster(self, name, folder, dataset, colorizer, vis=True, transp=0):
        d = self.base("CIMRasterLayer", name, vis, transp)
        d.update({"dataConnection": {"type": "CIMStandardDataConnection", "workspaceConnectionString": "DATABASE=" + folder,
                                     "workspaceFactory": "Raster", "dataset": dataset, "datasetType": "esriDTAny"},
                  "colorizer": colorizer})
        return d["uRI"]
    def rgba(self, name, dataset, vis=False, transp=0):
        return self.raster(name, RD, dataset, {
            "type": "CIMRasterRGBColorizer", "resamplingType": "NearestNeighbor", "noDataColor": col("#ffffff", 0),
            "backgroundColor": col("#ffffff", 0), "redBandIndex": 0, "greenBandIndex": 1, "blueBandIndex": 2, "alphaBandIndex": 3,
            "stretchType": "None", "useAlphaBand": True, "useRedBand": True, "useGreenBand": True, "useBlueBand": True,
            "useDefaultMapping": False, "useGammaStretch": False, "gammaR": 1, "gammaG": 1, "gammaB": 1, "saturation": 100}, vis, transp)
    def cmap(self, name, dataset, colors, labels=None, vis=False, transp=0):
        ks = sorted(colors)
        return self.raster(name, VD, dataset, {
            "type": "CIMRasterColorMapColorizer", "resamplingType": "NearestNeighbor", "noDataColor": col("#ffffff", 0),
            "colors": [col(colors[k]) for k in ks], "values": ks,
            "labels": [(labels or {}).get(k, str(k)) for k in ks], "bandID": -1, "max": max(ks)}, vis, transp)
    def group(self, name, children, vis=True, expanded=True):
        d = self.base("CIMGroupLayer", name, vis)
        d.update({"expanded": expanded, "sublayerVisibilityMode": "Independent", "layers": children}); return d["uRI"]
    def tiled(self, name, svc, ltype, transp=0):
        d = self.base("CIMTiledServiceLayer", name, True, transp)
        d.update({"layerType": ltype, "allowDrapingOnIntegratedMesh": False,
                  "serviceConnection": {"type": "CIMAGSServiceConnection", "objectName": svc.split('/')[-1], "objectType": "MapServer",
                                        "url": f"https://services.arcgisonline.com/ArcGIS/rest/services/{svc}/MapServer",
                                        "serverConnection": {"type": "CIMInternetServerConnection", "anonymous": True, "hideUserProperty": True,
                                                             "url": "https://services.arcgisonline.com/ArcGIS/services"}},
                  "transparentColor": col("#fefefe"), "backgroundColor": col("#fefefe")})
        return d["uRI"]
    def save(self, fn, layers):
        bx = [180, 90, -180, -90]
        for r in D["bnd"]["features"][0]["geometry"]["coordinates"]:
            for x, y in r[0]: bx = [min(bx[0], x), min(bx[1], y), max(bx[2], x), max(bx[3], y)]
        (ax, ay), (bx_, by) = merc(bx[0], bx[1]), merc(bx[2], bx[3])
        sr = {"wkid": 102100, "latestWkid": 3857}
        doc = {"type": "CIMMapDocument", "version": "3.6.0", "build": 59527,
               "mapDefinition": {"type": "CIMMap", "name": self.name, "uRI": f"CIMPATH={self.key}/map.json",
                                 "sourceModifiedTime": {"type": "TimeInstant"}, "useSourceMetadata": True, "layers": layers,
                                 "defaultViewingMode": "Map", "mapType": "Map",
                                 "defaultExtent": {"xmin": ax, "ymin": ay, "xmax": bx_, "ymax": by, "spatialReference": sr},
                                 "spatialReference": sr, "illumination": {"type": "CIMIlluminationProperties", "ambientLight": 75,
                                 "sunPositionX": -0.61237243569579, "sunPositionY": 0.61237243569579, "sunPositionZ": 0.5,
                                 "illuminationSource": "AbsoluteSunPosition", "sunAzimuth": 315, "sunAltitude": 30},
                                 "colorModel": "RGB", "scaleDisplayFormat": "Value", "clippingMode": "None"},
               "layerDefinitions": self.defs}
        json.dump(doc, open(os.path.join(OUT, fn), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        log(f"  {fn}: {len(self.defs)} layers")

# shared layer builders (one per map document)
def common_top(d):
    hr = d.feature("Masjid an-Nabawi", "Masjid_an_Nabawi", simple(pt_sym("#ffd166", 12, "#ffd166", 3, 100, 35)))
    bd = d.feature("Madinah boundary (analysis)", "Madinah_boundary", simple(poly_sym(None, stroke("#7dd3fc", 1.05, 100, [3, 2]))))
    ad = d.feature("Madinah boundary", "Madinah_admin_boundary", simple(poly_sym(fill("#22c55e", 5), stroke("#4ade80", 1.4, 90))))
    return hr, bd, ad
def basemaps(d):
    return [d.tiled("World Dark Gray Reference (labels)", "Canvas/World_Dark_Gray_Reference", "BasemapTopReference", 40),
            d.tiled("World Imagery", "World_Imagery", "BasemapBackground", 0)]
def streets_layer(d, vis):
    # dashboard: white, opacity 0.22 (quiet) .. 0.5 (busy 60) .. 0.7 (busiest)
    op = lambda p: 0.22 + (0.5 - 0.22) * p / 60 if p < 60 else 0.5 + 0.2 * (p - 60) / 40
    return d.feature("All streets of Madinah", "All_streets", unique("sym", [
        (k, f"Street, busy rank {k * 20}-{k * 20 + 20}", line_sym("#ffffff", 0.7, round(op(k * 20 + 10) * 100))) for k in range(5)],
        "Busy rank (0-100)"), vis)
def corr_layer(d, street_col, vis):
    W = [0.9, 1.6, 2.4]
    cl = [(f"street{i}", f"Busy street ({['low', 'medium', 'high'][i]} flow)", line_sym(street_col, W[i], 90)) for i in range(3)] + \
         [(f"ped{i}", f"Footpath / pedestrian way ({['low', 'medium', 'high'][i]} flow)", line_sym("#7dd3fc", W[i], 90)) for i in range(3)]
    return d.feature("Busy street corridors", "Busy_street_corridors", unique("sym", cl, "Corridor"), vis)
def places_layers(d, cats, vis, outline, size):
    return [d.feature(CAT[k][1], "Places", simple(pt_sym(CAT[k][0], size, outline, 1 if outline == "#ffffff" else 0.7)), vis,
                      where=f"cat = '{k}'") for k in cats]

log("ArcGIS Pro maps")
# ===== Map 01: Cooling priority (layer by layer) =====
m = Doc("Map01 Cooling Priority")
hr, bd, ad = common_top(m)
pl = m.group("Places (by category)", places_layers(m, ["Mosque", "School", "Bus", "Mall", "Park", "Shop"], False, "#0b1016", 6), False)
et = m.feature("Existing tree canopy (Meta/WRI)", "Existing_tree_canopy", simple(poly_sym(fill("#14532d", 78), stroke("#86efac", 0.6))), False)
pk = m.feature("Parks", "Parks", simple(poly_sym(fill("#4ade80", 35), stroke("#4ade80", 0.7))), False)
so_ = m.feature("Site outlines", "Site_outlines", simple(poly_sym(None, stroke("#ffffff", 0.6, 80))), True, min_scale=72224)
steps = [
    m.rgba("= Cooling priority (result)", RGBA["prio"], True, 8),
    m.rgba("5 Missing shade (10 %)", RGBA["shade"], False, 3),
    m.feature("4 Land surface temperature (35 %)", "Land_surface_temperature", unique("h", [
        (k, HEAT_LBL[k], poly_sym(fill(HEAT_COL[k]))) for k in range(7, 0, -1)], "Surface temperature"), False, 17),
    m.group("3 Where people walk (15 %)", [corr_layer(m, "#fff7d6", True), streets_layer(m, True),
                                          m.rgba("Pedestrian movement", RGBA["pmi"], True, 22)], False),
    m.rgba("2 Places people use (15 %)", RGBA["sens"], False, 22),
    m.rgba("1 Land cover classification (25 %)", RGBA["lcc"], False, 40)]
lbl = m.group("Layer by layer (dashboard steps)", steps, True)
vals = m.group("Cell values, 30 m (click card)", [
    m.cmap("Cooling priority class", VAL["prio_c"], CPI_COL, CPI_LBL),
    m.cmap("Cooling priority score (0-100)", VAL["prio_s"], ramp_cols(RAMP["prio"])),
    m.cmap("Land surface temperature class", VAL["heat"], HEAT_COL, HEAT_LBL),
    m.cmap("Places people use score (0-100)", VAL["sens"], ramp_cols(RAMP["sens"])),
    m.cmap("Pedestrian movement score (0-100)", VAL["walk"], ramp_cols(RAMP["walk"])),
    m.cmap("Missing shade score (0-100)", VAL["shade"], ramp_cols(RAMP["shade"])),
    m.cmap("Green cover nearby (%)", VAL["green"], ramp_cols(RAMP["green"])),
    m.cmap("Vegetation share of cell (%)", VAL["veg"], ramp_cols(RAMP["green"])),
    m.cmap("Built-up share of cell (%)", VAL["built"], ramp_cols(RAMP["built"])),
    m.cmap("Open land share of cell (%)", VAL["other"], ramp_cols([(0, "#f5f5f5"), (1, "#7a7a7a")]))], False, False)
m.save("Map01_Cooling_Priority.mapx", [hr, bd, ad, pl, et, pk, so_, lbl, vals] + basemaps(m))

# ===== Map 02: Pedestrian movement =====
m = Doc("Map02 Pedestrian Movement")
hr, bd, ad = common_top(m)
pl = m.group("Places (by category)", places_layers(m, ["Mosque", "Bus", "Mall", "Shop"], False, "#ffffff", 7), True)
tr = m.feature("Pedestrians walking to the Haram", "Pedestrians_to_Haram", simple(line_sym("#ffd166", 1.6, 95)))
cw_ = m.feature("People walking across the city", "People_walking_in_city", simple(line_sym("#a5f3fc", 1.1, 90)))
co = corr_layer(m, "#ffffff", True)
st = streets_layer(m, True)
pm = m.rgba("Pedestrian movement (colour)", RGBA["pmi"], True, 22)
pv = m.cmap("Pedestrian movement class (30 m values)", VAL["pmi_c"], PMI_COL, PMI_LBL, False)
m.save("Map02_Pedestrian_Movement.mapx", [hr, bd, ad, pl, tr, cw_, co, st, pm, pv] + basemaps(m))
log(f"Done: {OUT}")
