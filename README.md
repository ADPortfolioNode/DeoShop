# DeoShop — ConciergeShopper + Hustle Concierge

Mobile resale app, PocketPro style. Free first, profit priority.

## The rules (Deo, 2026-12-08)

- Little or no money out. Free-to-sale profit is optimum.
- Buy-in under $100 only when expected profit is over $1,000.
- Sale price is just below what the market will bear (1% under the market
  max, at least $1 under), or the requested price, whichever is HIGHER, then
  negotiated. Market ceiling comes from SOLD listings, never asking prices.
- The Hustle Concierge ranks free items first, then highest profit, and
  always shows ROI and days to return.

## Run it

Git Bash, in this folder:

```
./start.sh            # Docker stack when Docker works, else native venv/Vite
./start.sh --native   # local venv/Vite processes
./start.sh --build    # rebuild from scratch, then start
./start.sh --test     # monitored startup, PASS/FAIL, stack keeps running
./start.sh --down     # stop the stack (data is kept)
```

Backend :5009, frontend :3009 by default; both bump +1 (up to 10) when a
port is held by another app. A stale DeoShop server is stopped instead and
the port is kept. Data lives in `data/` as JSON — first run reads the
labelled demo seed in `data/seed/`; your real finds replace it.

## Test it

```
.venv/bin/python -m pytest tests/ -q
```

27 tests (pricing rule, API, real boot check). V1 is local only — no GitHub
repo exists yet, nothing is pushed.

## What V1 does

- Config: sources on/off (Facebook Marketplace, Craigslist, eBay, Google
  Shopping), fee rate, seller profile shown to buyers for validation.
- Items: full meta + photos, buy-in, requested price, market max from sold
  comps, computed sale price / profit / ROI / days to return, gate status.
- Hustle: ranked list, free first, then profit.
- Possible sales per item: computed only from the item's recorded sold comps.
- Find buyers: V1 records the search request. Live buyer wiring is V2 — the
  backend calls no live marketplace API and invents no buyers.

## What V1 does NOT do (V2)

- Live marketplace search / live buyer results.
- Real email or messaging to buyers/sellers.
- Docker boot verified on this VM (containers cannot run here) — Docker
  files ship untested; native boot is the verified path here.
- Rendered-page click-through in a browser (loopback is not reachable from
  the browser tools here) — judge the live screens on the user's machine.
