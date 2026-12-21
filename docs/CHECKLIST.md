# DeoShop checklist — regression gate (Deo 2026-12-21)

Every requested action is a box. Every Denise flag is an unchecked
box, never a comment. Under 100% = not done, Denise not HAPPY, no
reclaim. Zero regression means data handoffs across the app verified
end-to-end (select → cart → buyers), and the concierge can use all
app functions so voice commands work — voice and taps run the same
handlers.

## Flip cart handoff / sources / concierge (2026-12-21)
- [x] Request listed, DeoShop locked, main pulled fresh (`8bb9fad6`)
- [x] Reproduced: selected posted to backend (cart=2) but screen said
      "Cart is empty" — FlipCart stuck on `refreshKey={0}`
- [x] Fix: add selected reads cart back, claims only verified ids,
      refreshes rendered cart; Find buyers adds then opens Step 3
- [x] Items visible from each source: Source label on cards + Step 2
- [x] Filter works across all sources: Source chips w/ counts in
      Step 1 + Step 2, select-all = shown, concierge filter source
- [x] Concierge/voice: typed + 🎤 SpeechRecognition same parser,
      same handlers (step/select/add/filter/search/prepare/confirm/open)
- [x] Denise: every workflow, every control/effect/contrast walked
- [x] Targeted + full suite zero regression
- [x] Merge once, blob SHA verified, tracker updated
- [ ] Live proof on Deo's machine (pull + ./start.sh --build, select
      items, cart shows them; source filter; concierge command)
- [ ] Reclaim dojo resources + cleanup (only at 100%)
