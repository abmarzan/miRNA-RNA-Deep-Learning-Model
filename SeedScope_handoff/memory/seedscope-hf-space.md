---
name: seedscope-hf-space
description: "SeedScope Hugging Face Space (abmarzan/seedscope) setup facts: private repo needs GITHUB_TOKEN build secret, Windows CRLF breaks uploads"
metadata:
  node_type: memory
  type: project
  originSessionId: b16cd29e-ca0a-4496-8671-6c4b8468ae34
  modified: 2026-09-30T21:17:12.283Z
---

SeedScope backup engine + accounts run on HF Space `abmarzan/seedscope` (https://abmarzan-seedscope.hf.space), set up 2026-09-30. User has HF PRO. Private bucket `abmarzan/seedscope-accounts`. Secrets: HF_TOKEN (bucket-only), SESSION_SECRET, GITHUB_TOKEN (read-only Contents on the now-private abmarzan/portfolio-source). Variables: BUCKET_ID, ENGINE_REF (pinned commit), ALLOWED_ORIGINS=https://marzan.org (www redirects to apex).

Google sign-in (added 2026-09-30): Google Cloud project `seedscope-510217` (published, External, openid+profile only), secrets GOOGLE_CLIENT_ID/SECRET, variable GOOGLE_PUBLIC_URL=https://api.marzan.org (Cloudflare CNAME api→hf.space, DNS only; Space custom domain). Google callback must stay on api.marzan.org because hf.space is a public suffix. Testing locally needs ALLOWED_ORIGINS temporarily extended with http://localhost:8000, then reset.

State on 2026-10-01: SeedScope 3.7.0 live. Sign-in is Google only (Space variable SIGNIN_PROVIDERS=google; HF code kept, per the user's "never remove a feature" rule). Pro billing via Lemon Squeezy is built but OFF until the user creates the LS account and sets LEMONSQUEEZY_* secrets/variables (hf-space/SETUP.md §9c). Price decided: $9/month, $79/year, founding-member price lock. Next planned step: feature distribution per plan (proposed Pro features are listed as "soon" on the Plans page).

State on 2026-10-01 (later): SeedScope 3.9.0 live with the full Pro suite (genome scan, batch, variant report, 3D interactions, design check, protools, composer, pubpack, projects/share, alerts, API keys /v1, Pro priority). Releases: run `python tools/release.py X.Y.Z` (bumps ?v=, rebuilds import map, CSP hashes). CSP is still Report-Only in _headers (switch to enforcing after checking violations). RIGHT4/eCRF protected by Cloudflare Access (team square-thunder-efa2, owner email only); Cloudflare transform rule sets X-Client-IP=ip.src for mirna/mirna2. Space TRUSTED_PROXY_COUNT=1.

**Why:** portfolio-source went private, so the Docker build can only fetch mirna/backend_api with the GITHUB_TOKEN build secret. Uploading hf-space/ straight from the Windows checkout sent CRLF files and broke tools/RNAfold's shebang.

**How to apply:** upload the Space from `git archive HEAD hf-space` (LF), not the working copy; local login is the fine-grained `seedscope-upload` token. The user can't use a terminal well, so put secrets on the clipboard (Set-Clipboard) rather than asking them to run commands. Never paste or type tokens yourself.

Data library (added 2026-10-01, hf-space/seedscope_account/datasets.py): 7 datasets built on the Space from primary sources and stored in the bucket (datasets/lib/*-b1.bin, BUILD_TAG b1; bump to rebuild): miRBase 23.1 full (2,789 human + 22.1 names; 23.1 changed 505 human sequences, 247 seeds), HGNC, MANE transcripts, GO+Reactome sets, HPA tissue, GENCODE 50 lncRNA (197k), RefSeq viral (19,625). Public catalog /account/data/catalog (59/59 checks), Pro data at /account/data/mirnas, /set/<name>, /seq/<viral|lncrna>. Page seedscope/datasets/. Licence rule: only CC0/CC BY/open/public-domain data, because Pro is paid (MirGeneDB 3.0, miRTarBase, TargetScan, KEGG, MSigDB excluded).

State on 2026-10-01 (evening): SeedScope 3.11.0 live (main d1ccd91): ten new Pro tools (prohub keys exprint, sylamer, enrich, cerna, sponge, viralatlas, seedvariant, offtarget, luciferase, report), one shared 3'UTR loader in genomescan.js (loadUtrReference + loadUtrBlob wrapper), public Data library page /seedscope/datasets/. Real-data test harness: scratchpad realdata_server.py (port 8999) + in-page fetch shim. Merging agent branches that each touch genomescan.js caused duplicate exports / a lost brace — always import every changed module in the browser after merging. Never `git add -A seedscope` (the local data file is now in .gitignore).

3.12.0 live 2026-10-01 (main 88f1ad2): public /seedscope/validation/ page (164 GEO perturbation experiments; family rank 1 51.2% [43.6–58.8], primary set 41.2%; decoys/shuffles 0/164 at rank 1; CDF test over-rejects ~4x on real data) and the calibrated seed-family scan in Expression integration; JS matches the Python reference (family rank-1 164/164). Validation resource (not in any repo): E:\1. Github\1. miRNA-RNA-Deep-Learning-Model\tool_validation_2026-10-01\ (REPORT.md, JS_CROSSCHECK.md). Known gap: no public siRNA guide sequences, so the off-target scanner is unvalidated.

3.12.3 live 2026-10-01 (main a47a204). Full hand-over: E:\1. Github\1. miRNA-RNA-Deep-Learning-Model\tool_validation_2026-10-01\SeedScope_HANDOFF_2026-10-01.md (state, rules, what is live, validation numbers, pending agents siRNA + accuracy research, next steps, gotchas). CSP dry-run under enforcement found no violations from our code (report window inline handlers fixed); enforcing switch still pending the user's go-ahead.
