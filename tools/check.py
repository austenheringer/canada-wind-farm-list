"""Checks a new sites-v1.tsv before it is published. Usage: python3 -I check.py new.tsv published.tsv
Errors stop the publishing. Changes to published sites are listed, to be looked at one by one."""
import sys
def load(path):
    text = open(path, encoding='utf-8', newline='').read()
    assert text.endswith('\n') and '\r' not in text, 'must end with a line break, without carriage returns'
    sites = {}
    for line in text.split('\n')[:-1]:
        c = line.split('\t')
        assert len(c) in (9, 10), 'columns: ' + line[:60]
        key = c[0] + '/' + c[1]
        assert c[0] and key not in sites, 'name missing or twice: ' + key
        assert c[2] in ('built', 'planned'), 'status: ' + key
        lat, lon = float(c[4]), float(c[5])
        here = lambda a, b: 41 < a < 84 and -142 < b < -52
        assert here(lat, lon), 'centre outside Canada: ' + key
        models = [m.split('|') for m in c[6].split(';')] if c[6] else []
        for m in models: assert len(m) == 3 and m[1] and (not m[2] or 10 <= float(m[2]) <= 250), 'model: ' + key
        towers = [t.split(',') for t in c[7].split(';')] if c[7] else []
        for t in towers:
            assert len(t) == 4 and here(lat + int(t[1]) / 1e5, lon + int(t[2]) / 1e5), 'tower: ' + key
            assert t[3] == '' or 0 <= int(t[3]) < len(models), 'tower model: ' + key
            assert abs(int(t[1])) < 60000 and abs(int(t[2])) < 90000, 'tower far from the centre: ' + key
        for r in c[8].split(';') if c[8] else []:
            v = r.split(' ')
            assert v[0] in 'sp' and len(v) % 2 == 1 and [int(x) for x in v[1:]], 'road: ' + key
        for e in c[9].split(';') if len(c) > 9 and c[9] else []:
            a, b, name = e.split(',')
            int(a), int(b)
        sites[key] = c
    assert len(sites) >= 300, 'fewer than 300 sites: phones refuse the list'
    return sites
new, old = load(sys.argv[1]), load(sys.argv[2])
bad = 0
for k in old:
    if k not in new: print('ERROR gone or renamed:', k); bad = 1
    elif new[k][4:6] != old[k][4:6]: print('ERROR centre moved:', k); bad = 1
    elif new[k] != old[k]: print('changed:', k, [n for n, a, b in zip('name region status source lat lon models towers roads entrances'.split(), new[k], old[k]) if a != b])
for k in new:
    if k not in old: print('added:', k, new[k][3], new[k][7].count(';') + bool(new[k][7]), 'towers')
print(len(new), 'sites', sum(c[7].count(';') + bool(c[7]) for c in new.values()), 'towers', 'NOT OK' if bad else 'OK')
sys.exit(bad)
