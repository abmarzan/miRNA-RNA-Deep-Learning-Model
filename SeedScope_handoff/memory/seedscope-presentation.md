---
name: seedscope-presentation
description: SeedScope 20-slide presentation (pptx) built 2026-10-01/02 from real tool captures; where the build scripts live and which panels are simulated or locally computed
metadata:
  node_type: memory
  type: project
  originSessionId: 4f564216-d563-4c44-a389-f2bafb4bfaf4
  modified: 2026-10-01T12:46:47.634Z
---

Deck: `SeedScope_presentation_2026-10-02/SeedScope_presentation.pptx` (20 slides, speaker notes on all). Build chain in `SeedScope_presentation_2026-10-02/build/`: `capall.py` / `capdesign.py` / `capdc.py` / `capcards.py` (Playwright captures of the running tool in Demo mode) -> `figs_all.py` + `figs_tools.py` (PIL figure panels, `figlib.py`) -> `content.py` (slide text + notes) -> `deck.py` (python-pptx) -> `render.ps1` (PowerPoint COM export to PNG for QA).

**Why:** user (Abdullah) has to present to the supervisor and prepare for IELTS, so every slide carries Input -> Analysis -> Output, a KEY number, HOW TO READ and KEEP IN MIND, plus notes to read from. LinkedIn post only after the supervisor approves.

**How to apply:** if numbers change, edit `content.py`, re-run the capture/figure step for that tool, then `python deck.py`. Honest labelling is part of the design: expression table, luciferase plate and kinetics are SIMULATED/model (labelled on slides); fold, duplex and primer panels (slide 18) were computed by running the server's own `rnatools.py` (ViennaRNA 2.7.2, Primer3 2.3.1) on the laptop through `_devshim.js`, because the live service needs a Pro sign-in. TargetScan like-for-like (0.677 vs 0.629) and viral ROC-AUC about 0.59 are kept visible. See [[seedscope-demo-mode]] for the Demo switch the captures rely on.
