import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  ScanSearch,
  Activity,
  UsersRound,
  ListChecks,
  Building2,
  ChartNoAxesCombined,
  Blocks,
  Settings2,
  PanelLeft,
  ChevronRight,
  Search,
  Bell,
  Sun,
  Moon,
  Menu,
  X,
  ChevronsUpDown,
  ShieldCheck,
  ArrowUpRight,
  CheckCircle2,
  AlertTriangle,
  ChevronDown,
  Command,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/manrope/index.css";
import "./styles.css";
import { Overview, Analytics, Companies } from "./insights";
import { Find, Monitor, Settings, Connections } from "./workspace";
import { Results, Reviews } from "./people";
import { request, Context, label, Empty } from "./shared";

import { WorkspaceConnection, disconnect } from "./directory";
import { hosted, owner, guest } from "./visitor";
const workspace = owner ? "Private workspace" : guest ? "Visitor workspace" : "Local workspace";
const pages = [
  "Overview",
  "Find People",
  "Agent Monitor",
  "Search Results",
  "Review Queue",
  "Companies",
  "Analytics",
  "API & Integrations",
  "Settings",
];
const icons = [
  LayoutDashboard,
  ScanSearch,
  Activity,
  UsersRound,
  ListChecks,
  Building2,
  ChartNoAxesCombined,
  Blocks,
  Settings2,
];
const views = [
  Overview,
  Find,
  Monitor,
  Results,
  Reviews,
  Companies,
  Analytics,
  hosted ? WorkspaceConnection : Connections,
  Settings,
];
const pageFromURL = () =>
  Math.max(
    0,
    pages.findIndex(
      (p) => location.hash === "#" + p.toLowerCase().replaceAll(" ", "-"),
    ),
  );
