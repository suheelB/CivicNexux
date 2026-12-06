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

## Points of interest (severity)

`davanagere_pois.geojson` holds schools, hospitals and markets. The AI pass uses
the distance from a complaint to the nearest one of each (`pois` table, 300 m
search radius) to raise severity near places where people cannot easily move away.

The committed file is **five sample points** inside the three sample wards, with
`"sample": true` on every feature. It exists so the loader, the proximity query and
the tests have something real to work on; it is not the corporation's facility
list.

To replace it, get the list from the DCC education, health and market departments
(or their GIS cell) and convert it to a GeoJSON `FeatureCollection` of `Point`s in
EPSG:4326:

```json
{
  "type": "Feature",
  "properties": {
    "kind": "school",
    "name_en": "Govt. Primary School, Gandhi Nagar",
    "name_kn": "ಸರ್ಕಾರಿ ಪ್ರಾಥಮಿಕ ಶಾಲೆ, ಗಾಂಧಿ ನಗರ"
  },
  "geometry": { "type": "Point", "coordinates": [75.9185, 14.461] }
}
```

`kind` is one of `school`, `hospital`, `market`; all three properties are required
and both names must be non-blank. The loader upserts on `(kind, name_en)`, so a
corrected file moves a facility instead of duplicating it, and it refuses the whole
file if one feature is malformed.

```bash
make pois                                     # bash scripts/dev.sh pois
```

The severity model is only as good as this list: a school missing from it is a
school that earns no proximity points. Kannada names from a transliterated source
must be confirmed with the corporation and marked `TODO(kn-review)` until they are.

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
