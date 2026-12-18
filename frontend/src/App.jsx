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


/* --- Flip property dashboard (2026-12-18) ---
   Start with the purchase price. Find buyers who pay more than
   all-in cost. Keep the difference. Plain words, big numbers. */

const bigMoney = (n) =>
  n === null || n === undefined ? "—" : "$" + Math.round(Number(n)).toLocaleString();
const pct = (n) => (n === null || n === undefined ? "—" : (n * 100).toFixed(1) + "%");

function FlipCard({ prop, onOpen }) {
  const f = prop.flip;
  const r = prop.rental;
  return (
    <button className="card flip-card" onClick={() => onOpen(prop)}>
      <span className="card-body">
        <span className="card-top">
          <span className="card-title">🏠 {prop.address}</span>
          {prop.seed && <span className="demo-tag">SAMPLE</span>}
        </span>
        <span className="card-sub">
          {prop.kind === "rental" ? "Rental" : prop.kind === "both" ? "Flip or rent" : "Flip"}
          {prop.area ? " · " + prop.area : ""}
        </span>
        <span className="flip-steps">
          <span>1. Pay <b>{bigMoney(f.purchase_price)}</b></span>
          <span>2. All-in <b>{bigMoney(f.all_in_cost)}</b></span>
          <span>3. Buyer pays <b>{bigMoney(f.target_buyer_price)}</b></span>
        </span>
        <span className="card-hero">
          <span className="card-amounts">
            <span>Return {pct(f.roi)} in {f.hold_months} mo</span>
            {r.cash_left_monthly !== null && (
              <span>Rent leaves <b>{bigMoney(r.cash_left_monthly)}/mo</b></span>
            )}
          </span>
          <span className={"card-profit" + (f.difference_kept > 0 ? " good" : "")}>
            {bigMoney(f.difference_kept)}
            <span className="card-profit-label">You keep</span>
          </span>
        </span>
        <span className="card-foot">
          <span className="card-sub">{f.verdict}</span>
          <span className="gate">Tap for buyers →</span>
        </span>
      </span>
    </button>
  );
}

