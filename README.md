# canada-wind-farm-list
Canadian wind farms from public records: names, tower positions, turbine models and hub heights.

`sites-v1.tsv` holds the whole list, one wind farm per line. Phones read it straight from the `main` branch, so whatever is on `main` is live.

## What to know before relying on it
- Positions come from public records and can be out of date or slightly off. Tower numbers may differ from the numbers on the doors.
- Sites marked `planned` use planned positions, not surveyed ones.
- Public records run behind, so a new site can be missing while crews are already working there.
- Do not use this list as the only way to find a tower in an emergency.

## Sources
- [Canadian Wind Turbine Database](https://open.canada.ca/data/en/dataset/79fdad93-9025-49ad-ba16-c26d718cc070), Natural Resources Canada. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
- Madawaska: planned positions and site roads from the project maps dated November 2025 in Quebec's public environmental assessment register, file 3211-12-252. Road names from the National Road Network (Open Government Licence – Canada).
- Des Neiges - Secteur Sud: planned positions from the developer's December 2024 table in the same register, file 3211-12-242, approved in March 2025. The make and model are not public, so it only says 7 MW, with the 118 m tower height from the same file.

Only publicly recorded information goes in. Please don't send anything from a confidential site map.

## Columns (tab separated)
1. Name
2. Province or territory
3. Status: `built` or `planned`
4. Where the positions come from
5. Centre latitude
6. Centre longitude
7. Models, separated by `;`: `make|model|hub height in metres`
8. Towers, separated by `;`: `label,latitude offset,longitude offset,model number`
9. Roads, separated by `;`: `s` (site) or `p` (public), then pairs of offsets
10. Entrances, separated by `;`: `latitude offset,longitude offset,road name` (left out when there are none)

Offsets are from the centre, in 0.00001 degrees. Models are numbered from 0; empty means not known.

## Updating
Never rename a published site or move its centre: phones keep roads and pictures measured from it.

```
python3 -I tools/make_sites.py - Wind_Turbine_Database_en.xlsx tools/new_sites.json new.tsv sites-v1.tsv
python3 -I tools/check.py new.tsv sites-v1.tsv
```
Sites that aren't in the national database yet go in `tools/new_sites.json`.

## Roads and satellite pictures: extras-v1.tsv and roads-v1/

The app (2.22 and later) reads `extras-v1.tsv` right after `sites-v1.tsv`. It only lists sites that aren't built into the app yet, or whose roads were rebuilt.

First line: `extras`, `1`, and how many lines follow. After that, tab separated:

- `road`, Name/Region, centre latitude, centre longitude, file in `roads-v1/` (without `.bin`), bytes, sha256
- `sky`, Name/Region, picture path, UTM zone, left, top, day, megabytes

The app skips a line it can't read and keeps the rest. It keeps a road file only if its checksum is right. If a file is missing or doesn't match, it tries again at the next check. If the first line's count is wrong, it treats the file as cut off and keeps what it had.

To add a site, after it is in `sites-v1.tsv`:

    pip install pyarrow numpy shapely pyproj
    python3 tools/extras/make_extras.py . "Name/Region"
    python3 tools/extras/make_extras.py . --check

Publish `extras-v1.tsv` and `roads-v1/` in one commit. Every road file's name ends in part of its checksum, so an old copy can't be mistaken for a new one.

### Sources and licence

`roads-v1/` is made from OpenStreetMap data, by way of the Overture Maps transportation and base themes. © OpenStreetMap contributors, Overture Maps Foundation. It is available under the [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). This is separate from the government and public-record data in `sites-v1.tsv`.

The satellite pictures are not stored here. The `sky` lines point to Copernicus Sentinel-2 pictures in a public store.

The roads come from a public map. Nobody has checked them on site.
