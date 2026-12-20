import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { Search } from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/manrope/index.css";
import "./styles.css";
import "./directory.css";
import { Heading, Panel, Empty, date } from "./shared";

function Directory() {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function search(event) {
    event.preventDefault();
    const query = new URLSearchParams(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    setRows(null);
    try {
      const res = await fetch(PUBLIC_API_ORIGIN + "/results?" + query, {
        signal: AbortSignal.timeout(120000),
      });
      if (!res.ok) throw Error();
      setRows(await res.json());
    } catch {
      setError("The directory is unavailable. Please try again in a minute.");
    } finally {
      setBusy(false);
    }
  }
  return <div className="shell directory">
    <div className="directory-content">
      <Heading title="Role Finder AI" sub="Search published profiles by company or job title." />
      <form className="panel" onSubmit={search}>
        <label>Company<input name="company" maxLength={100} placeholder="Any company" /></label>
        <label>Role<input name="role" maxLength={100} placeholder="e.g. CTO" /></label>
        <button className="btn primary" disabled={busy}><Search size={16} />Search</button>
      </form>
      <div aria-live="polite">
        {busy && <p>Searching… The first request can take a minute while the server wakes up.</p>}
        {error && <p role="alert">{error}</p>}
        {rows && <Panel title="Search results" sub="Up to 50 most recently checked matches.">
          {!rows.length ? <Empty title="No matching profiles" /> :
            <div className="scroll"><table>
              <thead><tr><th>Name</th><th>Company</th><th>Title</th><th>Checked</th></tr></thead>
              <tbody>{rows.map(p => <tr key={p.id}>
                <td>{p.name}</td><td>{p.company_name}</td><td>{p.actual_title}</td>
                <td>{date(p.checked_date)}</td>
              </tr>)}</tbody>
            </table></div>}
        </Panel>}
      </div>
    </div>
  </div>;
}
createRoot(document.getElementById("root")).render(<Directory />);
