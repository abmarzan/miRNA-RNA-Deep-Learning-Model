---
name: seedscope-feedback-and-engines
description: "SeedScope 3.12.7 live state 2026-10-01: feedback page + owner inbox, engine order mirna2-first, CSP enforcing, pending items"
metadata:
  node_type: memory
  type: project
  originSessionId: 4f564216-d563-4c44-a389-f2bafb4bfaf4
  modified: 2026-10-01T03:52:30.073Z
---

Live 2026-10-01 (main 4c3fd45, SeedScope 3.12.7). Related: [[seedscope-hf-space]].

- **CSP is enforcing** since 3.12.4 (`tools/update_csp.py` writes `Content-Security-Policy`; Cloudflare Web Analytics beacon allowed; Cloudflare's inline bot snippet stays blocked, harmless). Inline `onerror=` handlers were replaced by `data-fallback` in ui.js.
- **Engine order** (3.12.5): `api.js` ENGINES = mirna2 first, mirna second, HF Space last resort. It is load-balanced: list order only breaks ties/default. On 2026-10-01 both laptop engines answered Cloudflare error 1033 (tunnels off), so the site ran on the Space.
- **Feedback** (3.12.6/3.12.7): page `#/feedback` (`js/feedback.js`, `css/feedback.css`), server `hf-space/seedscope_account/feedback.py`. POST `/account/feedback` is public; inbox/export/update/delete are owner-only (others get 404). Owner = uids in Space **secret** `OWNER_UIDS` (set to the user's Google account id). Stored as `feedback/<yyyymm>/<id>.json` in the private bucket; Excel built with the standard library (no openpyxl on the Space). Test suite: `tool_validation_2026-10-01/dev_tools/test_feedback.py` (needs Flask venv; the scratchpad `fbvenv` was temporary).
- Deploy method that worked: upload only changed files with `HfApi.create_commit` from a `git archive HEAD hf-space` extraction (LF); `hf auth` login is `abmarzan` and can also set Space secrets/variables.

**Pending:** HF CPU upgrade (~$22/month, Space is on `cpu-basic`) needs the user's go-ahead/payment; siRNA, accuracy-research and sponge/viral positive-control sub-studies in `tool_validation_2026-10-01/{sirna,improve,posctl}` were stopped unfinished (agents died); payments (Lemon Squeezy) still off; leftover empty folder `E:\1. Github\ps-engine-order` can be deleted by the user.

**Why:** the user wants the tool shared widely after feedback + hosting are ready, and plans the next updates from feedback.
**How to apply:** start by checking the feedback inbox/export when asked "what do users say"; do not claim research sub-studies finished.