function PropertyDetail({ prop, onBack, onChanged }) {
  const [match, setMatch] = useState(null);
  const [lookup, setLookup] = useState(null);
  const [busy, setBusy] = useState("");
  const f = prop.flip;
  const r = prop.rental;
  useEffect(() => {
    api(`/api/properties/${prop.id}/buyers`).then(setMatch).catch(() => setMatch(null));
  }, [prop.id]);

  const runLookup = async () => {
    setBusy("Checking free public records…");
    try {
      setLookup(await api("/api/flip/lookup", {
        method: "POST",
        body: JSON.stringify({ address: prop.address.replace(/^SAMPLE — /, "") }),
      }));
      setBusy("");
    } catch (e) {
      setBusy("Lookup failed: " + e.message);
    }
  };

  return (
    <div className="detail-card">
      <button className="btn" onClick={onBack}>← Back to dashboard</button>
      <h2>🏠 {prop.address}</h2>
      {prop.seed && <p className="demo-tag">SAMPLE property — not a real listing. Add your own to replace it.</p>}
      <p className="concierge">🤝 {prop.concierge_line}</p>

      <h3>The flip math</h3>
      <dl className="meta">
        <div><dt>1. Purchase price</dt><dd><b>{bigMoney(f.purchase_price)}</b></dd></div>
        <div><dt>Closing costs to buy</dt><dd>{bigMoney(f.closing_costs_buy)}</dd></div>
        <div><dt>Repairs</dt><dd>{bigMoney(f.repairs)}</dd></div>
        <div><dt>Holding costs ({f.hold_months} months)</dt><dd>{bigMoney(f.carrying_total)}</dd></div>
        <div><dt>Cash in</dt><dd>{bigMoney(f.cash_in)}</dd></div>
        <div><dt>Selling fees ({pct(f.sell_fee_rate)})</dt><dd>{bigMoney(f.sell_fees)}</dd></div>
        <div><dt>All-in cost</dt><dd><b>{bigMoney(f.all_in_cost)}</b></dd></div>
        <div><dt>Buyer pays</dt><dd><b>{bigMoney(f.target_buyer_price)}</b></dd></div>
        <div><dt>You keep the difference</dt><dd><b className="good">{bigMoney(f.difference_kept)}</b></dd></div>
        <div><dt>Return on cash in</dt><dd>{pct(f.roi)} in {f.hold_months} months ({pct(f.roi_annualised)} a year)</dd></div>
        <div><dt>Lowest buyer price that breaks even</dt><dd>{bigMoney(f.break_even_buyer_price)}</dd></div>
        <div><dt>Most you can pay and still keep {bigMoney(f.target_profit)}</dt><dd>{bigMoney(f.max_purchase_for_target)}</dd></div>
        <div><dt>Verdict</dt><dd>{f.verdict}</dd></div>
      </dl>

      <h3>If you rent it instead</h3>
      {r.monthly_rent === null ? (
        <p className="muted">No rent number yet — add one to see the rental angle.</p>
      ) : (
        <dl className="meta">
          <div><dt>Rent in</dt><dd>{bigMoney(r.monthly_rent)}/mo</dd></div>
          <div><dt>Costs out</dt><dd>{bigMoney(r.monthly_expenses)}/mo</dd></div>
          <div><dt>Cash left</dt><dd><b className="good">{bigMoney(r.cash_left_monthly)}/mo</b> ({bigMoney(r.cash_left_yearly)}/yr)</dd></div>
          <div><dt>Yearly return on cash in</dt><dd>{pct(r.yield_on_cash_in)}</dd></div>
          <div><dt>Verdict</dt><dd>{r.verdict}</dd></div>
        </dl>
      )}

      <h3>Buyers who will pay more</h3>
      <p className="muted">
        Break-even buyer price is {bigMoney(match?.break_even_buyer_price)}. Anyone above
        it pays more than all-in — you keep the difference.
      </p>
      {match === null ? <p className="muted">Loading buyers…</p> : (
        <div className="cards">
          {match.buyers.map((b) => (
            <div className="buyer-card" key={b.id}>
              <div className="card-top">
                <b>👤 {b.name}</b>
                {b.seed && <span className="demo-tag">SAMPLE</span>}
              </div>
              <p className="card-sub">{b.kind || "buyer"}{b.areas?.length ? " · " + b.areas.join(", ") : " · any area"}</p>
              <p>Top price <b>{bigMoney(b.max_price)}</b> → you keep{" "}
                <b className={b.spread_if_top_price > 0 ? "good" : "error"}>{bigMoney(b.spread_if_top_price)}</b>
              </p>
              <p className="card-sub">{b.match_label}. {b.proof}</p>
            </div>
          ))}
          {match.buyers.length === 0 && <p className="muted">No buyers recorded yet. Add real buyers in the Buyers tab.</p>}
        </div>
      )}
      <p className="muted">{match?.note}</p>

      <h3>Free public records check</h3>
      <button className="btn primary" onClick={runLookup}>Check this address (free)</button>
      {busy && <p className="muted">{busy}</p>}
      {lookup && (
        <div>
          {Object.entries(lookup.sources).map(([name, s]) => (
            <p key={name} className="card-sub">
              <b>{name.replaceAll("_", " ")}</b>: {s.status}
              {s.display_name ? " — " + s.display_name : ""}
              {s.matched_address ? " — " + s.matched_address : ""}
              {s.rows?.length ? " — " + s.rows.map((x) => `${x.address} (${x.borough}), built ${x.yearbuilt || "?"}, assessed ${bigMoney(x.assesstot)}`).join("; ") : ""}
              {s.error ? " — " + s.error : ""}
            </p>
          ))}
          <p className="muted">{lookup.note}</p>
        </div>
      )}
      {prop.notes && <p className="muted">{prop.notes}</p>}
    </div>
  );
}

const EMPTY_PROP = {
  address: "", area: "", kind: "flip", purchase_price: "", closing_costs_buy: "",
  repairs: "", carrying_monthly: "", hold_months: 6, target_buyer_price: "",
  monthly_rent: "", monthly_expenses: "", target_profit: 50000,
};

