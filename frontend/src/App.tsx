import { useEffect, useState } from "react";
import Ask from "./Ask";

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

type Claim = { source: string; as_of: string | null; metric: string; value: number; url: string; verified: boolean };
type Site = { name: string; beds: number | null; status: string; source_url: string };
type Data = { claims: Claim[]; sites: Site[]; checks: string[] };

const METRICS: Record<string, string> = {
  existing_beds: "Existing beds",
  shortfall_beds: "Shortfall",
  need_beds: "Beds needed",
  permitted_pipeline_beds: "Permitted, not yet built",
};
const words = (s: string) => (s.charAt(0).toUpperCase() + s.slice(1)).replace(/_/g, " ");
const num = (n: number) => n.toLocaleString("en-GB");

async function get<T>(path: string): Promise<T> {
  const res = await fetch(API + path);
  if (!res.ok) throw new Error(`${path} returned ${res.status}`);
  return res.json();
}

function Claims({ claims }: { claims: Claim[] }) {
  const [metric, setMetric] = useState("existing_beds");
  const rows = claims.filter((c) => c.metric === metric);
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <section>
      <h2>What each source says</h2>
      <div className="tabs">
        {Object.entries(METRICS).map(([key, label]) => (
          <button key={key} aria-pressed={key === metric} onClick={() => setMetric(key)}>{label}</button>
        ))}
      </div>
      {rows.map((r) => (
        <div className="claim" key={r.source}>
          <a href={r.url} target="_blank" rel="noreferrer">{words(r.source)}</a>
          <span className="muted">{r.as_of ?? "Undated"}</span>
          <strong>{num(r.value)}</strong>
          {/* bars start at zero so gaps are not exaggerated */}
          <div className="track"><div className={r.verified ? "bar" : "bar unchecked"} style={{ width: `${(r.value / max) * 100}%` }} /></div>
          <span className="muted">{r.verified ? "Checked against source" : "Not yet checked"}</span>
        </div>
      ))}
      <p className="muted">Sources may define these figures differently, so a gap is a question to answer, not proof of an error.</p>
    </section>
  );
}

function Sites({ sites }: { sites: Site[] }) {
  const [status, setStatus] = useState("");
  const rows = sites.filter((s) => !status || s.status === status);
  return (
    <section>
      <h2>Sites</h2>
      <label>Status{" "}
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>
          {[...new Set(sites.map((s) => s.status))].map((s) => <option key={s} value={s}>{words(s)}</option>)}
        </select>
      </label>
      <div className="scroll">
        <table>
          <thead><tr><th>Site</th><th>Status</th><th>Beds</th></tr></thead>
          <tbody>
            {rows.map((s) => (
              <tr key={s.name}>
                <td><a href={s.source_url} target="_blank" rel="noreferrer">{s.name}</a></td>
                <td>{words(s.status)}</td>
                <td>{s.beds === null ? "Unknown" : num(s.beds)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">This list is partial and is not a city total.</p>
    </section>
  );
}

export default function App() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    setError("");
    Promise.all([get<Claim[]>("/api/claims"), get<Site[]>("/api/sites"), get<string[]>("/api/checks")])
      .then(([claims, sites, checks]) => setData({ claims, sites, checks }))
      .catch((e: Error) => setError(e.message));
  }, [attempt]);

  return (
    <main>
      <h1>How many student beds does Southampton have?</h1>
      <p>It depends which document you read. Compare the figures and follow each one to its source.</p>
      {error ? (
        <p role="alert">Couldn’t load the data ({error}). The server may still be waking up. <button onClick={() => setAttempt(attempt + 1)}>Try again</button></p>
      ) : !data ? (
        <p role="status">Loading. A sleeping server can take about a minute to wake.</p>
      ) : (
        <>
          <Ask api={API} />
          <Claims claims={data.claims} />
          <Sites sites={data.sites} />
          <section>
            <h2>Needs a human</h2>
            {data.checks.length ? <ul>{data.checks.map((c) => <li key={c}>{c}</li>)}</ul> : <p>No open checks.</p>}
          </section>
        </>
      )}
    </main>
  );
}
