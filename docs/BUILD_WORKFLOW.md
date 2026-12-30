# DeoShop build workflow — optimized (NEXT_TOUCH standard 11)

DeoShop is retail only. One repo, one batch, one merge.

1. **Fresh main first.** Verify main live; dojo blobs match main.
   Diverged main is the regression sign: stop, redo on fresh main,
   never snapshot-push over it.
2. **Design before code.** Goal/layout, ADD-proof (one next step,
   resume, park), REDUCTION (one workflow surface), concierge can
   use every function, typed = tapped = voice.
3. **Accumulate in the one dojo.** Smaller batches, never piecemeal
   push/PR. Nothing sent or paid; money stays draft-only.
4. **Targeted tests while building; full suite once** on the final
   candidate. Dynamic counts only. Zero regression; environmental
   failures named plainly, never hidden.
5. **Denise evidence, not claims.** Real starting state, mobile +
   desktop, every control, dynamic control/check counts, chat
   inspection dialogue, verbose inline in chat. Every flag is an
   unchecked checklist box with fix + re-walk.
6. **Preflight before the approval card.**
   `python scripts/workflow_preflight.py --manifest <manifest> \
   --checklist docs/CHECKLIST.md --section "next-touch" \
   --folder "/d/2026build/DeoShop"`
   READY only when unchecked = merge go / live proof / reclaim.
7. **Merge once** on Deo's go; blobs verified on main; tracker updated.
8. **Live proof** — Git Bash, one line at a time:
   `cd /d/2026build/DeoShop`, `git pull origin main`,
   `./start.sh --build`. Network WiFi link first, 127.0.0.1 second.
   Deo's screen is the verdict.
9. **Reclaim last**, only at confirmed 100%.

Metrics per batch: cycle time, approval cards + timeouts, defects
pre-merge vs live, suite counts, checklist percent.
