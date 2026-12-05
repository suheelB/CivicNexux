# Ward boundary data

`davanagere_wards.geojson` in this folder currently holds **three made-up square
wards** covering a small patch of central Davanagere (ward numbers 1-3). They are
geometrically valid, carry `en` and `kn` names, and exist so the loader, the
geofence query and the tests have something real to work on. They are **not** the
corporation's wards and must not be used for a live deployment.

## Obtaining the real 45-ward boundary file

The authoritative source is **Davanagere City Corporation** (DCC). Ask its GIS /
e-governance cell for the ward boundary layer as SHP, KML or GeoJSON; the request
usually goes through the Commissioner's office. Karnataka State Remote Sensing
Applications Centre (KSRSAC) also publishes ward-level municipal boundary data
and is the fallback source.

Requirements for whatever file you obtain:

- 45 wards, ward numbers 1-45, matching the corporation's official numbering.
- EPSG:4326 (WGS84 lat/lon). Reproject with `ogr2ogr -t_srs EPSG:4326`.
- Polygon or MultiPolygon per ward; the loader wraps single Polygons into
  MultiPolygons automatically.
- `name_en` and `name_kn` for every ward. If the source only carries transliterated
  names, get the Kannada spelling confirmed by the corporation and mark it
  `TODO(kn-review)` in the commit until it is.

Convert SHP to GeoJSON:

```bash
ogr2ogr -f GeoJSON -t_srs EPSG:4326 davanagere_wards.geojson davanagere_wards.shp
```

Then make sure each feature has the properties the loader expects:

```json
{ "ward_number": 7, "code": "W07", "name_en": "Vinobha Nagar", "name_kn": "ವಿನೋಬಾ ನಗರ" }
```

`code` is optional (derived as `W07`), the other three are required.

## Loading

From the repository root, with the stack running:

```bash
make wards                                     # docker compose run --rm api python scripts/load_wards.py
bash scripts/dev.sh wards                      # same, without GNU make
```

Or point it at a file explicitly:

```bash
docker compose run --rm api python scripts/load_wards.py \
  --geojson /data/davanagere_wards.geojson
```

The compose file mounts this folder read-only at `/data` in the api container,
which is also the loader's fallback path.

The loader is idempotent: it upserts on `ward_number`, so re-running it with a
corrected file updates names and boundaries in place. It validates every polygon
with `ST_IsValid` before writing and refuses the whole file if one ward is bad.

The real 45-ward file is **not** committed until the corporation supplies it:
publishing boundary data we do not have the rights to would be worse than a
documented gap.
