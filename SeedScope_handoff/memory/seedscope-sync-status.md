---
name: seedscope-sync-status
description: GitHub sync check of 2026-10-02 for portfolio-source and the research repo, what is local-only, and the transfer folder for the personal laptop
metadata:
  type: project
---

On 2026-10-02 both repos were checked against GitHub. portfolio-source: main = origin/main = 71cccf2 (SeedScope 3.13.0 live), clean tree, no stashes. Research repo `miRNA-RNA-Deep-Learning-Model`: local was 3 README-only commits behind; fast-forwarded to origin/main 8beaa65 (nothing pushed).

**Local-only (never on GitHub):** big untracked folders in the research repo (tool_validation 1.8 GB, external_validation 1.1 GB, reproducibility package, presentation folder, etc.), `seedscope/_devshim.js`, branch `codex/phd-portfolio-refresh` (2 unpushed commits) and `yolo-final-attempt` (remote deleted on purpose), and these memory notes.

**Why:** the user is moving to the personal laptop (mirna2 host) for the next session; a new session there has no memory of this chat.

**How to apply:** point a new session at `SeedScope_transfer_2026-10-02/handoff/` (inside the research repo folder, untracked) and `tool_validation_2026-10-01/SeedScope_HANDOFF_2026-10-02.md`. Do not push the big data folders. Do not push the two old local branches without asking. See [[seedscope-demo-mode]].
