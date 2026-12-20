import React, { createContext, useContext } from "react";
import { Inbox, X, ExternalLink } from "lucide-react";
export const Context = createContext(null),
  useApp = () => useContext(Context);
import {guest,owner,visitorRequest,ownerFetch} from "./visitor";
export async function request(path, body) {
  if (guest) return visitorRequest(path,body);
  const res = owner ? await ownerFetch(path, body) : await fetch(
    path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok) {
    let err = await res.json().catch(() => ({}));
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : "Check your entries and try again",
    );
  }
  return res.json();
}
export const label = (v) =>
  String(v || "Unknown")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
export const date = (v) =>
  v
    ? new Date(v.slice(0, 10) + "T00:00:00").toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "—";
export const unique = (arr) => Array.from(new Set(arr.filter(Boolean)));
export function Heading({ title, sub, children }) {
  return (
    <div className="heading">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="row wrap">{children}</div>
    </div>
  );
}
export function Empty({ title, children }) {
  return (
    <div className="empty">
      <Inbox />
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function Metric({
  icon: Icon,
  title,
  value,
  tone = "var(--accent)",
  detail,
}) {
  return (
    <div className="panel metric" style={{ "--tone": tone }}>
      <div className="symbol">
        <Icon size={18} />
      </div>
      <span>{title}</span>
      <strong>{value}</strong>
      {detail && <p>{detail}</p>}
    </div>
  );
}
export function Badge({ value }) {
  return (
    <span
      className={"badge " + String(value).toLowerCase().replaceAll(" ", "_")}
    >
      {label(value)}
    </span>
  );
}
export function Panel({ title, sub, action, children, cls = "" }) {
  return (
    <section className={"panel " + cls}>
      <div className="panelhead">
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Select({ title, value, onChange, options }) {
  return (
    <label>
      {title}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((x) => {
          const [v, n] = Array.isArray(x) ? x : [x, x];
          return (
            <option key={v} value={v}>
              {n}
            </option>
          );
        })}
      </select>
    </label>
  );
}
export function Modal({ title, close, children }) {
  React.useEffect(() => {
    function key(e) {
      if (e.key === "Escape") close();
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [close]);
  return (
    <div
      className="overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div role="dialog" aria-modal="true" className="panel dialog">
        <div className="panelhead">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
export function Link({ url, children }) {
  return /^https?:\/\//i.test(url || "") ? (
    <a target="_blank" rel="noreferrer" href={url}>
      {children}
      <ExternalLink size={13} />
    </a>
  ) : null;
}
