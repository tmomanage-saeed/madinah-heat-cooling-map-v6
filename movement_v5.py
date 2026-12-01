# Pedestrian movement surface v5 (replaces the 250 m PMI hexes as the movement input of BOTH maps).
#
# Why: the PMI hexes gave high movement in dense housing with no destination nearby. People walk TO places,
# so movement is now driven by destinations within walking distance, on the street network.
#
# Basis
#  Destinations (where people walk to)
#   - OpenStreetMap (Madinah_City.gdb): Mosques 3, Schools 3, Bus stations / stops 2.5, Shopping malls 2.5, Parks 1.5,
#     Masjid an-Nabawi 10  -> the same weights as "Places people use" in Map 01.
#   - Overture Maps places, release 2026-11-18.0 (overture/places_madinah_2026-11-18.csv), confidence >= 0.4, not closed:
#       mosques 3 (if no OSM mosque within 40 m), malls / department stores 2.5 (none within 80 m),
#       schools (elementary, high, pre, specialty; none within 60 m) 3, parks / playgrounds / gardens (none within 100 m) 1.5,
#       public transport 2.5, shops / hotels / food / health / banks / colleges / government / visitor places 1.0.
#     Car-only, industrial, office-only and natural features are left out (list SKIP below).
#  Walking distance
#   - each destination spreads over 800 m (a 10-minute walk at 1.1 m/s, rounded) with the same quartic kernel as Map 01;
#     beyond 800 m from every destination the movement is zero.
#  Streets
#   - movement = destinations x (0.5 + 0.5 x street density), street density = walkable OSM street length within 150 m
#     (motorways and motorway links excluded). Few streets -> half the movement; dense street grid -> full.
#  Classes (Very Low ... Very High) = 40 / 65 / 85 / 95th percentiles of cells with movement, as in Map 01.
# Output (web_v6): movement_30m.npy (+ .tif for ArcGIS Pro), movement_v5.json (extra points, breaks, hotspot stats)
import os, json, math, csv
import numpy as np
from osgeo import gdal, ogr, osr
from scipy.signal import fftconvolve
from scipy.ndimage import label
gdal.UseExceptions(); ogr.UseExceptions()
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
GDB = os.path.join(ROOT, "Madinah_City.gdb")
OV = os.path.join(ROOT, "overture", "places_madinah_2026-11-18.csv")
ROADS = os.path.join(ROOT, "geofabrik_unzip", "gis_osm_roads_free_1.shp")
PIX, WALK_R, STREET_R = 30.0, 800.0, 150.0
W_OSM = {"Mosques": 3.0, "Schools": 3.0, "Bus_Stations": 2.5, "Shopping_Malls": 2.5}
PARK_W, NABAWI_W, SHOP_W = 1.5, 10.0, 1.0
OV_MOSQUE = {"muslim_place_of_worship"}
OV_MALL = {"shopping_mall", "department_store", "superstore", "warehouse_club_store"}
OV_TRANSIT = {"public_transit_facility_or_service", "train_station", "taxi_or_ride_share_service"}
OV_SCHOOL = {"elementary_school", "high_school", "preschool", "specialty_school"}
OV_PARK = {"park", "playground", "garden"}
SKIP = {"", "gas_station", "fueling_station", "home_service", "real_estate_service", "professional_service",
        "corporate_or_business_office", "auto_dealer", "automotive_service", "vehicle_dealer", "vehicle_parts_store",
        "airport", "air_transport_facility_or_service", "mountain", "farm", "river", "beach", "bridge",
        "geographic_entities", "national_park", "building_or_construction_service", "manufacturer",
        "supplier_or_distributor", "storage_facility", "wholesaler", "military_site", "public_utility",
        "electric_utility_provider", "agricultural_service", "parking", "christian_place_of_worship",
        "shipping_or_delivery_service", "technical_service", "rental_service", "recreational_equipment_rental",
        "media_service", "design_service", "telecommunications_service", "attorney_or_law_firm",
        "political_organization", "embassy", "campground", "event_or_party_service", "printing_service",
        "sport_league", "b2b_service", "b2b_office_and_professional_service", "b2b_energy_and_utility_service",
        "b2b_transportation_and_storage_service", "religious_organization"}
