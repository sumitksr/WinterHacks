import { useEffect, useMemo, useState } from "react";
import QRCode from "qrcode";
import { extractGuests, fileToBase64, parseRules, savePlan, solvePlan } from "./api";
import "./App.css";

const STEPS = ["Guests", "Tables", "Rules", "Seating plan"];

function makeTables({ count, capacity, warm, draughty, accessibleEvery }) {
  return Array.from({ length: count }, (_, i) => {
    const n = i + 1;
    return {
      id: `t${n}`,
      name: `Table ${n}`,
      capacity,
      warmth: n <= warm ? "warm" : n > count - draughty ? "draughty" : "normal",
      accessible: accessibleEvery > 0 && i % accessibleEvery === 0,
    };
  });
}

export default function App() {
  const [step, setStep] = useState(0);
  const [guests, setGuests] = useState([]);
  const [notes, setNotes] = useState([]);
  const [tableCfg, setTableCfg] = useState({ count: 42, capacity: 10, warm: 12, draughty: 8, accessibleEvery: 4 });
  const [rulesText, setRulesText] = useState("Keep Raj Uncle and Suresh Uncle at separate tables.");
  const [rules, setRules] = useState([]);
  const [unmatched, setUnmatched] = useState([]);
  const [plan, setPlan] = useState(null);
  const [share, setShare] = useState(null);         // { id, finder_id } once shared
  const [sharedPlan, setSharedPlan] = useState(null); // the plan the guest finder shows
  const [shareTitle, setShareTitle] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const tables = useMemo(() => makeTables(tableCfg), [tableCfg]);
  const byId = useMemo(() => Object.fromEntries(guests.map((g) => [g.id, g])), [guests]);

  async function run(label, fn) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }

  const loadFile = (file) =>
    run(file.type.startsWith("image/") ? "Reading the photo with AI…" : "Reading the list…", async () => {
      const payload = file.type.startsWith("image/")
        ? { image_base64: await fileToBase64(file), image_type: file.type }
        : { text: await file.text() };
      const res = await extractGuests(payload);
      setGuests(res.guests);
      setNotes(res.notes || []);
      setPlan(null);
      setShare(null);
    });

  const loadSample = () =>
    run("Loading sample wedding…", async () => {
      const text = await (await fetch("/guests.csv")).text();
      const res = await extractGuests({ text });
      setGuests(res.guests);
      setNotes([]);
      setPlan(null);
      setShare(null);
    });

  const understandRules = () =>
    run("Understanding your rules…", async () => {
      const res = await parseRules(rulesText, guests);
      setRules(res.rules);
      setUnmatched(res.unmatched);
    });

  const generate = (allGuests = guests, previous = undefined) =>
    run(previous ? "Re-planning with as few moves as possible…" : "Finding the best seating…", async () => {
      const res = await solvePlan(allGuests, tables, rules, previous);
      setPlan(res);
      setStep(3);
    });

  const addLateFamily = (family, names) => {
    const start = guests.length + 1;
    const late = names.map((name, i) => ({
      id: `late${start + i}`, name, family, wheelchair: false,
      age_group: /^(dadi|dada|nani|nana|bua|tauji|taiji|mausi)\b/i.test(name) ? "elder" : "adult",
    }));
    const all = [...guests, ...late];
    setGuests(all);
    generate(all, plan?.assignment);
  };

  const publish = () =>
    run(share ? "Updating the guest finder…" : "Creating the guest finder…", async () => {
      const ids = await savePlan({ guests, tables, rules, plan }, shareTitle,
                                 share ? { id: share.id, finder_id: share.finder_id } : {});
      setShare(ids);
      setSharedPlan(plan);
    });

  const elders = guests.filter((g) => g.age_group === "elder").length;
  const wheelchairs = guests.filter((g) => g.wheelchair).length;

  return (
    <div className="app">
      <header>
        <div className="brand">Shaadi Seating</div>
        <h1>Seat every guest, warmly.</h1>
        <p className="lede">AI reads your guest list. A solver seats everyone and keeps every rule, from
          Dadi by the heater to the uncles at separate tables.</p>
      </header>

      <nav className="steps">
        {STEPS.map((s, i) => (
          <button key={s} className={i === step ? "active" : ""} onClick={() => setStep(i)}
                  disabled={(i > 0 && !guests.length) || (i === 3 && !plan)}>
            <span>0{i + 1}</span>{s}
          </button>
        ))}
      </nav>

      {busy && <div className="notice busy">{busy}</div>}
      {error && <div className="notice error">{error}</div>}

      {step === 0 && (
        <section>
          <h2>Who is coming?</h2>
          <p className="hint">Upload a CSV, or a photo of a handwritten list in Hindi, Hinglish or English.</p>
          <label className={`drop ${guests.length ? "compact" : ""}`}>
            <strong>{guests.length ? "Upload a different list" : "Choose a CSV or photo"}</strong>
            <small>JPG, PNG or CSV</small>
            <input type="file" accept=".csv,text/csv,image/*" hidden
                   onChange={(e) => e.target.files[0] && loadFile(e.target.files[0])} />
          </label>
          <div className="or">or</div>
          <div className="center"><button onClick={loadSample}>Try a sample 400-guest wedding</button></div>

          {notes.length > 0 && (
            <div className="notice warn">
              Please check what the AI guessed:
              <ul>{notes.map((n) => <li key={n}>{n}</li>)}</ul>
            </div>
          )}
          {guests.length > 0 && (
            <>
              <div className="summary">
                <div><b className="num">{guests.length}</b><span>guests</span></div>
                <div><b className="num">{elders}</b><span>elders</span></div>
                <div><b className="num">{wheelchairs}</b><span>wheelchair users</span></div>
              </div>
              <GuestTable guests={guests} setGuests={setGuests} />
              <div className="row"><span className="spacer" />
                <button className="primary" onClick={() => setStep(1)}>Continue to tables</button>
              </div>
            </>
          )}
        </section>
      )}

      {step === 1 && (
        <section>
          <h2>The venue</h2>
          <p className="hint">Warm tables sit near heaters; draughty ones are by the entrance.</p>
          <div className="form">
            {[["count", "Tables"], ["capacity", "Seats per table"],
              ["warm", "Warm tables"], ["draughty", "Draughty tables"],
              ["accessibleEvery", "Every nth table is accessible"]].map(([k, label]) => (
              <label key={k}>{label}
                <input type="number" min="0" value={tableCfg[k]}
                       onChange={(e) => setTableCfg({ ...tableCfg, [k]: Number(e.target.value) })} />
              </label>
            ))}
          </div>
          <p className="seats"><b className="num">{tables.length * tableCfg.capacity}</b> seats
            for <b className="num">{guests.length}</b> guests</p>
          {tableCfg.warm + tableCfg.draughty > tableCfg.count && (
            <div className="notice warn">
              {tableCfg.warm} warm + {tableCfg.draughty} draughty is more than {tableCfg.count} tables.
              A table can't be both, so {Math.min(tableCfg.draughty, tableCfg.warm + tableCfg.draughty - tableCfg.count)} of
              the draughty ones will count as warm.
            </div>
          )}
          {tables.length * tableCfg.capacity < guests.length && (
            <div className="notice error">
              Not enough seats: add {guests.length - tables.length * tableCfg.capacity} more.
            </div>
          )}
          <div className="row"><span className="spacer" />
            <button className="primary" onClick={() => setStep(2)}>Continue to rules</button>
          </div>
        </section>
      )}

      {step === 2 && (
        <section>
          <h2>Any special wishes?</h2>
          <p className="hint">Write them the way you'd say them. Warmth for elders and wheelchair access are
            handled for you.</p>
          <textarea rows={3} value={rulesText} onChange={(e) => setRulesText(e.target.value)} />
          <div className="row">
            <button onClick={understandRules} disabled={!rulesText.trim()}>Understand my wishes</button>
            <span className="spacer" />
            <button className="primary" onClick={() => generate()}>Create seating plan</button>
          </div>
          {rules.length > 0 && (
            <>
              <h3>Check these rules</h3>
              <ul className="rules">
                {rules.map((r, i) => (
                  <li key={i}>
                    <span className={`tag ${r.type}`}>{r.type === "apart" ? "Apart" : "Together"}</span>
                    <span className="who">{r.guests.map((id) => byId[id]?.name || id).join(", ")}</span>
                    <small>“{r.source}”</small>
                    <button className="ghost" aria-label="Remove rule"
                            onClick={() => setRules(rules.filter((_, j) => j !== i))}>Remove</button>
                  </li>
                ))}
              </ul>
            </>
          )}
          {unmatched.length > 0 && (
            <div className="notice warn">Couldn't match: {unmatched.join("; ")}</div>
          )}
        </section>
      )}

      {step === 3 && plan && (
        <PlanView plan={plan} tables={tables} byId={byId} onLate={addLateFamily}
                  share={<ShareCard share={share} stale={!!share && sharedPlan !== plan} busy={!!busy}
                                    title={shareTitle} setTitle={setShareTitle} onPublish={publish} />} />
      )}

      <footer>Built on AWS · Lambda, API Gateway, DynamoDB and Amplify</footer>
    </div>
  );
}

