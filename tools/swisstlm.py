"""swissTLM3D roads (© swisstopo, open data): every road and track in Switzerland as a 3D line, with its class
(motorway, or a road graded by width: 10 m, 8 m, 6 m, 4 m, 3 m, 2 m tracks, 1 m paths), surface and whether it is a
bridge or tunnel. Only the roads files are taken out of the 3.6 GB national download (by HTTP range requests);
the roads around a box are then kept in the shared cache and the big files deleted.
"""
import json, math, mmap, os, struct, urllib.request, zlib

ZIP = 'https://data.geo.admin.ch/ch.swisstopo.swisstlm3d/swisstlm3d_2026-02/swisstlm3d_2026-02_2056_5728.shp.zip'
DIR = 'tools/.cache/tiles/tlm'
LAYER = 'TLM_STRASSEN\\swissTLM3D_TLM_STRASSE'

def _range(url, a, b):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'Range': f'bytes={a}-{b}', 'User-Agent': 'golden-hour-ride-poc'}), timeout=600)

def _members(url):
    """The zip's central directory: {name: (local header offset, compressed size, size, method)}."""
    size = int(urllib.request.urlopen(urllib.request.Request(url, method='HEAD')).headers['Content-Length'])
    tail = _range(url, size - 65536, size - 1).read()
    i = tail.rfind(b'PK\x06\x06')                     # zip64 end record
    if i >= 0: cd_size, cd_off = struct.unpack_from('<QQ', tail, i + 40)
    else: i = tail.rfind(b'PK\x05\x06'); cd_size, cd_off = struct.unpack_from('<II', tail, i + 12)
    cd = _range(url, cd_off, cd_off + cd_size - 1).read(); out, p = {}, 0
    while p < len(cd) and cd[p:p + 4] == b'PK\x01\x02':
        method, csize, usize, nlen, xlen, clen = struct.unpack_from('<H8xIIHHH', cd, p + 10)[0:1] + struct.unpack_from('<IIHHH', cd, p + 20)
        off = struct.unpack_from('<I', cd, p + 42)[0]; name = cd[p + 46:p + 46 + nlen].decode('cp437')
        x = p + 46 + nlen; xe = x + xlen
        while x + 4 <= xe:                           # zip64 sizes and offset live in the extra field
            tag, ln = struct.unpack_from('<HH', cd, x)
            if tag == 1:
                vals, q = [], x + 4
                for v in (usize, csize, off):
                    if v == 0xFFFFFFFF: vals.append(struct.unpack_from('<Q', cd, q)[0]); q += 8
                    else: vals.append(v)
                usize, csize, off = vals
            x += 4 + ln
        out[name] = (off, csize, usize, method); p = xe + clen
    return out

def fetch_layer():
    """Download and unpack the roads layer's .shp and .dbf (about 3 GB unpacked) into DIR."""
    os.makedirs(DIR, exist_ok=True)
    mem = _members(ZIP)
    for ext in ('.shp', '.dbf'):
        dst = os.path.join(DIR, 'strasse' + ext)
        if os.path.exists(dst): continue
        off, csize, usize, method = mem[LAYER + ext]
        head = _range(ZIP, off, off + 29).read(); nlen, xlen = struct.unpack_from('<HH', head, 26)
        start = off + 30 + nlen + xlen
        src = _range(ZIP, start, start + csize - 1); z = zlib.decompressobj(-15); done = 0
        with open(dst + '.part', 'wb') as fh:
            while True:
                chunk = src.read(1 << 22)
                if not chunk: break
                data = z.decompress(chunk) if method == 8 else chunk; fh.write(data); done += len(data)
                print('\r  %s %d of %d MB' % (ext, done >> 20, usize >> 20), end='', flush=True)
            fh.write(z.flush())
        print(); os.replace(dst + '.part', dst)

def _dbf_fields(m):
    n, hlen, rlen = struct.unpack_from('<IHH', m, 4); fields, o, p = {}, 1, 32
    while m[p] != 0x0D:
        name = m[p:p + 11].split(b'\0')[0].decode('latin-1'); ln = m[p + 16]
        fields[name] = (o, ln); o += ln; p += 32
    return n, hlen, rlen, fields

def roads(E0, N0, E1, N1):
    """Roads touching the box, as dicts: kind, surface, bridge, tunnel, pts [(E, N, H), ...]. Cached per box."""
    key = os.path.join(os.path.dirname(DIR), 'tlm_roads_%d_%d_%d_%d.json' % (E0, N0, E1, N1))
    if os.path.exists(key): return json.load(open(key))
    for k in os.listdir(os.path.dirname(DIR)):        # a cached bigger box will do
        if k.startswith('tlm_roads_'):
            a = list(map(int, k[10:-5].split('_')))
            if a[0] <= E0 and a[1] <= N0 and a[2] >= E1 and a[3] >= N1:
                return [r for r in json.load(open(os.path.join(os.path.dirname(DIR), k))) if _touches(r['pts'], E0, N0, E1, N1)]
    fetch_layer()
    shp = open(os.path.join(DIR, 'strasse.shp'), 'rb'); S = mmap.mmap(shp.fileno(), 0, access=mmap.ACCESS_READ)
    dbf = open(os.path.join(DIR, 'strasse.dbf'), 'rb'); D = mmap.mmap(dbf.fileno(), 0, access=mmap.ACCESS_READ)
    n, hlen, rlen, F = _dbf_fields(D)
    want = {k: F[k] for k in F if k in ('OBJEKTART', 'BELAGSART', 'KUNSTBAUTE', 'VERKEHRSBE', 'STUFE', 'WANDERWEGE', 'NAME')}
    out, p, i, end = [], 100, 0, len(S)
    while p + 8 <= end:
        clen = struct.unpack_from('>i', S, p + 4)[0] * 2; r = p + 8; p = r + clen
        st = struct.unpack_from('<i', S, r)[0]
        if st not in (3, 13, 23): i += 1; continue
        x0, y0, x1, y1 = struct.unpack_from('<4d', S, r + 4)
        if x1 < E0 or x0 > E1 or y1 < N0 or y0 > N1: i += 1; continue
        npart, npt = struct.unpack_from('<ii', S, r + 36)
        parts = list(struct.unpack_from('<%di' % npart, S, r + 44)) + [npt]
        xy = struct.unpack_from('<%dd' % (2 * npt), S, r + 44 + 4 * npart)
        zo = r + 44 + 4 * npart + 16 * npt + 16
        zs = struct.unpack_from('<%dd' % npt, S, zo) if st == 13 else [0.0] * npt
        rec = hlen + i * rlen; attrs = {}
        for k, (o, ln) in want.items(): attrs[k] = D[rec + o:rec + o + ln].decode('utf-8', 'replace').strip()
        for a, b in zip(parts, parts[1:]):
            pts = [(round(xy[2 * j], 2), round(xy[2 * j + 1], 2), round(zs[j], 2)) for j in range(a, b)]
            if len(pts) >= 2: out.append({'kind': attrs.get('OBJEKTART', ''), 'surface': attrs.get('BELAGSART', ''), 'bridge': attrs.get('KUNSTBAUTE', ''),
                                          'level': attrs.get('STUFE', ''), 'use': attrs.get('VERKEHRSBE', ''), 'pts': pts})
        i += 1
    json.dump(out, open(key, 'w'))
    return out

def _touches(pts, E0, N0, E1, N1):
    return any(E0 <= x <= E1 and N0 <= y <= N1 for x, y, _ in pts)
