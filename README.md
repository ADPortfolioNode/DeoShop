# DeoShop — ConciergeShopper

Retail online products, mobile-first, PocketPro style. Free-first
resale, profit priority. DeoShop is retail — real estate is PocketProRE
(Deo, 2026-12-18).

## The loop

1. **Find it free or cheap.** Free to sale is optimum. A buy-in under
   $100 only surfaces as "consider" when profit is over $1,000.
2. **Price it right.** Sale price is just below what the market will
   bear (from sold listings, not asking prices), or the requested
   price — whichever is higher — and negotiated. Profit priority.
3. **Find buyers who pay more.** On select, record a buyer search
   across the enabled sources (Facebook Marketplace, Craigslist, eBay,
   Google Shopping) and record real buyers with the top price each
   will pay. Buyers are ranked by spread over purchase price + fees —
   anyone above break-even pays more. The app never invents a buyer.
4. **Keep the difference.** Buyer price minus purchase price minus
   marketplace fees, shown with ROI and days to return. The Hustle
   Concierge ranks free products first, then highest profit.

Same mechanism as PocketProRE, retail domain: every product carries a
probability-of-sale score from previous recorded sales (evidence,
price fit vs the typical buyer price, buyer demand, money-out gate),
a likely-profit figure (profit × chance), and a typical-buyer sales
profile — price band, trend, best source — built from recorded sold
comps in its category. No comps means thin evidence, said plainly.
Google Trends interest (direction, velocity, seasonality, regional
interest) is a weighted indicator in the same score, through a cached
strategy adapter: there is no official free Trends API and the
unofficial endpoint rate-limits (verified HTTP 429, 2026-12-18), so
signals cache for 24 hours, scoring reads cache only, refresh is one
explicit attempt, and no signal means neutral trend points with the
score from recorded sales only — trend data is never faked.

**Real-world salepoints** (Deo, 2026-12-18): "Where it sells" searches
the real channels a product sells on. Live asking-price evidence comes
from OfferUp + Poshmark public search (verified 2026-12-18); eBay sold
prices need an API key, and Facebook Marketplace (login-walled),
Mercari / Craigslist / Etsy (HTTP 403) and Walmart (HTTP 412) block
automated reads — those channels show a search link to open by hand
with honest status, never a guessed price. Each channel shows asking
median/band, typical-fee estimate, and net keep after fees + buy-in
(before shipping). Cached evidence (6 hours) feeds the chance-it-sells
score; no search means no change to the score.

**Free retail APIs + StainlessDeoism.biz autoload** (Deo, 2026-12-18):
the WooCommerce Store API is free, keyless and public, so DeoShop
loads StainlessDeoism.biz products automatically on home — photos,
prices, scored in the catalog, upserted on refresh (never
duplicates, your buy-in/notes kept, no login or password). Other
free retail APIs are listed with honest badges: DummyJSON and
FakeStoreAPI are sample data only, Open Food Facts was not answering
(HTTP 503 at check), UPCitemdb needs a key (trial HTTP 429). Sample
or blocked sources are never loaded as real stock.

## Patterns and pillars

- Strategy: scoring weights (`ProbabilityStrategy`) and source
  adapters (Facebook Marketplace / Craigslist / eBay / Google
  Shopping behind one interface, created by one factory; Google
  Trends provider is swappable the same way).
- Repository: routes depend on item/buyer/search/config repositories,
  not file layout.
- Optimized ranking: profiles, buyers, and searches are indexed once
  per board — no N+1 — with deterministic pure scoring functions.
- Three pillars, scaled from funkStudio: audited actions, an
  append-only hash-chained SQLite money ledger (triggers refuse
  edits), admin-only money-out and ledger export/verify/archive
  (`DEOSHOP_ADMIN_TOKEN` in local `.env`; unset = honestly disabled),
  365-day retention status with the live ledger never pruned.

Home ("Your shop") is the retail dashboard: product count, free count,
likely profit, money in, and the ranked product cards. DEMO
products are labelled — replace them with your own finds.

## Run it

Git Bash, in this folder:

```
./start.sh            # Docker stack when Docker works, else native venv/Vite
./start.sh --native   # local venv/Vite processes
./start.sh --build    # rebuild from scratch, then start
./start.sh --test     # monitored startup, PASS/FAIL, stack keeps running
./start.sh --down     # stop the stack (data is kept)
```

Backend :5009, frontend :3009 by default; both bump +1 (up to +50) when a
port is held by another app. A stale DeoShop server is stopped instead and
the port is kept. Data lives in `data/` as JSON — first run reads the
labelled demo seed in `data/seed/`; your real finds replace it.

On startup, next to the localhost link, `start.sh` prints a phone link:

```
Open on your phone (same WiFi): http://192.168.1.42:3009
```

(the address and the resolved frontend port are yours — if 3009 was held
and the frontend bumped to 3010, the phone link says 3010). Open it on a
phone on the same WiFi. If no WiFi address is found it says so plainly —
"could not find your WiFi address — use the localhost link on this
computer" — and never invents one. If detection picks the wrong address,
set it yourself: `DEOSHOP_LAN_IP=192.168.1.42 ./start.sh`.

**Anyone on the same WiFi can open that link too** — the frontend binds
all interfaces and proxies `/api` to the backend, so the phone gets the
full app. Only use it on a network you trust. The backend port itself is
not exposed on the LAN (native binds 127.0.0.1; Docker publishes it on
127.0.0.1 only) — admin/ledger endpoints are reached only through the
frontend proxy, never directly.

## Test it

```
.venv/bin/python -m pytest tests/ -q
```

Retail dashboard, pricing rule, API, port resolution, real boot check.

## What it does

- Your shop: retail home dashboard, counts and profit totals derived
  from the products actually on file.
- Add: add a product with photos, condition, category, location,
  source, buy-in, requested price, market max from sold comps, days to
  return.
- Find / Hustle: product cards and the Hustle Concierge ranking, free
  first, then profit.
- Product detail: full meta + photos, computed sale price / profit /
  ROI / days to return, gate status, possible sales from recorded sold
  comps only, find-buyers recording, seller profile shown to buyers for
  validation.
- Config: sources on/off, fee rate, seller profile.

## What it does NOT do (V2)

- Live buyer results. Buyer-search requests are recorded and no buyers
  are invented; live salepoint asking prices come only from the public
  OfferUp/Poshmark search pages above.
- Real email or messaging to buyers/sellers.
- Docker boot verified on this VM (containers cannot run here) — Docker
  files ship untested; native boot is the verified path here.
- Rendered-page click-through in a browser (loopback is not reachable from
  the browser tools here) — judge the live screens on the user's machine.
