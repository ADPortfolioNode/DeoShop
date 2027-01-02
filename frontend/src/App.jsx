import React, { useEffect, useMemo, useRef, useState } from "react";
import { SORTS, applyCatalog, facets, sourceOf } from "./catalog.js";
import { CONCIERGE_HELP, appendThread, parseCommand } from "./concierge.js";
import { apiUrl } from "./api.js";
import { GUIDE_STEPS, TIMELINE_NODES, backAction, nextAction, timelineTask, workflowProgress } from "./guided.js";

/* Sin City shell, COLOR products (Deo 2026-12-18): the website is
   black-and-white; each product pops in full color. With no photo yet,
   a color stage + big product symbol stands in — never a fake photo. */
const CATEGORY_ART = [
  [/furniture|sofa|chair|table|shelf|desk|bed/i, "🛋️", "linear-gradient(140deg,#f59e0b,#ef4444 55%,#7c2d12)"],
  [/electronic|console|game|phone|computer|tv|audio/i, "🎮", "linear-gradient(140deg,#22d3ee,#2563eb 55%,#1e1b4b)"],
  [/camera|lens|photo/i, "📷", "linear-gradient(140deg,#facc15,#f97316 55%,#831843)"],
  [/cloth|shoe|sneaker|fashion|bag|watch|jewel/i, "👟", "linear-gradient(140deg,#f472b6,#a855f7 55%,#312e81)"],
  [/bike|car|tool|sport|fitness/i, "🚲", "linear-gradient(140deg,#4ade80,#0d9488 55%,#052e2b)"],
  [/book|music|vinyl|instrument/i, "🎸", "linear-gradient(140deg,#fb7185,#dc2626 55%,#450a0a)"],
  [/toy|kid|baby/i, "🧸", "linear-gradient(140deg,#fde047,#fb923c 55%,#9a3412)"],
  [/kitchen|home|garden/i, "🍳", "linear-gradient(140deg,#a3e635,#16a34a 55%,#052e16)"],
];
function productArt(item) {
  const text = `${item.category || ""} ${item.title || ""}`;
  for (const [re, icon, bg] of CATEGORY_ART) if (re.test(text)) return { icon, bg };
  return { icon: "🛍️", bg: "linear-gradient(140deg,#e879f9,#7c3aed 55%,#1e1b4b)" };
}
function ProductStage({ item, hero }) {
  const art = productArt(item);
  const photo = item.photos && item.photos.length > 0 ? item.photos[0] : null;
  return (
    <span className={hero ? "detail-hero" : "card-stage"} style={{ background: art.bg }}>
      {photo ? <img src={photo} alt={item.title} /> : <span className="card-art" aria-hidden="true">{art.icon}</span>}
      {!hero && <span className="card-price-tag">{money(item.sale_price)}</span>}
      {hero && (
        <span className="detail-hero-text">
          <h2>{item.title}</h2>
          <span className="card-sub">{item.category || "Product"} · {item.location || "—"} · sale {money(item.sale_price)}</span>
        </span>
      )}
    </span>
  );
}
function Meter({ label, pct, hot }) {
  const w = Math.max(0, Math.min(100, Number(pct) || 0));
  return (
    <span className="meter">
      <span className="meter-head"><span>{label}</span><b>{Math.round(w)}%</b></span>
      <span className="meter-track"><span className={"meter-fill" + (hot ? " hot" : "")} style={{ "--w": w + "%" }} /></span>
    </span>
  );
}

const money = (n) =>
  n === null || n === undefined ? "—" : "$" + Number(n).toFixed(2);
const GATE_LABEL = {
  free: "FREE — optimum",
  consider: "Consider — profit over $1,000 on under $100 in",
  "needs free or higher profit": "Needs free or higher profit — don't spend on this as it stands",
  review: "Review — buy-in is $100 or more, human decides",
  "needs pricing": "Needs pricing — add a requested price or sold comps",
  "needs cost": "Needs Printful cost — profit unknown, retail is not profit",
};

