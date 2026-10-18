"""Sequence-evidence features for a miRNA : target pair.

This is a line-by-line port of the SeedScope web app's scanner and pairing code
(seedscope/js/analysis.js `scanSeeds`/`bestHit` and seedscope/js/pairing.js), run with
the consensus model's fixed settings: Watson-Crick seed pairing only, no mismatches.
The browser computes exactly the same numbers, so the trained weights transfer 1:1.

References for each quantity:
  canonical site types ............ Bartel 2009, Cell 136:215
  seed-duplex dG (nearest-neighbour) Xia et al. 1998 / Turner 2004; Garcia et al. 2011
  3'-supplementary pairing 13-16 .. Grimson et al. 2007, Mol Cell 27:91
  local AU content ................ Grimson et al. 2007
"""
import math
import re

WC = {'AU', 'UA', 'GC', 'CG'}
RANK = {'8mer': 4, '7mer-m8': 3, '7mer-A1': 2, '6mer': 1}
STACK = {
    'AA': -0.93, 'UU': -0.93, 'AU': -1.10, 'UA': -1.33,
    'CU': -2.08, 'AG': -2.08, 'CA': -2.11, 'UG': -2.11,
    'GU': -2.24, 'AC': -2.24, 'GA': -2.35, 'UC': -2.35,
    'CG': -2.36, 'GG': -3.26, 'CC': -3.26, 'GC': -3.42,
}
INIT, TERM_AU = 4.09, 0.45
_NON = re.compile(r'[^ACGUNRYKMSWBDHV]')


def to_rna(s):
    return _NON.sub('', str(s or '').upper().replace('T', 'U'))


def js_round2(x):
    """Math.round(x * 100) / 100 exactly as JavaScript does it (half rounds up)."""
    return math.floor(x * 100 + 0.5) / 100


def scan_seeds(m, t):
    """Canonical seed sites, Watson-Crick only, 0 mismatches (JS scanSeeds with allowGU=false, maxMM=0)."""
    hits = []
    if len(m) < 8 or not t:
        return hits
    long_starts = set()
    for L in (7, 6):
        probe = m[1:1 + L][::-1]
        # target window must be the Watson-Crick complement of the probe, base by base
        want = probe.translate(str.maketrans('ACGU', 'UGCA'))
        i = t.find(want)
        while i >= 0:
            if not (L == 6 and (i - 1) in long_starts):
                if L == 7:
                    long_starts.add(i)
                a1 = i + L < len(t) and t[i + L] == 'A'
                hits.append({'start': i + 1, 'end': i + L, 'seed_len': L,
                             'seed_type': ('8mer' if a1 else '7mer-m8') if L == 7 else ('7mer-A1' if a1 else '6mer')})
            i = t.find(want, i + 1)
    return hits


def best_hit(hits):
    if not hits:
        return None
    return sorted(hits, key=lambda h: (-RANK[h['seed_type']], h['start']))[0]


def seed_duplex_dg(m, t, hit):
    i, L = hit['start'] - 1, hit['seed_len']
    pairs = []
    for k in range(L):
        j = i + k
        q = i + L + 1 - j
        pairs.append((t[j], m[q - 1]))
    dg = INIT
    for k in range(len(pairs) - 1):
        (ta, ma), (tb, mb) = pairs[k], pairs[k + 1]
        if (ma + ta) in WC and (mb + tb) in WC:
            dg += STACK[ta + tb]

    def end_au(p):
        return (p[0] + p[1]) in ('AU', 'UA', 'GU', 'UG')
    if pairs:
        if end_au(pairs[0]):
            dg += TERM_AU
        if end_au(pairs[-1]):
            dg += TERM_AU
    return js_round2(dg)


def supplementary(m, t, hit):
    if len(m) < 16:
        return 0
    i, L = hit['start'] - 1, hit['seed_len']
    best = (0, 0, 0)  # contiguous, pairs, offset
    for d in range(-2, 5):
        pairs = run = max_run = 0
        for q in range(13, 17):
            j = i + L + 1 - q - d
            ok = 0 <= j < len(t) and (m[q - 1] + t[j]) in WC
            if ok:
                pairs += 1
                run += 1
                max_run = max(max_run, run)
            else:
                run = 0
        c, p, o = best
        if max_run > c or (max_run == c and pairs > p) or (max_run == c and pairs == p and abs(d) < abs(o)):
            best = (max_run, pairs, d)
    return best[0]


def local_au(t, hit, span=30):
    a = max(0, hit['start'] - 1 - span)
    b = min(len(t), hit['end'] + 1 + span)
    region = t[a:hit['start'] - 1] + t[hit['end'] + 1:b]
    if not region:
        return None
    return sum(1 for c in region if c in 'AU') / len(region)


FEATURES = ['n8', 'n7m8', 'n7a1', 'n6', 'supp', 'au', 'dg']


def features(mirna, target):
    """Raw (unscaled) feature vector. Must match seedscope/js/consensus.js `features`."""
    m, t = to_rna(mirna), to_rna(target)
    hits = scan_seeds(m, t)
    cnt = {k: 0 for k in RANK}
    for h in hits:
        cnt[h['seed_type']] += 1
    f = {'n8': math.log1p(cnt['8mer']), 'n7m8': math.log1p(cnt['7mer-m8']),
         'n7a1': math.log1p(cnt['7mer-A1']), 'n6': math.log1p(cnt['6mer']),
         'supp': 0.0, 'au': 0.0, 'dg': 0.0}
    b = best_hit(hits)
    if b:
        f['supp'] = supplementary(m, t, b) / 4
        au = local_au(t, b)
        f['au'] = 0.0 if au is None else au - 0.5
        f['dg'] = -seed_duplex_dg(m, t, b) / 10
    best_type = b['seed_type'] if b else 'none'
    return f, best_type
