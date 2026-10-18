"""SeedScope Consensus — a transparent supporting model for the SeedScope network.

Question: can interpretable sequence evidence, combined with the network score, give
users better-calibrated predictions today, while the network itself is being retrained?

Data (all external to SeedScope's training; built on 2026-09-18, see ../external_validation_2026-09-18):
  * Human 3'UTR benchmark: miRTarBase 10.0 functional MTIs (luciferase / western blot),
    8,840 pairs, 50% positives, negatives = a different miRNA on the SAME 3'UTR.
  * Viral benchmark: curated human-miRNA : virus-genome pairs, 20 dinucleotide-shuffled
    decoy miRNAs per positive, scored against the same genome (tiers A strict, B permissive).

Protocol (fixed before looking at results):
  1. Features = seed_features.FEATURES (+ the network score), computed by the exact port
     of the web app's code.
  2. Logistic regression, L2 (C=1), standardised features.
  3. Human benchmark: 5-fold cross-validation GROUPED BY SEED (miRNA nt 2-8), so every test
     fold contains only seeds never seen in training. Out-of-fold predictions -> AUC with
     2,000-sample bootstrap 95% CI.
  4. The network weight is constrained to be >= 0: a binding-affinity score must not count
     against binding. If the unconstrained fit gives it a negative weight, it is set to 0
     and this is reported.
  5. Final model = fit on ALL human pairs. Independent test = viral benchmark, never used
     for fitting or for any choice above.
Outputs: CONSENSUS_VALIDATION.txt, consensus_model.json (used by the web app),
         oof_predictions.csv, viral_predictions.csv, benchmark_features.json (for the
         interactive model page).
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from sklearn.model_selection import GroupKFold

sys.path.insert(0, os.path.dirname(__file__))
from seed_features import features, FEATURES, RANK  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.join(HERE, '..', 'external_validation_2026-09-18')
RNG = np.random.default_rng(20260928)
out_lines = []


def say(s=''):
    print(s)
    out_lines.append(s)


def boot_auc(y, p, n=2000):
    y, p = np.asarray(y), np.asarray(p)
    base = roc_auc_score(y, p)
    idx_pos, idx_neg = np.where(y == 1)[0], np.where(y == 0)[0]
    vals = []
    for _ in range(n):
        s = np.concatenate([RNG.choice(idx_pos, len(idx_pos)), RNG.choice(idx_neg, len(idx_neg))])
        vals.append(roc_auc_score(y[s], p[s]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return base, lo, hi


def fmt(y, p):
    a, lo, hi = boot_auc(y, p)
    return f"{a:.4f} [{lo:.3f},{hi:.3f}]", a


def feature_table(mirnas, targets):
    rows, types = [], []
    for m, t in zip(mirnas, targets):
        f, bt = features(m, t)
        rows.append([f[k] for k in FEATURES])
        types.append(bt)
    return np.array(rows, dtype=float), types


class Consensus:
    """Standardise -> logistic regression, with an optional non-negative network weight."""

    def __init__(self, use_nn=True):
        self.use_nn = use_nn

    def _fit(self, X, nn, y):
        Z = np.column_stack([X, nn]) if self.use_nn else X
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-9
        self.lr = LogisticRegression(C=1.0, max_iter=2000).fit((Z - self.mu) / self.sd, y)

    def fit(self, X, nn, y):
        self._fit(X, nn, y)
        self.nn_raw_coef = float(self.lr.coef_[0][-1]) if self.use_nn else None
        self.nn_constrained_to_zero = False
        if self.use_nn and self.nn_raw_coef < 0:          # constraint: network weight >= 0
            self.use_nn = False
            self._fit(X, nn, y)
            self.nn_constrained_to_zero = True
        return self

    def predict(self, X, nn):
        Z = np.column_stack([X, nn]) if self.use_nn else X
        return self.lr.predict_proba((Z - self.mu) / self.sd)[:, 1]


# ------------------------------------------------------------------ human benchmark
ev = pd.read_csv(os.path.join(EXT, 'external_eval_set.csv'))
sc = pd.read_csv(os.path.join(EXT, 'external_scored.csv'))
assert (ev['miRNA'].values == sc['miRNA'].values).all()
X, best_types = feature_table(ev.mirna_seq, ev.utr_seq)
y = ev.label.values.astype(int)
nn = sc.seedscope.values
seed_ord = np.array([RANK.get(b, 0) for b in best_types])
assert (seed_ord == sc.seed_match_score.values).all(), 'scanner disagrees with the benchmark seed ordinal'
groups = ev.mirna_seq.str.upper().str.replace('T', 'U').str[1:8].values

say('SEEDSCOPE CONSENSUS — external validation of a supporting model')
say('=' * 92)
say(f'Human 3\'UTR benchmark: {len(y):,} pairs, {y.sum():,} positives, {len(set(ev.miRNA)):,} miRNAs, '
    f'{len(set(groups)):,} seed families, {ev["Target Gene"].nunique():,} UTRs')
say('Cross-validation: 5 folds grouped by seed (nt 2-8); every test fold contains unseen seeds.')
say()

oof = {k: np.zeros(len(y)) for k in ['evidence', 'consensus', 'unconstrained']}
nn_coefs = []
for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
    m_e = Consensus(use_nn=False).fit(X[tr], nn[tr], y[tr])
    oof['evidence'][te] = m_e.predict(X[te], nn[te])
    m_c = Consensus(use_nn=True).fit(X[tr], nn[tr], y[tr])
    oof['consensus'][te] = m_c.predict(X[te], nn[te])
    nn_coefs.append(m_c.nn_raw_coef)
    Z = np.column_stack([X[tr], nn[tr]])
    mu, sd = Z.mean(0), Z.std(0) + 1e-9
    lr = LogisticRegression(C=1.0, max_iter=2000).fit((Z - mu) / sd, y[tr])
    oof['unconstrained'][te] = lr.predict_proba((np.column_stack([X[te], nn[te]]) - mu) / sd)[:, 1]

say(f'{"Method":52s} {"ROC-AUC [95% CI]":24s} {"AvgPrec":>8s} {"Brier":>7s}')
rows = [('SeedScope network alone (raw score)', nn, False),
        ('Canonical seed-match ordinal (baseline)', seed_ord, False),
        ('Sequence evidence model (no network), out-of-fold', oof['evidence'], True),
        ('Consensus: evidence + network (weight >= 0), OOF', oof['consensus'], True),
        ('  (diagnostic) unconstrained network weight, OOF', oof['unconstrained'], True)]
for name, p, prob in rows:
    s, _ = fmt(y, p)
    say(f'{name:52s} {s:24s} {average_precision_score(y, p):8.4f} {brier_score_loss(y, p) if prob else float("nan"):7.4f}')
say()
say('Network coefficient (standardised) in each training fold, before the >= 0 constraint:')
say('  ' + ', '.join(f'{c:+.3f}' for c in nn_coefs))
say()

# strata
say('Stratified (out-of-fold consensus vs raw network):')
for name, mask in [('miRNAs never in SeedScope training', ev.mirna_in_training.values == 0),
                   ('pairs TargetScan can score', ~sc.targetscan_score.isna().values)]:
    yy = y[mask]
    say(f'  {name}: n={mask.sum():,}, positives={yy.sum():,}')
    for lab, p in [('network', nn[mask]), ('seed ordinal', seed_ord[mask]), ('consensus', oof['consensus'][mask])]:
        s, _ = fmt(yy, p)
        say(f'      {lab:14s} {s}')
    if name.startswith('pairs TargetScan'):
        s, _ = fmt(yy, sc.targetscan_score.values[mask])
        say(f'      {"TargetScan":14s} {s}')
say()

# calibration of the out-of-fold consensus
say('Calibration of the out-of-fold consensus (balanced benchmark, 50% positives):')
bins = np.linspace(0, 1, 11)
say(f'  {"predicted":>12s} {"n":>6s} {"observed":>9s}')
calib = []
for lo, hi in zip(bins[:-1], bins[1:]):
    msk = (oof['consensus'] >= lo) & (oof['consensus'] < hi + (1e-9 if hi == 1 else 0))
    if msk.sum() >= 20:
        say(f'  {lo:.1f}-{hi:.1f}      {msk.sum():6d} {y[msk].mean():9.3f}')
        calib.append({'lo': round(lo, 2), 'hi': round(hi, 2), 'n': int(msk.sum()), 'obs': round(float(y[msk].mean()), 4),
                      'pred': round(float(oof['consensus'][msk].mean()), 4)})
say()

# ------------------------------------------------------------------ final model
final = Consensus(use_nn=True).fit(X, nn, y)
names = FEATURES + (['nn'] if final.use_nn else [])
coef = final.lr.coef_[0]
say('Final model (fit on all human pairs) — standardised coefficients:')
for n_, c in zip(names, coef):
    say(f'  {n_:6s} {c:+.4f}')
say(f'  intercept {final.lr.intercept_[0]:+.4f}')
say(f'  network weight: {"constrained to 0 (unconstrained fit was " + format(final.nn_raw_coef, "+.4f") + ")" if final.nn_constrained_to_zero else "kept"}')
say()

# ------------------------------------------------------------------ viral benchmark (independent)
vg = json.load(open(os.path.join(EXT, 'viral_genomes.json')))
vs = pd.read_csv(os.path.join(EXT, 'viral_scored.csv'))
vX, vtypes = feature_table(vs.mirna_seq, [vg[v] for v in vs.virus])
vy = vs.label.values.astype(int)
vnn = vs.seedscope.values
vp = final.predict(vX, vnn)
vord = np.array([RANK.get(b, 0) for b in vtypes])
say('INDEPENDENT TEST — viral benchmark (never used for fitting or choices)')
say('  positives: curated human miRNA : virus pairs; negatives: 20 dinucleotide-shuffled decoy')
say('  miRNAs per positive against the same genome (prevalence 4.8%).')
for tier in ['A', 'B']:
    msk = vs.tier.values == tier
    yy = vy[msk]
    say(f'  Tier {tier}: rows={msk.sum():,} positives={yy.sum():,}')
    for lab, p in [('network', vnn[msk]), ('seed ordinal', vord[msk]), ('consensus', vp[msk])]:
        s, _ = fmt(yy, p)
        say(f'      {lab:14s} {s}   AvgPrec {average_precision_score(yy, p):.4f}')
say()
say('Reading: AUC 0.50 = no signal. CIs from 2,000 stratified bootstrap resamples.')
say('The consensus is a supporting model: it does not change the network; it reports how much')
say('each piece of evidence contributes, so users can see and adjust the weighting.')

open(os.path.join(HERE, 'CONSENSUS_VALIDATION.txt'), 'w', encoding='utf-8').write('\n'.join(out_lines) + '\n')

# ------------------------------------------------------------------ artefacts
model = {
    'name': 'SeedScope Consensus',
    'version': '1.0.0',
    'date': '2026-09-28',
    'features': names,
    'mean': [float(v) for v in final.mu],
    'sd': [float(v) for v in final.sd],
    'coef': [float(v) for v in coef],
    'intercept': float(final.lr.intercept_[0]),
    'network_weight_constrained_to_zero': bool(final.nn_constrained_to_zero),
    'network_unconstrained_coef': final.nn_raw_coef,
    'scanner': {'allowGU': False, 'maxMM': 0},
    'trained_on': 'miRTarBase 10.0 functional MTIs (luciferase/western), 8,840 matched pairs',
    'prevalence': 0.5,
}
json.dump(model, open(os.path.join(HERE, 'consensus_model.json'), 'w'), indent=2)

pd.DataFrame({'miRNA': ev.miRNA, 'target_gene': ev['Target Gene'], 'label': y, 'seed_group': groups,
              'best_site': best_types, **{k: X[:, i] for i, k in enumerate(FEATURES)},
              'network': nn, 'seed_ordinal': seed_ord, 'evidence_oof': oof['evidence'],
              'consensus_oof': oof['consensus']}).to_csv(os.path.join(HERE, 'oof_predictions.csv'), index=False)
pd.DataFrame({'tier': vs.tier, 'miRNA': vs.miRNA, 'virus': vs.virus, 'label': vy, 'best_site': vtypes,
              **{k: vX[:, i] for i, k in enumerate(FEATURES)}, 'network': vnn, 'seed_ordinal': vord,
              'consensus': vp}).to_csv(os.path.join(HERE, 'viral_predictions.csv'), index=False)

# compact numeric table for the interactive model page (no names, no sequences)
seed_ids = {s: i for i, s in enumerate(sorted(set(groups)))}
bench = {'features': FEATURES + ['nn'], 'label': y.tolist(), 'group': [seed_ids[g] for g in groups],
         'X': [[round(float(v), 4) for v in row] + [round(float(n_), 4)] for row, n_ in zip(X, nn)],
         'calibration': calib}
json.dump(bench, open(os.path.join(HERE, 'benchmark_features.json'), 'w'), separators=(',', ':'))
print('\nwrote artefacts to', HERE)
