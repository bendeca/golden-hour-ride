"""Builds assets/<course>_roads.js: every other road and track around a Swiss course, from swissTLM3D (© swisstopo).

Each line keeps its class (which sets its width and markings), its surface (paved or gravel) and, for bridges, its
surveyed height; everything else is laid on the ground by the page. Tunnels, stairs and paths inside buildings are
left out; tracks and paths (2 m and 1 m) only within 1.5 km of the ridden road, where they can still be seen.
Run after build_course.py:  python3 tools/build_course_roads.py basel
"""
import base64, json, math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import swisstlm as T

COURSE = sys.argv[1] if len(sys.argv) > 1 else 'basel'
course = json.loads(open(f'assets/{COURSE}.js').read().split(' = ', 2)[2].rstrip().rstrip(';'))
cE, cN = course['origin']; HALF = course['size'] / 2
# class: (code, width in metres); the page draws markings from the width and the code
KINDS = {'Autobahn': (1, 11.0), 'Autostrasse': (2, 9.0), 'Einfahrt': (3, 5.0), 'Ausfahrt': (3, 5.0), 'Verbindung': (4, 5.0),
         '10m Strasse': (5, 10.0), '8m Strasse': (6, 8.0), '6m Strasse': (7, 6.0), '4m Strasse': (8, 4.2), '3m Strasse': (9, 3.2),
         'Platz': (10, 6.0), 'Zufahrt': (8, 4.0), 'Dienstzufahrt': (8, 4.0), 'Raststaette': (10, 6.0),
         '2m Weg': (11, 2.2), '1m Weg': (12, 1.3), '1m Wegfragment': (12, 1.3), '2m Wegfragment': (11, 2.2)}
SKIP = {'Tunnel', 'Treppe', 'in/auf Gebaeude', 'Galerie', 'Unterfuehrung mit Treppe', 'Bruecke mit Treppe'}
BRIDGE = {'Bruecke', 'Gedeckte Bruecke', 'Bruecke mit Galerie', 'Steg', 'Staumauer, Wehr'}
road = [(p[0], p[2]) for p in course['road']]
def rdist(x, z):                                    # coarse: is a track worth keeping?
    return min(math.hypot(x - a, z - b) for a, b in road[::4])

def simplify(pts, tol):                             # Douglas-Peucker on the plan, keeping the ends
    if len(pts) < 3: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop(); (x1, z1), (x2, z2) = pts[a][:2], pts[b][:2]; L = math.hypot(x2 - x1, z2 - z1) or 1e-9; best, bi = 0, -1
        for i in range(a + 1, b):
            d = abs((x2 - x1) * (z1 - pts[i][1]) - (x1 - pts[i][0]) * (z2 - z1)) / L
            if d > best: best, bi = d, i
        if best > tol: keep[bi] = True; stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]

R = T.roads(int(cE - HALF), int(cN - HALF), int(cE + HALF) + 1, int(cN + HALF) + 1)
out, counts, npts = bytearray(), {}, 0
for r in R:
    if r['bridge'] in SKIP or r['kind'] not in KINDS: continue
    code, w = KINDS[r['kind']]
    pts = [(E - cE, -(N - cN), H) for E, N, H in r['pts'] if abs(E - cE) < HALF - 5 and abs(N - cN) < HALF - 5]
    if len(pts) < 2: continue
    if code >= 11 and min(rdist(x, z) for x, z, _ in pts[::max(1, len(pts) // 4)]) > 1500: continue
    bridge = r['bridge'] in BRIDGE
    pts = simplify(pts, 0.3)
    flags = (1 if r['surface'] == 'Natur' else 0) | (2 if bridge else 0)
    out += struct.pack('<BBH', code, flags, len(pts))
    for x, z, h in pts: out += struct.pack('<hh', round(x * 4), round(z * 4))
    if bridge: out += struct.pack('<%dh' % len(pts), *[round(h * 10) for _, _, h in pts])
    counts[r['kind']] = counts.get(r['kind'], 0) + 1; npts += len(pts)
print('lines kept: %d, points %d' % (sum(counts.values()), npts)); print(' ', sorted(counts.items(), key=lambda kv: -kv[1]))
js = f'window.RIDE_COURSES.{COURSE}.roads = ' + json.dumps({'lines': base64.b64encode(bytes(out)).decode(), 'credit': 'Roads: swissTLM3D © swisstopo.'}) + ';\n'
open(f'assets/{COURSE}_roads.js', 'w').write(js)
print(f'wrote assets/{COURSE}_roads.js', os.path.getsize(f'assets/{COURSE}_roads.js') // 1024, 'KB')
