import React, { useState } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import {
  Building2,
  BriefcaseBusiness,
  UsersRound,
  BadgeCheck,
  Clock3,
  ChartPie,
  Plus,
  ArrowRight,
  ScanSearch,
  Search,
  Target,
  FileQuestion,
  Activity,
} from "lucide-react";
import {
  Heading,
  Panel,
  Empty,
  Metric,
  Select,
  useApp,
  label,
  date,
  unique,
} from "./shared";
import { Table } from "./directory";
import { CandidateTable } from "./people";
const colors = [
  "#9485ff",
  "#37caa0",
  "#f2b668",
  "#67acf8",
  "#ed7b92",
  "#51c7d9",
];
const count = (arr, key) =>
  Object.entries(
    arr.reduce((out, item) => {
      const k = item[key] || "Unknown";
      out[k] = (out[k] || 0) + 1;
      return out;
    }, Object.create(null)),
  )
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);
const pct = (n, t) => (t ? +((100 * n) / t).toFixed(1) + "%" : "—");
const tick = { fontSize: 11, fill: "var(--muted)" },
  tip = (
    <Tooltip
      cursor={{ fill: "var(--hover)" }}
      contentStyle={{
        background: "var(--panel)",
        border: "1px solid var(--line)",
        borderRadius: 10,
        color: "var(--text)",
      }}
      itemStyle={{ color: "var(--text)" }}
    />
  );