function AddProperty({ onSaved }) {
  const [draft, setDraft] = useState(EMPTY_PROP);
  const [preview, setPreview] = useState(null);
  const [msg, setMsg] = useState("");
  const set = (k, v) => setDraft({ ...draft, [k]: v });
  const payload = () => {
    const out = { ...draft };
    for (const k of ["purchase_price", "closing_costs_buy", "repairs", "carrying_monthly",
      "hold_months", "target_buyer_price", "monthly_rent", "monthly_expenses", "target_profit"]) {
      out[k] = draft[k] === "" ? null : Number(draft[k]);
    }
    out.purchase_price = out.purchase_price ?? 0;
    return out;
  };
  const calc = async () => {
    try { setPreview(await api("/api/flip/calc", { method: "POST", body: JSON.stringify(payload()) })); }
    catch (e) { setMsg("Check the numbers: " + e.message); }
  };
  const save = async () => {
    if (!draft.address.trim()) { setMsg("Type the address first."); return; }
    await api("/api/properties", { method: "POST", body: JSON.stringify(payload()) });
    setDraft(EMPTY_PROP); setPreview(null); setMsg("Saved to the dashboard.");
    onSaved();
  };
  const field = (label, key, hint) => (
    <label>{label}{hint ? <span className="muted"> — {hint}</span> : null}
      <input type="number" inputMode="decimal" value={draft[key]} onChange={(e) => set(key, e.target.value)} />
    </label>
  );
  return (
    <div>
      <h2>Add a property</h2>
      <p className="muted">Start with the purchase price. Then what a buyer will pay. The difference is yours.</p>
      <label>Address<input value={draft.address} onChange={(e) => set("address", e.target.value)} placeholder="123 Example St, Hollis, NY" /></label>
      <label>Area<input value={draft.area} onChange={(e) => set("area", e.target.value)} placeholder="Hollis" /></label>
      <label>Plan
        <select value={draft.kind} onChange={(e) => set("kind", e.target.value)}>
          <option value="flip">Flip it</option>
          <option value="rental">Rent it</option>
          <option value="both">Flip or rent</option>
        </select>
      </label>
      {field("1. Purchase price ($)", "purchase_price", "what you pay")}
      {field("Closing costs to buy ($)", "closing_costs_buy")}
      {field("Repairs ($)", "repairs")}
      {field("Holding costs per month ($)", "carrying_monthly", "tax, insurance, utilities")}
      {field("Months until sold", "hold_months")}
      {field("2. Buyer will pay ($)", "target_buyer_price", "find buyers above all-in")}
      {field("Or rent it for ($/month)", "monthly_rent")}
      {field("Rental costs ($/month)", "monthly_expenses")}
      {field("Profit you want to keep ($)", "target_profit")}
      <div className="row">
        <button className="btn" onClick={calc}>Show me the math</button>
        <button className="btn primary" onClick={save}>Save property</button>
      </div>
      {msg && <p className="muted">{msg}</p>}
      {preview && (
        <div className="buyer-card">
          <p className="concierge">🤝 {preview.concierge_line}</p>
          <p>All-in <b>{bigMoney(preview.flip.all_in_cost)}</b> · You keep{" "}
            <b className="good">{bigMoney(preview.flip.difference_kept)}</b> ·{" "}
            {preview.flip.verdict}</p>
          <p className="card-sub">Break-even buyer price {bigMoney(preview.flip.break_even_buyer_price)} ·
            most you can pay and still keep {bigMoney(preview.flip.target_profit)}: {bigMoney(preview.flip.max_purchase_for_target)}</p>
        </div>
      )}
    </div>
  );
}

function BuyersView({ buyers, onChanged }) {
  const [draft, setDraft] = useState({ name: "", contact: "", max_price: "", areas: "", kind: "", proof: "" });
  const set = (k, v) => setDraft({ ...draft, [k]: v });
  const save = async () => {
    if (!draft.name.trim()) return;
    await api("/api/property-buyers", {
      method: "POST",
      body: JSON.stringify({
        ...draft,
        max_price: draft.max_price === "" ? null : Number(draft.max_price),
        areas: draft.areas.split(",").map((a) => a.trim()).filter(Boolean),
      }),
    });
    setDraft({ name: "", contact: "", max_price: "", areas: "", kind: "", proof: "" });
    onChanged();
  };
  return (
    <div>
      <h2>Buyers</h2>
      <p className="muted">Real buyers you found, with the top price each will pay. The dashboard matches them to every property — anyone above break-even pays more, and you keep the difference.</p>
      <div className="cards">
        {buyers.map((b) => (
          <div className="buyer-card" key={b.id}>
            <div className="card-top"><b>👤 {b.name}</b>{b.seed && <span className="demo-tag">SAMPLE</span>}</div>
            <p className="card-sub">{b.kind || "buyer"} · {b.areas?.length ? b.areas.join(", ") : "any area"} · {b.contact}</p>
            <p>Top price <b>{bigMoney(b.max_price)}</b></p>
            <p className="card-sub">{b.proof}</p>
          </div>
        ))}
        {buyers.length === 0 && <p className="muted">No buyers yet — add your first below.</p>}
      </div>
      <h3>Add a buyer</h3>
      <label>Name<input value={draft.name} onChange={(e) => set("name", e.target.value)} /></label>
      <label>Contact<input value={draft.contact} onChange={(e) => set("contact", e.target.value)} /></label>
      <label>Top price they will pay ($)<input type="number" inputMode="decimal" value={draft.max_price} onChange={(e) => set("max_price", e.target.value)} /></label>
      <label>Areas they want (comma separated)<input value={draft.areas} onChange={(e) => set("areas", e.target.value)} placeholder="Hollis, Jamaica" /></label>
      <label>Kind of buyer<input value={draft.kind} onChange={(e) => set("kind", e.target.value)} placeholder="cash investor, landlord, home buyer" /></label>
      <label>Proof of money<input value={draft.proof} onChange={(e) => set("proof", e.target.value)} placeholder="proof of funds / pre-approval" /></label>
      <button className="btn primary" onClick={save}>Save buyer</button>
    </div>
  );
}

