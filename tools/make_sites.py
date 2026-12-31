"""Builds sites-v1.tsv, one wind farm per line:
name, region, status (built/planned), where the positions come from, centre lat, lon, models, towers, roads
models: make|model|hub height;...   towers: label,dlat,dlon,model;...  (label may be empty; offsets from the centre in 0.00001 degrees)
roads: s or p (site or public), then dlat dlon dlat dlon ...;
entrances (left out when there are none): dlat,dlon,name;... with road names from the National Road Network (Open Government Licence - Canada)
Sources: Canadian Wind Turbine Database (Open Government Licence - Canada), US Wind Turbine Database (public domain) if asked for,
and new_sites.json for sites that aren't in either yet.
Sites already in the published list keep their centre: phones hold roads and pictures measured from it.
Usage: python3 -I make_sites.py - Wind_Turbine_Database_en.xlsx new_sites.json out.tsv published.tsv   (give us-wind-turbines.csv in place of - to add the US)"""
import collections, csv, json, sys
import openpyxl
STATES = dict(AL='Alabama', AK='Alaska', AZ='Arizona', AR='Arkansas', CA='California', CO='Colorado', CT='Connecticut', DE='Delaware', FL='Florida', GA='Georgia', HI='Hawaii', ID='Idaho', IL='Illinois', IN='Indiana', IA='Iowa', KS='Kansas', KY='Kentucky', LA='Louisiana', ME='Maine', MD='Maryland', MA='Massachusetts', MI='Michigan', MN='Minnesota', MS='Mississippi', MO='Missouri', MT='Montana', NE='Nebraska', NV='Nevada', NH='New Hampshire', NJ='New Jersey', NM='New Mexico', NY='New York', NC='North Carolina', ND='North Dakota', OH='Ohio', OK='Oklahoma', OR='Oregon', PA='Pennsylvania', RI='Rhode Island', SC='South Carolina', SD='South Dakota', TN='Tennessee', TX='Texas', UT='Utah', VT='Vermont', VA='Virginia', WA='Washington', WV='West Virginia', WI='Wisconsin', WY='Wyoming', PR='Puerto Rico', GU='Guam')
def clean(s): return ' '.join(str(s or '').replace('|', ' ').replace(';', ' ').replace(',', ' ').split())
sites = collections.defaultdict(list)  # (region, name, status, source) -> (label, lat, lon, (make, model, hub))
for x in csv.DictReader(open(sys.argv[1], encoding='utf-8')) if sys.argv[1] != '-' else []:
    if 'unknown' in x['project'].lower() or x['offshore'] == 'true' and not x['latitude']: continue
    sites[STATES.get(x['state'], x['state']), ' '.join(x['project'].split()), 'built', 'US list'].append(
        ('', float(x['latitude']), float(x['longitude']), (clean(x['manufacturer']), clean(x['model']), x['hub_height_m'])))
rows = openpyxl.load_workbook(sys.argv[2], read_only=True)['WTD'].iter_rows(values_only=True)
at = {name: i for i, name in enumerate(next(rows))}
for r in rows:
    g = lambda n: r[at[n]]
    if not g('Project Name') or g('Latitude') is None: continue
    sites[g('Province_Territory'), ' '.join(str(g('Project Name')).split()), 'built', 'Canadian list'].append(
        (clean(g('Turbine Number')), g('Latitude'), g('Longitude'), (clean(g('Manufacturer')), clean(g('Model')), g('Hub Height (m)') or '')))
empty, roads, ways = {}, {}, {}
pins = {(c[1], c[0]): (float(c[4]), float(c[5])) for c in (l.split('\t') for l in open(sys.argv[5], encoding='utf-8'))}
for s in json.load(open(sys.argv[3], encoding='utf-8')):
    k = s['region'], s['name'], s['status'], s['source']
    models = [tuple(m) for m in s['models']]
    sites[k] = [(t[0], t[1], t[2], models[t[3]] if t[3] is not None else None) for t in s['towers']]
    empty[k] = s['centre'], models
    roads[k] = s.get('roads', [])
    ways[k] = s.get('entrances', [])
def hub(h):  # a range such as 85-98 is left empty, so the crew sets it
    try: return '%g' % float(h)
    except (TypeError, ValueError): return ''
n = 0
with open(sys.argv[4], 'w', encoding='utf-8') as f:
    for k in sorted(sites, key=lambda k: (k[1].lower(), k[0])):
        t = sites[k]
        count = collections.Counter(x[3] for x in t if x[3])
        models = [m for m, _ in count.most_common()]
        if k in empty: models += [m for m in empty[k][1] if m not in models]
        lat, lon = ((min(x[i] for x in t) + max(x[i] for x in t)) / 2 for i in (1, 2)) if t else empty[k][0]
        lat, lon = pins.get(k[:2], (round(lat, 5), round(lon, 5)))
        towers = ';'.join('%s,%d,%d,%s' % (x[0], round((x[1] - lat) * 1e5), round((x[2] - lon) * 1e5), models.index(x[3]) if x[3] else '') for x in t)
        f.write('\t'.join([k[1], k[0], k[2], k[3], '%.5f' % lat, '%.5f' % lon, ';'.join('%s|%s|%s' % (m[0], m[1], hub(m[2])) for m in models), towers,
            ';'.join(r[0] + ' ' + ' '.join('%d %d' % (round((a - lat) * 1e5), round((b - lon) * 1e5)) for a, b in r[1]) for r in roads.get(k, []))] + ([';'.join('%d,%d,%s' % (round((a - lat) * 1e5), round((b - lon) * 1e5), clean(n)) for a, b, n in ways[k])] if ways.get(k) else [])) + '\n')
        n += len(t)
print(len(sites), 'sites', n, 'towers')
