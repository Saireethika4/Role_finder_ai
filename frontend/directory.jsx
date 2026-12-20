import React, { useState } from "react";
import { Search, RefreshCw } from "lucide-react";
import { Heading, Panel, Empty, date, useApp } from "./shared";
import summary from "./summary.json";
import "./directory.css";

export const publicMode = typeof PUBLIC_API_ORIGIN !== "undefined";
export const initialDirectory = {
  summary, stats: summary.stats, people: [], jobs: [], companies: [], loaded: false,
};

async function query(params) {
  const response = await fetch(PUBLIC_API_ORIGIN + "/results?" + params, {
    signal: AbortSignal.timeout(120000), cache: "no-store",
  });
  if (!response.ok) throw Error("Could not load published profiles. Retry in API & Integrations.");
  return response.json();
}

export async function loadDirectory() {
  const people = await query("");
  const companies = [...new Set(people.map(p => p.company_name))].map(name => ({ name }));
  return { ...initialDirectory, loaded: true, people, companies };
}

export function Table({ rows }) {
  if (!rows.length) return <Empty title="No matching profiles">Only profiles selected for publication appear here.</Empty>;
  return <div className="scroll"><table>
    <thead><tr><th>Name</th><th>Company</th><th>Title</th><th>Checked</th></tr></thead>
    <tbody>{rows.map(p => <tr key={p.id}>
      <td>{p.name}</td><td>{p.company_name}</td><td>{p.actual_title}</td><td>{date(p.checked_date)}</td>
    </tr>)}</tbody>
  </table></div>;
}

function Directory({ results = false }) {
  const { form, filter, data, refresh } = useApp();
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [text, setText] = useState(filter);
  async function search(event) {
    event.preventDefault();
    const params = new URLSearchParams(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    setText("");
    try {
      setRows(await query(params));
    } catch {
      setError("The directory is unavailable. Please try again in a minute.");
    } finally {
      setBusy(false);
    }
  }
  const visible = (rows ?? data.people).filter(p =>
    [p.name, p.company_name, p.actual_title].join(" ").toLowerCase().includes(text.toLowerCase()));
  return <>
    <Heading title={results ? "Search Results" : "Find People"} sub="Search the published directory by company or job title." />
    <form className="panel directory-form" onSubmit={search}>
      <label>Company<input name="company" defaultValue={form.companies[0] || ""} maxLength={100} placeholder="Any company" /></label>
      <label>Role<input name="role" maxLength={100} placeholder="e.g. CTO" /></label>
      <button className="btn primary" disabled={busy}><Search size={16} />Search</button>
    </form>
    <Panel title="Search results" sub="Up to 50 most recently checked published matches."
      action={<input aria-label="Filter results" placeholder="Filter results" value={text} onChange={e => setText(e.target.value)} />}>
      <div aria-live="polite">
        {error ? <p role="alert">{error}</p> : busy ? <p>Searching…</p> :
          rows === null && !data.loaded ? <button className="btn" onClick={refresh}>Load profiles</button> :
          <Table rows={visible} />}
      </div>
    </Panel>
  </>;
}

function Results() {
  return <Directory results />;
}

function Companies() {
  const { data, go, setForm, filter } = useApp();
  return <>
    <Heading title="Companies" sub="Companies in the latest 50 published profiles" />
    <div className="grid3">
      {data.companies.filter(c => c.name.includes(filter)).map(c =>
        <Panel key={c.name} title={c.name}>
          <button className="btn" onClick={() => {setForm({ companies: [c.name], roles: [] }); go(1);}}>Find People</button>
        </Panel>)}
    </div>
    {!data.companies.length && <Empty title={data.loaded ? "No companies published yet" : "Waiting for the directory"} />}
  </>;
}

function Monitor() {
  return <>
    <Heading title="Agent Monitor" sub={"Recorded activity through " + summary.asOf + " UTC. Agent controls are private."} />
    <Panel title="Search history"><div className="scroll"><table>
      <thead><tr><th>Day</th><th>Searches</th><th>Matched</th></tr></thead>
      <tbody>{Object.entries(summary.activity).reverse().map(([day, counts]) =>
        <tr key={day}><td>{date(day)}</td><td>{counts.searches}</td><td>{counts.matched}</td></tr>)}</tbody>
    </table></div></Panel>
  </>;
}

function Reviews() {
  const { go } = useApp();
  return <><Heading title="Review Queue" sub={"Research summary through " + summary.asOf} />
    <Panel title={summary.stats.pending_reviews + " pending reviews"} sub="Candidate details and review decisions are private.">
      <button className="btn" onClick={() => go(3)}>View published results</button>
    </Panel></>;
}

function Connections() {
  const { online, refresh } = useApp();
  return <><Heading title="API & Integrations" sub="Public directory connection" />
    <Panel title={online ? "API connected" : "Waiting for the API"} sub="The directory is read-only. Provider credentials stay private.">
      <button className="btn" onClick={refresh}><RefreshCw />Refresh profiles</button>
    </Panel></>;
}

function Settings() {
  const { theme, setTheme } = useApp();
  return <><Heading title="Settings" sub="Saved in this browser" />
    <Panel title="Appearance">
      <button className="btn" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
        Use {theme === "dark" ? "light" : "dark"} mode
      </button>
    </Panel></>;
}

export const publicViews = analytics => [Directory, Monitor, Results, Reviews, Companies, analytics, Connections, Settings];
