import React, { useState } from "react";
import {
  Download,
  ArrowUpRight,
  List,
  LayoutGrid,
  ChevronLeft,
  ChevronRight,
  Check,
  X,
  Pencil,
  MessageSquare,
  ExternalLink,
  CheckCheck,
  Search,
} from "lucide-react";
import {
  request,
  useApp,
  Panel,
  Empty,
  Link,
  Badge,
  Heading,
  Select,
  Modal,
  date,
  label,
  unique,
} from "./shared";

import {hosted} from "./visitor";
import {DownloadResults} from "./directory";
function Identity({ p }) {
  return (
    <div className="row identity">
      <div className="avatar">
        {p.name
          .split(/\s+/)
          .slice(0, 2)
          .map((x) => x[0])
          .join("")
          .toUpperCase()}
      </div>
      <div>
        <strong>{p.name}</strong>
        <p>{p.actual_title || "Title unavailable"}</p>
      </div>
    </div>
  );
}
function Score({ p }) {
  return (
    <span
      className="score"
      style={{
        "--score":
          p.confidence_score >= 85
            ? "var(--mint)"
            : p.confidence_score >= 60
              ? "var(--gold)"
              : "var(--muted)",
      }}
    >
      <i>
        <b style={{ width: p.confidence_score + "%" }} />
      </i>
      {p.confidence_level === "Unscored"
        ? "Unscored"
        : p.confidence_score + "%"}
    </span>
  );
}
function Sources({ p }) {
  return (
    <div className="row wrap sources">
      <Link url={p.linkedin_url}>LinkedIn</Link>
      {p.source_urls?.map((url, i) => (
        <Link key={i} url={url}>
          Source {i + 1}
        </Link>
      ))}
    </div>
  );
}
function Candidate({ p, children }) {
  return (
    <article className="panel candidate">
      <div className="row between wrap">
        <Identity p={p} />
        <Badge value={p.verification_status} />
      </div>
      <dl>
        {[
          ["Company", p.company_name],
          ["Requested role", p.requested_role],
          ["Confidence", <Score p={p} />],
          ["Last checked", date(p.checked_date)],
        ].map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
      <Sources p={p} />
      <h4>Evidence</h4>
      <p>{p.evidence_summary || "No supporting excerpt recorded."}</p>
      <h4>Confidence rationale</h4>
      <p>{p.confidence_reason || "No explanation recorded."}</p>
      {p.reviewer_note && <p className="notice">{p.reviewer_note}</p>}
      {children}
    </article>
  );
}
export function CandidateTable({ rows, compact = false }) {
  const [chosen, C] = useState(null);
  if (!rows.length) return <Empty title="No matching people" />;
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Person",
                "Company",
                "Requested role",
                "Confidence",
                "Status",
                "Checked",
                ...(compact ? [] : ["Sources"]),
                "",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <td>
                  <button onClick={() => C(p)}>
                    <Identity p={p} />
                  </button>
                </td>
                <td>{p.company_name}</td>
                <td>{p.requested_role}</td>
                <td>
                  <Score p={p} />
                </td>
                <td>
                  <Badge value={p.verification_status} />
                </td>
                <td>{date(p.checked_date)}</td>
                {!compact && (
                  <td>
                    <Sources p={p} />
                  </td>
                )}
                <td>
                  <button
                    className="icon"
                    aria-label={"View " + p.name}
                    onClick={() => C(p)}
                  >
                    <ArrowUpRight />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {chosen && (
        <Modal title="Candidate details" close={() => C(null)}>
          <Candidate p={chosen} />
        </Modal>
      )}
    </>
  );
}
export function Results() {
  const {
      data: { people, jobs },
      filter,
    } = useApp(),
    [view, V] = useState("table"),
    [f, F] = useState({
      q: filter,
      company_name: "",
      requested_role: "",
      verification_status: "",
      min: 0,
      sort: "checked_date",
    }),
    [page, P] = useState(0);
  const update = (k, v) => {
    F({ ...f, [k]: v });
    P(0);
  };
  const fields = [
    ["company_name", "Company"],
    ["requested_role", "Role"],
    ["verification_status", "Status"],
  ];
  const rows = people
    .filter(
      (p) =>
        fields.every(([key]) => !f[key] || p[key] === f[key]) &&
        p.confidence_score >= f.min &&
        [p.name, p.company_name, p.requested_role, p.actual_title]
          .join(" ")
          .toLowerCase()
          .includes(f.q.toLowerCase()),
    )
    .sort((a, b) =>
      f.sort === "name"
        ? a.name.localeCompare(b.name)
        : f.sort === "confidence_score"
          ? b.confidence_score - a.confidence_score
          : String(b.checked_date).localeCompare(a.checked_date),
    );
  const index = Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1)),
    slice = rows.slice(index * 10, index * 10 + 10);
  return (
    <>
      <Heading
        title="Search Results"
        sub={
          people.length +
          " people across " +
          jobs.length +
          " company-role searches."
        }
      >
        {hosted ? <DownloadResults /> : <a className="btn primary" href="/export.xlsx" download>
          <Download />
          Export all to Excel
        </a>}
      </Heading>
      <div className="panel filters">
        <label>
          Search
          <input
            placeholder="Name, title or company"
            value={f.q}
            onChange={(e) => update("q", e.target.value)}
          />
        </label>
        {fields.map(([k, title]) => (
          <Select
            key={k}
            title={title}
            options={[
              ["", "All"],
              ...unique(people.map((p) => p[k])).map((v) => [
                v,
                k === "verification_status" ? label(v) : v,
              ]),
            ]}
            value={f[k]}
            onChange={(v) => update(k, v)}
          />
        ))}
        <label>
          Min confidence · {f.min}%
          <input
            aria-label="Min confidence"
            type="range"
            min="0"
            max="100"
            value={f.min}
            onChange={(e) => update("min", +e.target.value)}
          />
        </label>
      </div>
      <Panel
        title={rows.length + " matches"}
        action={
          <div className="row wrap">
            <Select
              title=""
              options={[
                ["checked_date", "Most recent"],
                ["confidence_score", "Highest confidence"],
                ["name", "Name A–Z"],
              ]}
              value={f.sort}
              onChange={(v) => update("sort", v)}
            />
            <div className="seg">
              {[
                ["table", List],
                ["cards", LayoutGrid],
              ].map(([key, Icon]) => (
                <button
                  key={key}
                  aria-label={key + " view"}
                  className={view === key ? "on" : ""}
                  onClick={() => V(key)}
                >
                  <Icon size={17} />
                </button>
              ))}
            </div>
          </div>
        }
      >
        {view === "table" || !slice.length ? (
          <CandidateTable rows={slice} />
        ) : (
          <div className="grid2">
            {slice.map((p) => (
              <Candidate key={p.id} p={p} />
            ))}
          </div>
        )}
        {rows.length > 0 && (
          <div className="row justify-end pt-4">
            <button
              className="btn"
              disabled={!index}
              onClick={() => P(index - 1)}
            >
              Previous
            </button>
            {index + 1} / {Math.ceil(rows.length / 10)}
            <button
              className="btn"
              disabled={(index + 1) * 10 >= rows.length}
              onClick={() => P(index + 1)}
            >
              Next
            </button>
          </div>
        )}
      </Panel>
      <Panel
        title="Search history"
        sub="Latest outcome for each company and role"
      >
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["Company", "Role", "Status", "Attempts", "Last updated"].map(
                  (k) => (
                    <th key={k}>{k}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {jobs
                .filter(
                  (j) =>
                    !f.q ||
                    [j.company, j.role]
                      .join(" ")
                      .toLowerCase()
                      .includes(f.q.toLowerCase()),
                )
                .map((j) => (
                  <tr key={j.id}>
                    <td>{j.company}</td>
                    <td>{j.role}</td>
                    <td>
                      <Badge value={j.status} />
                    </td>
                    <td>{j.attempts}</td>
                    <td>{date(j.updated_at)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}
function ReviewCard({ p }) {
  const { refresh, notify } = useApp(),
    [note, N] = useState(p.reviewer_note || ""),
    [edit, E] = useState(false),
    [fields, F] = useState({
      name: p.name,
      title: p.actual_title || "",
      link: p.linkedin_url || "",
    }),
    [busy, B] = useState(false),
    [decision, D] = useState(null);
  async function submit(action) {
    B(true);
    try {
      await request("/review/" + p.id, { action, note, ...fields });
      E(false);
      D(null);
      await refresh();
      notify("Review saved");
    } catch (e) {
      notify(e.message, true);
    } finally {
      B(false);
    }
  }
  return (
    <Candidate p={p}>
      <label className="mt-4">
        Review notes
        <textarea rows={2} value={note} onChange={(e) => N(e.target.value)} />
      </label>
      <div className="row wrap mt-4">
        <button
          className="btn primary"
          disabled={busy}
          onClick={() => submit("approved")}
        >
          <Check />
          Approve
        </button>
        <button className="btn danger" onClick={() => D("rejected")}>
          Reject
        </button>
        <button className="btn" onClick={() => E(true)}>
          <Pencil />
          Edit
        </button>
        <button
          className="btn"
          disabled={!note.trim() || busy}
          onClick={() => submit("noted")}
        >
          Save note
        </button>
        <button className="textlink" onClick={() => D("not_found")}>
          Not found
        </button>
      </div>
      {edit && (
        <Modal title="Edit candidate" close={() => E(false)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              submit("edited");
            }}
          >
            {Object.entries({
              name: "Person name",
              title: "Actual title",
              link: "LinkedIn URL",
            }).map(([k, v]) => (
              <label key={k}>
                {v}
                <input
                  required={k !== "link"}
                  value={fields[k]}
                  onChange={(e) => F({ ...fields, [k]: e.target.value })}
                />
              </label>
            ))}
            <p>Edits reset confidence and keep the candidate in review.</p>
            <button disabled={busy} className="btn primary">
              Save changes
            </button>
          </form>
        </Modal>
      )}
      {decision && (
        <Modal
          title={"Mark " + p.name + " as " + label(decision) + "?"}
          close={() => D(null)}
        >
          <p>This removes the record from pending reviews.</p>
          <div className="row mt-4">
            <button className="btn" onClick={() => D(null)}>
              Cancel
            </button>
            <button
              className="btn danger"
              disabled={busy}
              onClick={() => submit(decision)}
            >
              Confirm
            </button>
          </div>
        </Modal>
      )}
    </Candidate>
  );
}
export function Reviews() {
  const { data, go } = useApp(),
    rows = data.people.filter((p) =>
      ["pending", "needs_review"].includes(p.verification_status),
    );
  return (
    <>
      <Heading
        title="Review Queue"
        sub={
          rows.length +
          " pending · Check source evidence before approving matches."
        }
      />
      {rows.length ? (
        <div className="grid2 items-start">
          {rows.map((p) => (
            <ReviewCard key={p.id} p={p} />
          ))}
        </div>
      ) : (
        <Empty title="All caught up">
          <button className="btn" onClick={() => go(3)}>
            View results
          </button>
        </Empty>
      )}
    </>
  );
}
