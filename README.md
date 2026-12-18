# DeoShop — Flip Property Dashboard + Hustle Concierge

Mobile-first property flipping, PocketPro style. Purchase price first,
profit priority.

## The flip loop (Deo, 2026-12-18)

1. **Start with the purchase price.** Enter a property: what you pay,
   closing costs, repairs, holding costs per month, months to sell.
2. **Find buyers who will pay more.** Record real buyers with the top
   price each will pay; the dashboard matches them to every property.
   Anyone above the break-even buyer price pays more than all-in cost.
3. **Keep the difference.** Buyer price minus all-in cost (including
   selling fees) is what you keep — shown with ROI and months to return.
4. **Rentals too.** Rent in, costs out: cash left per month/year and
   yearly return on cash in, on the same property card.

The concierge always shows the profit angle, the break-even buyer
price, and the most you can pay and still keep your target profit.
SAMPLE properties/buyers are labelled — replace them with real ones.
The app never invents a buyer, a price, or a rent.

## Free APIs (verified live 2026-12-18)

Keyless and wired: OpenStreetMap Nominatim (address → map point,
~1 req/sec), US Census Geocoder (address → map point/area), NYC Open
Data PLUTO (lot, year built, assessed value) and ACRIS (recorded
sales/mortgages) — Socrata shared pool ~1,000 req/hour without a token.

Free tier, key needed (honest status in the app until a key is in your
local `.env`, see `.env.example`): RentCast (50 free requests/month —
value + rent estimates), HUD Fair Market Rents (free token), FRED
mortgage rates (free key), Census ACS (free key).

The original resale loop (free-first items, Hustle ranking, possible
sales from sold comps) stays in the Find/Hustle tabs.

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

40 tests (flip math, buyer matching, free-API honesty, pricing rule, API, port resolution, real boot check).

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
