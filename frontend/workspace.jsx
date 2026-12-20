import React, { useState, useEffect, useRef } from "react";
import Papa from "papaparse";
import {
  Play,
  Square,
  Plus,
  X,
  Building2,
  BriefcaseBusiness,
  Upload,
  ShieldCheck,
  Activity,
  UsersRound,
  BadgeCheck,
  Database,
  KeyRound,
  Wifi,
  RefreshCw,
  ArrowRight,
  Globe,
  Check,
  SlidersHorizontal,
  ScanSearch,
  Clock3,
} from "lucide-react";
import {
  request,
  useApp,
  Heading,
  Panel,
  Select,
  Badge,
  Metric,
  Empty,
  Modal,
  label,
} from "./shared";
import {guest} from "./visitor";
const names = {
  gemini: "Google Gemini",
  groq: "Groq",
  openrouter: "OpenRouter",
  ollama: "Ollama",
  tavily: "Tavily",
  exa: "Exa",
  searxng: "SearXNG",
};
const popular = [
  "CEO",
  "CTO",
  "CFO",
  "CHRO",
  "Head of HR",
  "HR Manager",
  "Marketing Director",
  "VP Engineering",
];
function clean(list) {
  const items = new Map();
  for (let raw of list) {
    const s = raw.trim().replace(/\s+/g, " ");
    if (s) items.set(s.toLowerCase(), s);
  }
  return [...items.values()];
}
function Tags({ company, values, set, draft, type, suggestions }) {
  const item = company ? "company" : "role";
  const add = (s) => {
    set(clean([...values, ...s.split(/[;\n]/)]));
    type("");
  };
  return (
    <Panel
      title={
        <span className="row">
          {company ? <Building2 /> : <BriefcaseBusiness />}
          {company ? "Companies" : "Job roles"}
        </span>
      }
      action={<span className="count">{values.length}</span>}
    >
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          add(draft);
        }}
      >
        <input
          aria-label={item}
          placeholder={company ? "Enter a company name" : "Enter any job title"}
          value={draft}
          onPaste={(e) => {
            let t = e.clipboardData.getData("text");
            if (t.includes("\n")) {
              e.preventDefault();
              add(t);
            }
          }}
          onChange={(e) => type(e.target.value)}
        />
        <button className="btn" disabled={!draft.trim()}>
          <Plus />
          Add {item}
        </button>
      </form>
      <div className="tags my-3">
        {values.map((v) => (
          <button
            key={v}
            className="chip activechip"
            aria-label={"Remove " + v}
            onClick={() => set(values.filter((x) => x !== v))}
          >
            {v}
            <X size={13} />
          </button>
        ))}
      </div>
      {suggestions.length > 0 && (
        <>
          <h4>{company ? "Recent companies" : "Popular roles"}</h4>
          <div className="tags mt-2">
            {suggestions.map((v) => (
              <button
                key={v}
                className="chip"
                disabled={values.some(
                  (x) => x.toLowerCase() === v.toLowerCase(),
                )}
                onClick={() => set(clean([...values, v]))}
              >
                <Plus size={13} />
                {v}
              </button>
            ))}
          </div>
        </>
      )}
    </Panel>
  );
}
function Config({ config, set }) {
  const { services } = useApp();
  if (guest) return <Panel title="Visitor search" sub="Up to 10 company and role combinations. Searches use Wikipedia biographies and published profiles. Check current roles before approving.">
    <p>Search terms go to both sources. Keep this tab open while searching. Results are stored only in this tab.</p>
  </Panel>;
  const update = (k) => (v) => set({ ...config, [k]: v });
  const opts = (type) =>
    Object.entries(names)
      .filter(
        ([k]) =>
          ["exa", "tavily", "searxng"].includes(k) === (type === "search"),
      )
      .map(([k, n]) => {
        const s = services?.items.find((x) => x.name === k);
        return [
          k,
          n +
            (s?.model ? " · " + s.model : "") +
            (s && !["Connected", "Configured"].includes(s.status)
              ? " (unavailable)"
              : ""),
        ];
      });
  return (
    <Panel
      title={
        <span className="row">
          <SlidersHorizontal />
          Search configuration
        </span>
      }
    >
      <div className="grid2">
        <Select
          title="Search mode"
          value={config.mode}
          onChange={update("mode")}
          options={[
            ["standard", "Standard · reuse recent matches"],
            ["fresh", "Refresh · bypass cache"],
            ["profiles", "Indexed profiles only"],
          ]}
        />
        <Select
          title="Search provider"
          value={config.search}
          onChange={update("search")}
          options={[["auto", "Automatic fallback"], ...opts("search")]}
        />
        <Select
          title="AI model"
          value={config.ai}
          onChange={update("ai")}
          options={[
            ["auto", "Automatic · rules fallback"],
            ["rules", "Rules only"],
            ...opts("ai"),
          ]}
        />
        <label>
          Maximum attempts
          <input
            type="number"
            min="1"
            max="15"
            value={config.attempts}
            onChange={(e) => update("attempts")(e.target.value)}
          />
        </label>
        <label className="full">
          Confidence threshold · {config.threshold}%
          <input
            type="range"
            min="0"
            max="100"
            value={config.threshold}
            onChange={(e) => update("threshold")(+e.target.value)}
          />
          <small>
            Lower scores go to manual review. Independent source checks still
            apply.
          </small>
        </label>
      </div>
    </Panel>
  );
}
function valid(config) {
  return (
    Number.isInteger(+config.attempts) &&
    config.attempts >= 1 &&
    config.attempts <= 15
  );
}
export function Find() {
  const { form, setForm, go, preferences, data, notify, run, setRun } =
    useApp();
  const [co, C] = useState(""),
    [role, R] = useState(""),
    [busy, B] = useState(false),
    [config, S] = useState(preferences);
  const input = useRef();
  const companies = clean([...form.companies, co]),
    roles = clean([...form.roles, role]),
    total = companies.length * roles.length;
  function upload(file) {
    if (!file) return;
    Papa.parse(file, {
      header: true,
      skipEmptyLines: "greedy",
      transformHeader: (x) =>
        x
          .toLowerCase()
          .trim()
          .replace(/^companies$/, "company")
          .replace(/^roles$/, "role"),
      error: () => notify("Cannot read CSV", true),
      complete: (r) => {
        let fields = r.meta.fields;
        if (
          r.errors.length ||
          !fields.some((x) => ["company", "role"].includes(x))
        )
          return notify("Use a CSV with company and/or role columns.", true);
        const patch = {};
        if (fields.includes("company")) {
          patch.companies = clean(r.data.map((x) => x.company || ""));
          C("");
        }
        if (fields.includes("role")) {
          patch.roles = clean(r.data.map((x) => x.role || ""));
          R("");
        }
        setForm({ ...form, ...patch });
        notify("CSV imported. Check the search summary.");
      },
    });
  }
  async function start() {
    B(true);
    try {
      await request("/agent/start", {
        ...config,
        attempts: +config.attempts,
        companies,
        roles,
      });
      setForm({ companies, roles });
      setRun(await request("/agent"));
      go(2);
    } catch (e) {
      notify(e.message, true);
    } finally {
      B(false);
    }
  }
  return (
    <>
      <Heading
        title="Find Decision Makers"
        sub="Discover the right professionals at your target companies."
      >
        <input
          type="file"
          hidden
          accept=".csv"
          ref={input}
          onChange={(e) => {
            upload(e.target.files[0]);
            e.target.value = "";
          }}
        />
        <button className="btn" onClick={() => input.current.click()}>
          <Upload />
          Upload CSV
        </button>
      </Heading>
      <div className="wide items-start">
        <div className="stack">
          <Tags
            company
            values={form.companies}
            draft={co}
            type={C}
            suggestions={data.companies
              .map((c) => c.name)
              .reverse()
              .slice(0, 6)}
            set={(companies) => setForm({ ...form, companies })}
          />
          <Tags
            values={form.roles}
            draft={role}
            type={R}
            suggestions={popular}
            set={(roles) => setForm({ ...form, roles })}
          />
          <Config config={config} set={S} />
        </div>
        <div className="stack stickybox">
          <Panel title="Search summary">
            <dl>
              {[
                ["Companies", companies.length],
                ["Job roles", roles.length],
                ["Total combinations", total],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <button
              className="btn primary w-full"
              disabled={busy || !total || !valid(config) || run.running}
              onClick={start}
            >
              <Play size={16} />
              {busy ? "Starting…" : "Start Agent"}
            </button>
            {run.running ? (
              <button className="textlink mt-3" onClick={() => go(2)}>
                View active run <ArrowRight />
              </button>
            ) : (
              <p className="mt-3">
                {!valid(config)
                  ? "Choose 1–15 attempts."
                  : !total
                    ? "Enter at least one company and one role."
                    : "Every company will be searched for every selected role."}
              </p>
            )}
          </Panel>
          <Panel title="Search tips">
            <p>
              Paste one entry per line or upload CSV columns named company and
              role. Imported columns replace current selections.
            </p>
            <p className="mt-3">
              Use full company names to avoid ambiguous matches. Try HR for a
              broader range of titles.
            </p>
          </Panel>
        </div>
      </div>
    </>
  );
}
export function Monitor() {
  const { run: r, setRun, notify, go } = useApp(),
    [confirm, C] = useState(false);
  const total = r.tasks.length,
    found = r.tasks.reduce((s, t) => s + (t.found || 0), 0),
    pct = total ? Math.round((r.done / total) * 100) : 0;
  async function stop() {
    try {
      await request("/stop", {});
      setRun(await request("/agent"));
      C(false);
    } catch (e) {
      notify(e.message, true);
    }
  }
  return (
    <>
      <Heading
        title="Agent Monitor"
        sub="Track the current research batch and its evidence checks."
      >
        <Badge value={r.stopping && r.running ? "Stopping" : r.stage} />
        {r.running ? (
          <button
            disabled={r.stopping}
            className="btn danger"
            onClick={() => C(true)}
          >
            <Square />
            Stop Agent
          </button>
        ) : (
          <button className="btn primary" onClick={() => go(1)}>
            <Plus />
            Find People
          </button>
        )}
      </Heading>
      {!total ? (
        <Empty title="No active run">
          <p>Launch a search to follow each task here.</p>
        </Empty>
      ) : (
        <>
          <div className="grid4">
            <Metric
              title="Tasks processed"
              value={r.done + " / " + total}
              icon={Activity}
            />
            <Metric
              title="Candidates"
              value={
                found +
                (r.running &&
                !["Done", "Not Found", "Skipped (cached)", "Error"].includes(
                  r.stage,
                )
                  ? r.candidates || 0
                  : 0)
              }
              icon={UsersRound}
            />
            <Metric title="Verified" value={r.verified} icon={BadgeCheck} />
            <Metric
              title="Failed"
              value={r.tasks.filter((t) => t.stage === "Error").length}
              icon={Clock3}
            />
          </div>
          <Panel
            title={r.company ? r.company + " · " + r.role : "Preparing search"}
            action={<strong>{pct}%</strong>}
          >
            <div className="progress">
              <i style={{ width: pct + "%" }} />
            </div>
            <div className="grid4 mt-5">
              {[
                ["Stage", r.stage],
                ["Search provider", r.provider],
                ["AI model", r.model],
                ["Attempt", (r.attempt || 0) + " / " + r.limit],
              ].map(([k, v]) => (
                <div key={k}>
                  <p>{k}</p>
                  <strong>{v || "—"}</strong>
                </div>
              ))}
            </div>
            <h4>Search query</h4>
            <code>{r.query || "No query yet"}</code>
          </Panel>
          <div className="grid2 items-start">
            <Panel title="Task status">
              <div className="timeline">
                {r.tasks.map((t, i) => (
                  <div key={i} className="row between">
                    <div>
                      {t.company}
                      <p>{t.role}</p>
                    </div>
                    <Badge value={t.stage} />
                  </div>
                ))}
              </div>
            </Panel>
            <Panel title="Activity log" sub="Latest first · local time">
              <div className="timeline">
                {[...r.log].reverse().map((l, i) => (
                  <div key={i} className="row">
                    <time>{new Date(l.time).toLocaleTimeString()}</time>
                    <div>
                      <strong>{l.stage}</strong>
                      <p>{l.message}</p>
                    </div>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
          <button className="btn self-end" onClick={() => go(3)}>
            Search Results
            <ArrowRight />
          </button>
        </>
      )}
      {confirm && (
        <Modal title="Stop this run?" close={() => C(false)}>
          <p>
            Completed results will be kept. An outstanding request may take time
            to finish.
          </p>
          <div className="row mt-4">
            <button className="btn" onClick={() => C(false)}>
              Cancel
            </button>
            <button className="btn danger" onClick={stop}>
              Confirm stop
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}

export function Settings() {
  const { preferences, theme, setTheme, save } = useApp(),
    [c, S] = useState(preferences);
  const ok =
    valid(c) &&
    c.ttl !== "" &&
    Number.isInteger(+c.ttl) &&
    c.ttl >= 0 &&
    c.ttl <= 720;
  return (
    <>
      <Heading
        title="Settings"
        sub="Preferences are saved in this browser and applied to new searches."
      >
        <button
          className="btn primary"
          disabled={!ok}
          onClick={() => save({ ...c, ttl: +c.ttl, attempts: +c.attempts })}
        >
          <Check />
          Save preferences
        </button>
      </Heading>
      <div className="grid2 items-start">
        <Config config={c} set={S} />
        <div className="stack">
          <Panel title="Appearance">
            <Select
              title="Theme"
              value={theme}
              onChange={setTheme}
              options={[
                ["dark", "Dark"],
                ["light", "Light"],
              ]}
            />
          </Panel>
          <Panel title="Cache & refresh">
            <div className="stack">
              <label>
                Cache lifetime in hours
                <input
                  type="number"
                  min="0"
                  max="720"
                  value={c.ttl}
                  onChange={(e) => S({ ...c, ttl: e.target.value })}
                />
                <small>
                  Set to zero to bypass cached data. Maximum 720 hours.
                </small>
              </label>
              <Select
                title="Refresh workspace data"
                value={c.refresh}
                options={[10, 30, 60, 120].map((n) => [n, n + " seconds"])}
                onChange={(v) => S({ ...c, refresh: +v })}
              />
            </div>
          </Panel>
        </div>
      </div>
      {!ok && <p>Use 1–15 attempts and 0–720 cache hours.</p>}
    </>
  );
}
export function Connections() {
  const { data, services, probes, run, notify } = useApp(),
    [modal, M] = useState(null),
    [testing, T] = useState(""),
    [states, U] = useState({});
  async function test(name) {
    T(name);
    try {
      const r = await request("/connections/" + name, {});
      U((old) => ({ ...old, [name]: r.message }));
      notify(r.message);
      probes();
    } catch (e) {
      notify(e.message, true);
    } finally {
      T("");
    }
  }
  async function credential(e) {
    e.preventDefault();
    const key = e.target.elements.secret?.value;
    try {
      await request("/credentials/" + modal.name, {
        key,
        remove: modal.remove,
      });
      M(null);
      U({});
      notify(
        modal.remove ? "Key removed" : "Saved in Windows Credential Manager",
      );
      probes();
    } catch (e) {
      notify(e.message, true);
    }
  }
  if (!services)
    return (
      <Empty title="Checking local providers">
        <button className="btn" onClick={probes}>
          Retry
        </button>
      </Empty>
    );
  return (
    <>
      <Heading
        title="API & Integrations"
        sub="Manage local tools, free-tier connections and request usage."
      >
        <button
          className="btn"
          onClick={async () => {
            U({});
            await probes();
            notify("Status refreshed");
          }}
        >
          <RefreshCw />
          Refresh
        </button>
      </Heading>
      <div className="notice row">
        <ShieldCheck />
        {services.offline
          ? "Offline mode · cached results and local models"
          : services.local
            ? "Local providers only. Storing a key does not enable hosted requests."
            : "Only accounts marked free-only are eligible. Billing remains under your control."}
      </div>
      <div className="grid3">
        {services.items.map((s) => {
          const name = s.name,
            u = data.usage.find((x) => x.provider_name === name),
            active =
              run.running &&
              (run.provider === name || (s.model && run.model === s.model));
          return (
            <Panel
              key={name}
              title={names[name]}
              sub={s.model ? "AI model" : "Search provider"}
              action={
                <Badge
                  value={states[name] === "Connected" ? "Connected" : s.status}
                />
              }
            >
              <p className="break-all">{s.model || "Public web search"}</p>
              <dl>
                <div>
                  <dt>Activity</dt>
                  <dd>{active ? "Active" : "Inactive"}</dd>
                </div>
                <div>
                  <dt>Requests</dt>
                  <dd>{u?.requests_made || 0}</dd>
                </div>
                <div>
                  <dt>Quota errors</dt>
                  <dd>{u?.rate_limit_errors || 0}</dd>
                </div>
              </dl>
              <div className="row wrap">
                <button
                  className="btn"
                  disabled={!!testing}
                  onClick={() => test(name)}
                >
                  <Wifi />
                  {testing === name ? "Testing…" : "Test connection"}
                </button>
                {s.cloud && (
                  <button className="textlink" onClick={() => M({ name })}>
                    {s.stored ? "Update key" : "Set key"}
                  </button>
                )}
                {s.stored && (
                  <button
                    className="textlink"
                    onClick={() => M({ name, remove: true })}
                  >
                    Remove
                  </button>
                )}
              </div>
              {states[name] && <p className="mt-3">{states[name]}</p>}
            </Panel>
          );
        })}
      </div>
      <Panel
        title="Provider fallback"
        sub="Recent provider changes in this process"
      >
        {services.fallback.length ? (
          services.fallback.map((v, i) => (
            <div className="row py-2" key={i}>
              {v.from}
              <ArrowRight size={15} />
              {v.to} · {v.reason}
            </div>
          ))
        ) : (
          <p>No fallback events recorded.</p>
        )}
      </Panel>
      {modal && (
        <Modal
          title={
            (modal.remove ? "Remove key for " : "Configure ") +
            names[modal.name]
          }
          close={() => M(null)}
        >
          <form onSubmit={credential} className="stack">
            {!modal.remove && (
              <label>
                API key
                <input
                  type="password"
                  required
                  name="secret"
                  autoComplete="new-password"
                />
              </label>
            )}
            <p>
              {modal.remove
                ? "Only the Windows vault entry will be removed. Existing environment settings remain."
                : "Stored in Windows Credential Manager. Hosted requests require an eligible billing-disabled account and explicit free-only configuration in .env."}
            </p>
            <button className="btn primary">
              {modal.remove ? "Confirm removal" : "Save securely"}
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
