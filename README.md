# Madinah Cooling Map, v6 (surface heat + Sentinel-2 land cover + destination-based pedestrian movement)

Two interactive web maps for Madinah, built on the measured land surface temperature map.
Every layer follows the real 30 m heat pixels, real streets and real buildings. There are no circles and no 1 km cells.

**Open:** `index.html` (single file, data embedded). The satellite basemap needs an internet connection.

**What changed in v6 (1 Dec 2026):**
- Map 01 uses the client methodology: LST 35 %, Land cover 25 %, Places people use 15 %, Pedestrian movement 15 %, Missing shade 10 %. Land cover is a new fifth step and layer.
- Land cover: Sentinel-2 L2A, February 2026, 10 m, Random Forest, 3 classes (`../maps/lulc_madinah.tif`, `Madinah_LULC_Technical_Report.docx`, 98.3 % cross-validated accuracy). It covers 663.8 of the 664 km² boundary.
- No new trees anywhere: no tree data, no tree text, no buttons, no tree plan in the click cards. Existing trees (measured canopy) are still shown.
- Map 02: walkers are the same moving points at every zoom (no walking figures); one clear colour per movement class so High and Very High are easy to tell apart.

**What changed in v5:** pedestrian movement is now driven by destinations. A street has movement only if a mosque, school, bus or rail stop, mall, park or shop / food / service place is within a 10-minute walk (800 m). The old 250 m Pedestrian Movement Index hexes gave high movement in dense housing with no destination nearby, so they are no longer used. The new movement feeds both maps: the Map 02 colour and the 20 % "Where people walk" step of Map 01.

## Pedestrian movement (both maps), `movement_v5.py`

| Input | Source | Weight |
|---|---|---|
| Mosques, schools | OpenStreetMap (`Madinah_City.gdb`) | 3 |
| Bus stations / stops, shopping malls | OpenStreetMap | 2.5 |
| Parks | OpenStreetMap | 1.5 |
| Masjid an-Nabawi | OpenStreetMap | 10 |
| Extra mosques (no OSM mosque within 40 m) | Overture Maps places, release 2026-11-18.0 | 3 |
| Extra malls / department stores (no OSM mall within 80 m) | Overture Maps | 2.5 |
| Extra schools (elementary, high, pre, specialty; no OSM school within 60 m) | Overture Maps | 3 |
| Extra parks / playgrounds / gardens (no OSM park within 100 m) | Overture Maps | 1.5 |
| Public transport (bus, rail, taxi) | Overture Maps | 2.5 |
| Shops, hotels & services: shops, restaurants, cafes, hotels, hospitals, clinics, pharmacies, banks, colleges, government offices, museums and historic sites | Overture Maps | 1 |

- The weights are the same as "Places people use" in Map 01.
- Overture places are used only with confidence of 0.4 or more and if not marked closed. Car-only, industrial, office-only and natural features are left out (full list in `movement_v5.py`).
- **Walking distance:** each destination spreads over 800 m, a 10-minute walk at 1.1 m/s, using the same quartic kernel as Map 01. Beyond 800 m from every destination, movement is zero.
- **Streets:** movement = destinations × (0.5 + 0.5 × street density). Street density is the walkable OSM street length within 150 m (motorways excluded).
- **Classes** are the 40 / 65 / 85 / 95th percentiles of the cells with movement, as in Map 01: Very Low, Low, Medium, High, Very High.
- **Result:**
  - 263 km² of the 664 km² city boundary has movement. 401 km² has none (mountains, desert, empty land, housing with no destination within 800 m).
  - Very High movement covers 13.0 km² in 8 zones.
- **Destinations used:**
  - 747 from OpenStreetMap.
  - 3,547 extra from Overture: 165 mosques, 32 schools, 24 parks, 66 malls, 18 public transport stops and 3,242 shops, hotels and services.

## Map 01: Priority Areas for Cooling (layer by layer)

| Step | Layer | Weight | Source |
|---|---|---|---|
| 1 | Land surface temperature | 35 % | `Heat_Zones_Madinah` (land surface temperature classes, 30 m) |
| 2 | Land cover | 25 % | Sentinel-2 land cover, 10 m: built-up 1, open land (bare, rock, sand) 1; vegetation is cut out (below) |
| 3 | Places people use | 15 % | Same destinations and weights as the movement (OSM + Overture: mosques and schools 3, bus / rail and malls 2.5, parks 1.5, shops / hotels / services 1, Masjid an-Nabawi 10), within 300 m |
| 4 | Where people walk | 15 % | Pedestrian movement v5 (percentile rank, above). It is potential movement from walking access, not counted people |
| 5 | Missing shade | 10 % | 1 − green share within about 75 m: tree canopy (Meta/WRI 1 m), OSM green and Sentinel-2 vegetation, whichever is highest (30 % = fully shaded). In the layer, existing tree crowns and every Sentinel-2 vegetation pixel are cut out (empty) |
| = | Cooling priority | | All five combined on a 30 m grid |

The steps are listed by weight, largest first, in the panel, the click cards and the calculation table.

