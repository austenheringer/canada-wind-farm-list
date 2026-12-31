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
