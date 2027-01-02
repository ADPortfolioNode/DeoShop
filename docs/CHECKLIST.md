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
- [x] Merge once on Deo's go (PR #17, main f9cadeaa)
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
- [x] Merge once on Deo's go (PR #17, main f9cadeaa)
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
- [x] Merge once on Deo's go (PR #17, main f9cadeaa)
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Printful costs + wholesale outlets batch (2026-12-21, dojo, NOT merged)
- [x] Printful vendor: buy-in = base variant cost + $5 customization
      (Deo rule); highest variant recorded, low/high shown
- [x] Honest access: catalog public, exact variant mapping needs
      Deo's PRINTFUL_API_TOKEN in local .env — NEEDS TOKEN badge,
      0/53 costs known until sync, never guessed from titles
- [x] Sync exact-match only (name/external_id), unmatched reported;
      manual base-cost record fallback (+$5), autoload preserves cost
- [x] Margin/wholesale tiers recalc from buy-in, viable flag,
      retail margin; concierge "printful cost for <product>",
      "sync printful costs", "wholesale outlets for <product>"
- [x] Wholesale outlets preferred: outlet + jobber channels ranked
      first by shown probability factors, draft-only pitch,
      exact-text approval, no invented contacts
- [x] Google dial-in queries where wholesale purchasers listed:
      relevance quantified w/ factors, OPEN BY HAND, result count
      unknown until opened, never scraped/invented
- [x] Denise rendered: 122 controls, outlets preferred, NEEDS
      TOKEN, sync gate, record base 8.50 -> buy-in $13.50 read back,
      retail margin $5.69, tier below-buy-in flagged, draft-only,
      0 page errors; screenshot your_files/deoshop-printful-costs/
- [x] Targeted + full suite zero regression (143 passed), build ok
- [x] Merge once, one approval, only on Deo's go (Deo go 2026-12-22, merge all but mentor)
- [ ] Live proof on Deo's machine (+ Printful token in .env, sync)
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Keystone / bulk pricing batch (2026-12-22, dojo, NOT merged)
- [x] Printful vendor store buy-in; paid orders honored by vendor
      fulfilment, no stock bought ahead; display keystone shown
      (2x cost, display keystoned/below-keystone flagged)
- [x] Profit uses item cost, not retail: store product with unknown
      Printful cost = profit unknown + "needs cost" gate, never
      retail counted as profit / never "free"
- [x] Customer pays retail unless bulk in consideration; bulk =
      Printful cost + half profit margin (margin = retail - cost),
      same bulk unit at 12/24/50/100, pitch + inference carry it;
      cost unknown = bulk unknown, old 50%-of-retail test price gone
- [x] Concierge infers: "bulk price for <product>" / "profit for
      <product>" typed+voice same handler, inference read back
- [x] Denise rendered (data copy only): 122 controls, NEEDS TOKEN
      before, record base $8.50 -> cost $13.50, retail $28.85,
      margin $15.35, bulk $21.18/unit tiers read back, concierge
      bulk command opened product + inference; screenshot
      your_files/deoshop-keystone-bulk/denise-keystone-bulk.png;
      product-image tunnel errors on VM only, no page JS errors
- [x] Targeted 33 + full suite zero regression (147 passed), build ok
- [x] Merge once, one approval, only on Deo's go (Deo go 2026-12-22, merge all but mentor)
- [ ] Live proof on Deo's machine (+ Printful token in .env, sync)
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Wholesale correction batch (2026-12-22, dojo)
- [x] Cost = Printful.com price (no $5 added to cost); StainlessDeoism
      sale price keystoned (2x cost shown, below-keystone flagged)
- [x] Wholesale/sell price = cost + $5 negotiation room — negotiate
      from there, never break the cost floor; supersedes bulk =
      cost + half margin everywhere (backend, UI, pitch, inference,
      concierge); profit = retail - cost; unknown cost honest
- [x] Denise rendered (data copy only): 195 controls, opened Radiate
      tee, recorded Printful price $8.50 -> cost $8.50, wholesale
      $13.50/unit tiers + cost-floor wording read back, 0 page
      errors; screenshot your_files/deoshop-wholesale-correction/
- [x] Targeted 20 + full suite zero regression (147 passed), build ok
- [ ] Merge once, one approval, only on Deo's go (go given 2026-12-22)
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Simplify UI batch (2026-12-22, same dojo batch)
- [x] One workflow per page: only the active step open; inactive
      steps minimized to compact bars, tap to open
- [x] Concierge task timeline rendered: heard -> understood ->
      worked -> next nodes lit per command, reply read back
- [x] Denise rendered (data copy): 195 controls, 1 active + 2
      minimized, "where am i" timeline 4 lit nodes, concierge
      "next" opened Step 2 (still 1 active/2 minimized), 0 page
      errors; screenshot your_files/deoshop-wholesale-correction/
      denise-one-workflow-timeline.png
- [x] Full suite zero regression (148 passed), frontend build ok
- [ ] Merge once with wholesale correction, only on Deo's go (given)
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Flip-buying resource batch (2026-12-28, dojo)
- [x] Facebook reel https://www.facebook.com/share/r/1FhBPDHm2g/
      saved as flip-buying resource, OPEN BY HAND — NOT DECODED
      (Facebook not connected; no reel content claimed/invented)
- [x] Buying workflow attached: open by hand -> note item/source/
      price -> Step 1 search/paste scored -> likely keep checked,
      cost floor never guessed -> Step 2 select -> Step 3 buyers
