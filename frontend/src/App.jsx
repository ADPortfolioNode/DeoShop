import React, { useEffect, useState } from "react";

const money = (n) =>
  n === null || n === undefined ? "—" : "$" + Number(n).toFixed(2);
const GATE_LABEL = {
  free: "FREE — optimum",
  consider: "Consider — profit over $1,000 on under $100 in",
  "needs free or higher profit": "Needs free or higher profit — don't spend on this as it stands",
  review: "Review — buy-in is $100 or more, human decides",
  "needs pricing": "Needs pricing — add a requested price or sold comps",
};

async function api(path, opts) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...(opts || {}),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function ItemCard({ item, onOpen }) {
  return (
    <button className="card" onClick={() => onOpen(item)}>
      {item.photos && item.photos.length > 0 && (
        <img className="card-thumb" src={item.photos[0]} alt="" />
      )}
      <span className="card-body">
        <span className="card-top">
          <span className="card-title">{item.title}</span>
          {item.seed && <span className="demo-tag">DEMO DATA</span>}
        </span>
        <span className="card-sub">
          {item.source || "—"} · {item.location || "—"} · {item.condition || "—"}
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
          <span className="card-sub">{item.rating} — {item.probability_pct}% chance · likely profit {money(item.likely_profit)}</span>
        )}
      </span>
    </button>
  );
}

function ItemDetail({ item, config, onBack, onChanged }) {
  const [sales, setSales] = useState(null);
  const [buyers, setBuyers] = useState(null);
  const [buyerDraft, setBuyerDraft] = useState({ name: "", contact: "", max_price: "", wants: "", location: "" });
  const [finding, setFinding] = useState("");
  const [trendMsg, setTrendMsg] = useState("");
  const [negotiated, setNegotiated] = useState(item.negotiated_price ?? "");

  useEffect(() => {
    api(`/api/items/${item.id}/sales`).then(setSales).catch(() => setSales(null));
    api(`/api/items/${item.id}/buyers`).then(setBuyers).catch(() => setBuyers(null));
  }, [item.id]);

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
      <button className="btn" onClick={onBack}>← Back to list</button>
      <h2>{item.title}</h2>
      {item.seed && <p className="demo-tag">DEMO DATA — not a real listing. Replace with your own finds.</p>}
      {item.photos && item.photos.length > 0 ? (
        <div className="photos">
          {item.photos.map((p, i) => (
            <img key={i} src={p} alt={item.title + " photo " + (i + 1)} />
          ))}
        </div>
      ) : (
        <p className="muted">No photos yet — add photo URLs when you list the item.</p>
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

      <h3>Find buyers</h3>
      <button className="btn primary" onClick={findBuyers}>Find buyers for this item</button>
      {finding && <p className="muted">{finding}</p>}
      <p className="muted">V1 records the buyer search. Live buyer wiring is V2 — no marketplace API is called yet.</p>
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
      <h4>Add a buyer</h4>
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
    const res = await fetch(path, {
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

function RetailDashboard({ dash, onOpen, onAdd }) {
  if (!dash) return <p className="muted">Loading your shop…</p>;
  const c = dash.counts;
  const t = dash.totals;
  return (
    <div>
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
      <div className="cards">
        {dash.items.map((it) => <ItemCard key={it.id} item={it} onOpen={onOpen} />)}
      </div>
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
  estimated_days_to_return: "", photo_url: "", notes: "",
};

function AddProduct({ onSaved }) {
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
      <h2>Add a product</h2>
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
    if (q.get("tab")) setTab(q.get("tab"));
    const iid = q.get("item");
    if (iid && dash) {
      const found = dash.items.find((x) => x.id === iid);
      if (found) setOpen(found);
    }
  }, [dash]);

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
        <button className={tab === "home" ? "active" : ""} onClick={() => go("home")}>🛍️ Your shop</button>
        <button className={tab === "find" ? "active" : ""} onClick={() => go("find")}>Find</button>
        <button className={tab === "add" ? "active" : ""} onClick={() => go("add")}>➕ Add</button>
        <button className={tab === "hustle" ? "active" : ""} onClick={() => go("hustle")}>Hustle</button>
        <button className={tab === "config" ? "active" : ""} onClick={() => go("config")}>Config</button>
      </nav>
      <main>
        {open ? (
          <ItemDetail item={open} config={config} onBack={() => setOpen(null)} onChanged={closeAndRefresh} />
        ) : tab === "home" ? (
          <RetailDashboard dash={dash} onOpen={openItem} onAdd={() => go("add")} />
        ) : tab === "add" ? (
          <AddProduct onSaved={refresh} />
        ) : tab === "config" ? (
          <ConfigView config={config} onSaved={refresh} />
        ) : tab === "hustle" ? (
          <div>
            <h2>Hustle Concierge</h2>
            <p className="muted">{hustle?.rule}</p>
            <div className="cards">
              {hustle && hustle.items.map((it) => <ItemCard key={it.id} item={it} onOpen={openItem} />)}
            </div>
          </div>
        ) : (
          <div>
            <h2>Find — products</h2>
            <p className="muted">Free products first, then highest profit. Demo products are labelled — replace them with your own finds.</p>
            <div className="cards">
              {items.map((it) => <ItemCard key={it.id} item={it} onOpen={openItem} />)}
            </div>
            {items.length === 0 && <p className="muted">No products yet. Add your first find in the Add tab.</p>}
          </div>
        )}
      </main>
    </div>
  );
}