function App() {
  const [page, setPage] = useState(pageFromURL),
    [data, setData] = useState(null),
    [run, setRun] = useState({ stage: "Idle", tasks: [], log: [] }),
    [services, setServices] = useState(null);
  const [theme, themeSet] = useState(localStorage.theme || "dark"),
    [small, collapse] = useState(false),
    [drawer, open] = useState(false),
    [popup, pop] = useState(""),
    [query, Q] = useState(""),
    [toast, T] = useState(null),
    [online, O] = useState(false),
    [filter, F] = useState("");
  const [defaults, D] = useState(JSON.parse(localStorage.defaults || "{}")),
    [form, setForm] = useState({ companies: [], roles: [] });
  const timer = useRef(),
    wasRunning = useRef(false),
    input = useRef();
  function notify(text, error = false) {
    clearTimeout(timer.current);
    T({ text, error });
    timer.current = setTimeout(() => T(null), 4500);
  }
  function setTheme(value) {
    themeSet(value);
    localStorage.theme = value;
  }
  function save(d) {
    D(d);
    localStorage.defaults = JSON.stringify(d);
    notify("Preferences saved");
  }
  function go(index, value = "") {
    F(value);
    setPage(index);
    location.hash = pages[index].toLowerCase().replaceAll(" ", "-");
    open(false);
    pop("");
    Q("");
    window.scrollTo(0, 0);
  }
  async function refresh() {
    try {
      setData(await request("/results"));
      O(true);
    } catch (e) {
      O(false);
      notify(e.message, true);
    }
  }
  async function probes() {
    try {
      setServices(await request("/connections"));
    } catch (e) {
      notify(e.message, true);
    }
  }
  useEffect(() => {
    if (page !== 7) probes();
    function hash() {
      setPage(pageFromURL());
      pop("");
    }
    function key(e) {
      if (e.key === "Escape") {
        pop("");
        open(false);
      }
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        input.current.focus();
      }
    }
    window.addEventListener("hashchange", hash);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("hashchange", hash);
      window.removeEventListener("keydown", key);
    };
  }, []);
  useEffect(() => {
    let live = true,
      timeout;
    async function poll() {
      let delay = 3000;
      try {
        const r = await request("/agent");
        if (!live) return;
        setRun((previous) => previous.running || r.running || previous.stage !== r.stage || previous.log?.at(-1)?.time !== r.log?.at(-1)?.time ? r : previous);
        O(true);
        if (wasRunning.current && !r.running) {
          refresh();
          probes();
          notify("Agent " + r.stage.toLowerCase(), r.stage === "Failed");
        }
        wasRunning.current = r.running;
        delay = r.running ? 800 : 10000;
      } catch {
        if (live) O(false);
      }
      if (live) timeout = setTimeout(poll, delay);
    }
    poll();
    return () => {
      live = false;
      clearTimeout(timeout);
    };
  }, [page]);
  useEffect(() => {
    if (page === 7) probes();
    refresh();
    const id = setInterval(refresh, 1000 * (defaults.refresh || 30));
    return () => clearInterval(id);
  }, [page, defaults.refresh]);

  useEffect(() => { if (!run.running && run.done) refresh(); }, [run.running, run.done]);
  const View = views[page],
    pending = data?.stats.pending_reviews || 0,
    errors = data?.jobs.filter((j) => j.status === "error").length || 0;
  const links = [
    ...pages.map((p, i) => [p, i]),
    ...(data?.people || []).map((p) => [
      p.name + " · " + p.company_name,
      3,
      p.name,
    ]),
    ...(data?.companies || []).map((c) => [c.name, 5, c.name]),
    ...new Set(data?.jobs.map((j) => j.role).filter(Boolean)),
  ]
    .map((x) => (typeof x === "string" ? [x, 3, x] : x))
    .filter(([name]) => name.toLowerCase().includes(query.toLowerCase()))
    .slice(0, 10);
  const preferences = {
    search: "auto",
    ai: "auto",
    mode: "standard",
    ttl: 24,
    refresh: 30,
    threshold: 85,
    attempts: 5,
    ...data?.defaults,
    ...defaults,
  };
  return (
    <Context.Provider
      value={{
        go,
        data,
        run,
        setRun,
        refresh,
        services,
        probes,
        notify,
        preferences,
        save,
        theme,
        setTheme,
        form,
        setForm,
        filter,
        online,
      }}
    >
      <div
        className={
          "shell " +
          theme +
          (small ? " collapsed" : "") +
          (drawer ? " drawer" : "")
        }
        onClick={() => pop("")}
      >
        {drawer && <div className="veil" onClick={() => open(false)} />}
        <aside>
          <div className="brand">
            <div className="mark">
              <ScanSearch size={23} strokeWidth={2.3} />
            </div>
            <strong>
              Role Finder <b>AI</b>
            </strong>
            <button
              className="mobile"
              aria-label="Close menu"
              onClick={() => open(false)}
            >
              <X />
            </button>
          </div>
          <nav>
            {pages.map((name, i) => {
              const Icon = icons[i];
              return (
                <React.Fragment key={name}>
                  {[0, 5, 7].includes(i) && (
                    <small>
                      {i === 0
                        ? "Workspace"
                        : i === 5
                          ? "Intelligence"
                          : "System"}
                    </small>
                  )}
                  <button
                    title={name}
                    className={page === i ? "selected" : ""}
                    onClick={() => go(i)}
                  >
                    <Icon />
                    <span>{name}</span>
                    {i === 4 && pending > 0 && <b>{pending}</b>}
                    {i === 2 && run.running && <i className="dot" />}
                  </button>
                </React.Fragment>
              );
            })}
          </nav>
          <button
            className="local"
            onClick={() => go(7)}
            title="Integration settings"
          >
            <ShieldCheck />
            <span>
              Zero-cost mode
              <small>
                {guest ? "Browser searches" : !services
                  ? "Checking providers"
                  : services.offline
                    ? "Offline"
                    : services.local
                      ? "Local providers"
                      : "Free accounts only"}
              </small>
            </span>
            <ChevronRight size={14} />
          </button>
          <button className="profile" onClick={() => go(8)}>
            <div className="avatar">LW</div>
            <span>
              {workspace}<small>{guest ? "This tab only" : "Personal account"}</small>
            </span>
            <ChevronsUpDown size={16} />
          </button>
        </aside>
        <div className="stage">
          <header onClick={(e) => e.stopPropagation()}>
            <button
              className="icon desktop"
              aria-label="Collapse navigation"
              onClick={() => collapse(!small)}
            >
              <PanelLeft />
            </button>
            <button
              className="icon mobile"
              aria-label="Open menu"
              onClick={() => open(true)}
            >
              <Menu />
            </button>
            <div className="crumb">
              <span>Workspace</span>
              <ChevronRight size={14} />
              <strong>{pages[page]}</strong>
            </div>
            <div className="global">
              <Search size={16} />
              <input
                ref={input}
                placeholder="Search workspace..."
                aria-label="Global search"
                value={query}
                onFocus={() => pop("search")}
                onChange={(e) => {
                  Q(e.target.value);
                  pop("search");
                }}
              />
              <kbd>Ctrl K</kbd>
              {popup === "search" && (
                <div className="popup">
                  {links.length
                    ? links.map(([item, i, value], k) => (
                        <button key={k} onClick={() => go(i, value)}>
                          {item}
                          <ChevronRight size={14} />
                        </button>
                      ))
                    : "No matches"}
                </div>
              )}
            </div>
            <button className="connect" onClick={() => go(7)}>
              <i className={"dot " + (!online ? "bad" : "")} />
              {guest ? "Visitor mode" : online ? "API connected" : "Reconnecting"}
            </button>
            <button
              className="icon"
              title="Switch theme"
              aria-label="Switch theme"
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            >
              {theme === "dark" ? <Sun /> : <Moon />}
            </button>
            <button
              className="icon relative"
              title="Notifications"
              onClick={() => pop(popup === "alerts" ? "" : "alerts")}
            >
              <Bell />
              {(pending + errors > 0 || run.running) && <i />}
            </button>
            <button
              className="avatar"
              title="Profile menu"
              onClick={() => pop(popup === "user" ? "" : "user")}
            >
              LW
            </button>
            {popup === "alerts" && (
              <div className="popup right">
                <h3>Notifications</h3>
                <button onClick={() => go(4)}>
                  {pending} pending reviews
                  <ChevronRight />
                </button>
                <button onClick={() => go(3)}>
                  {errors} failed searches
                  <ChevronRight />
                </button>
                <button onClick={() => go(2)}>
                  Agent · {run.stage}
                  <ChevronRight />
                </button>
              </div>
            )}
            {popup === "user" && (
              <div className="popup right">
                <h3>{workspace}</h3>
                <button onClick={() => go(8)}>
                  Preferences
                  <Settings2 />
                </button>
                {!hosted && <a href="/docs" target="_blank" rel="noreferrer">
                  API documentation <ArrowUpRight />
                </a>}
              </div>
            )}
          </header>
          <main>
            {guest && page===0 && <div className="notice row">
              Your searches and reviews stay in this tab.
              <button className="textlink" onClick={()=>go(7)}>Owner access</button>
            </div>}
            {owner && <div className="notice row">Private workspace on this PC
              <button className="textlink" onClick={disconnect}>Disconnect owner</button>
            </div>}
            {data ? (
              <View key={page + "-" + filter} />
            ) : online ? (
              <div className="skeleton" />
            ) : (
              <Empty title={owner ? "Check your private PC connection" : "Connecting to workspace"}>
                {owner && <button className="btn" onClick={disconnect}>Disconnect owner</button>}
                <button className="btn" onClick={refresh}>
                  Retry
                </button>
              </Empty>
            )}
          </main>
        </div>
        {toast && (
          <div className="toast" role="status">
            {toast.error ? (
              <AlertTriangle color="orange" />
            ) : (
              <CheckCircle2 color="var(--mint)" />
            )}
            {toast.text}
            <button aria-label="Dismiss" onClick={() => T(null)}>
              <X size={15} />
            </button>
          </div>
        )}
      </div>
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")).render(<App />);