function GuestTable({ guests, setGuests }) {
  const update = (id, k, v) => setGuests(guests.map((g) => (g.id === id ? { ...g, [k]: v } : g)));
  return (
    <div className="list">
      <table className="guests">
        <thead><tr><th>Name</th><th>Family</th><th>Age</th><th>Wheelchair</th></tr></thead>
        <tbody>
          {guests.slice(0, 200).map((g) => (
            <tr key={g.id}>
              <td><input value={g.name} onChange={(e) => update(g.id, "name", e.target.value)} /></td>
              <td><input value={g.family} onChange={(e) => update(g.id, "family", e.target.value)} /></td>
              <td>
                <select value={g.age_group} onChange={(e) => update(g.id, "age_group", e.target.value)}>
                  <option value="elder">Elder</option><option value="adult">Adult</option><option value="child">Child</option>
                </select>
              </td>
              <td><input type="checkbox" checked={!!g.wheelchair}
                         onChange={(e) => update(g.id, "wheelchair", e.target.checked)} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      {guests.length > 200 && <p className="more">Showing the first 200 of {guests.length}.</p>}
    </div>
  );
}

function PlanView({ plan, tables, byId, onLate, share }) {
  const [selected, setSelected] = useState(null);
  const [lateFamily, setLateFamily] = useState("Kapoor family");
  const [lateNames, setLateNames] = useState("Anil Kapoor, Sunita Kapoor, Rhea Kapoor, Kabir Kapoor, Dadi Kapoor, Rohit Kapoor");

  if (plan.status !== "ok") {
    return (
      <section>
        <h2>No plan fits these rules</h2>
        <div className="notice error"><ul>{plan.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>
      </section>
    );
  }

  const seated = {};
  for (const [gid, tid] of Object.entries(plan.assignment)) (seated[tid] ||= []).push(gid);
  const moved = new Set(plan.moved);
  const elders = Object.keys(plan.assignment).filter((id) => byId[id]?.age_group === "elder");
  const warmElders = elders.filter((id) => tables.find((t) => t.id === plan.assignment[id])?.warmth === "warm");
  const used = tables.filter((t) => seated[t.id]?.length);
  const selTable = selected && tables.find((t) => t.id === plan.assignment[selected]);

  return (
    <section>
      <h2>Seating plan</h2>
      <div className="summary">
        <div><b className="num">{Object.keys(plan.assignment).length}</b><span>guests seated</span></div>
        <div><b className="num">{warmElders.length}/{elders.length}</b><span>elders at warm tables</span></div>
        <div><b className="num">{used.length}</b><span>tables used</span></div>
        <div><b className="num">0</b><span>rules broken</span></div>
        {plan.moved.length > 0 && <div className="moved"><b className="num">{plan.moved.length}</b><span>people moved</span></div>}
      </div>

      <div className="legend">
        <span><i className="dot warm" /> Warm</span>
        <span><i className="dot" /> Normal</span>
        <span><i className="dot draughty" /> Draughty</span>
        <span><i className="ring" /> Accessible</span>
        <span><i className="dot moved" /> Moved</span>
        <span className="spacer" />
        <a className="ghost-link" href="#share">Share with guests</a>
      </div>

      <div className="hall">
        {tables.map((t) => {
          const list = seated[t.id] || [];
          return (
            <div key={t.id} className={`tbl ${t.warmth} ${list.length ? "" : "empty"}`}>
              <div className="tname">
                <i className={`dot ${t.warmth === "normal" ? "" : t.warmth}`} />
                {t.name}
                {t.accessible && <i className="ring" title="Wheelchair accessible" aria-label="Wheelchair accessible" />}
                <span className="count">{list.length}/{t.capacity}</span>
              </div>
              {list.map((gid) => {
                const g = byId[gid];
                return (
                  <button key={gid} onClick={() => setSelected(gid)}
                          className={`guest ${moved.has(gid) ? "moved" : ""} ${selected === gid ? "sel" : ""}`}>
                    {g?.name}
                    {g?.age_group === "elder" && <span className="mark">elder</span>}
                    {g?.wheelchair && <span className="mark">wheelchair</span>}
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>

      {selected && (
        <div className="why" role="dialog">
          <button className="ghost close" onClick={() => setSelected(null)} aria-label="Close">Close</button>
          <div className="label">Why here · {selTable?.name}</div>
          <h4>{byId[selected]?.name}</h4>
          <ul>{plan.reasons[selected].map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      )}

      {share}

      <div className="late">
        <h2>Last-minute RSVP</h2>
        <p className="hint">Add a family and re-plan. Everyone already seated stays put where possible.</p>
        <div className="row">
          <input value={lateFamily} onChange={(e) => setLateFamily(e.target.value)} aria-label="Family name" />
          <input className="wide" value={lateNames} onChange={(e) => setLateNames(e.target.value)} aria-label="Names, comma separated" />
          <button className="primary" onClick={() =>
            onLate(lateFamily, lateNames.split(",").map((s) => s.trim()).filter(Boolean))}>
            Add and re-plan
          </button>
        </div>
      </div>
    </section>
  );
}

// Planner side of the guest finder: one QR code for the venue gate.
function ShareCard({ share, stale, busy, title, setTitle, onPublish }) {
  const [qr, setQr] = useState("");
  const [copied, setCopied] = useState(false);
  const link = share ? `${window.location.origin}/?find=${share.finder_id}` : "";

  useEffect(() => {
    if (!link) return;
    QRCode.toDataURL(link, { margin: 1, width: 560, color: { dark: "#1f1b18", light: "#ffffff" } })
      .then(setQr);
  }, [link]);

  useEffect(() => {
    const done = () => document.body.classList.remove("print-poster");
    window.addEventListener("afterprint", done);
    return () => window.removeEventListener("afterprint", done);
  }, []);

  const copy = async () => {
    await navigator.clipboard.writeText(link);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  const printPoster = () => {
    document.body.classList.add("print-poster");
    window.print();
  };

  return (
    <div className="share" id="share">
      <h2>Share with guests</h2>
      <p className="hint">Put one QR code at the gate. Guests scan it, type their name and see their table.
        No app, no login, and nobody sees the full guest list.</p>

      {!share && (
        <div className="row">
          <input className="wide" value={title} onChange={(e) => setTitle(e.target.value)}
                 placeholder="Wedding name, e.g. Priya ki Shaadi" aria-label="Wedding name" />
          <button className="primary" onClick={onPublish} disabled={busy}>Create guest finder</button>
        </div>
      )}

      {share && (
        <div className="share-body">
          {qr && <img className="qr" src={qr} alt="QR code for the guest finder" />}
          <div className="share-side">
            {stale && (
              <div className="notice warn">
                The plan changed after you shared it. Update, and the same QR code will show the new tables.
                <div className="row"><button className="primary" onClick={onPublish} disabled={busy}>
                  Update guest finder</button></div>
              </div>
            )}
            <div className="label">Guest finder link</div>
            <a className="share-link" href={link} target="_blank" rel="noreferrer">{link}</a>
            <div className="row">
              <button onClick={copy}>{copied ? "Copied" : "Copy link"}</button>
              <button onClick={printPoster}>Print poster</button>
              <a className="ghost-link" href={link} target="_blank" rel="noreferrer">Open as a guest</a>
            </div>
          </div>
        </div>
      )}

      {share && qr && (
        <div className="poster" aria-hidden="true">
          <div className="brand">{title || "Our wedding"}</div>
          <h1>Find your table</h1>
          <img src={qr} alt="" />
          <p>Scan with your phone camera and type your name.</p>
          <p className="poster-hi">Apni table dhundhne ke liye scan kijiye.</p>
        </div>
      )}
    </div>
  );
}
