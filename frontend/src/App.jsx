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
            <span>Buy in <b>{money(item.buy_in)}</b></span>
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
      </span>
    </button>
  );
}

function ItemDetail({ item, config, onBack, onChanged }) {
  const [sales, setSales] = useState(null);
  const [buyers, setBuyers] = useState([]);
  const [finding, setFinding] = useState("");
  const [negotiated, setNegotiated] = useState(item.negotiated_price ?? "");

  useEffect(() => {
    api(`/api/items/${item.id}/sales`).then(setSales).catch(() => setSales(null));
    api(`/api/items/${item.id}/buyers`).then(setBuyers).catch(() => setBuyers([]));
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
      </dl>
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
      {buyers.length > 0 && (
        <ul>
          {buyers.map((b) => (
            <li key={b.id}><b>{b.name}</b> — {b.contact} ({b.source})</li>
          ))}
        </ul>
      )}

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
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("find");
  const [items, setItems] = useState([]);
  const [hustle, setHustle] = useState(null);
  const [config, setConfig] = useState(null);
  const [open, setOpen] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");

  const refresh = async () => {
    try {
      setHealth(await api("/api/health"));
      setItems(await api("/api/items"));
      setHustle(await api("/api/hustle"));
      setConfig(await api("/api/config"));
      setError("");
    } catch (e) {
      setError("Backend not answering: " + e.message);
    }
  };
  useEffect(() => { refresh(); }, []);

  const openItem = (item) => setOpen(item);
  const closeAndRefresh = async () => { setOpen(null); await refresh(); };

  return (
    <div className="app">
      <header>
        <h1>DeoShop</h1>
        <p className="tagline">ConciergeShopper + Hustle Concierge — free first, profit priority.</p>
        {health && <p className="muted">Backend: {health.app} {health.version}</p>}
        {error && <p className="error">{error}</p>}
      </header>
      <nav className="tabs">
        <button className={tab === "find" ? "active" : ""} onClick={() => { setTab("find"); setOpen(null); }}>Find</button>
        <button className={tab === "hustle" ? "active" : ""} onClick={() => { setTab("hustle"); setOpen(null); }}>Hustle</button>
        <button className={tab === "config" ? "active" : ""} onClick={() => { setTab("config"); setOpen(null); }}>Config</button>
      </nav>
      <main>
        {open ? (
          <ItemDetail item={open} config={config} onBack={() => setOpen(null)} onChanged={closeAndRefresh} />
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
            <h2>Find — items</h2>
            <p className="muted">Free items first, then highest profit. Demo items are labelled — replace them with your own finds.</p>
            <div className="cards">
              {items.map((it) => <ItemCard key={it.id} item={it} onOpen={openItem} />)}
            </div>
            {items.length === 0 && <p className="muted">No items yet. Add your first find.</p>}
          </div>
        )}
      </main>
    </div>
  );
}