function FlipDashboard({ dash, apis, onOpen }) {
  if (!dash) return <p className="muted">Loading dashboard…</p>;
  const c = dash.counts;
  const t = dash.totals;
  return (
    <div>
      <h2>Flip dashboard</h2>
      <p className="concierge">🤝 {dash.rule}</p>
      <div className="stat-grid">
        <div className="stat"><b>{c.properties}</b><span>Properties</span></div>
        <div className="stat"><b>{c.buyers}</b><span>Buyers</span></div>
        <div className="stat"><b>{bigMoney(t.difference_kept_all)}</b><span>Total you keep</span></div>
        <div className="stat"><b>{bigMoney(t.rent_cash_left_monthly_all)}/mo</b><span>Rent cash left</span></div>
      </div>
      {c.sample_properties > 0 && (
        <p className="muted">{c.sample_properties} SAMPLE properties shown so you can see the math — add your own and delete the samples.</p>
      )}
      <div className="cards">
        {dash.properties.map((p) => <FlipCard key={p.id} prop={p} onOpen={onOpen} />)}
      </div>
      {dash.properties.length === 0 && <p className="muted">No properties yet. Add your first in the Add tab — start with the purchase price.</p>}
      <h3>Free data sources</h3>
      <div className="cards">
        {(apis?.apis || []).map((a) => (
          <div className="buyer-card" key={a.name}>
            <div className="card-top"><b>{a.ready ? "✅" : "🔑"} {a.name}</b></div>
            <p className="card-sub">{a.gives}</p>
            <p className="card-sub">{a.cost} · {a.limit}</p>
            <p className={a.ready ? "good" : "muted"}>{a.status}</p>
          </div>
        ))}
      </div>
      <p className="muted">{apis?.note}</p>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("flip");
  const [items, setItems] = useState([]);
  const [hustle, setHustle] = useState(null);
  const [config, setConfig] = useState(null);
  const [open, setOpen] = useState(null);
  const [dash, setDash] = useState(null);
  const [apis, setApis] = useState(null);
  const [propBuyers, setPropBuyers] = useState([]);
  const [openProp, setOpenProp] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");

  const refresh = async () => {
    try {
      setHealth(await api("/api/health"));
      setItems(await api("/api/items"));
      setHustle(await api("/api/hustle"));
      setConfig(await api("/api/config"));
      setDash(await api("/api/flip/dashboard"));
      setApis(await api("/api/flip/apis"));
      setPropBuyers(await api("/api/property-buyers"));
      setError("");
    } catch (e) {
      setError("Backend not answering: " + e.message);
    }
  };
  useEffect(() => { refresh(); }, []);
  // Deep links: ?tab=buyers, ?property=<id> opens that property.
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    if (q.get("tab")) setTab(q.get("tab"));
    const pid = q.get("property");
    if (pid && dash) {
      const found = dash.properties.find((x) => x.id === pid);
      if (found) setOpenProp(found);
    }
  }, [dash]);

  const openItem = (item) => setOpen(item);
  const closeAndRefresh = async () => { setOpen(null); await refresh(); };

  return (
    <div className="app">
      <header>
        <h1>DeoShop</h1>
        <p className="tagline">Flip property dashboard — pay, find a buyer who pays more, keep the difference. Rentals too.</p>
        {health && <p className="muted">Backend: {health.app} {health.version}</p>}
        {error && <p className="error">{error}</p>}
      </header>
      <nav className="tabs">
        <button className={tab === "flip" ? "active" : ""} onClick={() => { setTab("flip"); setOpen(null); setOpenProp(null); }}>🏠 Flip</button>
        <button className={tab === "add" ? "active" : ""} onClick={() => { setTab("add"); setOpen(null); setOpenProp(null); }}>➕ Add</button>
        <button className={tab === "buyers" ? "active" : ""} onClick={() => { setTab("buyers"); setOpen(null); setOpenProp(null); }}>👥 Buyers</button>
        <button className={tab === "find" ? "active" : ""} onClick={() => { setTab("find"); setOpen(null); setOpenProp(null); }}>Find</button>
        <button className={tab === "hustle" ? "active" : ""} onClick={() => { setTab("hustle"); setOpen(null); }}>Hustle</button>
        <button className={tab === "config" ? "active" : ""} onClick={() => { setTab("config"); setOpen(null); }}>Config</button>
      </nav>
      <main>
        {openProp ? (
          <PropertyDetail prop={openProp} onBack={() => setOpenProp(null)} onChanged={refresh} />
        ) : tab === "flip" ? (
          <FlipDashboard dash={dash} apis={apis} onOpen={setOpenProp} />
        ) : tab === "add" ? (
          <AddProperty onSaved={refresh} />
        ) : tab === "buyers" ? (
          <BuyersView buyers={propBuyers} onChanged={refresh} />
        ) : open ? (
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