- **Why these weights (client methodology):** temperature and land cover together are 60 %, so hot open land is found as well as built-up areas, even where few people are today. Places and movement are 30 %. Missing shade is kept at 10 % so vegetation, already in the land cover, is not counted twice.
- **Already green is cut out, the same way for both sources:** the share of each 30 m cell under existing tree canopy (Meta/WRI, 10.5 km²) or Sentinel-2 vegetation (41.9 km²), together 43.6 km², is removed from the priority. This is the "Restricted" class of a weighted overlay: these areas already cool themselves. Before this change only the tree canopy was cut and vegetation got a lower land cover score (0.66), so green land was treated in two different ways.
- On the part of each cell that is left, the land cover score is 1 (built-up = open land, as in the methodology). Vegetation is therefore not counted twice. Note: because built-up and open land score the same, the 25 % land cover weight now acts through the vegetation cut; within the remaining land it adds the same 25 points everywhere.
- **Classes** are set by share of street length: Critical is the top 5 %, Very High 85–95 %, High 65–85 %, Moderate 40–65 %, Low below 40 %.
- **Result:** Critical 16.6 km², Very High 34.4 km², High 82.9 km², Moderate 221.6 km², Low 264.7 km² (area not already green).
- **Checks against the land cover** (shown in "Why these numbers?"):
  - The heat map agrees with the land cover: the two coolest heat classes are 82 % vegetation, the hottest classes only 1.7 %; heat vs. green share correlation −0.48.
  - Critical + Very High areas are 81.3 % built-up, 18.7 % open land and 0.0 % vegetation.
  - Missing shade layer: 0 of the 509,225 Sentinel-2 vegetation pixels (10 m) are drawn.
- **Land cover layer colours** (ESA WorldCover palette): built-up #FA0000, open land #B4B4B4, vegetation #006400; drawn at 40 % transparency.
- **Places list and chips** = OSM + Overture (719 mosques, 122 schools, 47 bus / rail stops, 89 malls, 75 parks, 3,242 shops, hotels and services). Each place's score is this map's priority at its location × 100.
- **Colours:** Critical is #A50026.
- **Where people walk** shows every OSM street (brightness = movement) plus the busy corridors, the same streets as Map 02.
- **Click anywhere** for the cell's own calculation: CP = 0.35T + 0.25L + 0.15P + 0.15M + 0.10S, with each part's value (0–100), weight and points, the cut for land already green, and the land cover share of that 30 m cell. Each criterion is a continuous 0–100 score (not reclassified to 1–5), so differences between cells are kept.

## Cell-level accuracy (v6)
- Every layer is drawn cell by cell (nearest, no smoothing or blending): priority, places, shade and Map 02 movement at 30 m; land cover at 10 m.
- The click cards read the same 30 m cell as the colour under the cursor. Before v6 they read a 90 m sample, and on 14.9 % of cells the card class differed from the map colour.
- Checked on every cell:
  - Map 01: 895,341 cells, card class = map colour on all of them. The card's parts × weights − cut equal the cell's priority within 0.4 points (storage step 1/250).
  - Map 02: 354,860 cells, popup class = map colour on all of them. The colour and the popup come from one class array.
  - In the browser, 5,000 random clicks on each map gave 0 differences.

## Map 02: Pedestrian Movement
- **Colour:** pedestrian movement v5, one colour per class: Very Low #FFD166, Low #F4895F, Medium #D6456B, High #9A2F9E, Very High #2B1660. No colour where nothing is within a 10-minute walk.
- **Streets:** all 7,713 km of OSM streets inside the boundary, motorways excluded. Brighter means more movement.
- **Walkers:**
  - Walkers are moving points at every zoom level.
  - 7,000 walkers on random 300–900 m walks along the streets. They start in proportion to street length × movement, so there are none where movement is zero.
  - The v3 walkers to the Haram and across the city are kept where movement is above zero.
  - Walkers go both ways on the Quba – Masjid an-Nabawi walkway (the two OSM footways of Quba Avenue).
- **Busy street corridors:** 732 km. The v3 corridors are kept only where movement is above zero (21 km dropped).
- **Points:** mosques, bus / rail stops, malls, and shops / hotels / services. All are off by default; click a point for its name and source.
- **Click anywhere** for the movement class and the destinations within a 10-minute walk.

## Rebuild
```
python -I movement_v5.py      # destination-based movement -> movement_30m.npy, movement_rank_30m.npy, movement_v5.json
python -I heat_priority.py    # priority grid (with ../maps/lulc_madinah.tif), land cover checks, layers -> madinah_data_v4.json
python -I pmi_layer.py        # Map 02 movement colour, extra points, click grid
python -I quba_walk.py        # Quba - Masjid an-Nabawi walkway paths
python -I streets_walk.py     # all streets + walkers; filters v3 walkers / corridors to movement > 0
python -I patch_v4.py         # template_v4.html from ../web/template.html
python -I patch_v4_existing.py
python -I patch_v4_map2clean.py
python -I patch_v5_movement.py
python -I patch_v5_notrees.py   # Map 01 without the new-tree layers
python -I patch_v6.py           # v6: no tree code left, Land cover step, Map 02 points + class colours
python -I inject_v4.py        # -> index.html
```
Use the ArcGIS Pro Python (`arcgispro-py3`). Only GDAL, numpy, scipy and duckdb are needed, no arcpy.
The Overture download script is `../overture/get_overture_places.py`.
