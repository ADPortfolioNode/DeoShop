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

## Buyer match + item sources batch (2026-12-21, dojo, NOT merged)
- [x] Item clicked searches buyers from metadata: who's looking /
      wholesale / marketplace buyer queries built per item
- [x] All buyer resources: Google, Craigslist wanted, Facebook
      Marketplace, eBay sold, OfferUp, Poshmark, Mercari, Nextdoor,
      local merchants — honest OPEN BY HAND / NEEDS KEY / LIVE badges
- [x] Buyers on file matched by wants/category/tags, ranked top price
- [x] Item search: Marketplace/Craigslist/Google available items +
      Deo products, source labels + dynamic counts, honest badges
- [x] Other items (not only Deo products) listed sellable with
      profit/likely keep + Match buyers per item
- [x] Concierge inference/friendly chat, voice+typed same handlers
      ("who's looking for tshirts", "find buyers for tee", "hi")
- [x] Denise rendered: 224 controls, each source verified, buyer
      match panel, 0 page errors; screenshot your_files/deoshop-buyer-match/
- [x] Targeted + full suite zero regression, frontend build compiled
- [ ] Merge once, one approval, only on Deo's go
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Wholesale/franchise workflow batch (2026-12-21, dojo, NOT merged)
- [x] His items as products to wholesalers/franchise buyers: 6-step
      workflow pack -> tiers -> high-probability targets -> pitch
      draft -> sample/deposit gate -> fulfil legal
- [x] Price tiers 12/24/50/100, test wholesale 50% retail; Deo
      margin unknown until real cost recorded, never guessed
- [x] Channels ranked probability fit score w/ shown factors:
      local retailers, Faire, franchise groups, corporate/uniform,
      RangeMe, distributors, campus/gift, LinkedIn, Thomasnet,
      trade shows — honest OPEN BY HAND / NEEDS ACCOUNT badges
- [x] Metadata queries wholesale/distributor/stockist/franchise/
      corporate/campus; junk store category flag fixed (title wins)
- [x] Wholesale/franchise buyers on file scored, retail-only excluded
- [x] Pitch draft only, exact-text approval, copy control verified;
      legal own-it/wholesale agreement, never retail arbitrage
- [x] Concierge inference + voice/typed same handlers
      ("wholesale buyers for tee", "franchise buyers for tshirts")
- [x] Denise rendered: 224 controls, 12/12 checks, copy effect,
      contrast white-on-noir, 0 page errors; screenshot
      your_files/deoshop-wholesale/denise-wholesale.png
- [x] Targeted + full suite zero regression (131 passed), build ok
- [ ] Merge once, one approval, only on Deo's go
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Simplify UI batch (2026-12-21, dojo, accumulates buyer+wholesale)
- [x] Buttons + progress bars guided workflow: one progress bar
      (Step X of 3, 33/67/100%), three big step buttons with real
      counts + gate checkmarks, one big Next button, Back button
- [x] Next disabled honestly (no items / nothing selected), label
      says why; Step 3 Next = Prepare flip drafts, nothing sent
- [x] Simple view default: secondary find tools + salepoints hide
      behind More tools, nothing removed, toggle aria-expanded
- [x] Concierge inference/voice+typed same handlers: next, back,
      where am i/progress, more tools, simple view (goNext/goBack)
- [x] Item detail quick buttons (Find buyers/Wholesale/Where it
      sells/Add a buyer) + wholesale pack/steps progress bars
- [x] Denise rendered: guide 33->67->100, Next gating, select 2,
      concierge where-am-i + next to Step 3 cart rendered, More
      tools show/hide, mobile 390/390 no bleed, white-on-noir,
      0 page errors; screenshot your_files/deoshop-simple-guided/
- [x] Targeted + full suite zero regression (136 passed), build ok
- [ ] Merge once, one approval, only on Deo's go
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)