UTM = osr.SpatialReference(); UTM.ImportFromEPSG(32637); UTM.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
WGS = osr.SpatialReference(); WGS.ImportFromEPSG(4326); WGS.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
to_utm = osr.CoordinateTransformation(WGS, UTM); to_wgs = osr.CoordinateTransformation(UTM, WGS)

# grid: identical to heat_priority.py / pmi_layer.py
gds = ogr.Open(GDB); _bf = gds.GetLayerByName("Madinah_City_Boundary").GetNextFeature(); bnd = _bf.GetGeometryRef().Clone()
x0, x1, y0, y1 = bnd.GetEnvelope()
x0 = math.floor(x0 / PIX) * PIX - PIX; y1 = math.ceil(y1 / PIX) * PIX + PIX
NX = int(math.ceil((x1 - x0) / PIX)) + 2; NY = int(math.ceil((y1 - y0) / PIX)) + 2
GT = (x0, PIX, 0, y1, 0, -PIX)
def px(x, y):
    c = ((np.asarray(x) - x0) / PIX).astype(int); r = ((y1 - np.asarray(y)) / PIX).astype(int)
    return np.clip(r, 0, NY - 1), np.clip(c, 0, NX - 1)
def mem(dt=gdal.GDT_Float32):
    r = gdal.GetDriverByName("MEM").Create("", NX, NY, 1, dt); r.SetGeoTransform(GT); r.SetProjection(UTM.ExportToWkt()); return r