- [x] GET /api/flip-resources + Step 1 card with open-by-hand link
- [x] Denise check: endpoint 200, badge/link/4 steps read back,
      built bundle carries card; no flags
- [x] Targeted 3 + full suite zero regression (151 passed), build ok
- [ ] Merge once, one approval, only on Deo's separate go
- [ ] Live proof on Deo's machine
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Containers + hub redesign batch (2026-12-28, dojo, accumulates flip resource)
- [x] Free container APIs integrated: Western Container Sales MCP
      (delivered prices) + Container Corridor MCP (depot prices),
      no key/account; parent-child spider GET /api/containers/spider
      discovers child tools live (2 parents, 16 children live)
- [x] Containers workflow Step 1: ZIP/size/condition search,
      delivered vs depot comparison, verdict, workflow steps,
      concierge "containers <ZIP>" typed=voice=tap
- [x] Denise live: spider 2/16, search 11423 = 18 offers
      (western 10 + corridor 8), cheapest delivered 20ft WWT
      $2,144, delivery check SKU EWR20SCWWT $655/$2,144;
      flaky-API retry + limit-8 truncation guard; no flags
- [x] Hub redesign: one spine Find->Rate->Select->Buyers->
      Pay (PayPal)->Ledger, parent-child API registry by fit,
      simplifications named; nothing removed
- [x] PayPal payment: PayPal.Me amount link from Config
      seller.paypal_me, draft exact-text approval, NOT SENT/
      NOT PAID, verify in PayPal before shipping; no handle =
      NEEDS SETUP, no link invented
- [x] Infographic: your_files/deoshop-hub-infographic/
      deoshop-hub-infographic.svg
- [x] Targeted containers+hub tests + full suite zero
      regression, frontend build ok
- [ ] Merge once, one approval, only on Deo's separate go
- [ ] Live proof on Deo's machine (+ PayPal.Me name in Config)
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Next-touch 1-11 + WiFi start batch (2026-12-30, dojo)
- [x] Fresh main verified live first (591b73be PR #21), dojo = main,
      DeoShop retail only, one dojo, one merge planned
- [x] 1 brain/body/face/nerves: backend/architecture.py, one
      concierge identity, GET /api/concierge/architecture
- [x] 2+10 clones: backend/clones.py, 5-char task names, ID-first
      reports, timeline clone name rendered, reclaim only at 100%
- [x] 3+7 WiFi verbose start: compose bare ports (0.0.0.0 publish),
      native uvicorn + vite bind 0.0.0.0, bind-test 0.0.0.0 +
      127.0.0.1 + ::1, busy + next port holder untouched, [step N]
      every phase, network WiFi link primary identity-probed,
      127.0.0.1 second, loopback name never printed, LAN_IP override,
      start.sh guard (PR #21) preserved
- [x] 4 always infers: backend/inference.py cited or honest none,
      POST /api/concierge/infer, never a dead end
- [x] 5+8 checklist/Denise verbose gate: backend/checklist.py
      STANDARD/DENISE_VERBOSE/WORKFLOW actions, flag = unchecked box
- [x] 6 ADD-proof: backend/focus.py where/resume/park/metric +
      concierge park/recall/what-was-i-doing in the workflow surface
- [x] 9 chat inspection: identity/park/recall/lost/search-ask/
      continue/nonsense honest-none, typed = tapped = voice handlers
- [x] 11 optimized workflow: docs/BUILD_WORKFLOW.md +
      scripts/workflow_preflight.py, dynamic counts, zero regression
- [x] Targeted tests + Denise walk + full suite once (see delivery)
- [ ] Merge once on Deo's go, blobs verified on main, tracker updated
- [ ] Live proof on Deo's machine (Git Bash cd /d/2026build/DeoShop,
      git pull origin main, ./start.sh --build, network link first
      opens DeoShop on WiFi, local 127 second, concierge park/recall)
- [ ] Reclaim dojo resources + cleanup (only at 100%)

## Next-touch Jan 1 gaps (2027-01-02, dojo, DeoShop retail only)
- [x] Fresh main verified live first (f72ab72e PR #23), one dojo
      models main, gaps only, one merge planned
- [x] Dynamic WiFi (SBA PR #42 pattern): private-LAN origin
      (192.168/10/172.16-31) always same-origin /api ignoring
      baked VITE_API_BASE_URL/backend_host (frontend/src/api.js,
      api + adminApi), loopback baked ignored off-loopback,
      nginx.prod.conf server_name _ + no-store index.html +
      /api proxy to backend:5009 (Docker frontend), root
      .dockerignore keeps frontend/.env* out of the build,
      Vite dev/preview no-store headers, guard tests
- [x] Recursive spider: container MCP children that declare
      their own MCP endpoint are walked as parents,
      path-addressed, cycle guard by endpoint identity on the
      ancestor path, depth guard, dynamic parent/child/node
      counts, declared web links open-by-hand never fetched,
      nothing invented; nested render with paths + open-by-hand
- [x] Thread: concierge conversation appends timestamped
      entries over time in a scrolling thread, fixed
      You/Concierge labels, earlier entries never relabelled
- [x] Targeted tests + Denise walk (see delivery), zero regression
- [ ] Merge once on Deo's go, blobs verified on main, tracker updated
- [ ] Live proof on Deo's machine (Git Bash cd /d/2026build/DeoShop,
      git pull origin main, ./start.sh --build, network WiFi link
      first opens DeoShop + /api answers same-origin on phone,
      local 127 second, spider nested paths, thread scrolls)
- [ ] Reclaim dojo resources + cleanup (only at 100%)
