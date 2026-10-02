# SeedScope — hand-over supplement (state at 2026-10-02)

Read `SeedScope_HANDOFF_2026-10-01.md` first (rules, architecture, validation numbers). This file only adds what changed since then, and where it differs this file wins. It contains no secrets.

## 1. Where things stand

| | State |
|---|---|
| Website `E:\1. Github\3. portfolio-source` (private repo `abmarzan/portfolio-source`) | `main` = `origin/main` = `71cccf2`, **SeedScope 3.13.0 is live**. Working tree clean, no stashes. |
| Research repo `E:\1. Github\1. miRNA-RNA-Deep-Learning-Model` | `main` = `origin/main` = `8beaa65` (3 README-only commits from GitHub were pulled on 2026-10-02; nothing pushed). |
| HF Space `abmarzan/seedscope` | No server change since the 2026-10-01 handoff (all 3.12.4–3.13.0 work is front-end). |

## 2. What was added after 3.12.3 (all live on main)

- 3.12.4 Content-Security-Policy is **enforcing** (`tools/update_csp.py`). 3.12.5 engine order. 3.12.6/3.12.7 **Feedback page** (`js/feedback.js`; server `hf-space/seedscope_account/feedback.py`; owner-only inbox + Excel export; owner = Space secret `OWNER_UIDS`).
- A single navigation menu groups **Guide / Community / Feedback** (`js/helpmenu.js`, `css/helpmenu.css`); the engine pill no longer overflows; the BETA word stays until plans are active.
- 3.12.10 Community page shows an honest "early days" card (the user asked for ~500 fake visitors; this was declined — real counts only). 3.12.11 Plans show 5 highlights per plan plus a "See all features" dialog. 3.12.12 plan cards draw a dark outline on hover (Pro keeps its static blue border).
- **3.13.0 Demo mode**: header switch, dashed "Sample" rows with a Use button, a violet bar per tool, a floating "Demo path" with 26 steps. One connected case everywhere: miR-122-5p, four validated targets (SLC7A1, CCNG1, ADAM17, ALDOA) + GAPDH negative control, HCV NC_004102.1 5′UTR, PDB 6N4O. Files: `js/demo.js`, `demodata.js`, `demo-core-tools.js`, `demo-pro-a/b/c.js`, `css/demo.css`.
- **Engine rule (user, 2026-10-02): use only `mirna2.marzan.org` (personal laptop). NEVER `mirna.marzan.org` (slow office laptop). When mirna2 is down or has ≥ 3 jobs running+queued, overflow to the Hugging Face Space.** Implemented in `api.js` (`ENGINES`, `BUSY_AT = 3`). The personal laptop must have the mirna2 engine and its Cloudflare tunnel running or the site runs on the Space.

## 3. Presentation (done, 2026-10-02)

Folder `SeedScope_presentation_2026-10-02/` (office laptop only, **untracked**, not needed on the personal laptop): `SeedScope_presentation.pptx` (20 slides, English notes) and `SeedScope_presentation_v2.pptx` (same slides with the Bangla notes, saved from PowerPoint by the user: part 1 background to delete after reading, part 2 what to say; the English-notes file was edited further by the user). Build scripts in `build/` (`content.py` text, `deck.py`, `figs_*.py`, `notes_bn_*.py`, `apply_notes_bn.py`). Honest-labelling: the expression table, luciferase plate and kinetics model are SIMULATED/model (stated on the slides); slide 18's fold/duplex/primer panels were computed by running the server's own `rnatools.py` (ViennaRNA 2.7.2, Primer3 2.3.1) locally because the live service needs a Pro sign-in. LinkedIn post: **only after the supervisor approves**. Known small simplification: slide 9 side text writes 7mer-m8 as `ACACUCC`; the tool's table shows `ACACUCCC`.

## 4. Still pending (nothing here was done)

1. HF CPU upgrade (~$22/month; Space is on `cpu-basic`) — waits for the user to say "upgrade".
2. Payments (Lemon Squeezy) still OFF; beta is free, every signed-in user gets Pro features.
3. Research sub-studies stopped unfinished: `tool_validation_2026-10-01/{sirna,improve,posctl}`. Do not claim they finished. The siRNA off-target scanner is unvalidated.
4. Optional small fix (would be 3.13.1): in the Molecule Designer the sample values are lost when switching tabs; add a tab-click auto-fill in the `design` entry of `js/demo-core-tools.js`.
5. User can delete the leftover empty folder `E:\1. Github\ps-engine-order`.

## 5. Not on GitHub (stays on the office laptop; NOT needed for website work)

- Big untracked folders in the research repo folder: `tool_validation_2026-10-01` (1.8 GB of validation data/results; the two handoffs and `dev_tools/` from it are copied into `SeedScope_handoff/` on GitHub), `external_validation_2026-09-18` (1.1 GB), `reproducibility_package_CLEAN_2026-09-09`, `consensus_2026-09-28`, `SeedScope_presentation_2026-10-02` (two decks + build scripts), `z_new_review_analysis_2026-09-04`, `z. ISC Fig Validation files`, `Claude outputs`, several `s5_evaluate_isc_final*.py` scripts and zips. The repos are code-only on purpose.
- Two old local-only branches: `codex/phd-portfolio-refresh` (2 commits, 2026-09-09, portfolio-source) and `yolo-final-attempt` (1 commit, 2025, research repo; its remote branch was deleted on purpose). Do not push them without asking.
- Claude memory notes (the useful content is copied into `SeedScope_handoff/memory/`).
- Everything the website, the Hugging Face server code (`hf-space/`) and the engine proxy need is in `portfolio-source` on GitHub. Both GitHub repos are private.

## 6. Working plan (decided by the user on 2026-10-02)

- **Office laptop is frozen**: no edits there. When work resumes there, only run `git pull --ff-only` in both repos (`portfolio-source`, `miRNA-RNA-Deep-Learning-Model`) to receive what was done on the personal laptop.
- **Personal laptop works from GitHub only** (it never needs the office laptop's folders): clone/pull `portfolio-source`, create a branch, make the changes the user asks for, run `python tools/release.py X.Y.Z`, push the branch, then the user approves the merge into `main` (every push/merge to `main` goes live on marzan.org). Never commit data files, results or secrets.
- Read these handoff files from the research repo: `SeedScope_handoff/SeedScope_HANDOFF_2026-10-01.md` then `SeedScope_handoff/SeedScope_HANDOFF_2026-10-02.md`. Local test helpers (`SeedScope_handoff/dev_tools/`, `devshim.js.txt` = the `_devshim.js` testing shim, copy it into `seedscope/` as `_devshim.js`, keep it out of git) are optional.
- Hugging Face / Cloudflare / Google logins are per machine: the user logs in themselves (tokens by clipboard, never typed or pasted into chat). Upload the Space from `git archive HEAD hf-space` (LF endings). The mirna2 engine and its Cloudflare tunnel run on the personal laptop.

## 7. Rules that still apply (unchanged)

Code only in the repo; never `git add -A seedscope`; every push to `main` is live, so work on a branch and run `python tools/release.py X.Y.Z` per release; never remove a feature; do not change `consensus.js` numbers, `mirna/backend_api/`, `mirna/classic/` or the `api.js` contract (the engine-list change above was requested explicitly); honest claims only (Consensus v2.0 ROC-AUC 0.804 [0.795–0.813]; show TargetScan like-for-like 0.677 vs 0.629; never "beats TargetScan" or "100% accurate"); short answers, simple language, they/them for unknown pronouns.