m = mem(gdal.GDT_Byte); bl = ogr.GetDriverByName("Memory").CreateDataSource(""); L = bl.CreateLayer("b", UTM); f_ = ogr.Feature(L.GetLayerDefn()); f_.SetGeometry(bnd); L.CreateFeature(f_)
gdal.RasterizeLayer(m, [1], L, burn_values=[1]); mask = m.GetRasterBand(1).ReadAsArray() > 0
def kern(r):
    n = int(r // PIX); yy, xx = np.mgrid[-n:n + 1, -n:n + 1] * PIX
    d2 = (xx ** 2 + yy ** 2) / r ** 2
    return np.where(d2 < 1, (1 - d2) ** 2, 0)

# ---- destinations ----
pts = np.zeros((NY, NX), np.float32); osm = {"Mosques": [], "Shopping_Malls": [], "Schools": [], "Parks": []}; n_osm = 0
for fc, w in W_OSM.items():
    for f in gds.GetLayerByName(fc):
        g = f.GetGeometryRef(); nm = f.GetField("name") or ""
        ww = NABAWI_W if fc == "Mosques" and ("النبوي" in nm or "nabawi" in nm.lower()) else w
        r, c = px(g.GetX(), g.GetY()); pts[r, c] += ww; n_osm += 1
        if fc in osm: osm[fc].append((g.GetX(), g.GetY()))
for f in gds.GetLayerByName("Parks"):
    p = f.GetGeometryRef().PointOnSurface(); r, c = px(p.GetX(), p.GetY()); pts[r, c] += PARK_W; n_osm += 1; osm["Parks"].append((p.GetX(), p.GetY()))
near = lambda lst, x, y, d: any((a - x) ** 2 + (b - y) ** 2 < d * d for a, b in lst)
extra = {"Mosque": [], "School": [], "Park": [], "Mall": [], "Bus": [], "Shop": []}; skipped = 0
for row in csv.DictReader(open(OV, encoding="utf-8")):
    cat = row["cat"] or ""; conf = float(row["confidence"] or 0)
    if cat in SKIP or conf < 0.4 or row["st"] in ("temporarily_closed", "permanently_closed"): skipped += 1; continue
    lon, lat = float(row["lon"]), float(row["lat"]); x, y, _ = to_utm.TransformPoint(lon, lat)
    pt = ogr.Geometry(ogr.wkbPoint); pt.AddPoint_2D(x, y)
    if not bnd.Contains(pt): continue
    if cat in OV_MOSQUE:
        if near(osm["Mosques"], x, y, 40): continue
        k, w = "Mosque", 3.0
    elif cat in OV_MALL:
        if near(osm["Shopping_Malls"], x, y, 80): continue
        k, w = "Mall", 2.5
    elif cat in OV_SCHOOL:
        if near(osm["Schools"], x, y, 60): continue
        k, w = "School", 3.0
    elif cat in OV_PARK:
        if near(osm["Parks"], x, y, 100): continue
        k, w = "Park", PARK_W
    elif cat in OV_TRANSIT: k, w = "Bus", 2.5
    else: k, w = "Shop", SHOP_W
    r, c = px(x, y); pts[r, c] += w
    extra[k].append([round(lon, 5), round(lat, 5), (row["name"] or "")[:60], cat])
print("OSM destinations", n_osm, "| Overture added", {k: len(v) for k, v in extra.items()}, "| Overture skipped", skipped)
A = fftconvolve(pts, kern(WALK_R), mode="same"); A[A < 1e-6] = 0

# ---- street density ----
src = ogr.Open(ROADS); lay = src.GetLayer(0); ct = osr.CoordinateTransformation(lay.GetSpatialRef(), UTM)
sl = np.zeros((NY, NX), np.float32)
for f in lay:
    if (f.GetField("fclass") or "") in ("motorway", "motorway_link"): continue
    g = f.GetGeometryRef()
    if g is None: continue
    g = g.Clone(); g.Transform(ct)
    for k in range(max(g.GetGeometryCount(), 1)):
        part = g.GetGeometryRef(k) if g.GetGeometryCount() else g
        P = np.array(part.GetPoints())[:, :2]
        for (ax, ay), (bx, by) in zip(P, P[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) // 10))
            for t in (np.arange(n) + 0.5) / n:
                r, c = px(ax + (bx - ax) * t, ay + (by - ay) * t); sl[r, c] += math.hypot(bx - ax, by - ay) / n
SD = fftconvolve(sl, kern(STREET_R), mode="same"); SD[SD < 1e-6] = 0
def norm(v, pct=99):
    pos = v[mask & (v > 0)]; return np.clip(v / np.percentile(pos, pct), 0, 1)
M = norm(A) * (0.5 + 0.5 * norm(SD)); M = norm(np.where(mask, M, 0)).astype(np.float32)

# ---- classes + hotspots ----
valid = mask & (M > 0.01)
brk = np.percentile(M[valid], [40, 65, 85, 95])
cls = np.where(valid, 1 + np.searchsorted(brk, M, side="right"), 0)
lab, n = label(cls == 5); sizes = np.bincount(lab.ravel())[1:] * PIX * PIX / 1e6
hot_n = int((sizes >= 0.05).sum()); hot_km2 = round(float(sizes[sizes >= 0.05].sum()), 1)
none_km2 = round(float((mask & ~valid).sum() * PIX * PIX / 1e6), 1)
print("breaks", [round(float(b), 3) for b in brk], "| Very High", hot_km2, "km2 in", hot_n, "zones | no movement", none_km2, "km2 of",
      round(float(mask.sum() * PIX * PIX / 1e6)), "km2")
np.save(os.path.join(H, "movement_30m.npy"), M)
t = gdal.GetDriverByName("GTiff").CreateCopy(os.path.join(H, "movement_30m.tif"), (lambda r: (r.GetRasterBand(1).WriteArray(M), r)[1])(mem())); t = None
json.dump({"extra": extra, "breaks": [float(b) for b in brk], "hot_km2": hot_km2, "hot_n": hot_n, "none_km2": none_km2,
           "grid": [NX, NY, *GT], "source": "OSM (Madinah_City.gdb) + Overture Maps places 2026-11-18.0"},
          open(os.path.join(H, "movement_v5.json"), "w", encoding="utf-8"), ensure_ascii=False)
# ---- rank surface used by both maps: share of moving cells with less movement (0 = no movement, 1 = busiest) ----
# Classes are percentiles, so the rank shows them evenly (Very Low < 0.40 < Low < 0.65 < Medium < 0.85 < High < 0.95 < Very High).
def rank_surface(M, mask):
    v = mask & (M > 0.01); R = np.zeros_like(M, dtype=np.float32)
    order = np.argsort(M[v], kind="stable"); rk = np.empty(order.size, np.float32); rk[order] = (np.arange(order.size) + 1) / order.size
    R[v] = rk; return R
np.save(os.path.join(H, "movement_rank_30m.npy"), rank_surface(M, mask))