async function api(path, opts) {
  const res = await fetch(apiUrl(path), {
    headers: { "Content-Type": "application/json" },
    ...(opts || {}),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function ItemCard({ item, onOpen, index = 0 }) {
  return (
    <button className="card" style={{ animationDelay: Math.min(index, 11) * 60 + "ms" }} onClick={() => onOpen(item)}>
      <ProductStage item={item} />
      <span className="card-body">
        <span className="card-top">
          <span className="card-title">{item.title}</span>
          {item.seed && <span className="demo-tag">DEMO DATA</span>}
          {item.meta?.source_system === "stainlessdeoism" && <span className="demo-tag">YOUR STORE</span>}
          {item.meta?.source_system === "deliverable_find" && <span className="demo-tag">DELIVERABLE FIND</span>}
        </span>
        <span className="card-sub">
          Source: {sourceOf(item)} · {item.location || "—"} · {item.condition || "—"}
        </span>
        <span className="card-hero">
          <span className="card-amounts">
            <span>Purchase price <b>{money(item.purchase_price ?? item.buy_in)}</b></span>
            <span>Sale <b>{money(item.sale_price)}</b></span>
          </span>
          <span className={"card-profit" + (item.profit > 0 ? " good" : "")}>
            {money(item.profit)}
            <span className="card-profit-label">Profit</span>
          </span>
        </span>
        <span className="card-foot">
          <span className="card-sub">
            ROI {item.roi_label === "free" ? "FREE" : item.roi === null ? "—" : (item.roi * 100).toFixed(0) + "%"}
            {" · "}
            {item.estimated_days_to_return ? item.estimated_days_to_return + " days to return" : "days to return not set"}
          </span>
          <span className={"gate gate-" + item.gate.replaceAll(" ", "-")}>{GATE_LABEL[item.gate] || item.gate}</span>
        </span>
        {item.probability_pct !== undefined && (
          <>
            <Meter label={`${item.rating} it sells`} pct={item.probability_pct} hot={item.probability_pct >= 70} />
            <span className="card-sub">Likely profit <b>{money(item.likely_profit)}</b> — profit × chance</span>
          </>
        )}
        {item.tags && item.tags.length > 0 && (
          <span className="tag-row">{item.tags.slice(0, 4).map((t) => <span className="mini-tag" key={t}>#{t}</span>)}</span>
        )}
      </span>
    </button>
  );
}


/* --- Real-world salepoints (Deo 2026-12-18) ---
   Where this product actually sells. Live asking prices from OfferUp
   + Poshmark; blocked channels show a link to open by hand and say
   why. Asking is not sold, fees are typical estimates, net keep is
   before shipping — plain words, nothing guessed. */
const SALEPOINT_BADGE = {
  live: "LIVE PRICES",
  not_searched: "READY TO SEARCH",
  needs_key: "NEEDS API KEY",
  login_walled: "OPEN BY HAND",
  blocked: "OPEN BY HAND",
  rate_limited: "RATE-LIMITED",
  unavailable: "COULD NOT REACH",
  no_results: "NO MATCHES",
};

function SalepointResults({ result }) {
  if (!result) return null;
  const ev = result.evidence || {};
  return (
    <div>
      {result.searched ? (
        ev.listings_found > 0 ? (
          <p className="concierge">
            🎯 {ev.listings_found} live asking listings on {ev.live_channels.join(" + ")} —
            asking about <b>{money(ev.asking_median)}</b> ({money(ev.asking_low)}–{money(ev.asking_high)}).
            {ev.best_channel && <> Best keep so far: <b>{ev.best_channel}</b>, about <b>{money(ev.best_net_keep)}</b> after typical fees and your buy-in.</>}
          </p>
        ) : (
          <p className="concierge">🎯 Searched — no live listings found for “{result.query}”. Try plainer words, or open a channel below by hand.</p>
        )
      ) : (
        <p className="muted">Real places this sells. Tap search for live asking prices on OfferUp and Poshmark; the rest open by hand.</p>
      )}
      <div className="cards">
        {result.channels.map((c) => (
          <div className="buyer-card salepoint-card" key={c.key}>
            <div className="card-top">
              <b>🏪 {c.label}</b>
              <span className={"gate " + (c.status === "live" ? "gate-free" : "gate-review")}>
                {SALEPOINT_BADGE[c.status] || c.status}
              </span>
            </div>
            <p className="card-sub">{c.kind}</p>
            {c.evidence_count > 0 ? (
              <>
                <p>
                  Asking about <b>{money(c.asking_median)}</b> ({money(c.asking_low)}–{money(c.asking_high)},
                  {" "}{c.evidence_count} listings)
                </p>
                {c.net_keep_at_median !== null && c.net_keep_at_median !== undefined && (
                  <p>You keep about{" "}
                    <b className={c.net_keep_at_median > 0 ? "good" : "error"}>{money(c.net_keep_at_median)}</b>
                    {" "}at that price, after typical fees and buy-in, before shipping.
                  </p>
                )}
                <ul className="sales">
                  {c.listings.slice(0, 4).map((l, i) => (
                    <li key={i}>
                      <a href={l.url} target="_blank" rel="noreferrer">{l.title}</a>
                      {" — "}<b>{money(l.price)}</b> asking{l.place ? " · " + l.place : ""}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="card-sub">{c.note}</p>
            )}
            <p className="card-sub">{c.fee_note} {c.shipping_note}</p>
            {c.fetched_at && <p className="card-sub">Checked {new Date(c.fetched_at).toLocaleString()} — asking prices move, re-search before you price.</p>}
            <p><a href={c.search_url} target="_blank" rel="noreferrer">Open {c.label} search ↗</a></p>
          </div>
        ))}
      </div>
      <p className="muted">{result.note}</p>
    </div>
  );
}

function SalepointsTab() {
  const [query, setQuery] = useState("");
  const [buyIn, setBuyIn] = useState("");
  const [result, setResult] = useState(null);
  const [msg, setMsg] = useState("");
  const search = async () => {
    if (!query.trim()) { setMsg("Type what the product is first."); return; }
    setMsg("Searching real salepoints…");
    try {
      const res = await api("/api/salepoints/search", {
        method: "POST",
        body: JSON.stringify({ query: query.trim(), buy_in: buyIn === "" ? 0 : Number(buyIn) }),
      });
      setResult(res);
      setMsg("");
    } catch (e) {
      setMsg("Search failed: " + e.message);
    }
  };
  return (
    <div>
      <h2>Where it sells</h2>
      <p className="muted">
        1. Type the product. 2. See real places it sells and what sellers ask today.
        3. Pick the channel where you keep the most. Asking prices are not sold prices —
        eBay sold prices need an API key, so that link opens by hand.
      </p>
      <label>What is the product?
        <input value={query} onChange={(e) => setQuery(e.target.value)}
          placeholder="Wooden bookshelf" aria-label="Product to search salepoints for" />
      </label>
      <label>You pay to get it ($)
        <input type="number" inputMode="decimal" value={buyIn}
          onChange={(e) => setBuyIn(e.target.value)} placeholder="0 if free" />
      </label>
      <button className="btn primary" onClick={search}>Search where it sells</button>
      {msg && <p className="muted">{msg}</p>}
      <SalepointResults result={result} />
    </div>
  );
}

function ItemDetail({ item, config, onBack, onChanged }) {
  const [sales, setSales] = useState(null);
  const [buyers, setBuyers] = useState(null);
  const [buyerDraft, setBuyerDraft] = useState({ name: "", contact: "", max_price: "", wants: "", location: "" });
  const [finding, setFinding] = useState("");
  const [trendMsg, setTrendMsg] = useState("");
  const [negotiated, setNegotiated] = useState(item.negotiated_price ?? "");
  const [salepoints, setSalepoints] = useState(null);
  const [salepointMsg, setSalepointMsg] = useState("");
  const [buyerMatches, setBuyerMatches] = useState(null);
  const [wholesale, setWholesale] = useState(null);
  const [franchiseArt, setFranchiseArt] = useState(null);
  const [pitchMsg, setPitchMsg] = useState("");
  const [printfulCost, setPrintfulCost] = useState(null);
  const [printfulBase, setPrintfulBase] = useState("");
  const [printfulMsg, setPrintfulMsg] = useState("");

  useEffect(() => {
    api(`/api/items/${item.id}/sales`).then(setSales).catch(() => setSales(null));
    api(`/api/items/${item.id}/buyers`).then(setBuyers).catch(() => setBuyers(null));
    api(`/api/items/${item.id}/salepoints`).then(setSalepoints).catch(() => setSalepoints(null));
    api(`/api/items/${item.id}/buyer-matches`).then(setBuyerMatches).catch(() => setBuyerMatches(null));
    api(`/api/items/${item.id}/wholesale`).then(setWholesale).catch(() => setWholesale(null));
    api(`/api/items/${item.id}/franchise-custom-art`).then(setFranchiseArt).catch(() => setFranchiseArt(null));
    api(`/api/items/${item.id}/printful-cost`).then(setPrintfulCost).catch(() => setPrintfulCost(null));
  }, [item.id]);

  const reloadCosts = async () => {
    setWholesale(await api(`/api/items/${item.id}/wholesale`).catch(() => null));
    setPrintfulCost(await api(`/api/items/${item.id}/printful-cost`).catch(() => null));
  };
  const syncPrintful = async () => {
    setPrintfulMsg("Syncing Printful costs…");
    try { const r = await api("/api/printful/sync-costs", { method: "POST" });
      setPrintfulMsg(r.plain || r.badge); await reloadCosts();
    } catch (e) { setPrintfulMsg("Printful sync failed: " + e.message); }
  };
  const recordPrintfulBase = async () => {
    const base = Number(printfulBase);
    if (!(base > 0)) { setPrintfulMsg("Type the Printful.com price from your dashboard first — that price is the cost."); return; }
    try { const r = await api(`/api/items/${item.id}/printful-cost`, { method: "POST", body: JSON.stringify({ base_cost: base }) });
      setPrintfulMsg("Recorded: cost = Printful.com price " + money(r.buy_in) + "; wholesale = cost + $5 negotiation room = " + money(r.buy_in + 5) + ". Margins recalculated.");
      await reloadCosts();
    } catch (e) { setPrintfulMsg("Could not record cost: " + e.message); }
  };
  const findBuyers = async () => {
    setFinding("Recording…");
    try {
      const res = await api(`/api/items/${item.id}/find-buyers`, {
        method: "POST",
        body: JSON.stringify({ sources: [] }),
      });
      setFinding(res.note || "Recorded.");
    } catch (e) {
      setFinding("Could not record the search: " + e.message);
    }
  };

  const searchSalepoints = async () => {
    setSalepointMsg("Searching real salepoints…");
    try {
      const res = await api(`/api/items/${item.id}/salepoints/search`, { method: "POST" });
      setSalepoints(res);
      setSalepointMsg("Done — reload the product to see the chance it sells use this evidence.");
    } catch (e) {
      setSalepointMsg("Search failed: " + e.message);
    }
  };

  const saveNegotiated = async () => {
    const value = negotiated === "" ? null : Number(negotiated);
    await api(`/api/items/${item.id}`, {
      method: "PUT",
      body: JSON.stringify({ negotiated_price: value }),
    });
    onChanged();
  };

  const refreshTrend = async () => {
    setTrendMsg("Checking Google Trends…");
    try {
      const res = await api(`/api/items/${item.id}/trend/refresh`, { method: "POST" });
      setTrendMsg(res.signal.note + " Reload the product to see the updated chance.");
    } catch (e) {
      setTrendMsg("Trend check failed: " + e.message);
    }
  };

  const addBuyer = async () => {
    if (!buyerDraft.name.trim()) return;
    await api(`/api/items/${item.id}/buyers`, {
      method: "POST",
      body: JSON.stringify({
        name: buyerDraft.name.trim(),
        contact: buyerDraft.contact,
        max_price: buyerDraft.max_price === "" ? null : Number(buyerDraft.max_price),
        wants: buyerDraft.wants.split(",").map((w) => w.trim()).filter(Boolean),
        location: buyerDraft.location,
      }),
    });
    setBuyerDraft({ name: "", contact: "", max_price: "", wants: "", location: "" });
    setBuyers(await api(`/api/items/${item.id}/buyers`));
  };

  const seller = config?.seller || {};
  return (
    <div className="detail-card">
      <button className="btn" onClick={onBack}>← Back to products</button>
      <div className="guide-actions detail-actions" aria-label="Product actions">
        <button className="btn primary" onClick={() => document.getElementById("detail-buyers")?.scrollIntoView({ behavior: "smooth" })}>🤝 Find buyers</button>
        <button className="btn" onClick={() => document.getElementById("detail-wholesale")?.scrollIntoView({ behavior: "smooth" })}>🏭 Wholesale</button>
        <button className="btn" onClick={() => document.getElementById("detail-salepoints")?.scrollIntoView({ behavior: "smooth" })}>🏪 Where it sells</button>
        <button className="btn" onClick={() => document.getElementById("detail-add-buyer")?.scrollIntoView({ behavior: "smooth" })}>➕ Add a buyer</button>
      </div>
      <ProductStage item={item} hero />
      {item.seed && <p className="demo-tag">DEMO DATA — not a real listing. Replace with your own finds.</p>}
      {item.photos && item.photos.length > 0 ? (
        <div className="photos">
          {item.photos.map((p, i) => (
            <img key={i} src={p} alt={item.title + " photo " + (i + 1)} />
          ))}
        </div>
      ) : (
        <p className="muted">No photos yet — the color stage above stands in. Add photo URLs when you list the product and they show here in full color.</p>
      )}
      {item.description && <p>{item.description}</p>}
      {item.meta?.listing_url && (
        <p><a className="btn primary" href={item.meta.listing_url} target="_blank" rel="noreferrer">Open the listing ↗</a>{" "}
        <span className="muted">Check delivery/shipping there before you buy.</span></p>
      )}
      {item.tags && item.tags.length > 0 && (
        <p className="tag-row">{item.tags.map((t) => <span className="mini-tag" key={t}>#{t}</span>)}</p>
      )}
      <dl className="meta">
        <div><dt>Condition</dt><dd>{item.condition || "—"}</dd></div>
        <div><dt>Category</dt><dd>{item.category || "—"}</dd></div>
        <div><dt>Location</dt><dd>{item.location || "—"}</dd></div>
        <div><dt>Found on</dt><dd>{item.source || "—"}</dd></div>
        <div><dt>Buy in</dt><dd>{money(item.buy_in)}</dd></div>
        <div><dt>Requested price</dt><dd>{money(item.requested_price)}</dd></div>
        <div><dt>Market max (sold comps)</dt><dd>{money(item.market_max)}</dd></div>
        <div><dt>Sale price</dt><dd><b>{money(item.sale_price)}</b> — just below market max, or the requested price, whichever is higher</dd></div>
        <div><dt>Fees ({Math.round((config?.fee_rate ?? 0.1) * 100)}%)</dt><dd>{money(item.fees)}</dd></div>
        <div><dt>Profit</dt><dd><b>{money(item.profit)}</b></dd></div>
        <div><dt>ROI</dt><dd>{item.roi_label === "free" ? "FREE — no money in" : item.roi === null ? "—" : (item.roi * 100).toFixed(0) + "%"}</dd></div>
        <div><dt>Days to return</dt><dd>{item.estimated_days_to_return ?? "—"}</dd></div>
        <div><dt>Gate</dt><dd>{GATE_LABEL[item.gate] || item.gate}</dd></div>
        {item.meta && Object.entries(item.meta).map(([k, v]) => (
          <div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>
        ))}
        {item.probability_pct !== undefined && (
          <>
            <div><dt>Chance it sells</dt><dd><b>{item.rating} — {item.probability_pct}%</b></dd></div>
            <div><dt>Likely profit</dt><dd>{money(item.likely_profit)} <span className="muted">(profit × chance it sells)</span></dd></div>
            <div><dt>Lowest buyer price that breaks even</dt><dd>{money(item.break_even_buyer_price)}</dd></div>
          </>
        )}
      </dl>
      {item.sales_profile && (
        <div>
          <h3>Typical buyer for this</h3>
          <p className="concierge">🤝 {item.sales_profile.label}</p>
          <p className="muted">
            {item.sales_profile.band_low !== null && <>Buyers usually pay {money(item.sales_profile.band_low)}–{money(item.sales_profile.band_high)}. </>}
            {item.sales_profile.best_source && <>Sells best on {item.sales_profile.best_source}. </>}
            {item.sales_profile.trend_pct !== null && item.sales_profile.trend_pct !== undefined && (
              <>Prices {item.sales_profile.trend_pct >= 0 ? "rising" : "falling"} {(Math.abs(item.sales_profile.trend_pct) * 100).toFixed(1)}% in recorded sales.</>
            )}
          </p>
          <ul className="sales">
            {(item.indicators || []).map((line, i) => <li key={i}>{line}</li>)}
          </ul>
          <button className="btn" onClick={refreshTrend}>Check Google Trends for this</button>
          {trendMsg && <p className="muted">{trendMsg}</p>}
          <p className="muted">Google Trends has no official free API and rate-limits — if it cannot answer, the chance uses your recorded sales only. Trend data is never faked.</p>
        </div>
      )}
      {item.notes && <p className="muted">{item.notes}</p>}

      <h3>Negotiate — profit priority</h3>
      <p className="muted">A negotiated price becomes the price profit is measured on. It never rewrites the computed sale price.</p>
      <div className="row">
        <input
          type="number"
          inputMode="decimal"
          placeholder="Negotiated price"
          value={negotiated}
          onChange={(e) => setNegotiated(e.target.value)}
        />
        <button className="btn primary" onClick={saveNegotiated}>Save negotiated price</button>
      </div>
      {item.negotiated_price !== null && item.negotiated_price !== undefined && (
        <p>Negotiated at <b>{money(item.negotiated_price)}</b> — profit now measured on {money(item.effective_price)}.</p>
      )}

      <h3>Possible sales</h3>
      {sales === null ? (
        <p className="muted">Loading…</p>
      ) : sales.sales.length === 0 ? (
        <p className="muted">No sold-listing comps recorded for this item, so no possible sales are listed. Add comps — never invented ones.</p>
      ) : (
        <ul className="sales">
          {sales.sales.map((s, i) => (
            <li key={i}>
              <b>{s.source}</b> — sold before at {money(s.evidence_sold_price)}
              {s.evidence_date ? " (" + s.evidence_date + ")" : ""} → suggest{" "}
              <b>{money(s.suggested_price)}</b>
            </li>
          ))}
        </ul>
      )}

      <h3 id="detail-salepoints">Where it sells — real salepoints</h3>
      <button className="btn primary" onClick={searchSalepoints}>Search where this sells</button>
      {salepointMsg && <p className="muted">{salepointMsg}</p>}
      <SalepointResults result={salepoints} />

            <h3 id="detail-buyers">Buyers matched to this item</h3>
      {buyerMatches === null ? <p className="muted">Searching buyers from this item's metadata…</p> : (<div>
        <p className="concierge">🤝 {buyerMatches.inference}</p>
        <p><b>{buyerMatches.counts.matched_buyers} buyers on file match</b> · {buyerMatches.counts.resources} buyer resources · {buyerMatches.counts.queries} buyer queries</p>
        <ul className="sales">{buyerMatches.queries.map((q) => <li key={q.kind}><b>{q.query}</b> — {q.why}</li>)}</ul>
        <div className="cards">{buyerMatches.resources.map((r) => (
          <div className="buyer-card" key={r.key}><div className="card-top"><b>{r.label}</b><span className="card-sub">{r.badge}</span></div>
          <p className="card-sub">{r.note}</p><a className="btn" href={r.url} target="_blank" rel="noreferrer">Search buyers ↗</a></div>))}
        </div>
        {buyerMatches.matched_buyers.length > 0 && <ul className="sales">{buyerMatches.matched_buyers.map((b,i)=><li key={i}><b>{b.name}</b> — matched on {b.matched_on}, top price {money(b.max_price)}</li>)}</ul>}
        <p className="muted">{buyerMatches.note}</p>
      </div>)}
      <h3 id="detail-wholesale">Wholesale &amp; franchise workflow — your product to bulk buyers</h3>
      {wholesale === null ? <p className="muted">Scoring wholesale/franchise channels from this product's metadata…</p> : (<div>
        <p className="concierge">🏭 {wholesale.inference}</p>
        <Meter label="Wholesale pack ready" pct={wholesale.profile.readiness_pct} hot={wholesale.profile.readiness_pct>=70} />
        <Meter label="Wholesale steps done" pct={wholesale.steps.length ? wholesale.steps.filter((st)=>st.done).length/wholesale.steps.length*100 : 0} />
        <p><b>{wholesale.counts.high_probability} high-probability channels</b> · {wholesale.counts.channels} channels ranked · {wholesale.counts.buyers_on_file} wholesale/franchise buyers on file · pack {wholesale.profile.readiness_pct}% ready</p>
        <ol className="sales">{wholesale.steps.map((st)=>(<li key={st.step}>{st.done?"☑":"☐"} <b>Step {st.step}: {st.title}</b> — {st.detail} <span className="muted">Gate: {st.gate}</span></li>))}</ol>
        <h4>Wholesale pack readiness</h4>
        <ul className="sales">{wholesale.profile.readiness.map((r)=>(<li key={r.key}>{r.ok?"☑":"☐"} {r.label}</li>))}</ul>
        <h4>Printful vendor cost — cost is the Printful.com price</h4>
        {printfulCost ? (<div>
          <p><b>{printfulCost.badge}</b> · {printfulCost.status.counts.cost_known}/{printfulCost.status.counts.deo_products} of your products have a cost · wholesale = cost + $5 negotiation room</p>
          {printfulCost.cost_known
            ? <p>Printful.com price {money(printfulCost.base_cost_low)}{printfulCost.base_cost_high!==printfulCost.base_cost_low ? "–"+money(printfulCost.base_cost_high) : ""} = <b>cost {money(printfulCost.buy_in)}</b> · wholesale <b>{money(printfulCost.buy_in + 5)}</b> (cost + $5 negotiation room){wholesale.profile.retail_margin!==null && <> · retail margin {money(wholesale.profile.retail_margin)}</>}</p>
            : <p className="muted">{printfulCost.status.plain}</p>}
          <button className="btn" onClick={syncPrintful}>Sync Printful costs</button>{" "}
          <label>Printful.com price $ <input aria-label="Printful.com price" inputMode="decimal" value={printfulBase} onChange={(e)=>setPrintfulBase(e.target.value)} placeholder="e.g. 8.50" /></label>{" "}
          <button className="btn" onClick={recordPrintfulBase}>Record Printful price as cost</button>
          {printfulMsg && <p className="concierge" aria-live="polite">{printfulMsg}</p>}
        </div>) : <p className="muted">Checking Printful cost…</p>}
        <p><b>{wholesale.profile.vendor_fulfilment}.</b> {wholesale.profile.pricing_rule}.</p>
        <p>Customer pays retail <b>{money(wholesale.profile.customer_price)}</b>
          {wholesale.profile.cost_known
            ? <> · Printful cost <b>{money(wholesale.profile.unit_cost)}</b> · profit margin <b>{money(wholesale.profile.profit_margin)}</b> · wholesale <b>{money(wholesale.profile.bulk_unit_price)}/unit</b> (cost + $5 negotiation room — negotiate from there, never break the cost floor; your wholesale profit {money(wholesale.profile.bulk_profit)}/unit) · keystone display {money(wholesale.profile.keystone_display_price)}{wholesale.profile.display_keystoned ? " ✓ display keystoned" : " — display below keystone"}</>
            : <> · wholesale price and profit <b>unknown</b> until Printful cost is synced/recorded — never guessed from retail</>}</p>
        <h4>Wholesale tiers (wholesale = cost + $5 negotiation room — negotiate from there, never below cost)</h4>
        <ul className="sales">{wholesale.profile.tiers.map((t)=>(<li key={t.moq}><b>{t.moq}+ units</b> — {money(t.unit_price)}/unit · order {money(t.order_value)} · retailer margin {t.retailer_margin_pct ?? "—"}% · your margin {t.deo_margin===null?"unknown — sync/record Printful cost, not guessed from retail":money(t.deo_margin)+" ("+t.deo_margin_pct+"%)"+(t.viable?" ✓":" ✗ below buy-in")}</li>))}</ul>
        <h4>High-probability customers — wholesale outlets preferred</h4>
        <div className="cards">{wholesale.channels.map((c)=>(
          <div className="buyer-card" key={c.key}><div className="card-top"><b>{c.label}</b><span className="card-sub">{c.band} · {c.probability_pct}% · {c.badge}</span></div>
          <p className="card-sub">{c.why}</p>
          <p className="card-sub">{c.factors.map((f)=>f.factor+" "+(f.points>=0?"+":"")+f.points).join(" · ")}</p>
          <a className="btn" href={c.url} target="_blank" rel="noreferrer">Search wholesale buyers ↗</a></div>))}
        </div>
        <h4>Google dial-in — where wholesale purchasers are listed (open by hand)</h4>
        <ul className="sales">{(wholesale.google_dial_in||[]).map((d)=>(<li key={d.lane}><b>{d.relevance_pct}% relevant · {d.lane}</b> — “{d.query}” · {d.why} · {d.badge} · count unknown until opened <a href={d.url} target="_blank" rel="noreferrer">Open Google ↗</a></li>))}</ul>
        <h4>Metadata searches</h4>
        <ul className="sales">{wholesale.queries.map((q)=>(<li key={q.kind}><b>{q.query}</b> — {q.why}</li>))}</ul>
        {wholesale.buyers_on_file.length>0 && (<div><h4>Wholesale/franchise buyers on file</h4>
        <ul className="sales">{wholesale.buyers_on_file.map((b,i)=>(<li key={i}><b>{b.name}</b> — {b.probability_pct}% fit · top price {money(b.max_price)} · {b.factors.map((f)=>f.factor).join("; ")}</li>))}</ul></div>)}
        <h4>Pitch draft — draft only, exact-text approval before sending</h4>
        <pre className="muted" style={{whiteSpace:"pre-wrap"}}>{wholesale.pitch_draft}</pre>
        <button className="btn" onClick={async()=>{try{await navigator.clipboard.writeText(wholesale.pitch_draft);setPitchMsg("Pitch draft copied — nothing sent.");}catch{setPitchMsg("Copy blocked by browser — select the draft text by hand.");}}}>Copy pitch draft</button>
        {pitchMsg && <p className="concierge" aria-live="polite">{pitchMsg}</p>}
        <p className="muted">{wholesale.note}</p>
        {franchiseArt && (<div><h4>🎨 Franchise custom-art buyers — find &amp; market</h4>
        <p className="concierge">{franchiseArt.inference}</p>
        <ol className="sales">{franchiseArt.steps.map((st)=>(<li key={st.step}><b>Step {st.step}: {st.title}</b> — {st.detail}</li>))}</ol>
        <div className="cards">{franchiseArt.segments.map((sg)=>(
          <div className="card" key={sg.key}><b>{sg.fit_pct}% · {sg.band} — {sg.label}</b>
          <p>{sg.pitch_angle}</p><p className="muted">{sg.badge} · buyer: {sg.buyer_role}</p>
          <a className="btn" href={sg.url} target="_blank" rel="noreferrer">Find franchise buyers ↗</a></div>))}</div>
        <h4>Franchise pitch draft — draft only, nothing sent</h4>
        <pre className="muted" style={{whiteSpace:"pre-wrap"}}>{franchiseArt.pitch_draft}</pre>
        <p className="muted">{franchiseArt.note}</p></div>)}
      </div>)}
      <h3>Find buyers</h3>
      <button className="btn primary" onClick={findBuyers}>Find buyers for this item</button>
      {finding && <p className="muted">{finding}</p>}
      <p className="muted">This records your buyer search. Live salepoint prices are in “Where it sells” above; buyers here are people you recorded — never invented.</p>
      <p className="muted">
        Anyone above the break-even buyer price ({money(buyers?.break_even_buyer_price)})
        pays more than purchase price + fees — you keep the difference.
      </p>
      {buyers?.buyers?.length > 0 ? (
        <div className="cards">
          {buyers.buyers.map((b) => (
            <div className="buyer-card" key={b.id}>
              <div className="card-top"><b>👤 {b.name}</b><span className="card-sub">{b.rating} — {b.probability_pct}%</span></div>
              <p className="card-sub">{b.contact}{b.location ? " · " + b.location : ""}{b.wants?.length ? " · wants " + b.wants.join(", ") : ""}</p>
              <p>Top price <b>{money(b.max_price)}</b> → you keep{" "}
                <b className={b.spread_if_top_price > 0 ? "good" : "error"}>{money(b.spread_if_top_price)}</b>
              </p>
              <p className="card-sub">{b.match_label}.</p>
            </div>
          ))}
        </div>
      ) : (
        <p className="muted">No buyers recorded yet — add a real buyer below with the top price they will pay.</p>
      )}
      <h4 id="detail-add-buyer">Add a buyer</h4>
      <label>Name<input value={buyerDraft.name} onChange={(e) => setBuyerDraft({ ...buyerDraft, name: e.target.value })} /></label>
      <label>Contact<input value={buyerDraft.contact} onChange={(e) => setBuyerDraft({ ...buyerDraft, contact: e.target.value })} /></label>
      <label>Top price they will pay ($)<input type="number" inputMode="decimal" value={buyerDraft.max_price} onChange={(e) => setBuyerDraft({ ...buyerDraft, max_price: e.target.value })} /></label>
      <label>What they want (comma separated)<input value={buyerDraft.wants} onChange={(e) => setBuyerDraft({ ...buyerDraft, wants: e.target.value })} placeholder={item.category || "Furniture"} /></label>
      <label>Where they are<input value={buyerDraft.location} onChange={(e) => setBuyerDraft({ ...buyerDraft, location: e.target.value })} placeholder={item.location || "Queens, NY"} /></label>
      <button className="btn primary" onClick={addBuyer}>Save buyer</button>

      <h3>About the seller</h3>
      <p>Buyers can check this seller is legit:</p>
      <ul>
        <li><b>{seller.name || "—"}</b></li>
        <li>Contact: {seller.contact || "—"}</li>
        {seller.linkedin && <li><a href={seller.linkedin}>LinkedIn</a></li>}
        {seller.github && <li><a href={seller.github}>GitHub</a></li>}
        {seller.website && <li><a href={seller.website}>Website</a></li>}
      </ul>
    </div>
  );
}

function ConfigView({ config, onSaved }) {
  const [draft, setDraft] = useState(null);
  const [saved, setSaved] = useState("");
  const [adminToken, setAdminToken] = useState("");
  const [ledgerMsg, setLedgerMsg] = useState("");
  const [moneyOut, setMoneyOut] = useState({ amount: "", reason: "" });
  const adminApi = async (path, opts) => {
    const res = await fetch(apiUrl(path), {
      headers: { "Content-Type": "application/json", "X-DeoShop-Admin": adminToken },
      ...(opts || {}),
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  };
  const checkLedger = async () => {
    try {
      const v = await adminApi("/api/admin/audit/verify");
      setLedgerMsg(v.ok ? `Money ledger checks out — ${v.entries} entries, chain intact.`
                         : `Ledger problem at entry ${v.broken_at_seq}.`);
    } catch (e) { setLedgerMsg("Admin only: " + e.message); }
  };
  const recordMoneyOut = async () => {
    try {
      await adminApi("/api/admin/money-out", {
        method: "POST",
        body: JSON.stringify({ amount: Number(moneyOut.amount), reason: moneyOut.reason }),
      });
      setMoneyOut({ amount: "", reason: "" });
      setLedgerMsg("Money out recorded in the ledger.");
    } catch (e) { setLedgerMsg("Could not record: " + e.message); }
  };
  useEffect(() => {
    if (config) setDraft(JSON.parse(JSON.stringify(config)));
  }, [config]);
  if (!draft) return <p className="muted">Loading config…</p>;
  const setSource = (k, v) => setDraft({ ...draft, sources: { ...draft.sources, [k]: v } });
  const setSeller = (k, v) => setDraft({ ...draft, seller: { ...draft.seller, [k]: v } });
  const setStainless = (k, v) => setDraft({ ...draft, stainless: { ...(draft.stainless || {}), [k]: v } });
  const save = async () => {
    await api("/api/config", { method: "POST", body: JSON.stringify(draft) });
    setSaved("Saved.");
    onSaved();
  };
  return (
    <div>
      <h2>Config</h2>
      <h3>Sources</h3>
      {Object.entries(draft.sources).map(([k, v]) => (
        <label className="check" key={k}>
          <input type="checkbox" checked={v} onChange={(e) => setSource(k, e.target.checked)} />
          {k.replaceAll("_", " ")}
        </label>
      ))}
      <h3>Fees</h3>
      <label>
        Marketplace fee rate (as a decimal — 0.10 is 10%)
        <input
          type="number"
          step="0.01"
          value={draft.fee_rate}
          onChange={(e) => setDraft({ ...draft, fee_rate: Number(e.target.value) })}
        />
      </label>
      <h3>Seller profile — shown to buyers</h3>
      <label>Name<input value={draft.seller.name || ""} onChange={(e) => setSeller("name", e.target.value)} /></label>
      <label>Contact<input value={draft.seller.contact || ""} onChange={(e) => setSeller("contact", e.target.value)} /></label>
      <label>LinkedIn<input value={draft.seller.linkedin || ""} onChange={(e) => setSeller("linkedin", e.target.value)} /></label>
      <label>GitHub<input value={draft.seller.github || ""} onChange={(e) => setSeller("github", e.target.value)} /></label>
      <label>Website<input value={draft.seller.website || ""} onChange={(e) => setSeller("website", e.target.value)} /></label>
      <label>PayPal.Me name (for payment links — claim free at paypal.me)
        <input value={draft.seller.paypal_me || ""} onChange={(e) => setSeller("paypal_me", e.target.value)} placeholder="YourPayPalMeName" /></label>
      <h3>Your store — StainlessDeoism.biz</h3>
      <label className="check">
        <input type="checkbox" checked={draft.stainless?.autoload !== false}
          onChange={(e) => setStainless("autoload", e.target.checked)} />
        Load my store products automatically
      </label>
      <p className="muted">Products, photos and prices load from your store's public feed — no login or password. Refresh updates them in place, never duplicates.</p>
      <label>Store address<input value={draft.stainless?.store_url || ""} onChange={(e) => setStainless("store_url", e.target.value)} /></label>
      <button className="btn primary" onClick={save}>Save config</button>
      {saved && <p className="good">{saved}</p>}
      <h3>Money ledger — admin only</h3>
      <p className="muted">Every product, buyer, and money move is written to an append-only ledger that cannot be edited. Money out needs your admin token (in your local .env).</p>
      <label>Admin token<input type="password" value={adminToken} onChange={(e) => setAdminToken(e.target.value)} /></label>
      <div className="row">
        <button className="btn" onClick={checkLedger}>Check the ledger</button>
      </div>
      <label>Money out ($)<input type="number" inputMode="decimal" value={moneyOut.amount} onChange={(e) => setMoneyOut({ ...moneyOut, amount: e.target.value })} /></label>
      <label>Why<input value={moneyOut.reason} onChange={(e) => setMoneyOut({ ...moneyOut, reason: e.target.value })} placeholder="Buyer refund" /></label>
      <button className="btn primary" onClick={recordMoneyOut}>Record money out</button>
      {ledgerMsg && <p className="muted">{ledgerMsg}</p>}
    </div>
  );
}


/* --- Retail home dashboard (Deo correction 2026-12-18) ---
   DeoShop is retail online products, not real estate. Home is the
   ConciergeShopper loop: free products first, profit after sale,
   Hustle Concierge ranking. Plain words, big numbers. */

function useCatalog(items) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [tag, setTag] = useState("");
  const [freeOnly, setFreeOnly] = useState(false);
  const [source, setSource] = useState("");
  const [sort, setSort] = useState("likely");
  const f = useMemo(() => facets(items), [items]);
  const shown = useMemo(
    () => applyCatalog(items, { query, category, tag, source, freeOnly, sort }),
    [items, query, category, tag, source, freeOnly, sort]
  );
  return { query, setQuery, category, setCategory, tag, setTag, source, setSource, freeOnly, setFreeOnly, sort, setSort, facets: f, shown };
}

function CatalogBar({ cat, total }) {
  return (
    <div className="catalog-bar">
      <div className="catalog-row">
        <label>Search products
          <input value={cat.query} onChange={(e) => cat.setQuery(e.target.value)}
            placeholder="Try: lens, wood, free, Queens…" aria-label="Search by title, description, meta or tags" />
        </label>
        <label style={{ flex: "0 1 260px" }}>Sort by
          <select value={cat.sort} onChange={(e) => cat.setSort(e.target.value)} aria-label="Sort products">
            {SORTS.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>
      </div>
      {cat.facets.sources.length > 0 && (
        <div className="chip-row">
          <span className="chip-label">Source</span>
          <button className={"chip" + (!cat.source ? " on" : "")} onClick={() => cat.setSource("")}>All sources <span className="n">{total}</span></button>
          {cat.facets.sources.map((s) => (
            <button key={s.name} className={"chip" + (cat.source === s.name ? " on" : "")}
              aria-label={"Filter source " + s.name}
              onClick={() => cat.setSource(cat.source === s.name ? "" : s.name)}>
              {s.name} <span className="n">{s.count}</span>
            </button>
          ))}
        </div>
      )}
      {cat.facets.categories.length > 0 && (
        <div className="chip-row">
          <span className="chip-label">Category</span>
          <button className={"chip" + (!cat.category ? " on" : "")} onClick={() => cat.setCategory("")}>All <span className="n">{total}</span></button>
          {cat.facets.categories.map((c) => (
            <button key={c.name} className={"chip" + (cat.category === c.name ? " on" : "")}
              onClick={() => cat.setCategory(cat.category === c.name ? "" : c.name)}>
              {c.name} <span className="n">{c.count}</span>
            </button>
          ))}
          <button className={"chip" + (cat.freeOnly ? " on" : "")} onClick={() => cat.setFreeOnly(!cat.freeOnly)}>Free only</button>
        </div>
      )}
      {cat.facets.tags.length > 0 && (
        <div className="chip-row">
          <span className="chip-label">Tags</span>
          {cat.facets.tags.slice(0, 12).map((t) => (
            <button key={t.name} className={"chip" + (cat.tag === t.name ? " on" : "")}
              onClick={() => cat.setTag(cat.tag === t.name ? "" : t.name)}>
              #{t.name} <span className="n">{t.count}</span>
            </button>
          ))}
        </div>
      )}
      <p className="catalog-count">Showing {cat.shown.length} of {total} products. Tap a product to open its page.</p>
    </div>
  );
}

function ProductGrid({ cat, onOpen }) {
  if (cat.shown.length === 0) {
    return (
      <div className="empty-state">
        <span className="card-art" aria-hidden="true">🕵️</span>
        <p>No products match that. Clear the search or tap a different category.</p>
      </div>
    );
  }
  return (
    <div className="cards">
      {cat.shown.map((it, i) => <ItemCard key={it.id} item={it} index={i} onOpen={onOpen} />)}
    </div>
  );
}


/* --- Workflow search (Deo 2026-12-18) ---
   One prominent search runs the whole workflow: type a product and
   DeoShop searches your shop, searches where it sells, scores the
   chance, and ranks every way to sell by what you keep. Plain steps
   tick as it works; no dead ends. */
const WORKFLOW_STEPS = [
  "Search your shop",
  "Search where it sells",
  "Score the chance it sells",
  "Rank by what you keep",
];


/* --- Highest resale value start (Deo 2026-12-18) ---
   DeoShop starts with the hunt: search Craigslist + Facebook
   Marketplace first (they block automated reads / need a login, so
   they open by hand — honest badges), paste a find to score it, and
   the live board ranks resale opportunities highest keep first. */
function ResaleStart() {
  const [board, setBoard] = useState(null);
  const [pastes, setPastes] = useState([]);
  const [hunt, setHunt] = useState("");
  const [paste, setPaste] = useState({ source: "craigslist", title: "", price: "", url: "" });
  const [verdict, setVerdict] = useState("");
  const [msg, setMsg] = useState("");
  const load = async () => {
    try {
      const res = await api("/api/resale/board");
      setBoard(res); setPastes(res.ranked_pastes || []);
    } catch (e) { setMsg("Board could not load: " + e.message); }
  };
  useEffect(() => { load(); }, []);
  const refresh = async () => {
    setMsg("Searching live resale categories…");
    try {
      const res = await api("/api/resale/board/refresh", { method: "POST" });
      setBoard(res); setPastes(res.ranked_pastes || []); setMsg("");
    } catch (e) { setMsg("Live search could not finish: " + e.message); }
  };
  const scorePaste = async () => {
    if (!paste.title.trim()) { setMsg("Paste the listing title first."); return; }
    setMsg("Scoring that listing against live resale prices…");
    try {
      const res = await api("/api/resale/paste", {
        method: "POST",
        body: JSON.stringify({ source: paste.source, title: paste.title.trim(),
          price: paste.price === "" ? 0 : Number(paste.price), url: paste.url.trim() }),
      });
      setVerdict(res.paste.verdict); setPastes(res.ranked_pastes || []); setMsg("");
    } catch (e) { setMsg("Could not score it: " + e.message); }
  };
  const removePaste = async (id) => {
    try {
      const res = await api(`/api/resale/paste/${id}`, { method: "DELETE" });
      setPastes(res.ranked_pastes || []);
    } catch (e) { setMsg("Could not remove it: " + e.message); }
  };
  const huntLinks = (board?.start_sources || []).map((s) => ({
    ...s,
    search_url: hunt.trim()
      ? (s.key === "craigslist"
          ? "https://newyork.craigslist.org/search/sss?query=" + encodeURIComponent(hunt.trim())
          : "https://www.facebook.com/marketplace/search/?query=" + encodeURIComponent(hunt.trim()))
      : s.free_url,
  }));
  return (
    <section className="workflow-search resale-start" aria-label="Highest resale value">
      <h2>🏆 Highest resale value — start here</h2>
      <p className="muted">
        1. Hunt Craigslist and Facebook Marketplace, free first. 2. Paste what you
        find — DeoShop scores what you would keep reselling it. 3. The live board
        below ranks resale chances highest keep first.
      </p>
      <label>What are you hunting?
        <input value={hunt} onChange={(e) => setHunt(e.target.value)}
          placeholder="Leave blank for the free sections" aria-label="What to hunt on Craigslist and Facebook Marketplace" />
      </label>
      <div className="cards">
        {huntLinks.map((s) => (
          <div className="buyer-card salepoint-card" key={s.key}>
            <div className="card-top"><b>🕵️ {s.label}</b>
              <span className="gate gate-review">{s.badge}</span></div>
            <p className="card-sub">{s.note}</p>
            <p>
              <a href={s.search_url} target="_blank" rel="noreferrer">
                {hunt.trim() ? `Search ${s.label} for “${hunt.trim()}” ↗` : `Open ${s.label} free section ↗`}
              </a>{" · "}
              <a href={s.free_url} target="_blank" rel="noreferrer">Free section ↗</a>
            </p>
          </div>
        ))}
      </div>
      <h3>Paste a find — score its resale value</h3>
      <div className="workflow-row">
        <label>Found on
          <select value={paste.source} aria-label="Where you found it"
            onChange={(e) => setPaste({ ...paste, source: e.target.value })}>
            <option value="craigslist">Craigslist</option>
            <option value="facebook_marketplace">Facebook Marketplace</option>
            <option value="other">Somewhere else</option>
          </select>
        </label>
        <label className="workflow-query">Listing title
          <input value={paste.title} placeholder="Wooden bookshelf"
            onChange={(e) => setPaste({ ...paste, title: e.target.value })} />
        </label>
        <label className="workflow-buyin">They ask ($)
          <input type="number" inputMode="decimal" value={paste.price} placeholder="0 if free"
            onChange={(e) => setPaste({ ...paste, price: e.target.value })} />
        </label>
      </div>
      <label>Listing link (optional)
        <input value={paste.url} placeholder="https://…"
          onChange={(e) => setPaste({ ...paste, url: e.target.value })} />
      </label>
      <button className="btn primary" onClick={scorePaste}>Score this listing</button>
      {verdict && <p className="concierge">🎯 {verdict}</p>}
      {pastes.length > 0 && (
        <>
          <h3>Your pasted finds — ranked by what you keep</h3>
          <ol className="keep-rank">
            {pastes.map((r) => (
              <li key={r.id} className={r.keep_estimate === null ? "unpriced" : ""}>
                <span>{r.plain}</span>
                {r.keep_estimate !== null
                  ? <b className={r.keep_estimate > 0 ? "good" : "error"}>{money(r.keep_estimate)} keep</b>
                  : <span className="gate gate-review">NOT PROVEN</span>}
                {r.url && <> <a href={r.url} target="_blank" rel="noreferrer">Open ↗</a></>}
                {" "}<button className="btn" onClick={() => removePaste(r.id)}>Remove</button>
              </li>
            ))}
          </ol>
        </>
      )}
      <h3>Live resale board — highest keep first</h3>
      <button className="btn primary" onClick={refresh}>Search live board</button>
      {msg && <p className="muted">{msg}</p>}
      {board && board.opportunities.length === 0 && (
        <p className="muted">No live board yet — tap Search live board and DeoShop checks
          dressers, sofas, tables, bookshelves, bikes, TVs, consoles and cameras on
          OfferUp + Poshmark, ranked by what you keep.</p>
      )}
      {board && board.opportunities.length > 0 && (
        <ol className="keep-rank">
          {board.opportunities.map((r, i) => (
            <li key={i} className={r.keep_estimate === null ? "unpriced" : ""}>
              <span>{r.plain}</span>
              {r.keep_estimate !== null
                ? <b className={r.keep_estimate > 0 ? "good" : "error"}>{money(r.keep_estimate)} keep</b>
                : <span className="gate gate-review">NOT PROVEN</span>}
              {r.url && <> <a href={r.url} target="_blank" rel="noreferrer">Open ↗</a></>}
            </li>
          ))}
        </ol>
      )}
      {board && <p className="muted">{board.note}</p>}
    </section>
  );
}


/* --- Online deliverable flip goods (Deo 2026-12-19) ---
   Hit Find: live online listings searched, flippable ones added to
   your shop automatically. Animated radar shows places + product
   items popping in realtime as results arrive. Tap item = details. */
function blipPos(label, i) {
  let h = 0;
  for (const ch of String(label)) h = (h * 31 + ch.charCodeAt(0)) % 997;
  const angle = ((h + i * 67) % 360) * Math.PI / 180;
  const radius = 22 + (h % 24); // % from center, inside the rings
  return { left: (50 + radius * Math.cos(angle)) + "%",
           top: (50 + radius * Math.sin(angle)) + "%" };
}

function DeliverableFind({ onOpen, onChanged }) {
  const [cartKey, setCartKey] = useState(0);
  const [query, setQuery] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [result, setResult] = useState(null);
  const [shown, setShown] = useState(0); // events arrived so far
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const find = async () => {
    if (!query.trim()) { setMsg("Type what to find first — Find does the rest."); return; }
    setMsg(""); setResult(null); setShown(0); setBusy(true);
    try {
      const res = await api("/api/deliverable/find", {
        method: "POST",
        body: JSON.stringify({ query: query.trim(),
          max_price: maxPrice === "" ? null : Number(maxPrice) }),
      });
      setResult(res);
      // Realtime replay: places + items arrive on their own delays.
      res.events.forEach((ev, i) => {
        setTimeout(() => setShown((n) => Math.max(n, i + 1)), ev.delay_ms);
      });
      const last = res.events.length ? res.events[res.events.length - 1].delay_ms : 0;
      setTimeout(() => { setBusy(false); if (onChanged) onChanged(); }, last + 300);
    } catch (e) {
      setMsg("Find could not finish: " + e.message + " — try again, or open Where it sells.");
      setBusy(false);
    }
  };

  const arrived = result ? result.events.slice(0, shown) : [];
  const blips = arrived.filter((e) => e.kind === "place" || e.kind === "item");
  const done = result && shown >= result.events.length;

  return (
    <section className="workflow-search" aria-label="Find online deliverable goods to flip">
      <h2>📦 Find online goods to flip — added automatically</h2>
      <p className="muted">
        Type a product and hit Find. DeoShop searches live online listings,
        adds every flippable one to your shop by itself, and shows places and
        items on the radar as they arrive. Tap any item for details.
      </p>
      <div className="workflow-row">
        <label className="workflow-query">Product to find online
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") find(); }}
            placeholder="Wooden bookshelf" aria-label="Online deliverable product to find" />
        </label>
        <label className="workflow-buyin">Pay at most ($)
          <input type="number" inputMode="decimal" value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)} placeholder="Any" />
        </label>
        <button className="btn primary workflow-go" onClick={find} disabled={busy}>
          {busy ? "Finding…" : "Find & add"}
        </button>
      </div>
      {msg && <p className="muted">{msg}</p>}
      {(busy || result) && (
        <div className="radar-wrap">
          <div className={"radar" + (done ? " done" : "")} role="img"
            aria-label={`Search radar: ${blips.length} places and items found so far`}>
            <span className="radar-ring" /><span className="radar-cross" />
            <span className="radar-sweep" />
            <span className="radar-center" aria-hidden="true">🛍️</span>
            {blips.map((e, i) => (
              <span key={i} className={"radar-blip " + e.kind} style={blipPos(e.label, i)}>
                <span className="dot" />
                <span className="blip-label">{e.kind === "place" ? "📍 " + e.label : e.label.split(" ").slice(0, 3).join(" ") + " · keep " + money(e.keep_estimate)}</span>
              </span>
            ))}
          </div>
          <ol className="radar-feed" aria-live="polite">
            {arrived.map((e, i) => (
              <li key={i} className={e.kind}>
                <b>{e.kind === "place" ? "📍 " : e.kind === "item" ? "📦 " : ""}{e.label}</b>
                {e.detail && <span className="card-sub"> — {e.detail}</span>}
              </li>
            ))}
            {busy && !done && <li className="step"><b>Searching…</b>
              <span className="card-sub"> — sweeping live listings</span></li>}
          </ol>
        </div>
      )}
      {result && done && (
        <div>
          <p className="concierge">🎯 {result.verdict}</p>
          {result.items.length > 0 && (
            <>
              <h3>Added to your shop — tap for details</h3>
              <div className="cards">
                {result.items.map((it, i) => <ItemCard key={it.id} item={it} index={i} onOpen={onOpen} />)}
              </div>
              <ol className="keep-rank">
                {result.items.map((it) => (
                  <li key={"cart-" + it.id}>
                    <span>{it.title} — flip rate{" "}
                      <b>{it.buy_in > 0 && it.likely_profit !== null && it.likely_profit !== undefined
                        ? Math.round(it.likely_profit / it.buy_in * 100) + "% likely return"
                        : "free in"}</b>
                      {it.probability_pct !== undefined ? ` · ${it.probability_pct}% chance it sells` : ""}
                      {" "}· likely keep {money(it.likely_profit)}</span>
                    <button className="btn primary" onClick={async () => {
                      await api("/api/flip-cart/add", { method: "POST",
                        body: JSON.stringify({ item_id: it.id }) });
                      setCartKey((k) => k + 1);
                    }}>Add to flip cart</button>
                  </li>
                ))}
              </ol>
            </>
          )}
          <h3>Every place searched</h3>
          <SalepointResults result={result.salepoints} />
          <p className="muted">{result.note}</p>
        </div>
      )}
      <FlipCart onOpen={onOpen} refreshKey={cartKey} />
    </section>
  );
}


/* --- Flip cart + full flip workflow (Deo 2026-12-19) ---
   Rate displayed per item + cart total. Find people looking to
   purchase: bulk purchasers, merchants, marketplace/wanted channels,
   buyers on file. Automated or confirm mode; drafts prepared,
   nothing sent without exact-text approval. */
/* --- Money hub (Deo 2026-12-28): one spine, PayPal payment ---
   Find -> Rate -> Select -> Buyers -> Pay -> Ledger. Payment link
   built from Config PayPal.Me name; never sent/paid here. */
function MoneyHub() {
  const [hub, setHub] = useState(null);
  const [amount, setAmount] = useState("");
  const [label, setLabel] = useState("");
  const [pay, setPay] = useState(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { api("/api/hub").then(setHub).catch(() => setHub(null)); }, []);
  const build = async (amt) => {
    try {
      const res = await api("/api/hub/payment-link", {
        method: "POST",
        body: JSON.stringify({ amount: amt ?? (amount ? Number(amount) : null), label }),
      });
      setPay(res); setMsg(res.plain);
    } catch (e) { setMsg("Payment link could not build: " + e.message); }
  };
  useEffect(() => {
    const onCmd = (e) => { if (e.detail?.amount) { setAmount(String(e.detail.amount)); build(e.detail.amount); } };
    window.addEventListener("deoshop:paylink", onCmd);
    return () => window.removeEventListener("deoshop:paylink", onCmd);
  }, [label]);
  if (!hub) return null;
  return (
    <section className="workflow-search money-hub" aria-label="Money hub buy sell spine and PayPal payment">
      <h3>💰 Money hub — one spine: {hub.spine.map((s) => s.label).join(" → ")}</h3>
      <p className="concierge">{hub.money_rule}</p>
      <ol className="workflow-steps">{hub.spine.map((s, i) => (
        <li key={s.key} className="workflow-step working">
          <span className="step-mark">{i + 1}</span>
          <span><b>{s.label}</b><span className="card-sub"> — {s.plain}</span></span>
        </li>
      ))}</ol>
      <details>
        <summary>APIs by fit — parent → children ({hub.api_count} parents, {hub.child_count} children)</summary>
        <div className="cards">{hub.apis.map((a) => (
          <div className="buyer-card" key={a.parent}>
            <b>{a.parent}</b> <span className="badge">{a.badge}</span>
            <p className="card-sub">{a.fit} · {a.access}</p>
            <p className="card-sub">{a.why}</p>
            <p className="card-sub">Children: {a.children.join(", ")}</p>
          </div>
        ))}</div>
      </details>
      <h4>PayPal payment link</h4>
      <p className="muted">{hub.payment.plain}</p>
      <div className="workflow-row">
        <label className="workflow-query">Amount ($)
          <input type="number" inputMode="decimal" value={amount}
            onChange={(e) => setAmount(e.target.value)} placeholder="25"
            aria-label="PayPal amount" />
        </label>
        <label className="workflow-query">What it pays for
          <input value={label} onChange={(e) => setLabel(e.target.value)}
            placeholder="Container deposit" aria-label="Payment label" />
        </label>
        <button className="btn primary workflow-go" onClick={() => build()}>
          Build PayPal payment link</button>
      </div>
      {msg && <p className="concierge" aria-live="polite">{msg}</p>}
      {pay?.ready && (
        <div>
          <p><span className="badge">{pay.status}</span>{" "}
            <a href={pay.url} target="_blank" rel="noreferrer">{pay.url} ↗</a></p>
          <pre className="draft">{pay.draft}</pre>
          <p className="muted">Draft only — send with your exact-text approval; verify payment in PayPal before shipping.</p>
        </div>
      )}
    </section>
  );
}

function FlipCart({ onOpen, refreshKey }) {
  const [cart, setCart] = useState(null);
  const [msg, setMsg] = useState("");
  const load = async () => {
    try { setCart(await api("/api/flip-cart")); }
    catch (e) { setMsg("Flip cart could not load: " + e.message); }
  };
  useEffect(() => { load(); }, [refreshKey]);
  const act = async (path, opts, done) => {
    try { setCart(await api(path, opts)); setMsg(done || ""); }
    catch (e) { setMsg("Could not do that: " + e.message); }
  };
  if (!cart) return <section className="workflow-search"><h2>🛒 Flip cart</h2>
    <p className="muted">Loading your flip cart…</p>{msg && <p className="error">{msg}</p>}</section>;
  const automated = cart.mode === "automated";
  return (
    <section className="workflow-search" aria-label="Flip cart and full flip workflow">
      <h2>🛒 Flip cart — full flip workflow</h2>
      <p className="concierge">🎯 {cart.totals.plain}</p>
      <label className="flip-toggle">
        <input type="checkbox" checked={automated} aria-label="Automated flip mode"
          onChange={(e) => act("/api/flip-cart/mode", { method: "POST",
            body: JSON.stringify({ mode: e.target.checked ? "automated" : "confirm" }) },
            e.target.checked ? "Automated mode: one tap prepares everything. Sends still need your approval."
                             : "Confirm mode: your tap at each step.")} />
        <span><b>Automated flip</b> — prepare buyers, listing and outreach in one tap
          (off = confirm each step). Nothing sends without your exact-text approval either way.</span>
      </label>
      <ol className="workflow-steps">
        {cart.steps.map((st, i) => (
          <li key={st.key} className={"workflow-step " + (st.status === "done" ? "done" : "working")}>
            <span className="step-mark">{st.status === "done" ? "✓" : i + 1}</span>
            <span><b>{st.label}</b><span className="card-sub"> — {st.detail}</span></span>
          </li>
        ))}
      </ol>
      {msg && <p className="muted">{msg}</p>}
      {cart.rows.length === 0 ? (
        <p className="muted">Cart is empty — hit Find &amp; add above, then tap
          “Add to flip cart” on a find. Its flip rate shows here.</p>
      ) : (
        <>
          <div className="row">
            <button className="btn primary" onClick={() => act("/api/flip-cart/prepare",
              { method: "POST" }, "Prepared: buyer channels, listing and outreach drafts below. Nothing sent.")}>
              {automated ? "Prepare flip automatically" : "Prepare flip"}
            </button>
            {!automated && (
              <button className="btn" onClick={() => act("/api/flip-cart/confirm",
                { method: "POST", body: JSON.stringify({ step: "confirm" }) },
                "Confirmed. Drafts still need your exact-text approval before any send.")}>
                Confirm this flip
              </button>
            )}
          </div>
          {cart.rows.map((r) => (
            <div className="buyer-card salepoint-card" key={r.item.id}>
              <div className="card-top">
                <button className="btn" onClick={() => onOpen(r.item)}>{r.item.title}</button>
                <b className="good">{r.rate.rate_label}</b>
              </div>
              <p className="card-sub">{r.rate.plain} · sale {money(r.rate.sale_price)}</p>
              <p>
                <button className="btn" onClick={() => act(`/api/flip-cart/${r.item.id}`,
                  { method: "DELETE" }, "Removed from flip cart.")}>Remove from cart</button>
              </p>
              <h3>People looking to purchase</h3>
              {r.matched_buyers.length > 0 ? (
                <ul className="sales">
                  {r.matched_buyers.map((b, i) => (
                    <li key={i}><b>{b.name}</b> — pays up to {money(b.max_price)}
                      {" "}({b.matched_on}){b.location ? " · " + b.location : ""}</li>
                  ))}
                </ul>
              ) : <p className="card-sub">No buyer on file matches yet — channels below bring buyers and sellers together.</p>}
              <div className="cards">
                {r.buyer_channels.map((c) => (
                  <div className="buyer-card salepoint-card" key={c.key}>
                    <div className="card-top"><b>🤝 {c.label}</b>
                      <span className="gate gate-review">{c.badge}</span></div>
                    <p className="card-sub">{c.note}</p>
                    <p><a href={c.url} target="_blank" rel="noreferrer">Open {c.label} ↗</a></p>
                  </div>
                ))}
              </div>
              {r.prepared && (
                <details open>
                  <summary>Prepared outreach draft — not sent, your approval first</summary>
                  <p><b>{r.prepared.subject}</b></p>
                  <pre className="draft">{r.prepared.body}</pre>
                  <p className="card-sub">{r.prepared.status}</p>
                </details>
              )}
            </div>
          ))}
        </>
      )}
      <p className="muted">{cart.note}</p>
    </section>
  );
}

function WorkflowSearch({ onOpen, onAdd }) {
  const [query, setQuery] = useState("");
  const [buyIn, setBuyIn] = useState("");
  const [result, setResult] = useState(null);
  const [msg, setMsg] = useState("");
  const [working, setWorking] = useState(0); // steps ticked so far

  const search = async () => {
    if (!query.trim()) { setMsg("Type what the product is first — one search does the rest."); return; }
    setMsg("");
    setResult(null);
    setWorking(1);
    const ticker = setInterval(() => setWorking((w) => Math.min(w + 1, WORKFLOW_STEPS.length)), 900);
    try {
      const res = await api("/api/workflow/search", {
        method: "POST",
        body: JSON.stringify({ query: query.trim(), buy_in: buyIn === "" ? 0 : Number(buyIn) }),
      });
      setResult(res);
      setWorking(WORKFLOW_STEPS.length + 1);
    } catch (e) {
      setMsg("Search could not finish: " + e.message + " — try again, or open Where it sells.");
      setWorking(0);
    } finally {
      clearInterval(ticker);
    }
  };

  const stepState = (i) => {
    if (result) return "done";
    if (working > i + 1) return "done";
    if (working === i + 1) return "working";
    return "waiting";
  };

  return (
    <section className="workflow-search" aria-label="Search the whole workflow">
      <h2>🔎 What are you selling?</h2>
      <p className="muted">
        One search does the whole job: your shop, real places it sells, the chance it
        sells, and every way to sell ranked by what you keep.
      </p>
      <div className="workflow-row">
        <label className="workflow-query">Product
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            placeholder="Wooden bookshelf" aria-label="Product to search the whole workflow for" />
        </label>
        <label className="workflow-buyin">You pay ($)
          <input type="number" inputMode="decimal" value={buyIn}
            onChange={(e) => setBuyIn(e.target.value)} placeholder="0 if free" />
        </label>
        <button className="btn primary workflow-go" onClick={search}>Search it all</button>
      </div>
      {msg && <p className="muted">{msg}</p>}
      {(working > 0 || result) && (
        <ol className="workflow-steps">
          {WORKFLOW_STEPS.map((label, i) => (
            <li key={label} className={"workflow-step " + stepState(i)}>
              <span className="step-mark">{stepState(i) === "done" ? "✓" : stepState(i) === "working" ? "…" : i + 1}</span>
              <span>
                <b>{label}</b>
                {result && result.steps[i] && <span className="card-sub"> — {result.steps[i].detail}</span>}
              </span>
            </li>
          ))}
        </ol>
      )}
      {result && (
        <div>
          <p className="concierge">🎯 {result.verdict}</p>
          <h3>Best ways to sell — ranked by what you keep</h3>
          <ol className="keep-rank">
            {result.ranked_by_keep.map((r) => (
              <li key={r.kind + "-" + r.key} className={r.keep === null ? "unpriced" : ""}>
                <span>{r.plain}</span>
                {r.keep !== null
                  ? <b className={r.keep > 0 ? "good" : "error"}>{money(r.keep)} keep</b>
                  : <span className="gate gate-review">{SALEPOINT_BADGE[r.status] || "OPEN BY HAND"}</span>}
                {r.search_url && <> <a href={r.search_url} target="_blank" rel="noreferrer">Open ↗</a></>}
              </li>
            ))}
          </ol>
          {result.catalog_matches.length > 0 ? (
            <>
              <h3>Already in your shop</h3>
              <div className="cards">
                {result.catalog_matches.map((it, i) => <ItemCard key={it.id} item={it} index={i} onOpen={onOpen} />)}
              </div>
            </>
          ) : (
            <p className="muted">
              Not in your shop yet. <button className="btn" onClick={onAdd}>Add this product</button>{" "}
              and its chance it sells will use the prices above.
            </p>
          )}
          <h3>Where it sells — every salepoint</h3>
          <SalepointResults result={result.salepoints} />
          <p className="muted">{result.note}</p>
        </div>
      )}
    </section>
  );
}


/* --- StainlessDeoism.biz autoload (Deo 2026-12-18) ---
   Free retail API: WooCommerce Store API is public and keyless, so
   Deo's own store products load themselves on home — photos, prices,
   scored like everything else. Sample-only / needs-key free APIs are
   listed with honest badges, never loaded as real stock. */
function StainlessAutoload({ onLoaded }) {
  const [state, setState] = useState(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const load = async (force) => {
    setBusy(true);
    try {
      const res = await api("/api/stainless/autoload", {
        method: "POST", body: JSON.stringify({ force: !!force }),
      });
      setState(res);
      setMsg(res.plain || "");
      if (onLoaded && (res.products_in_catalog > 0 || res.fetched)) onLoaded();
    } catch (e) {
      setMsg("Your store products could not load just now — tap Refresh from my store to try again.");
    } finally { setBusy(false); }
  };
  useEffect(() => { load(false); }, []);
  return (
    <section className="workflow-search" aria-label="Your StainlessDeoism.biz products">
      <h2>🛍️ Your store products — loaded automatically</h2>
      <p className="muted">
        {state
          ? `${state.products_in_catalog} StainlessDeoism.biz products are in your shop below, with store photos and prices. No login needed — the store's public product feed does it.`
          : "Loading your StainlessDeoism.biz products…"}
      </p>
      {msg && <p className="concierge">{msg}</p>}
      <div className="row">
        <button className="btn primary" onClick={() => load(true)} disabled={busy}>
          {busy ? "Checking your store…" : "Refresh from my store"}
        </button>
        <a className="btn" href="https://stainlessdeoism.biz" target="_blank" rel="noreferrer">Open my store ↗</a>
      </div>
      {state?.free_apis && (
        <details>
          <summary>Free retail product APIs — what DeoShop found</summary>
          <ul className="sales">
            {state.free_apis.map((a) => (
              <li key={a.key}>
                <b>{a.label}</b>{" "}
                <span className="gate gate-review">{a.badge}</span>
                <span className="card-sub"> — {a.note}</span>{" "}
                <a href={a.url} target="_blank" rel="noreferrer">Open ↗</a>
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}


/* --- Deo's workflow, plainly (2026-12-19) ---
   1. Find items (autoload menu): Google, stainlessdeoism.biz
      (Deo owns it), other free sources.
   2. Then find buyers for products, including wholesale. */
function SourceMenu({ onLoaded }) {
  const [on, setOn] = useState({ google: true, stainless: true, free: true, gov: true });
  const [q, setQ] = useState("");
  const toggle = (k) => setOn({ ...on, [k]: !on[k] });
  const googleUrl = "https://www.google.com/search?tbm=shop&q=" +
    encodeURIComponent(q.trim() || "wholesale resale products");
  const card = (k, title, badge, note) => (
    <div className="buyer-card salepoint-card">
      <label className="flip-toggle">
        <input type="checkbox" checked={on[k]} aria-label={"Use " + title}
          onChange={() => toggle(k)} />
        <span><b>{title}</b> <span className="gate gate-review">{badge}</span></span>
      </label>
      <p className="card-sub">{note}</p>
    </div>
  );
  return (
    <section aria-label="Find items autoload menu">
      <h3>Autoload menu — pick your sources</h3>
      <div className="cards">
        {card("google", "🔎 Google", "OPEN BY HAND",
          "Google Shopping has no free keyless API, so DeoShop never fakes its prices. Type a product, open Google Shopping, paste a find below to score it.")}
        {card("stainless", "🛍️ StainlessDeoism.biz — your store", "AUTOLOADS",
          "Your own store. Its products load into the menu below by themselves, with photos and prices.")}
        {card("gov", "🏛️ Government auctions", "GSA SURPLUS",
          "GovAuctions/GSA surplus lots on the purchase side: sold comps, likely keep, plain bid ceiling. Bid by hand — never automated.")}
        {card("free", "🆓 Other free sources", "LIVE + OPEN BY HAND",
          "OfferUp and Poshmark prices are live. Craigslist and Facebook Marketplace open by hand — never scraped, never guessed.")}
      </div>
      {on.google && (
        <div className="workflow-row">
          <label className="workflow-query">Search Google Shopping
            <input value={q} onChange={(e) => setQ(e.target.value)}
              placeholder="Wooden bookshelf" aria-label="Google Shopping search" />
          </label>
          <a className="btn primary workflow-go" href={googleUrl}
            target="_blank" rel="noreferrer">Open Google Shopping ↗</a>
        </div>
      )}
      {on.stainless && <p className="concierge">🛍️ Your store products load at the top of Step 1 — look for “Get products”.</p>}
      {on.gov && <p className="concierge">🏛️ Government auctions search is in Step 1 under Get products — look for “Government auctions”.</p>}
      {on.free && <p className="concierge">🆓 Free sources search from the “Get products” box at the top of Step 1.</p>}
    </section>
  );
}

/* --- Get products loader (Deo 2026-12-19: "I do not see search or
   product loader, no products, only the form") ---
   First thing in Step 1: one search box that searches live and adds,
   your store autoloading on open with plain status, products right
   below. The Add form is secondary — products come from search. */
function ProductLoader({ count, onLoaded }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("Loading your store products…");
  const [busy, setBusy] = useState(false);
  const loadStore = async (force) => {
    setBusy(true);
    setStatus(force ? "Checking your store…" : "Loading your store products…");
    try {
      const res = await api("/api/stainless/autoload", {
        method: "POST", body: JSON.stringify({ force: !!force }),
      });
      setStatus(res.products_in_catalog > 0
        ? res.products_in_catalog + " products from your store are loaded below. Search to add more."
        : (res.plain || "No store products loaded yet — tap Load my store products."));
      if (onLoaded) onLoaded();
    } catch (e) {
      setStatus("Store products could not load — tap Load my store products to try again. Search below still works.");
    } finally { setBusy(false); }
  };
  useEffect(() => { loadStore(false); }, []);
  const search = async () => {
    if (!query.trim()) { setStatus("Type a product first — search finds it live and adds flippable ones below."); return; }
    setBusy(true); setStatus("Searching live listings for “" + query.trim() + "”…");
    try {
      const res = await api("/api/deliverable/find", {
        method: "POST", body: JSON.stringify({ query: query.trim(), max_price: null }),
      });
      setStatus(res.verdict || "Search done — products are below.");
      if (onLoaded) onLoaded();
    } catch (e) {
      setStatus("Search could not finish: " + e.message + " — try plainer words.");
    } finally { setBusy(false); }
  };
  return (
    <section className="workflow-search get-products" aria-label="Get products search and loader">
      <h3>🔎 Get products — search, or load your store</h3>
      <p className="concierge" aria-live="polite">{status}</p>
      <div className="workflow-row">
        <label className="workflow-query">Search products to flip
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            placeholder="Wooden bookshelf" aria-label="Search products to flip" />
        </label>
        <button className="btn primary workflow-go" onClick={search} disabled={busy}>
          {busy ? "Working…" : "Search & add products"}</button>
        <button className="btn workflow-go" onClick={() => loadStore(true)} disabled={busy}>
          Load my store products</button>
      </div>
      <p className="muted">{count} products in your shop right now, shown right below.
        Search adds live finds automatically — no form needed. The Add tab is
        only for typing in a product by hand.</p>
    </section>
  );
}

/* --- Flip-buying resources (Deo 2026-12-28) ---
   Leads Deo sends in, worked by hand. The Facebook reel is NOT
   decoded (Facebook not connected) — nothing in it is claimed. */
function FlipBuyingResources() {
  const [data, setData] = useState(null);
  useEffect(() => {
    api("/api/flip-resources").then(setData).catch(() => setData(null));
  }, []);
  if (!data || !data.resources?.length) return null;
  return (
    <section className="workflow-search flip-resources" aria-label="Flip buying resources">
      <h3>🎬 Flip buying resources — leads to work by hand</h3>
      <p className="concierge">{data.note}</p>
      <div className="cards">{data.resources.map((r) => (
        <div className="buyer-card" key={r.key}>
          <b>{r.title}</b>
          <p><span className="badge">{r.badge}</span></p>
          <p>{r.note}</p>
          <ol>{r.workflow.map((step, i) => <li key={i}>{step}</li>)}</ol>
          <a className="btn" href={r.url} target="_blank" rel="noreferrer">
            Open resource by hand ↗</a>
        </div>
      ))}</div>
    </section>
  );
}

/* --- Shipping containers (Deo 2026-12-28) ---
   Free MCP APIs, spidered parent-child: Western Container Sales
   (delivered prices) + Container Corridor (depot prices).
   No key, no account; delivery/resale never guessed. */
function SpiderNode({ node }) {
  return (
    <li><b>{node.name || node.label}</b>
      {node.path && <> · <span className="card-sub">{node.path}</span></>}
      {node.required?.length > 0 && <> — needs {node.required.join(", ")}</>}
      {node.read_only && <> · read-only</>}
      {node.status && node.status !== "ok" && <> · {node.status}</>}
      {node.open_by_hand && <> · <a href={node.open_by_hand} target="_blank" rel="noreferrer">open by hand ↗</a></>}
      {node.children?.length > 0 && (
        <ul>{node.children.map((c) => <SpiderNode key={c.path || c.name} node={c} />)}</ul>
      )}
    </li>
  );
}

function ShippingContainers() {
  const [zip, setZip] = useState("11423");
  const [size, setSize] = useState("");
  const [condition, setCondition] = useState("any");
  const [status, setStatus] = useState("Shipping containers from two free APIs — enter the delivery ZIP, compare delivered vs depot prices, check the box by hand before money moves.");
  const [result, setResult] = useState(null);
  const [spider, setSpider] = useState(null);
  const [busy, setBusy] = useState(false);
  const search = async (zipArg) => {
    const z = (zipArg || zip).trim();
    if (!/^\d{5}$/.test(z)) { setStatus("Enter a 5-digit delivery ZIP first."); return; }
    setBusy(true); setStatus("Asking both free container APIs for ZIP " + z + "…");
    try {
      const res = await api("/api/containers/search", {
        method: "POST",
        body: JSON.stringify({ zip_code: z, size, condition }),
      });
      setResult(res);
      setStatus(res.verdict);
    } catch (e) {
      setStatus("Container search could not finish: " + e.message);
    } finally { setBusy(false); }
  };
  const walkSpider = async () => {
    setBusy(true);
    try {
      const res = await api("/api/containers/spider");
      setSpider(res);
      setStatus(res.parent_count + " parent APIs, " + res.child_count +
        " child tools, " + res.node_count + " nodes discovered live. " + res.note);
    } catch (e) {
      setStatus("Spider could not walk the APIs: " + e.message);
    } finally { setBusy(false); }
  };
  useEffect(() => {
    const onCmd = (e) => { if (e.detail?.zip) { setZip(e.detail.zip); search(e.detail.zip); } };
    window.addEventListener("deoshop:containers", onCmd);
    return () => window.removeEventListener("deoshop:containers", onCmd);
  }, [size, condition]);
  return (
    <section className="workflow-search shipping-containers" aria-label="Shipping containers for sale">
      <h3>📦 Shipping containers — free APIs, delivered vs depot</h3>
      <p className="concierge" aria-live="polite">{status}</p>
      <div className="workflow-row">
        <label className="workflow-query">Delivery ZIP
          <input value={zip} onChange={(e) => setZip(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            placeholder="11423" aria-label="Container delivery ZIP" />
        </label>
        <label className="workflow-query">Size
          <select value={size} onChange={(e) => setSize(e.target.value)} aria-label="Container size">
            <option value="">Any size</option>
            <option value="20">20 ft</option>
            <option value="40">40 ft</option>
            <option value="40HC">40 ft high cube</option>
            <option value="10">10 ft</option>
          </select>
        </label>
        <label className="workflow-query">Condition
          <select value={condition} onChange={(e) => setCondition(e.target.value)} aria-label="Container condition">
            <option value="any">Any condition</option>
            <option value="used">Used</option>
            <option value="new">New / one-trip</option>
            <option value="cargo-worthy">Cargo-worthy</option>
            <option value="wind-watertight">Wind &amp; watertight</option>
            <option value="as-is">As-is</option>
          </select>
        </label>
        <button className="btn primary workflow-go" onClick={() => search()} disabled={busy}>
          {busy ? "Working…" : "Search containers"}</button>
        <button className="btn workflow-go" onClick={walkSpider} disabled={busy}>
          🕷 Spider APIs (parent → child)</button>
      </div>
      {spider && (
        <div className="cards">{spider.parents.map((p) => (
          <div className="buyer-card" key={p.key}>
            <b>{p.label}</b> <span className="badge">{p.status}</span>
            <p className="card-sub">Parent API · free, no key · {p.child_count} child tools · {p.node_count} nodes · {p.path}</p>
            <ul>{p.children.map((c) => <SpiderNode key={c.path || c.name} node={c} />)}</ul>
            {p.open_by_hand && <p className="card-sub"><a href={p.open_by_hand} target="_blank" rel="noreferrer">Open parent by hand ↗</a></p>}
            {p.error && <p className="card-sub">{p.error}</p>}
          </div>
        ))}</div>
      )}
      {result && (
        <div>
          <p className="muted">{result.count} offers for {result.zip_code} ·{" "}
            {Object.entries(result.counts_by_source).map(([k, v]) => k + " " + v).join(" · ")}
            {result.corridor_meta?.matching_units != null &&
              <> · Container Corridor matching units {result.corridor_meta.matching_units}
              {result.corridor_meta.stock_updated &&
                " (stock updated " + result.corridor_meta.stock_updated + ")"}</>}
          </p>
          {Object.entries(result.status).filter(([, v]) => v !== "ok").map(([k, v]) => (
            <p className="muted" key={k}>{k}: {v}</p>
          ))}
          <div className="cards">{result.offers.map((o, i) => (
            <article className="buyer-card salepoint-card" key={(o.sku || o.url) + i}>
              {o.photo && <img src={o.photo} alt="" style={{ maxWidth: "100%" }} />}
              <b>{o.title}</b>{" "}
              <span className="gate gate-review">{o.source_label}</span>
              <p className="card-sub">
                {o.delivered_price != null
                  ? <>Delivered {money(o.delivered_price)}
                      {o.container_price != null && <> · container {money(o.container_price)}</>}</>
                  : <>At depot {money(o.price_at_depot)} · delivery quoted by hand</>}
                {o.depot && <> · {o.depot}</>}
                {o.sku && <> · SKU {o.sku}</>}
                {o.qty != null && <> · qty {o.qty}</>}
                {o.available && o.available !== true && <> · {o.available}</>}
              </p>
              <p className="card-sub">{o.delivery_note}</p>
              <a className="btn" href={o.url} target="_blank" rel="noreferrer">
                Open at {o.source_label} ↗</a>
              {o.delivered_url && (
                <a className="btn" href={o.delivered_url} target="_blank" rel="noreferrer">
                  Get delivered price ↗</a>
              )}
            </article>
          ))}</div>
          {result.rental_note && <p className="muted">Rent offers: {result.rental_note}</p>}
          <ol>{result.workflow.map((step, i) => <li key={i}>{step}</li>)}</ol>
          <p className="muted">{result.note}</p>
        </div>
      )}
    </section>
  );
}

/* --- Government auctions purchase side (Deo 2026-12-20) ---
   GovAuctions/GSA surplus lots in Find items: live lots, sold
   comps, likely keep, plain bid ceiling, Trends cardinal.
   No bidding automation — bid by hand at the source link. */
function GovAuctions() {
  const [query, setQuery] = useState("");
  const [stateCode, setStateCode] = useState("NY");
  const [status, setStatus] = useState("Government surplus lots — search what to buy, see sold comps and your bid ceiling before you bid by hand.");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const search = async () => {
    if (!query.trim()) { setStatus("Type what to look for first — forklift, laptop, tools…"); return; }
    setBusy(true); setStatus("Searching government auctions for “" + query.trim() + "”…");
    try {
      const res = await api("/api/govauctions/search", {
        method: "POST",
        body: JSON.stringify({ query: query.trim(), state: stateCode.trim() }),
      });
      setResult(res);
      setStatus(res.count > 0
        ? res.count + " live government lots found. Bid ceiling is plain on each card — bid by hand at the source link."
        : "No live lots came back (" + res.listings_status + "). Comps: " + res.comps_status + ". Try plainer words or open GovAuctions by hand.");
    } catch (e) {
      setStatus("Government auction search could not finish: " + e.message);
    } finally { setBusy(false); }
  };
  return (
    <section className="workflow-search gov-auctions" aria-label="Government auctions purchase search">
      <h3>🏛️ Government auctions — buy surplus, flip it</h3>
      <p className="concierge" aria-live="polite">{status}</p>
      <div className="workflow-row">
        <label className="workflow-query">Search government surplus lots
          <input value={query} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            placeholder="Forklift, laptop, tools" aria-label="Search government surplus lots" />
        </label>
        <label className="workflow-query">State
          <input value={stateCode} onChange={(e) => setStateCode(e.target.value)}
            placeholder="NY" aria-label="Government auction state" />
        </label>
        <button className="btn primary workflow-go" onClick={search} disabled={busy}>
          {busy ? "Working…" : "Search government auctions"}</button>
      </div>
      {result && result.comps && (
        <p className="muted">Sold comps for “{result.query}”: median {money(result.comps.median)}
          {result.comps.p25 !== null && <> · p25 {money(result.comps.p25)}</>}
          {result.comps.p75 !== null && <> · p75 {money(result.comps.p75)}</>}
          {result.comps.confidence && <> · confidence {result.comps.confidence}</>}</p>
      )}
      {result && result.comps_status === "needs_key" && (
        <p className="muted">Sold comps need a free GovAuctions API key in .env
          (GOVAUCTIONS_API_KEY, 100 free/month) — no bid ceiling is guessed without comps.{" "}
          <a href={result.developers_url} target="_blank" rel="noreferrer">Get a free key ↗</a></p>
      )}
      {result && result.lots.length > 0 && (
        <div className="cards">
          {result.lots.map((lot) => (
            <article className="buyer-card salepoint-card" key={lot.id || lot.title}>
              <b>{lot.title}</b>{" "}
              <span className="gate gate-review">GOV AUCTION</span>
              <p className="card-sub">
                Current bid {money(lot.current_bid)}
                {lot.effective_bid !== null && lot.effective_bid !== lot.current_bid &&
                  <> · with premium {money(lot.effective_bid)}</>}
                {lot.location && <> · {lot.location}{lot.state ? ", " + lot.state : ""}</>}
                {lot.ends_at && <> · ends {lot.ends_at}</>}
              </p>
              {lot.bid_ceiling !== null ? (
                <p className="card-sub">
                  Resale estimate {money(lot.resale_estimate)} · likely keep {money(lot.likely_keep)} ·
                  flip score {lot.flip_score}/100<br />
                  <b>Bid ceiling {money(lot.bid_ceiling)}</b> — {lot.verdict}
                </p>
              ) : <p className="card-sub">{lot.verdict}</p>}
              <p className="card-sub">
                Google Trends cardinal: {lot.trend_cardinal.direction}
                {lot.trend_cardinal.velocity_pct !== null &&
                  " (" + (lot.trend_cardinal.velocity_pct * 100).toFixed(0) + "%)"}
                {" "}· {lot.trend_cardinal.region} · {lot.trend_cardinal.timeframe}{" "}
                <a href={lot.trend_cardinal.explore_url} target="_blank" rel="noreferrer">Trends ↗</a>
              </p>
              <a className="btn" href={lot.source_url} target="_blank" rel="noreferrer">
                Bid by hand at source ↗</a>
              <p className="muted">DeoShop never bids for you. Inspect, factor pickup/transport.</p>
            </article>
          ))}
        </div>
      )}
      {result && <p className="muted">{result.note}</p>}
    </section>
  );
}



function ItemSourceSearch({ onOpen, items }) {
  const [q, setQ] = useState(""); const [res, setRes] = useState(null);
  const run = async () => { try { setRes(await api("/api/item-search?q=" + encodeURIComponent(q))); } catch (e) { setRes({ error: e.message }); } };
  useEffect(() => { run(); }, []);
  return (<section className="workflow-search" aria-label="Search available items by source">
    <h3>Search available items — Marketplace, Craigslist, Google, your products</h3>
    <div className="row"><input value={q} onChange={(e)=>setQ(e.target.value)} onKeyDown={(e)=>{if(e.key==="Enter")run();}} placeholder="tshirts" aria-label="Item search" />
    <button className="btn primary" onClick={run}>Search all sources</button></div>
    {res && !res.error && (<div><p className="concierge">{res.total_matched} items on file match{res.query ? " “"+res.query+"”" : ""} · counts dynamic by source</p>
    <div className="cards">{res.sources.map((src)=>(<div className="buyer-card" key={src.key}>
      <div className="card-top"><b>{src.label}</b><span className="card-sub">{src.badge} · {src.count} on file</span></div>
      <p className="card-sub">{src.note}</p><a className="btn" href={src.url} target="_blank" rel="noreferrer">Search {src.label} ↗</a></div>))}</div>
    <h4>Other items you can sell — not only your products ({res.other_items_count})</h4>
    <ul className="sales">{res.items.map((it)=>(<li key={it.id}><b>{it.title}</b> · Source: {it.source}{it.is_deo_product?" · YOUR PRODUCT":" · OTHER ITEM"} · profit {money(it.profit)} · likely keep {money(it.likely_profit)} <button className="btn" onClick={()=>{const full=(items||[]).find((x)=>x.id===it.id); if(full&&onOpen)onOpen(full);}}>Match buyers</button></li>))}</ul>
    <p className="muted">{res.note}</p></div>)}
    {res?.error && <p className="error">{res.error}</p>}
  </section>);
}

function WorkflowHome({ dash, error, onOpen, onAdd, onLoaded }) {
  const [step, setStep] = useState(1);
  const [selected, setSelected] = useState([]);
  const [selMsg, setSelMsg] = useState("");
  const [cartKey, setCartKey] = useState(0);
  const [cmd, setCmd] = useState("");
  const [cmdMsg, setCmdMsg] = useState("");
  // Simple view default (Deo 2026-12-21): big buttons + progress bar
  // first; secondary find tools hide behind "More tools" until tapped.
  const [showMore, setShowMore] = useState(false);
  const [tasks, setTasks] = useState([]); // concierge task timeline
  const [thread, setThread] = useState([]); // scrolling thread, appends only
  const threadRef = useRef(null);
  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [thread]);
  const [parked, setParked] = useState(() => {
    try { return JSON.parse(localStorage.getItem("deoshop-parked") || "[]"); }
    catch { return []; }
  });
  const toggleSel = (id) => setSelected((cur) =>
    cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]);
  const cat = useCatalog(dash ? dash.items : []);
  // Handoff verified end-to-end (Deo 2026-12-21): post each selected
  // item, read the cart back, only claim added for ids the cart
  // actually holds, and refresh the rendered cart (cartKey). The old
  // code posted then left FlipCart on refreshKey={0} — backend had
  // the items, screen said "Cart is empty", message lied.
  const addSelected = async (ids = selected) => {
    if (!ids.length) { setSelMsg("Tick at least one item in Step 2 first."); return false; }
    try {
      for (const id of ids) {
        await api("/api/flip-cart/add", { method: "POST",
          body: JSON.stringify({ item_id: id }) });
      }
      const cart = await api("/api/flip-cart");
      const inCart = new Set(cart.rows.map((r) => r.item.id));
      const missing = ids.filter((id) => !inCart.has(id));
      setCartKey((k) => k + 1);
      if (missing.length) {
        setSelMsg("Cart check: " + (ids.length - missing.length) + " of " + ids.length +
          " selected are in the flip cart below — " + missing.length + " did not land, tap Add again.");
        return false;
      }
      setSelMsg(ids.length + " selected item" + (ids.length === 1 ? "" : "s") +
        " added to the flip cart below — verified in cart, buyers wholesale included matched there.");
      return true;
    } catch (e) {
      setSelMsg("Could not add to flip cart: " + e.message + " — nothing claimed added, try again.");
      return false;
    }
  };
  const findBuyers = async () => { await addSelected(); setStep(3); };
  const prepareFlip = async () => {
    await api("/api/flip-cart/prepare", { method: "POST" });
    setCartKey((k) => k + 1); setStep(3);
  };
  // The one big Next button and concierge "next" run THIS handler —
  // same code path, no drift between voice and taps.
  const goNext = async () => {
    const n = nextAction({ step, itemCount: dash ? dash.items.length : 0,
                           selectedCount: selected.length });
    if (n.disabled) { setCmdMsg(n.label + "."); return n; }
    if (n.action === "find-buyers") await findBuyers();
    else if (n.action === "prepare") await prepareFlip();
    else setStep(n.step);
    return n;
  };
  const goBack = () => {
    const b = backAction({ step });
    if (!b.disabled) setStep(b.step);
    return b;
  };
  // Concierge: voice + typed commands run the SAME handlers as taps.
  const runCommand = async (text) => {
    const items = dash ? dash.items : [];
    const sources = cat.facets.sources.map((s) => s.name);
    const c = parseCommand(text, items, sources);
    let lastMsg = "";
    const say = (m) => { lastMsg = m; setCmdMsg(m); };
    switch (c.action) {
      case "help": say(CONCIERGE_HELP); break;
      case "next": { const n = await goNext(); say(n.disabled ? n.label + "." : "Next: " + n.label); } break;
      case "back": { const b = goBack(); say(b.disabled ? "Already at Step 1." : "Back to Step " + b.step + "."); } break;
      case "progress": { const p = workflowProgress({ step, itemCount: items.length, selectedCount: selected.length });
        say(p.label + " — " + p.pct + "%. " + p.plain); } break;
      case "more-tools": setShowMore(true); say("More tools open — every find tool is below the steps."); break;
      case "simple-view": setShowMore(false); say("Simple view — big buttons and the progress bar only."); break;
      case "step": setStep(c.step); say("Step " + c.step + " open."); break;
      case "find-buyers": await findBuyers(); say("Selected added to flip cart, Step 3 buyers open."); break;
      case "containers": setStep(1);
        setTimeout(() => window.dispatchEvent(new CustomEvent("deoshop:containers", { detail: { zip: c.zip } })), 350);
        say("Shipping containers for ZIP " + c.zip + " — both free APIs, delivered vs depot prices in Step 1."); break;
      case "hub": setStep(3); say("Money hub in Step 3: Find, Rate, Select, Buyers, Pay by PayPal, Ledger."); break;
      case "paylink": setStep(3);
        if (c.amount) setTimeout(() => window.dispatchEvent(new CustomEvent("deoshop:paylink", { detail: { amount: c.amount } })), 350);
        say(c.amount ? "Building PayPal payment link for $" + c.amount + " in the Money hub — draft only, verify in PayPal before shipping."
                     : "Money hub open in Step 3 — enter the amount to build a PayPal payment link."); break;
      case "buyer-match": { const it = items.find((i) => i.id === c.id); if (it) onOpen(it); say("Searching buyers for " + c.title + " from its metadata — who's looking, wholesale, marketplace."); } break;
      case "chat": say(c.reply); break;
      case "park": { const nextParked = [...parked, c.thought];
        setParked(nextParked);
        try { localStorage.setItem("deoshop-parked", JSON.stringify(nextParked)); } catch {}
        say("Parked: “" + c.thought + "” — " + nextParked.length + " parked. Say recall any time; back to Step " + step + "."); } break;
      case "recall": say(parked.length
        ? "Parked thoughts (" + parked.length + "): " + parked.join(" · ") + ". Next: tap Next or say where am I."
        : "Nothing parked yet. Say park <thought> and I will hold it."); break;
      case "search-ask": setStep(1);
        say("Search what? Type the product words after search — I will not guess a target."); break;
      case "sync-printful": try { const r = await api("/api/printful/sync-costs", { method: "POST" }); say(r.plain || r.badge); } catch (e) { say("Printful sync failed: " + e.message); } break;
      case "printful-cost": { const it = items.find((i) => i.id === c.id); if (it) onOpen(it); say("Printful cost for " + c.title + " — cost is the Printful.com price, sale price is keystoned, wholesale is cost + $5 negotiation room, and profit is retail minus cost. Paid orders are honored by Printful vendor fulfilment. Unknown cost stays unknown until token sync or Printful price recorded."); } break;
      case "wholesale-match": { const it = items.find((i) => i.id === c.id); if (it) onOpen(it); say("Wholesale & franchise workflow for " + c.title + " — high-probability channels, price tiers, pitch draft. Nothing sent."); } break;
      case "add-selected": setStep(3); say(await addSelected() ? "Added — see flip cart below." : "See cart message below."); break;
      case "select-all": setSelected(cat.shown.map((i) => i.id)); setStep(2);
        say(cat.shown.length + " shown items selected" + (cat.source ? " from " + cat.source : "") + "."); break;
      case "select-none": setSelected([]); say("Selection cleared."); break;
      case "select": setSelected((cur) => [...new Set([...cur, ...c.ids])]); setStep(2);
        say("Selected: " + c.titles.join(", ") + "."); break;
      case "filter-source": cat.setSource(c.source); setStep(1);
        say(c.source ? "Showing only " + c.source + " items." : "Showing all sources."); break;
      case "unknown-source": say("No source named “" + c.heard + "”. Sources: " + c.sources.join(", ") + "."); break;
      case "search": cat.setQuery(c.query); setStep(1); say("Searching products for “" + c.query + "”."); break;
      case "clear-filters": cat.setQuery(""); cat.setCategory(""); cat.setTag(""); cat.setSource(""); cat.setFreeOnly(false);
        say("Filters cleared — all sources, all products."); break;
      case "free-only": cat.setFreeOnly(true); setStep(1); say("Free only on."); break;
      case "prepare": try { await prepareFlip();
        say("Flip prepared — drafts in cart below, nothing sent."); } catch (e) { say("Prepare failed: " + e.message); } break;
      case "confirm": try { await api("/api/flip-cart/confirm", { method: "POST", body: JSON.stringify({ step: "confirm" }) });
        setCartKey((k) => k + 1); setStep(3); say("Confirmed — drafts still need your exact-text approval."); }
        catch (e) { say("Confirm failed: " + e.message); } break;
      case "open": { const it = items.find((i) => i.id === c.id); if (it) onOpen(it); say("Opened " + c.title + "."); } break;
      default: say("Honest none — I did not catch that, and I will not guess. Next step: " + CONCIERGE_HELP);
    }
    // Thread appends over time: fixed You/Concierge labels,
    // timestamped, earlier entries never change.
    setThread((cur) => appendThread(
      appendThread(cur, "You", text), "Concierge", lastMsg));
    // Timeline: heard -> understood -> worked -> next, lit per task.
    setTasks((cur) => [timelineTask(text, c.action, lastMsg, step), ...cur].slice(0, 6));
  };
  const voice = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { setCmdMsg("Voice is not available in this browser — type the command, same concierge."); return; }
    const rec = new SR(); rec.lang = "en-US";
    setCmdMsg("Listening… say a command, e.g. “add selected to flip cart”.");
    rec.onresult = (e) => { const t = e.results[0][0].transcript; setCmd(t); runCommand(t); };
    rec.onerror = () => setCmdMsg("Voice did not catch that — type the command instead.");
    rec.start();
  };
  if (!dash) return (
    <div><h2>Flip workflow</h2>
      <p className="concierge">{error
        ? "Your shop could not load: " + error + " — check the backend is running, then refresh this page."
        : "Loading your shop and your store products…"}</p>
    </div>);
  const c = dash.counts; const t = dash.totals;
  const head = (n, title, sub) => (
    <button className="btn step-head" aria-expanded={step === n}
      onClick={() => setStep(n)}>
      <b>Step {n}: {title}</b><span className="card-sub"> — {sub}</span>
      <span>{step === n ? " ▾" : " ▸ tap to open"}</span>
    </button>
  );
  return (
    <div>
      <h2>Flip workflow — one workflow, one active step</h2>
      <p className="muted">Only the active step is open; inactive steps stay minimized below. Tap a minimized step to open it.</p>
      {(() => {
        const prog = workflowProgress({ step, itemCount: dash.items.length,
                                        selectedCount: selected.length });
        const nxt = nextAction({ step, itemCount: dash.items.length,
                                 selectedCount: selected.length });
        const bak = backAction({ step });
        return (
          <section className="guide" aria-label="Guided flip progress">
            <div className="guide-head">
              <b>{prog.label}</b><span>{prog.pct}%</span>
            </div>
            <div className="guide-track" role="progressbar" aria-label="Flip progress"
              aria-valuemin={0} aria-valuemax={100} aria-valuenow={prog.pct}
              aria-valuetext={prog.label}>
              <span className="guide-fill" style={{ width: prog.pct + "%" }} />
            </div>
            <div className="guide-steps">
              {GUIDE_STEPS.map((g) => (
                <button key={g.n} type="button"
                  className={"guide-step" + (step === g.n ? " current" : "") + (prog.gates[g.n] ? " done" : "")}
                  aria-current={step === g.n ? "step" : undefined}
                  aria-label={"Step " + g.n + ": " + g.title + (prog.gates[g.n] ? " — done" : "")}
                  onClick={() => setStep(g.n)}>
                  <span className="guide-step-mark">{prog.gates[g.n] ? "✓" : g.n}</span>
                  <span>{g.title}</span>
                  <span className="card-sub">
                    {g.n === 1 ? dash.items.length + " items"
                      : g.n === 2 ? selected.length + " selected"
                      : "incl. wholesale"}
                  </span>
                </button>
              ))}
            </div>
            <p className="guide-plain" aria-live="polite">{prog.plain}</p>
            <div className="guide-actions">
              <button className="btn guide-back" disabled={bak.disabled}
                onClick={goBack}>{bak.label}</button>
              <button className="btn primary guide-next" disabled={nxt.disabled}
                onClick={goNext}>{nxt.label}</button>
              <button className="btn guide-more" aria-expanded={showMore}
                onClick={() => setShowMore(!showMore)}>
                {showMore ? "Simple view" : "More tools"}</button>
            </div>
          </section>
        );
      })()}
      <section className="workflow-search" aria-label="Concierge commands">
        <h3>🤝 Concierge — say it or type it</h3>
        <div className="row">
          <input value={cmd} onChange={(e) => setCmd(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") runCommand(cmd); }}
            placeholder="add selected to flip cart" aria-label="Concierge command" />
          <button className="btn primary" onClick={() => runCommand(cmd)}>Ask concierge</button>
          <button className="btn" onClick={voice} aria-label="Voice command">🎤 Voice</button>
        </div>
        {cmdMsg && <p className="concierge" aria-live="polite">{cmdMsg}</p>}
        {thread.length > 0 && (
          <ol className="concierge-thread" aria-label="Concierge thread" ref={threadRef}>
            {thread.map((e) => (
              <li key={e.id} className="thread-entry">
                <b>{e.label}</b>{" "}
                <time dateTime={e.at}>{new Date(e.at).toLocaleTimeString()}</time>
                <span> {e.text}</span>
              </li>
            ))}
          </ol>
        )}
        {tasks.length > 0 && (
          <ol className="concierge-timeline" aria-label="Concierge task timeline">
            {tasks.map((t, i) => (
              <li key={i} className="timeline-task">
                <span className="timeline-nodes">
                  {t.nodes.map((n) => (
                    <span key={n.node} className={"timeline-node" + (n.lit ? " lit" : "")}>{n.node}</span>
                  ))}
                </span>
                <span><b>{t.clone}</b>: “{t.text}” → {t.action} — {t.reply}</span>
              </li>
            ))}
          </ol>
        )}
      </section>
      <div className="stat-grid">
        <div className="stat"><b>{c.items}</b><span>Products</span></div>
        <div className="stat"><b>{c.free_items}</b><span>Free to get</span></div>
        <div className="stat"><b>{money(t.likely_profit)}</b><span>Likely profit</span></div>
        <div className="stat"><b>{money(t.buy_in_total)}</b><span>Money in</span></div>
      </div>
      <section className={"workflow-search step-page " + (step === 1 ? "step-active" : "step-minimized")} aria-label="Step 1 find items">
        {head(1, "Find items", "autoload menu: Google, your store, free sources")}
        {step === 1 && (<div>
          <ItemSourceSearch onOpen={onOpen} items={dash.items} />
          <ProductLoader count={dash.items.length} onLoaded={onLoaded} />
          <FlipBuyingResources />
          <ShippingContainers />
          <GovAuctions />
          <h3>Your products — tap one, then Step 2 finds its buyers</h3>
          {dash.items.length === 0 ? (
            <p className="concierge">No products yet — your store is loading above.
              If this stays empty, tap “Load my store products” or type a product
              in the search box and tap “Search &amp; add products”. No form needed.</p>
          ) : (<>
            <CatalogBar cat={cat} total={dash.items.length} />
            <ProductGrid cat={cat} onOpen={onOpen} />
          </>)}
          <button className="btn primary" onClick={() => setStep(2)}>
            Done finding — go to Step 2: Select items →</button>
          {showMore && (<div>
          <h3>More ways to find items</h3>
          <SourceMenu onLoaded={onLoaded} />
          <StainlessAutoload onLoaded={onLoaded} />
          <ResaleStart />
          <DeliverableFind onOpen={onOpen} onChanged={onLoaded} />
          <WorkflowSearch onOpen={onOpen} onAdd={onAdd} />
          </div>)}
        </div>)}
      </section>
      <section className={"workflow-search step-page " + (step === 2 ? "step-active" : "step-minimized")} aria-label="Step 2 select items">
        {head(2, "Select items", selected.length + " selected — tick what you want to flip")}
        {step === 2 && (<div>
          <CatalogBar cat={cat} total={dash.items.length} />
          <div className="row">
            <button className="btn" onClick={() => setSelected(cat.shown.map((i) => i.id))}>Select all</button>
            <button className="btn" onClick={() => setSelected([])}>Select none</button>
            <b>{selected.length} selected</b>
            <span className="muted">Showing {cat.shown.length} of {dash.items.length}
              {cat.source ? " from " + cat.source : " from all sources"}</span>
          </div>
          <ul className="sales">
            {cat.shown.map((it) => (
              <li key={it.id}>
                <label className="flip-toggle">
                  <input type="checkbox" checked={selected.includes(it.id)}
                    aria-label={"Select " + it.title}
                    onChange={() => toggleSel(it.id)} />
                  <span><button type="button" className="btn" onClick={() => onOpen(it)}>{it.title} — find buyers</button> — likely keep {money(it.likely_profit)}
                    {" · Source: " + sourceOf(it)}
                    {it.meta?.source_system === "stainlessdeoism" ? " · YOUR STORE" : ""}</span>
                </label>
              </li>
            ))}
          </ul>
          {cat.shown.length === 0 && <p className="muted">No items from this source/filter — tap All sources above.</p>}
          <button className="btn primary" disabled={selected.length === 0}
            onClick={findBuyers}>
            {selected.length === 0 ? "Tick at least one item first"
              : "Find buyers for " + selected.length + " selected →"}</button>
          <button className="btn" onClick={() => setStep(1)}>← Back to Step 1: Find items</button>
        </div>)}
      </section>
      <section className={"workflow-search step-page " + (step === 3 ? "step-active" : "step-minimized")} aria-label="Step 3 find buyers">
        {head(3, "Find buyers", "for your selected items — retail, wholesale, bulk, merchants")}
        {step === 3 && (<div>
          <p className="concierge">{selected.length} selected item{selected.length === 1 ? "" : "s"} carried through: {dash.items.filter((i) => selected.includes(i.id)).map((i) => i.title).join(", ") || "none yet — go back to Step 2 and tick items"}</p>
          {selected.length > 0 && (
            <button className="btn primary" onClick={() => addSelected()}>Add selected to flip cart</button>
          )}
          {selMsg && <p className="muted">{selMsg}</p>}
          <p className="muted">Pick a product in Step 1, add it to the flip cart,
            and DeoShop finds people looking to purchase it — retail buyers,
            wholesale and bulk purchasers, and merchants looking for products.
            Outreach is drafted for you and never sent without your approval.</p>
          <MoneyHub />
          <FlipCart onOpen={onOpen} refreshKey={cartKey} />
          {showMore && <SalepointsTab />}
          <button className="btn" onClick={() => setStep(2)}>← Back to Step 2: Select items</button>
        </div>)}
      </section>
    </div>
  );
}

function RetailDashboard({ dash, onOpen, onAdd, onLoaded }) {
  const cat = useCatalog(dash ? dash.items : []);
  if (!dash) return <p className="muted">Loading your shop…</p>;
  const c = dash.counts;
  const t = dash.totals;
  return (
    <div>
      <ResaleStart />
      <StainlessAutoload onLoaded={onLoaded} />
      <WorkflowSearch onOpen={onOpen} onAdd={onAdd} />
      <h2>Your shop</h2>
      <p className="concierge">🤝 {dash.rule}</p>
      <div className="stat-grid">
        <div className="stat"><b>{c.items}</b><span>Products</span></div>
        <div className="stat"><b>{c.free_items}</b><span>Free to get</span></div>
        <div className="stat"><b>{money(t.likely_profit)}</b><span>Likely profit</span></div>
        <div className="stat"><b>{money(t.buy_in_total)}</b><span>Money in</span></div>
      </div>
      <p className="muted">
        1. Find a free or cheap product. 2. Price it just below what it sold for before.
        3. Find a buyer who pays more and keep the difference. Profit if everything sells is {money(t.profit_potential)}, if everything sells, weighted by each product's chance.
        Tap a product for its numbers, typical buyer, and buyers ranked by what you keep.
      </p>
      {c.demo_items > 0 && (
        <p className="muted">{c.demo_items} DEMO products shown so you can see the math — add your own finds and delete the demos.</p>
      )}
      <CatalogBar cat={cat} total={dash.items.length} />
      <ProductGrid cat={cat} onOpen={onOpen} />
      {dash.items.length === 0 && (
        <div>
          <p className="muted">No products yet. Add your first find — free is best.</p>
          <button className="btn primary" onClick={onAdd}>Add a product</button>
        </div>
      )}
    </div>
  );
}

const EMPTY_ITEM = {
  title: "", category: "", condition: "", location: "", source: "",
  buy_in: "", requested_price: "", market_max: "",
  estimated_days_to_return: "", photo_url: "", notes: "", description: "", tags: "",
};

function AddProduct({ onSaved, onFind }) {
  const [draft, setDraft] = useState(EMPTY_ITEM);
  const [msg, setMsg] = useState("");
  const set = (k, v) => setDraft({ ...draft, [k]: v });
  const num = (v) => (v === "" ? null : Number(v));
  const save = async () => {
    if (!draft.title.trim()) { setMsg("Type what the product is first."); return; }
    try {
      await api("/api/items", {
        method: "POST",
        body: JSON.stringify({
          title: draft.title.trim(),
          category: draft.category,
          condition: draft.condition,
          location: draft.location,
          source: draft.source,
          buy_in: num(draft.buy_in) ?? 0,
          requested_price: num(draft.requested_price),
          market_max: num(draft.market_max),
          estimated_days_to_return: num(draft.estimated_days_to_return),
          photos: draft.photo_url.trim() ? [draft.photo_url.trim()] : [],
          notes: draft.notes,
          description: draft.description,
          tags: draft.tags.split(",").map((t) => t.trim().replace(/^#/, "")).filter(Boolean),
        }),
      });
      setDraft(EMPTY_ITEM);
      setMsg("Saved — see it on Your shop, ranked by the Hustle Concierge.");
      onSaved();
    } catch (e) {
      setMsg("Could not save: " + e.message);
    }
  };
  const field = (label, key, hint) => (
    <label>{label}{hint ? <span className="muted"> — {hint}</span> : null}
      <input type="number" inputMode="decimal" value={draft[key]} onChange={(e) => set(key, e.target.value)} />
    </label>
  );
  return (
    <div>
      <h2>Add a product by hand</h2>
      <p className="concierge">Most products should come from search, not this form.
        On the home tab, “Get products” searches live and loads your store
        automatically. Use this form only for a product you already found.</p>
      {onFind && <button className="btn primary" onClick={onFind}>← Search &amp; load products instead</button>}
      <p className="muted">Free or cheap in, sold for more. The shop works out the profit for you.</p>
      <label>What is it?<input value={draft.title} onChange={(e) => set("title", e.target.value)} placeholder="Wooden bookshelf" /></label>
      <label>Category<input value={draft.category} onChange={(e) => set("category", e.target.value)} placeholder="Furniture" /></label>
      <label>Condition<input value={draft.condition} onChange={(e) => set("condition", e.target.value)} placeholder="Good, one scuff" /></label>
      <label>Where is it?<input value={draft.location} onChange={(e) => set("location", e.target.value)} placeholder="Queens, NY" /></label>
      <label>Found on<input value={draft.source} onChange={(e) => set("source", e.target.value)} placeholder="Craigslist free section" /></label>
      {field("You pay to get it ($)", "buy_in", "0 if it is free — free is optimum")}
      {field("Price you want ($)", "requested_price")}
      {field("Most it sold for before ($)", "market_max", "from sold listings, not asking prices")}
      {field("Days until the money is back", "estimated_days_to_return")}
      <label>Photo link<input value={draft.photo_url} onChange={(e) => set("photo_url", e.target.value)} placeholder="https://…" /></label>
      <label>Description<input value={draft.description} onChange={(e) => set("description", e.target.value)} placeholder="What a buyer should know" /></label>
      <label>Tags (comma separated)<input value={draft.tags} onChange={(e) => set("tags", e.target.value)} placeholder="wood, free, pickup" /></label>
      <label>Notes<input value={draft.notes} onChange={(e) => set("notes", e.target.value)} /></label>
      <button className="btn primary" onClick={save}>Save product</button>
      {msg && <p className="muted">{msg}</p>}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("home");
  const [items, setItems] = useState([]);
  const [hustle, setHustle] = useState(null);
  const [config, setConfig] = useState(null);
  const [open, setOpen] = useState(null);
  const [dash, setDash] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");

  const refresh = async () => {
    try {
      setHealth(await api("/api/health"));
      setDash(await api("/api/dashboard"));
      setItems(await api("/api/items"));
      setHustle(await api("/api/hustle"));
      setConfig(await api("/api/config"));
      setError("");
    } catch (e) {
      setError("Backend not answering: " + e.message);
    }
  };
  useEffect(() => { refresh(); }, []);
  // Deep links: ?tab=find, ?item=<id> opens that product.
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const qt=q.get("tab"); if (qt) setTab(["find","salepoints"].includes(qt)?"home":qt);
    const iid = q.get("item");
    if (iid && dash) {
      const found = dash.items.find((x) => x.id === iid);
      if (found) setOpen(found);
    }
  }, [dash]);

  const findCat = useCatalog(items);
  const hustleCat = useCatalog(hustle ? hustle.items : []);
  const openItem = (item) => setOpen(item);
  const closeAndRefresh = async () => { setOpen(null); await refresh(); };
  const go = (next) => { setTab(next); setOpen(null); };

  return (
    <div className="app">
      <header>
        <h1>DeoShop</h1>
        <p className="tagline">Retail online products — find it free or cheap, sell it for more, keep the profit.</p>
        {health && <p className="muted">Backend: {health.app} {health.version}</p>}
        {error && <p className="error">{error}</p>}
      </header>
      <nav className="tabs">
        <button className={tab === "home" ? "active" : ""} onClick={() => go("home")}>1 Find items → 2 Find buyers</button>
        <button className={tab === "products" ? "active" : ""} onClick={() => go("products")}>🛍️ Your products</button>
        <button className={tab === "add" ? "active" : ""} onClick={() => go("add")}>➕ Add</button>
        <button className={tab === "hustle" ? "active" : ""} onClick={() => go("hustle")}>Hustle ranking</button>
        <button className={tab === "config" ? "active" : ""} onClick={() => go("config")}>Config</button>
      </nav>
      <main>
        {open ? (
          <ItemDetail item={open} config={config} onBack={() => setOpen(null)} onChanged={closeAndRefresh} />
        ) : tab === "home" ? (
          <WorkflowHome dash={dash} error={error} onOpen={openItem} onAdd={() => go("add")} onLoaded={refresh} />
        ) : tab === "products" ? (
          <RetailDashboard dash={dash} onOpen={openItem} onAdd={() => go("add")} onLoaded={refresh} />
        ) : tab === "add" ? (
          <AddProduct onSaved={refresh} onFind={() => go("home")} />
        ) : tab === "config" ? (
          <ConfigView config={config} onSaved={refresh} />
        ) : tab === "hustle" ? (
          <div>
            <h2>Hustle Concierge</h2>
            <p className="muted">{hustle?.rule}</p>
            <CatalogBar cat={hustleCat} total={hustle ? hustle.items.length : 0} />
            <ProductGrid cat={hustleCat} onOpen={openItem} />
          </div>
        ) : (
          <div>
            <DeliverableFind onOpen={openItem} onChanged={refresh} />
            <h2>Find — products</h2>
            <p className="muted">Search, sort and filter by category, title, description, meta and tags. Demo products are labelled — replace them with your own finds.</p>
            <CatalogBar cat={findCat} total={items.length} />
            <ProductGrid cat={findCat} onOpen={openItem} />
            {items.length === 0 && <p className="muted">No products yet. Add your first find in the Add tab.</p>}
          </div>
        )}
      </main>
    </div>
  );
}
