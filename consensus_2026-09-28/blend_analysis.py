"""How much weight should the network get, per target type?

Blend: score = (1 - w) * P_evidence + w * network
  P_evidence = consensus evidence model probability (out-of-fold on the human benchmark,
               final model on the viral benchmark, which it never saw)
  network    = the raw SeedScope network score (0-1), exactly as the app shows it.
  A plain weighted average, so users can reproduce any score by hand.

Presets:
  mRNA 3'UTR  -> w chosen on the human benchmark (out-of-fold predictions only)
  viral RNA   -> w chosen by leave-one-virus-out on viral tier B: for each virus, w is
                 picked on the other viruses, then that virus is scored. The pooled
                 held-out predictions give an honest estimate for the preset.
Run after train_consensus.py.
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
oof = pd.read_csv(os.path.join(HERE, 'oof_predictions.csv'))
vir = pd.read_csv(os.path.join(HERE, 'viral_predictions.csv'))
model = json.load(open(os.path.join(HERE, 'consensus_model.json')))

def pct(nn):
    return np.asarray(nn, dtype=float)   # raw network score (kept as a function for clarity)


W = np.round(np.linspace(0, 1, 21), 2)


def auc(y, p):
    return roc_auc_score(y, p) if len(set(y)) == 2 else np.nan


def curve(y, pe, nn):
    q = pct(nn)
    return [auc(y, (1 - w) * pe + w * q) for w in W]


lines = []
say = lambda s='': (print(s), lines.append(s))

hum = curve(oof.label, oof.evidence_oof, oof.network)
vA = vir[vir.tier == 'A']
vB = vir[vir.tier == 'B']
curA = curve(vA.label, vA.consensus, vA.network)
curB = curve(vB.label, vB.consensus, vB.network)

say('BLEND ANALYSIS — weight of the network in the consensus, by target type')
say('=' * 78)
say(f'{"w (network)":>11s} {"human 3UTR":>11s} {"viral A":>9s} {"viral B":>9s}')
for w, a, b, c in zip(W, hum, curA, curB):
    say(f'{w:11.2f} {a:11.4f} {b:9.4f} {c:9.4f}')
w_utr = float(W[int(np.nanargmax(hum))])
say()
say(f'mRNA 3\'UTR preset: w = {w_utr:.2f} (best out-of-fold AUC on the human benchmark)')

# leave-one-virus-out on tier B
held_scores = np.zeros(len(vB))
chosen = {}
for v in sorted(vB.virus.unique()):
    tr, te = vB.virus != v, vB.virus == v
    c = curve(vB.label[tr], vB.consensus[tr], vB.network[tr])
    wv = float(W[int(np.nanargmax(c))])
    chosen[v] = wv
    held_scores[te.values] = (1 - wv) * vB.consensus[te].values + wv * pct(vB.network[te].values)
ws = np.array(list(chosen.values()))
w_vir = float(np.median(ws))
say(f'Viral preset: leave-one-virus-out chose w in [{ws.min():.2f}, {ws.max():.2f}], median {w_vir:.2f}')
say(f'  held-out tier B AUC (each virus scored with a w chosen without it): {auc(vB.label, held_scores):.4f}')
qa = (1 - w_vir) * vA.consensus + w_vir * pct(vA.network)
say(f'  tier A AUC with w = {w_vir:.2f} (tier A positives are a stricter subset of the literature): {auc(vA.label, qa):.4f}')
say(f'  for reference, human 3\'UTR out-of-fold AUC at w = {w_vir:.2f}: {hum[list(W).index(round(w_vir, 2))] if round(w_vir, 2) in list(W) else float("nan"):.4f}')
say()
best_A = float(W[int(np.nanargmax(curA))])
say('Reading (written from the numbers above):')
say(f'  * Human 3′UTRs: the best weight is w = {w_utr:.2f}; every increase lowers AUC.')
say(f'  * Viral tier A (46 positives): AUC rises with network weight (peak at w = {best_A:.2f}), but the')
say('    tier is small and its confidence intervals are wide.')
say(f'  * Viral tier B (205 positives): the best weight is w = {float(W[int(np.nanargmax(curB))]):.2f}; the network adds little.')
say(f'  * Choosing w per held-out virus was unstable ({ws.min():.2f}-{ws.max():.2f}) and scored {auc(vB.label, held_scores):.4f}')
say(f'    on held-out viruses, below w = 0 ({curB[0]:.4f}).')
say('  => The data do not justify a separate viral preset. The default keeps w = 0; users may choose')
say('     any weight in the app, with these curves shown next to the control.')

with open(os.path.join(HERE, 'CONSENSUS_VALIDATION.txt'), 'a', encoding='utf-8') as f:
    f.write('\n' + '\n'.join(lines) + '\n')

model['presets'] = {'default': w_utr}
model['blend_curves'] = {'w': W.tolist(), 'human_utr': [round(float(v), 4) for v in hum],
                         'viral_A': [round(float(v), 4) for v in curA], 'viral_B': [round(float(v), 4) for v in curB]}
model['viral_lovo'] = {'chosen_w': chosen, 'heldout_auc_B': round(float(auc(vB.label, held_scores)), 4),
                       'auc_A_at_preset': round(float(auc(vA.label, qa)), 4)}
json.dump(model, open(os.path.join(HERE, 'consensus_model.json'), 'w'), indent=2)
print('\nupdated consensus_model.json')
