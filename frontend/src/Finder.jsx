import { useEffect, useState } from "react";
import { findGuest, finderInfo } from "./api";
import "./App.css";

// The page a guest sees after scanning the QR code at the venue gate.
export default function Finder({ finderId }) {
  const [title, setTitle] = useState("");
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    finderInfo(finderId)
      .then((info) => {
        setTitle(info.title);
        document.title = `Find your table · ${info.title}`;
      })
      .catch((e) => setError(e.message));
  }, [finderId]);

  async function search(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setRes(await findGuest(finderId, q));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app finder">
      <header>
        <div className="brand">{title || "Shaadi Seating"}</div>
        <h1>Find your table</h1>
        <p className="lede">Apni table dhundhiye. Type your name as the family wrote it.</p>
      </header>

      <form className="find-form" onSubmit={search}>
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Your name, e.g. Anil Mehta"
               aria-label="Your name" autoComplete="name" enterKeyHint="search" />
        <button className="primary" disabled={busy || q.trim().length < 2}>{busy ? "Finding…" : "Find"}</button>
      </form>

      {error && <div className="notice error">{error}</div>}
      {res?.hint && <div className="notice warn">{res.hint}</div>}

      <div className="found">
        {res?.matches.map((m) => (
          <div key={m.name} className="found-card">
            <div className="found-name">{m.name}</div>
            <div className="found-table">{m.table}</div>
            {(m.warm || m.accessible) && (
              <div className="found-tags">
                {m.warm && <span><i className="dot warm" /> Near the heater</span>}
                {m.accessible && <span><i className="ring" /> Wheelchair accessible</span>}
              </div>
            )}
            {m.tablemates.length > 0 && (
              <p className="found-mates">Sitting with {m.tablemates.join(", ")}.</p>
            )}
          </div>
        ))}
      </div>

      <footer>Seating planned with Shaadi Seating · Built on AWS</footer>
    </div>
  );
}
