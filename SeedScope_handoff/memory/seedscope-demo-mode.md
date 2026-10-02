---
name: seedscope-demo-mode
description: "SeedScope Demo mode build (Oct 1-2 2026): header switch, sample rows, Demo path, one miR-122/HCV case; files, status, test recipe"
metadata:
  node_type: memory
  type: project
  originSessionId: 4f564216-d563-4c44-a389-f2bafb4bfaf4
  modified: 2026-10-01T05:40:43.902Z
---

Built on branch `wave18`, now merged: SeedScope 3.13.0 is live on main (71cccf2) and local main equals origin/main (checked 2026-10-02). Related: [[seedscope-feedback-and-engines]], [[seedscope-presentation]].

**What it is:** a small "Demo" switch in the top bar (default OFF, state in localStorage `ss-demo-v1`). ON shows dashed "Sample" rows with a Use button above registered inputs, a violet bar per tool ("Fill all", "Fill all & run", "Next: ..."), and a floating "Demo path" panel with 26 steps (Predict -> ... -> Publication pack). OFF removes everything, so no accidental overwrite. The user asked for this for a supervisor demo on the night of 2026-10-01.

**One connected case** (`js/demodata.js`): miR-122-5p, four validated targets with real MANE 3'UTR excerpts (SLC7A1, CCNG1, ADAM17, ALDOA) + GAPDH negative control, HCV NC_004102.1 5'UTR nt 1-400 (8mer at 22, 6mer at 38), 15-gene list, PDB 6N4O. Predict uses ~200-nt windows (`PREDICT_FASTA`) because the local engine was very slow on 400-520 nt targets.

**Files:** `js/demo.js` (core, STEPS, path), `js/demodata.js`, `js/demo-core-tools.js` (Predict, Studio, Lab, Design, Toolkit), `js/demo-pro-a.js` (genome, variants, batch, exprint, sylamer, enrich), `js/demo-pro-b.js` (cerna, sponge, viralatlas, offtarget, seedvariant, designcheck), `js/demo-pro-c.js` (biophys, seqlab, expdesign, protools, luciferase, composer, report, pubpack), `css/demo.css`. Entries register with `registerDemo({id, view|modal, fields:[{sel,label,get}], run, after, ...})`; the id must equal a STEPS id.

**Honesty rules:** simulated data (DE table, luciferase plate) must be labelled SIMULATED in the label, bar note and output. The user asked for ~500 fake visitors on the Community map; I declined (real counts only) and shipped an honest "early days" card instead.

**Local test recipe:** static server `scratchpad/static8011.py` on 8011; real data library `dev_tools/realdata_server.py` run with cwd = old scratchpad `...b16cd29e-.../scratchpad` (has dsroot/dswork) on 8999; untracked `seedscope/_devshim.js` (in .git/info/exclude) fakes a Pro login and redirects `/account/data/*` - import it after page load. Local prediction engine runs on 127.0.0.1:8080 (used automatically on localhost). Browser tabs share localStorage, so one tab's Demo toggle changes the next reload of another.

**Gotchas:** Bash heredocs mangle backslash-n in JS (use Write/Edit); header overflows were fixed with band rules in helpmenu.css/demo.css (verified 390-1920 px); `?prod` on localhost makes the site use the real marzan engines (both were down, Cloudflare 1033).

**Before the demo the user must:** start both laptop engines/tunnels (mirna, mirna2 answered error 1033) or use the HF CPU upgrade; sign in (Pro tools need a signed-in account during beta).

**Engine rule (user, 2026-10-02):** NEVER use mirna.marzan.org (slow office laptop). api.js ENGINES = ['https://mirna2.marzan.org'] (personal laptop) + the HF Space; overflow to the Space when mirna2 is down or has >= BUSY_AT (3) running+queued jobs. Verified with fetch stubs.

**Known limits of the samples:** Variant report depends on live Ensembl (5 genes in sample); sponge rank for HCV 5'UTR is fragile (1st-2nd); viral atlas ranks miR-122 4th; design-check samples give WARN/FAIL (honest); enrich uses a custom 15-gene set (circular by design); composer/report/pubpack need a Predict run open first.