function Bars({ title, rows, tone = colors[0], suffix = "" }) {
  return (
    <Panel title={title}>
      {rows.length ? (
        <ResponsiveContainer
          width="100%"
          height={Math.max(172, rows.length * 36)}
        >
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ right: 28, left: 4 }}
          >
            <XAxis
              type="number"
              allowDecimals={false}
              tick={tick}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="name"
              tick={tick}
              width={102}
              axisLine={false}
              tickLine={false}
              tickFormatter={(s) => (s.length > 17 ? s.slice(0, 15) + "…" : s)}
            />
            {tip}
            <Bar
              name={suffix ? "Coverage" : "People"}
              unit={suffix}
              dataKey="value"
              barSize={14}
              radius={[0, 5, 5, 0]}
              fill={tone}
            />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <Empty title="No matching records" />
      )}
    </Panel>
  );
}
function Status({ people, summary }) {
  const items = ["verified", "needs_review", "rejected", "not_found"].map(
    (s, i) => ({
      name: label(s),
      color: [colors[1], colors[2], colors[4], colors[3]][i],
      value: summary ? summary.status[s] : people.filter(
        (p) =>
          (p.verification_status === "pending"
            ? "needs_review"
            : p.verification_status) === s,
      ).length,
    }),
  );
  return (
    <Panel title="Verification status">
      <div className="breakdown">
        <div className="ring">
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie
                data={items}
                dataKey="value"
                innerRadius={59}
                outerRadius={75}
                stroke="none"
                startAngle={90}
                endAngle={-270}
              >
                {items.map((x) => (
                  <Cell key={x.name} fill={x.color} />
                ))}
              </Pie>
              {tip}
            </PieChart>
          </ResponsiveContainer>
          <div>
            <strong>{summary ? summary.stats.identified_people : people.length}</strong>
            <span>People</span>
          </div>
        </div>
        <div className="legend">
          {items.map((x) => (
            <div key={x.name}>
              <i style={{ background: x.color }} />
              {x.name}
              <b>{x.value}</b>
            </div>
          ))}
        </div>
      </div>
    </Panel>
  );
}
function History({ jobs, summary }) {
  const [days, setDays] = useState("7");
  const rows = Array.from({ length: +days }, (_, i) => {
    const d = summary ? new Date(summary.asOf) : new Date();
    d.setUTCDate(d.getUTCDate() - days + 1 + i);
    const iso = d.toISOString().slice(0, 10),
      matches = jobs.filter((j) => j.updated_at?.startsWith(iso));
    return {
      name: date(iso).split(",")[0],
      Searches: summary ? summary.activity[iso]?.searches || 0 : matches.length,
      Matched: summary ? summary.activity[iso]?.matched || 0 : matches.filter((j) => j.status === "done").length,
    };
  });
  return (
    <Panel
      title="Search activity"
      action={
        <Select
          title=""
          value={days}
          onChange={setDays}
          options={["7", "14", "30"].map((d) => [d, "Last " + d + " days"])}
        />
      }
    >
      <div className="keys">
        <i />
        Searches
        <i />
        Matched <span>{summary ? "Through " + summary.asOf : "By latest update"} · UTC</span>
      </div>
      <ResponsiveContainer width="100%" height={184}>
        <AreaChart data={rows} margin={{ top: 10, right: 18, left: -22 }}>
          <defs>
            {colors.slice(0, 2).map((c, i) => (
              <linearGradient
                key={c}
                id={"fill" + i}
                x1="0"
                y1="0"
                x2="0"
                y2="1"
              >
                <stop offset="0%" stopColor={c} stopOpacity=".35" />
                <stop offset="100%" stopColor={c} stopOpacity=".01" />
              </linearGradient>
            ))}
          </defs>
          <CartesianGrid
            strokeDasharray="3 5"
            stroke="var(--line)"
            vertical={false}
          />
          <XAxis
            dataKey="name"
            axisLine={false}
            tickLine={false}
            tick={tick}
            dy={8}
            minTickGap={20}
          />
          <YAxis
            allowDecimals={false}
            axisLine={false}
            tickLine={false}
            tick={tick}
          />
          {tip}
          {["Searches", "Matched"].map((key, i) => (
            <Area
              key={key}
              dataKey={key}
              type="monotone"
              stroke={colors[i]}
              strokeWidth={2.5}
              fill={"url(#fill" + i + ")"}
              dot={{ r: 3, strokeWidth: 2, fill: "var(--panel)" }}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </Panel>
  );
}
function Distributions({ people }) {
  return (
    <div className="grid3">
      <Bars title="People by company" rows={count(people, "company_name")} />
      <Bars
        title="Discovery by role"
        rows={count(people, "requested_role")}
        tone={colors[3]}
      />
      <Bars
        title="Confidence distribution"
        rows={["High", "Medium", "Low", "Unscored"].map((name) => ({
          name,
          value: people.filter((p) => p.confidence_level === name).length,
        }))}
        tone={colors[1]}
      />
    </div>
  );
}
export function Overview() {
  const {
    data: { people, jobs, stats: s, summary },
    go,
  } = useApp();
  return (
    <>
      <Heading
        title="Welcome to Role Finder AI"
        sub="Discover and verify decision-makers across companies using AI-powered research."
      >
        <button className="btn primary" onClick={() => go(1)}>
          <Plus />
          Find People
        </button>
      </Heading>
      <div className="metrics">
        {[
          [Building2, "Total companies", s.total_companies],
          [BriefcaseBusiness, "Roles searched", s.total_roles],
          [UsersRound, "People discovered", s.identified_people],
          [BadgeCheck, "Verified matches", s.verified_matches],
          [Clock3, "Pending reviews", s.pending_reviews],
          [ChartPie, "Search coverage", s.coverage_pct + "%"],
        ].map(([icon, title, value], i) => (
          <Metric
            key={title}
            {...{ icon, title, value }}
            tone={colors[[0, 3, 5, 1, 2, 0][i]]}
          />
        ))}
      </div>
      <div className="wide">
        <History jobs={jobs} summary={summary} />
        <Status people={people} summary={summary} />
      </div>
      <Panel
        title="Recent discoveries"
        sub={summary && "Only selected profiles are public. Totals include private research."}
        action={
          <button className="textlink" onClick={() => go(3)}>
            View all results <ArrowRight />
          </button>
        }
      >
        {summary ? <Table rows={people.slice(0, 5)} /> : <CandidateTable
          compact
          rows={[...people]
            .sort((a, b) => b.checked_date.localeCompare(a.checked_date))
            .slice(0, 5)}
        />}
      </Panel>
      {!summary && <Distributions people={people} />}
    </>
  );
}
export function PublicAnalytics() {
  const { data: { summary, jobs, people } } = useApp();
  return <>
    <Heading title="Analytics" sub={"Research summary through " + summary.asOf + " UTC"} />
    <div className="wide">
      <History jobs={jobs} summary={summary} />
      <Status people={people} summary={summary} />
    </div>
    <div className="grid2">
      <Bars title="Published profiles by company" rows={count(people, "company_name")} />
      <Bars title="Published profiles by title" rows={count(people, "actual_title")} />
    </div>
  </>;
}
export function Analytics() {
  const { data } = useApp(),
    [from, A] = useState(""),
    [to, B] = useState("");
  const within = (s) =>
    (!from || s?.slice(0, 10) >= from) && (!to || s?.slice(0, 10) <= to);
  const jobs = data.jobs.filter((j) => within(j.updated_at)),
    people = data.people.filter((p) => within(p.checked_date));
  const completed = jobs.filter((j) => j.status === "done").length,
    missing = jobs.filter((j) => j.status === "not_found").length;
  return (
    <>
      <Heading
        title="Analytics"
        sub="Searches by latest update and people by last check, in UTC."
      >
        <label>
          From
          <input
            type="date"
            value={from}
            max={to}
            onChange={(e) => A(e.target.value)}
          />
        </label>
        <label>
          To
          <input
            type="date"
            min={from}
            value={to}
            onChange={(e) => B(e.target.value)}
          />
        </label>
        <button
          className="btn"
          onClick={() => {
            A("");
            B("");
          }}
        >
          Reset
        </button>
      </Heading>
      <div className="grid4">
        <Metric icon={Activity} title="Searches" value={jobs.length} />
        <Metric
          icon={Target}
          title="Success rate"
          value={pct(completed, jobs.length)}
          detail="Matched / total"
          tone={colors[1]}
        />
        <Metric
          icon={FileQuestion}
          title="Not found"
          value={missing}
          tone={colors[2]}
        />
        <Metric
          icon={BadgeCheck}
          title="Verified share"
          value={pct(
            people.filter((p) => p.verification_status === "verified").length,
            people.length,
          )}
          detail="No independent accuracy benchmark"
        />
      </div>
      <div className="grid2">
        <Bars
          title="Company coverage"
          suffix="%"
          rows={count(jobs, "company").map((x) => ({
            name: x.name,
            value: Math.round(
              (jobs.filter((j) => j.company === x.name && j.status === "done")
                .length *
                100) /
                x.value,
            ),
          }))}
        />
        <Status people={people} />
      </div>
      <Distributions people={people} />
      <Panel
        title="Provider performance"
        sub="Lifetime request counters across all dates"
      >
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Provider",
                  "Requests",
                  "Success rate",
                  "Failures",
                  "Quota errors",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.usage.map((u) => (
                <tr key={u.id}>
                  <td>{label(u.provider_name)}</td>
                  <td>{u.requests_made}</td>
                  <td>{pct(u.successful_requests, u.requests_made)}</td>
                  <td>{u.failed_requests}</td>
                  <td>{u.rate_limit_errors}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!data.usage.length && <Empty title="No usage recorded" />}
      </Panel>
    </>
  );
}
export function Companies() {
  const { data, go, setForm, filter } = useApp(),
    [q, Q] = useState(filter);
  const rows = data.companies.filter((c) =>
    c.name.toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <>
      <Heading
        title="Companies"
        sub="Explore coverage and continue research by company."
      >
        <input
          aria-label="Filter companies"
          placeholder="Search companies"
          value={q}
          onChange={(e) => Q(e.target.value)}
        />
      </Heading>
      <div className="grid3">
        {rows.map((c) => {
          const jobs = data.jobs.filter((j) => j.company_id === c.id),
            people = data.people.filter((p) => p.company_id === c.id);
          return (
            <Panel
              key={c.id}
              title={c.name}
              sub={
                jobs.length + " roles searched · " + people.length + " people"
              }
              action={<Building2 />}
            >
              <div className="tags">
                {jobs.map((j) => (
                  <span className="chip" key={j.id}>
                    {j.role} · {label(j.status)}
                  </span>
                ))}
              </div>
              <div className="row wrap mt-5">
                <button className="btn" onClick={() => go(3, c.name)}>
                  Results
                </button>
                <button
                  className="textlink"
                  onClick={() => {
                    setForm((f) => ({ ...f, companies: [c.name] }));
                    go(1);
                  }}
                >
                  Find People <ArrowRight />
                </button>
              </div>
            </Panel>
          );
        })}
      </div>
      {!rows.length && (
        <Empty title="No companies found">
          <button className="btn" onClick={() => go(1)}>
            Find People
          </button>
        </Empty>
      )}
    </>
  );
}
