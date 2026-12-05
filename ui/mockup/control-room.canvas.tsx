import {
  Page,
  Text,
  Segmented,
  Select,
  Toggle,
  Button,
  Table,
  Properties,
  Status,
  Metrics,
  Bars,
  LineChart,
  Grid,
  useGrokTheme,
  useState,
  useEffect,
} from "grok/canvas";
import type { ChangeEvent, CSSProperties, KeyboardEvent } from "grok/canvas";

// ---------- types ----------
type Kind = "signal" | "claim" | "gate" | "merge" | "brief" | "telemetry";
type Tone = "success" | "warning" | "danger" | "neutral" | "accent";
type Env = "CI" | "RC" | "Prod-parity";
type Lane = "main" | "ci" | "rc" | "f1" | "f2";
type NodeKind = "cut" | "commit" | "merge" | "rc-fix" | "promote";
type EdgeKind = "branch" | "commit" | "merge-feature" | "rc-fix" | "promote";
type PageId = "project" | "needs" | "new" | "telemetry" | "agents" | "settings";
type TabId = "feed" | "repo" | "c2";
type Ev = { id: number; t: string; kind: Kind; issue?: number; role: string; text: string; branch?: string; tone: Tone };
type Note = { kind: Kind; role: string; issue?: number; text: string; branch?: string; tone?: Tone; from?: string[]; to?: string[] };
type GNode = { id: number; x: number; lane: Lane; kind: NodeKind; label?: string; tag?: string };
type GEdge = { id: number; x1: number; l1: Lane; x2: number; l2: Lane; kind: EdgeKind };
type Graph = {
  x: number; nid: number; nodes: GNode[]; edges: GEdge[]; last: Record<Lane, number>;
  fstep: number; rstep: number; rcN: number; issue: number;
  names: Record<"f1" | "f2", string>; issues: Record<"f1" | "f2", number>; waiting: boolean;
};
type Brief = { id: number; issue: number; title: string; question: string; facts: string; notDecided: string; answer?: string };
type Gate = { env: Env; name: string; status: "pass" | "running" | "fail" };
type Cont = { env: Env; id: string; status: "healthy" | "degraded" | "restarting"; lat: number; cpu: number; rps: number; bad: number };
type Agent = { runs: number; cost: number; issue?: number; lastTick: number };
type Handled = { title: string; detail: string; at: string };
type Sim = {
  step: number; sec: number; eid: number; events: Ev[]; counts: Record<string, number>; flash: string[];
  graph: Graph; approved: boolean; gates: Gate[]; conts: Cont[]; heat: Record<string, number>;
  agents: Record<string, Agent>; spend: number; spendHist: number[]; gateRuns: { pass: number; fail: number };
  spans: number; briefs: Brief[]; handled: Handled[]; created: number;
};

// ---------- constants (all example data) ----------
const REPO = "software-factory";
const ENVS: Env[] = ["CI", "RC", "Prod-parity"];
const ROLES = ["triage", "implementer", "reviewer", "escalation", "orchestrator"];
const ROLE_COST: Record<string, number> = { triage: 0.15, implementer: 0.9, reviewer: 0.3, escalation: 0.1, orchestrator: 0.05 };
const ROLE_ACTS: Record<string, string> = {
  triage: "needs-triage", implementer: "ready, claimed, in-progress, gates-failed, rc-fixing", reviewer: "needs-review",
  escalation: "needs-human", orchestrator: "approved, rc-open, rc-fix-validated, promote-approved",
};
const LABELS: { label: string; role: string }[] = [
  { label: "needs-triage", role: "triage" }, { label: "ready", role: "implementer" }, { label: "claimed", role: "implementer" },
  { label: "in-progress", role: "implementer" }, { label: "gates-failed", role: "implementer" }, { label: "needs-review", role: "reviewer" },
  { label: "needs-human", role: "you" }, { label: "approved", role: "orchestrator" }, { label: "rc-open", role: "orchestrator" },
  { label: "rc-fixing", role: "implementer" }, { label: "rc-fix-validated", role: "orchestrator" }, { label: "promote-approved", role: "you" },
];
const SLUGS = ["invoice-csv", "saved-filters", "reset-expiry", "role-audit", "webhook-retry", "widget-order", "session-banner", "locale-dates", "rate-limit-headers", "bulk-archive"];
const TITLES = ["Export invoices as CSV", "Saved search filters", "Password reset link expiry", "Audit trail for role changes", "Webhook retry policy", "Dashboard widget ordering"];
const SERVICES: Record<Env, string[]> = {
  CI: ["web", "api", "worker", "minio", "postgres", "llm", "otel"],
  RC: ["web", "api", "worker", "minio", "postgres", "llm", "otel"],
  "Prod-parity": ["web", "api", "worker", "minio", "postgres", "otel", "grafana"],
};
const NAME: Record<string, string> = { web: "web", api: "api", worker: "worker", minio: "MinIO", postgres: "Postgres 16", llm: "LLM stub", otel: "OTel collector", grafana: "Grafana" };
const WHAT: Record<string, string> = { web: "Web app", api: "HTTP API", worker: "Background worker", minio: "Object storage", postgres: "Database", llm: "Upstream model stub", otel: "Traces and metrics", grafana: "Dashboards" };
const CPORT: Record<string, string> = { web: "3000", api: "8080", worker: "8080", minio: "9000", postgres: "5432", llm: "11434", otel: "4317", grafana: "3000" };
const BASE_LAT: Record<string, number> = { web: 38, api: 24, worker: 52, minio: 12, postgres: 6, llm: 90, otel: 4, grafana: 30 };
const BASE_RPS: Record<string, number> = { web: 60, api: 110, worker: 25, minio: 40, postgres: 150, llm: 8, otel: 220, grafana: 5 };
const INIT_HEAT: Record<string, number> = {
  "starters/api/src": 1, "starters/api/tests": 2, "starters/web/src": 0, "starters/web/tests": 1,
  "starters/worker/src": 2, "starters/worker/tests": 1, "environments/compose": 2,
  "environments/tests/assert_telemetry.py": 2, "scripts/merge": 0, "scripts/claim": 1,
  "scripts/image-gates": 1, ".github/workflows/gates.yml": 0, "harness/hooks": 0,
};
const LEAVES = Object.keys(INIT_HEAT);
const TREE_PATHS: string[] = (() => {
  const set: Record<string, boolean> = {};
  LEAVES.forEach((p: string) => {
    const seg = p.split("/");
    for (let i = 1; i <= seg.length; i++) set[seg.slice(0, i).join("/")] = true;
  });
  return Object.keys(set).sort();
})();
const GATE_PATH = [
  "environments/compose", "starters/api/tests", "environments/compose",
  "environments/compose", "starters/web/tests", "environments/tests/assert_telemetry.py",
  "environments/compose", "starters/worker/tests", "environments/tests/assert_telemetry.py",
];
const FEATURE_PATHS = ["starters/worker/src", "starters/web/src", "starters/api/src"];
const BASE_SEC = 5 * 3600 + 56 * 60;

// ---------- helpers ----------
function hs(a: number, b: number): number {
  let x = (Math.imul(a + 1, 2654435761) ^ Math.imul(b + 7, 40503)) >>> 0;
  x = Math.imul(x ^ (x >>> 15), 2246822519) >>> 0;
  x = (x ^ (x >>> 13)) >>> 0;
  return (x % 10000) / 10000;
}
function p2(n: number): string { return n < 10 ? "0" + n : String(n); }
function fmt(sec: number): string { return p2(Math.floor(sec / 3600) % 24) + ":" + p2(Math.floor(sec / 60) % 60) + ":" + p2(sec % 60); }
function hostPort(env: Env, id: string): string {
  const off = env === "CI" ? 0 : env === "RC" ? 100 : 200;
  if (id === "web") return String(3000 + off);
  if (id === "api") return String(8080 + off);
  if (id === "worker") return String(8001 + off);
  if (id === "minio") return String(9000 + off);
  if (id === "llm") return String(11434 + (env === "RC" ? 100 : 0));
  if (id === "grafana") return "4000";
  return "internal";
}
function mainTag(g: Graph): string { return "v0." + (g.last.rc >= 0 ? g.rcN - 1 : g.rcN) + ".0"; }
function releaseState(g: Graph, approved: boolean): string {
  if (g.last.rc < 0) return "none open; the next one is cut from ci";
  if (g.waiting && approved) return "promote-approved, orchestrator is merging";
  if (g.waiting) return "rc-fix-validated, waiting for promote-approved";
  const st = g.rstep % 4;
  if (st === 1) return "rc-open, running the :rc image gate";
  if (st === 2) return "rc-fixing, a fix is on the branch";
  return "rc-fix-validated";
}

// ---------- git graph simulation ----------
function cloneG(g: Graph): Graph {
  return { ...g, nodes: [...g.nodes], edges: [...g.edges], last: { ...g.last }, names: { ...g.names }, issues: { ...g.issues } };
}
function addNode(g: Graph, lane: Lane, kind: NodeKind, label?: string, tag?: string) {
  g.nid += 1;
  g.nodes.push({ id: g.nid, x: g.x, lane, kind, label, tag });
}
function addEdge(g: Graph, l1: Lane, kind: EdgeKind, l2: Lane) {
  g.nid += 1;
  g.edges.push({ id: g.nid, x1: g.last[l1], l1, x2: g.x, l2, kind });
}
function growGraph(g0: Graph, approve: boolean): { g: Graph; notes: Note[]; promoted: boolean } {
  const g = cloneG(g0);
  const notes: Note[] = [];
  let promoted = false;
  g.x += 1;
  const fs = g.fstep % 6;
  g.fstep += 1;
  if (fs === 0 || fs === 2) {
    const lane: "f1" | "f2" = fs === 0 ? "f1" : "f2";
    const issue = g.issue;
    g.issue += 1;
    const name = "feature/" + issue + "/" + SLUGS[issue % SLUGS.length];
    g.issues[lane] = issue;
    g.names[lane] = name;
    addNode(g, lane, "cut", "#" + issue);
    addEdge(g, "ci", "branch", lane);
    g.last[lane] = g.x;
    notes.push({ kind: "claim", role: "implementer", issue, branch: name, text: "claimed; branch published from ci", from: ["ready"], to: ["claimed"] });
  } else if (fs === 1 || fs === 4) {
    const lane: "f1" | "f2" = fs === 1 ? "f1" : "f2";
    const issue = g.issues[lane];
    addNode(g, lane, "commit");
    addEdge(g, lane, "commit", lane);
    g.last[lane] = g.x;
    notes.push({ kind: "signal", role: "implementer", issue, branch: g.names[lane], text: "first commit pushed; claimed to in-progress", from: ["claimed"], to: ["in-progress"] });
  } else {
    const lane: "f1" | "f2" = fs === 3 ? "f1" : "f2";
    const issue = g.issues[lane];
    const name = g.names[lane];
    addNode(g, "ci", "merge", "#" + issue);
    addEdge(g, "ci", "commit", "ci");
    addEdge(g, lane, "merge-feature", "ci");
    g.last.ci = g.x;
    g.last[lane] = -1;
    notes.push({ kind: "gate", role: "gates", issue, branch: name, text: "pull request gates green: tests, build, lint, format", tone: "success", from: ["in-progress"], to: ["needs-review"] });
    notes.push({ kind: "signal", role: "reviewer", issue, text: "every acceptance criterion is met; set approved", tone: "success", from: ["needs-review"], to: ["approved"] });
    notes.push({ kind: "merge", role: "orchestrator", issue, branch: name, text: name + " into ci (--no-ff)", tone: "success", from: ["approved"] });
  }
  if (g.x % 3 === 2) {
    const st = g.rstep % 4;
    if (st === 0) {
      g.rcN += 1;
      addNode(g, "rc", "cut", "rc-" + g.rcN);
      addEdge(g, "ci", "branch", "rc");
      g.last.rc = g.x;
      g.rstep += 1;
      notes.push({ kind: "signal", role: "orchestrator", branch: "release-rc-" + g.rcN, text: "cut release-rc-" + g.rcN + " from ci; rc-open", to: ["rc-open"] });
    } else if (st === 1) {
      addNode(g, "rc", "commit", "fix");
      addEdge(g, "rc", "commit", "rc");
      g.last.rc = g.x;
      g.rstep += 1;
      notes.push({ kind: "claim", role: "implementer", branch: "release-rc-" + g.rcN, text: "release fix committed on release-rc-" + g.rcN + " (rc-fixing)", from: ["rc-open"], to: ["rc-fixing"] });
    } else if (st === 2) {
      addNode(g, "ci", "rc-fix", "fix");
      addEdge(g, "ci", "commit", "ci");
      addEdge(g, "rc", "rc-fix", "ci");
      g.last.ci = g.x;
      g.rstep += 1;
      notes.push({ kind: "gate", role: "gates", branch: "release-rc-" + g.rcN, text: ":rc image build, e2e and telemetry assertion pass", tone: "success", from: ["rc-fixing"], to: ["rc-fix-validated"] });
      notes.push({ kind: "merge", role: "orchestrator", branch: "release-rc-" + g.rcN, text: "release-rc-" + g.rcN + " into ci (validated fix, --no-ff)", tone: "success" });
    } else if (!approve) {
      if (!g.waiting) {
        g.waiting = true;
        notes.push({ kind: "brief", role: "orchestrator", branch: "release-rc-" + g.rcN, text: "release-rc-" + g.rcN + " is validated and waiting for promote-approved (needs you)", tone: "warning" });
      }
    } else {
      const tag = "v0." + g.rcN + ".0";
      addNode(g, "ci", "promote", "rc-" + g.rcN);
      addEdge(g, "ci", "commit", "ci");
      addEdge(g, "rc", "promote", "ci");
      addNode(g, "main", "promote", undefined, tag);
      addEdge(g, "main", "commit", "main");
      addEdge(g, "rc", "promote", "main");
      g.last.ci = g.x;
      g.last.main = g.x;
      g.last.rc = -1;
      g.waiting = false;
      g.rstep += 1;
      promoted = true;
      notes.push({ kind: "merge", role: "orchestrator", branch: "release-rc-" + g.rcN, text: "release-rc-" + g.rcN + " into ci, then into main; tagged " + tag, tone: "success", from: ["rc-fix-validated", "promote-approved"] });
    }
  }
  g.nodes = g.nodes.filter((n: GNode) => n.x > g.x - 40);
  g.edges = g.edges.filter((e: GEdge) => e.x2 > g.x - 40);
  return { g, notes, promoted };
}
function initGraph(): Graph {
  let g: Graph = {
    x: 0, nid: 2,
    nodes: [{ id: 1, x: 0, lane: "main", kind: "commit", label: "init" }, { id: 2, x: 0, lane: "ci", kind: "commit" }],
    edges: [], last: { main: 0, ci: 0, rc: -1, f1: -1, f2: -1 }, fstep: 0, rstep: 0, rcN: 1, issue: 62,
    names: { f1: "feature/none", f2: "feature/none" }, issues: { f1: 0, f2: 0 }, waiting: false,
  };
  for (let i = 0; i < 300; i++) {
    g = growGraph(g, g.x < 20).g;
    if (g.waiting && g.x >= 24) break;
  }
  return g;
}

// ---------- whole simulation ----------
function pushNotes(s: Sim, notes: Note[]): Sim {
  let eid = s.eid;
  const counts: Record<string, number> = { ...s.counts };
  const agents: Record<string, Agent> = { ...s.agents };
  const flash: string[] = [];
  let spend = s.spend;
  const evs: Ev[] = [];
  notes.forEach((n: Note) => {
    eid += 1;
    evs.push({ id: eid, t: fmt(s.sec), kind: n.kind, issue: n.issue, role: n.role, text: n.text, branch: n.branch, tone: n.tone ?? "neutral" });
    (n.from ?? []).forEach((f: string) => { if ((counts[f] ?? 0) > 0) { counts[f] -= 1; flash.push(f); } });
    (n.to ?? []).forEach((t: string) => { counts[t] = (counts[t] ?? 0) + 1; flash.push(t); });
    const a = agents[n.role];
    if (a) {
      const c = Math.round(ROLE_COST[n.role] * (0.6 + hs(eid, 3)) * 100) / 100;
      agents[n.role] = { ...a, issue: n.issue, lastTick: s.step, runs: a.runs + 1, cost: a.cost + c };
      spend += c;
    }
  });
  return { ...s, eid, counts, agents, spend, flash, events: [...evs.reverse(), ...s.events].slice(0, 90) };
}
function initSim(): Sim {
  const conts: Cont[] = [];
  ENVS.forEach((env: Env) => SERVICES[env].forEach((id: string) => conts.push({ env, id, status: "healthy", lat: BASE_LAT[id], cpu: 20, rps: BASE_RPS[id], bad: 0 })));
  const gates: Gate[] = [];
  const gateNames: Record<Env, string[]> = {
    CI: ["image build :ci", "integration suite", "collector up"],
    RC: ["image build :rc", "e2e suite", "telemetry assertion"],
    "Prod-parity": ["image build :prod", "smoke suite", "telemetry assertion"],
  };
  ENVS.forEach((env: Env) => gateNames[env].forEach((name: string) => gates.push({ env, name, status: "pass" })));
  const agents: Record<string, Agent> = {
    triage: { runs: 31, cost: 6.8, lastTick: -99 }, implementer: { runs: 58, cost: 54.2, lastTick: -99 },
    reviewer: { runs: 27, cost: 14.1, lastTick: -99 }, escalation: { runs: 9, cost: 2.9, lastTick: -99 },
    orchestrator: { runs: 44, cost: 8.4, lastTick: -99 },
  };
  const hist: number[] = [];
  for (let i = 0; i < 24; i++) hist.push(Math.round((80.4 + (6 * i) / 23) * 100) / 100);
  const base: Ev[] = [
    { id: 7, t: "05:55:48", kind: "claim", issue: 45, role: "implementer", text: "claimed again after the previous claim expired (2 h, no commit)", tone: "neutral" },
    { id: 6, t: "05:55:35", kind: "signal", issue: 46, role: "reviewer", text: "every acceptance criterion is met; set approved", tone: "success" },
    { id: 5, t: "05:55:20", kind: "brief", role: "orchestrator", text: "release-rc-3 is validated and waiting for promote-approved (needs you)", tone: "warning" },
    { id: 4, t: "05:55:00", kind: "merge", role: "orchestrator", text: "release-rc-3 into ci (validated fix, --no-ff)", tone: "success" },
    { id: 3, t: "05:54:30", kind: "gate", role: "gates", text: ":rc image build, e2e and telemetry assertion pass", tone: "success" },
    { id: 2, t: "05:54:02", kind: "brief", issue: 47, role: "escalation", text: "wrote Brief: banner threshold is 2 or 5 minutes? Waiting for you", tone: "warning" },
    { id: 1, t: "05:53:40", kind: "signal", issue: 47, role: "triage", text: "a decision is missing; needs-triage to needs-human", tone: "neutral" },
  ];
  return {
    step: 0, sec: BASE_SEC, eid: 7, events: base,
    counts: { "needs-triage": 2, ready: 3, claimed: 1, "in-progress": 2, "gates-failed": 1, "needs-review": 1, "needs-human": 1, approved: 1, "rc-open": 0, "rc-fixing": 0, "rc-fix-validated": 1, "promote-approved": 0 },
    flash: [], graph: initGraph(), approved: false, gates, conts, heat: { ...INIT_HEAT }, agents, spend: 86.4, spendHist: hist,
    gateRuns: { pass: 212, fail: 31 }, spans: 184200, handled: [], created: 0,
    briefs: [{ id: 1, issue: 47, title: "Session timeout banner", question: "Should the banner appear 2 minutes or 5 minutes before timeout?", facts: "The outcome says the user is warned before the session ends. Criterion 1 says 2 minutes. A comment cites a design note that says 5 minutes. No gate has run.", notDecided: "Which threshold to write into the acceptance criteria." }],
  };
}
function advance(s: Sim): Sim {
  const step = s.step + 1;
  const sec = s.sec + 5;
  const notes: Note[] = [];
  const gr = growGraph(s.graph, s.approved);
  gr.notes.forEach((n: Note) => notes.push(n));
  const heat: Record<string, number> = { ...s.heat };
  const bump = (path: string) => {
    heat[path] = (heat[path] ?? 0) + 1;
    if (heat[path] === 3) notes.push({ kind: "telemetry", role: "feedback", issue: 300 + step, text: "telemetry-feedback opened a needs-triage issue: Hot spot: " + path, tone: "warning", to: ["needs-triage"] });
  };
  const gateRuns = { ...s.gateRuns };
  let gates: Gate[] = s.gates.map((gt: Gate, gi: number) => {
    const h = hs(step, gi);
    if (gt.status === "running") {
      const failP = gt.env === "Prod-parity" ? 0.04 : 0.1;
      if (h < failP) {
        gateRuns.fail += 1;
        notes.push({ kind: "gate", role: "gates", text: gt.env + " · " + gt.name + ": fail", tone: "danger", from: ["in-progress"], to: ["gates-failed"] });
        bump(GATE_PATH[gi]);
        return { ...gt, status: "fail" as const };
      }
      gateRuns.pass += 1;
      notes.push({ kind: "gate", role: "gates", text: gt.env + " · " + gt.name + ": pass", tone: "success" });
      return { ...gt, status: "pass" as const };
    }
    if (gt.status === "fail") {
      notes.push({ kind: "signal", role: "implementer", text: gt.env + " · " + gt.name + ": fixed and pushed, green again", tone: "success", from: ["gates-failed"], to: ["in-progress"] });
      return { ...gt, status: "pass" as const };
    }
    if (gt.env !== "Prod-parity" && h > 0.94) return { ...gt, status: "running" as const };
    return gt;
  });
  if (gr.promoted) {
    gates = gates.map((gt: Gate) => (gt.env === "Prod-parity" ? { ...gt, status: "running" as const } : gt));
    notes.push({ kind: "gate", role: "gates", text: "main: :prod image build and smoke started" });
  }
  if (step % 9 === 4) {
    const issue = s.graph.issues.f2 || undefined;
    gateRuns.fail += 1;
    notes.push({ kind: "gate", role: "gates", issue, text: "feature behaviour tests failed", tone: "danger", from: ["in-progress"], to: ["gates-failed"] });
    bump(FEATURE_PATHS[Math.floor(hs(step, 5) * 3)]);
  }
  if (step % 9 === 7) notes.push({ kind: "signal", role: "implementer", text: "feature branch fixed and pushed; gates-failed to in-progress", tone: "success", from: ["gates-failed"], to: ["in-progress"] });
  if (step % 4 === 2) notes.push({ kind: "signal", role: "you", issue: 100 + step, text: "opened a request: " + TITLES[Math.floor(step / 4) % TITLES.length], to: ["needs-triage"] });
  if (step % 4 === 0) notes.push({ kind: "signal", role: "triage", issue: 98 + step, text: "wrote acceptance criteria; needs-triage to ready", from: ["needs-triage"], to: ["ready"] });
  let spans = s.spans;
  const conts: Cont[] = s.conts.map((c: Cont, i: number) => {
    const base = BASE_LAT[c.id];
    if (c.bad > 0) {
      const bad = c.bad - 1;
      if (bad === 0) {
        notes.push({ kind: "telemetry", role: "collector", text: c.env + " · " + NAME[c.id] + " recovered", tone: "success" });
        return { ...c, bad: 0, status: "healthy" as const, lat: base, cpu: 22 };
      }
      return { ...c, bad, lat: base * 3 };
    }
    if (hs(step, 200 + i) < 0.02) {
      const st = hs(step, 300 + i) < 0.5 ? ("degraded" as const) : ("restarting" as const);
      notes.push({ kind: "telemetry", role: "collector", text: c.env + " · " + NAME[c.id] + " is " + st, tone: "warning" });
      return { ...c, bad: hs(step, 400 + i) < 0.5 ? 2 : 3, status: st, lat: base * 4, cpu: 92 };
    }
    const rps = Math.round(BASE_RPS[c.id] * (0.6 + 0.8 * hs(step, i + 70)));
    if (c.id === "api" || c.id === "web" || c.id === "worker") spans += rps;
    return { ...c, status: "healthy" as const, lat: Math.round(base * (0.8 + 0.5 * hs(step, i + 10))), cpu: Math.round(8 + 50 * hs(step, i + 40)), rps };
  });
  let briefs = s.briefs;
  if (step === 14 || step === 40) {
    const issue = 200 + step;
    const b: Brief = step === 14
      ? { id: 2, issue, title: "Export scope for archived accounts", question: "Should exports include archived accounts by default?", facts: "The outcome says export all accounts. Criterion 2 says active accounts only. No test exists for either.", notDecided: "Which scope the acceptance criteria should name." }
      : { id: 3, issue, title: "Retry limit on webhook delivery", question: "Is 6 retries a hard limit or a default?", facts: "Criterion 2 says an endpoint is marked unhealthy after 6 failures. A comment asks for a per-endpoint setting.", notDecided: "Whether the limit is configurable." };
    briefs = [...briefs, b];
    notes.push({ kind: "brief", role: "escalation", issue, text: "wrote Brief: " + b.title + ". Waiting for you", tone: "warning", from: ["needs-triage"], to: ["needs-human"] });
  }
  const handled = gr.promoted
    ? [{ title: "release-rc-" + gr.g.rcN + " merged and tagged", detail: "The orchestrator merged it into ci and main and tagged v0." + gr.g.rcN + ".0.", at: fmt(sec) }, ...s.handled]
    : s.handled;
  const moved: Sim = { ...s, step, sec, graph: gr.g, heat, gates, gateRuns, conts, spans, briefs, handled, approved: gr.promoted ? false : s.approved };
  const nx = pushNotes(moved, notes);
  return { ...nx, spendHist: [...s.spendHist.slice(-23), Math.round(nx.spend * 100) / 100] };
}

function kindLabel(k: Kind): string {
  if (k === "signal") return "signal";
  if (k === "claim") return "claim";
  if (k === "gate") return "gate";
  if (k === "merge") return "merge";
  if (k === "brief") return "brief";
  return "telemetry";
}

// ---------- the app ----------
export default function App() {
  const theme = useGrokTheme();
  const [sim, setSim] = useState<Sim>(initSim);
  const [live, setLive] = useState<boolean>(true);
  const [speedKey, setSpeedKey] = useState<string>("1x");
  const [page, setPage] = useState<PageId>("project");
  const [tab, setTab] = useState<TabId>("feed");
  const [filter, setFilter] = useState<string>("all");
  const [selId, setSelId] = useState<number | null>(null);
  const [env, setEnv] = useState<string>("RC");
  const [needView, setNeedView] = useState<string>("open");
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [repoOpen, setRepoOpen] = useState<boolean>(false);
  const [form, setForm] = useState<{ outcome: string; criteria: string; notes: string }>({ outcome: "", criteria: "", notes: "" });

  const speed = speedKey === "4x" ? 4 : speedKey === "2x" ? 2 : 1;
  useEffect(() => {
    if (!live) return undefined;
    const id = setInterval(() => setSim((s: Sim) => advance(s)), Math.round(2200 / speed));
    return () => clearInterval(id);
  }, [live, speed]);

  const g = sim.graph;
  const openBriefs = sim.briefs.filter((b: Brief) => !b.answer);
  const waiting = g.waiting && !sim.approved;
  const needsCount = openBriefs.length + (waiting ? 1 : 0);
  const pulse = sim.step % 2 === 0;
  const seq = theme.dataviz.sequential;
  const cat = theme.dataviz.categorical;

  const small: CSSProperties = { ...theme.font.label, color: theme.text.tertiary };
  const body: CSSProperties = { ...theme.font.body2, color: theme.text.primary };
  const mono: CSSProperties = { ...theme.font.label, fontFamily: theme.font.mono, color: theme.text.tertiary };
  const row: CSSProperties = { display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" };
  const card: CSSProperties = { border: "1px solid " + theme.border.default, borderRadius: theme.radius.lg, padding: 14, display: "flex", flexDirection: "column", gap: 10 };
  const textarea: CSSProperties = { ...theme.font.body2, color: theme.text.primary, background: "transparent", border: "1px solid " + theme.border.default, borderRadius: theme.radius.md, padding: 10, width: "100%", boxSizing: "border-box", minHeight: 76, fontFamily: theme.font.family, resize: "vertical" };
  const sc = (st: string): string => (st === "healthy" || st === "pass" ? theme.text.success : st === "degraded" || st === "running" ? theme.text.warning : theme.text.danger);

  const goPage = (p: PageId, t?: TabId) => { setPage(p); if (t) setTab(t); };
  const NAV: { id: string; label: string; key: string; page: PageId; tab?: TabId; badge?: number }[] = [
    { id: "needs", label: "Needs you", key: "1", page: "needs", badge: needsCount },
    { id: "new", label: "New request", key: "2", page: "new" },
    { id: "signals", label: "Signals", key: "3", page: "project", tab: "feed" },
    { id: "releases", label: "Releases", key: "4", page: "project", tab: "repo" },
    { id: "envs", label: "Environments", key: "5", page: "project", tab: "c2" },
    { id: "telemetry", label: "Telemetry", key: "6", page: "telemetry" },
    { id: "agents", label: "Agents", key: "7", page: "agents" },
    { id: "settings", label: "Settings", key: "8", page: "settings" },
  ];
  const navActive = (n: { page: PageId; tab?: TabId }): boolean => (n.page === "project" ? page === "project" && tab === n.tab : page === n.page);
  const pageLabel = page === "needs" ? "Needs you" : page === "new" ? "New request" : page === "telemetry" ? "Telemetry" : page === "agents" ? "Agents" : page === "settings" ? "Settings" : tab === "feed" ? "Signals" : tab === "repo" ? "Releases" : "Environments";

  // ----- actions (example only) -----
  const approvePromote = () => {
    setSim((s: Sim) => {
      if (!s.graph.waiting || s.approved) return s;
      const n: Note = { kind: "signal", role: "you", branch: "release-rc-" + s.graph.rcN, text: "added promote-approved on release-rc-" + s.graph.rcN, tone: "success", to: ["promote-approved"] };
      const next = pushNotes({ ...s, approved: true }, [n]);
      return { ...next, handled: [{ title: "Promotion of release-rc-" + s.graph.rcN + " approved", detail: "You added promote-approved. The orchestrator merges at its next release step.", at: fmt(s.sec) }, ...s.handled] };
    });
  };
  const answerBrief = (id: number) => {
    const text = (drafts[id] ?? "").trim();
    if (!text) return;
    setSim((s: Sim) => {
      const b = s.briefs.find((x: Brief) => x.id === id);
      if (!b || b.answer) return s;
      const n: Note = { kind: "brief", role: "you", issue: b.issue, text: "answered the brief: " + text.slice(0, 80) + "; needs-human to ready", tone: "success", from: ["needs-human"], to: ["ready"] };
      const next = pushNotes({ ...s, briefs: s.briefs.map((x: Brief) => (x.id === id ? { ...x, answer: text } : x)) }, [n]);
      return { ...next, handled: [{ title: "#" + b.issue + " " + b.title, detail: "Your answer: " + text, at: fmt(s.sec) }, ...s.handled] };
    });
    setDrafts((d: Record<number, string>) => ({ ...d, [id]: "" }));
  };
  const fileIssue = () => {
    const outcome = form.outcome.trim();
    if (outcome.length < 4) return;
    setSim((s: Sim) => {
      const issue = 500 + s.created;
      const n: Note = { kind: "signal", role: "you", issue, text: "opened a request: " + (outcome.length > 70 ? outcome.slice(0, 67) + "..." : outcome), to: ["needs-triage"] };
      return { ...pushNotes(s, [n]), created: s.created + 1 };
    });
    setForm({ outcome: "", criteria: "", notes: "" });
    setPage("project");
    setTab("feed");
    setFilter("all");
  };

  // ----- keyboard -----
  const visibleEvents = sim.events.filter((e: Ev) => {
    if (filter === "signals") return e.kind === "signal" || e.kind === "claim";
    if (filter === "gates") return e.kind === "gate" || e.kind === "telemetry";
    if (filter === "merges") return e.kind === "merge";
    if (filter === "briefs") return e.kind === "brief";
    return true;
  });
  const selected = sim.events.find((e: Ev) => e.id === selId) ?? visibleEvents[0];
  const onKey = (e: KeyboardEvent) => {
    const tgt = e.target as unknown as { tagName?: string };
    const tag = (tgt.tagName ?? "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    const k = e.key.toLowerCase();
    const hit = NAV.find((n) => n.key === k);
    if (hit) { goPage(hit.page, hit.tab); return; }
    if (k === "f") goPage("project", "feed");
    else if (k === "r") goPage("project", "repo");
    else if (k === "c") goPage("project", "c2");
    else if (k === "p") setLive((v: boolean) => !v);
    else if ((k === "j" || k === "k") && page === "project" && tab === "feed" && visibleEvents.length > 0) {
      const idx = Math.max(0, visibleEvents.findIndex((x: Ev) => selected !== undefined && x.id === selected.id));
      const next = k === "j" ? Math.min(visibleEvents.length - 1, idx + 1) : Math.max(0, idx - 1);
      setSelId(visibleEvents[next].id);
    }
  };

  // ----- sidebar -----
  const sidebar = (
    <div style={{ flex: "1 1 200px", maxWidth: 240, boxSizing: "border-box", background: theme.bg.subtle, borderRight: "1px solid " + theme.border.subtle, padding: 10, display: "flex", flexDirection: "column", gap: 4 }}>
      <div role="button" onClick={() => setRepoOpen((v: boolean) => !v)} style={{ cursor: "pointer", padding: "8px 10px", borderRadius: theme.radius.md, border: "1px solid " + theme.border.default, background: theme.bg.base, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <div>
          <div style={{ ...theme.font.body2, color: theme.text.primary, fontWeight: theme.weight.semibold }}>{REPO}</div>
          <div style={small}>example project</div>
        </div>
        <span style={small}>{repoOpen ? "▴" : "▾"}</span>
      </div>
      {repoOpen ? (
        <div style={{ ...card, padding: 8, gap: 4 }}>
          <div style={body}>✓ {REPO}</div>
          <div style={small}>example-api: not connected</div>
          <div style={small}>example-web: not connected</div>
        </div>
      ) : null}
      <div style={{ height: 6 }} />
      {NAV.map((n) => {
        const active = navActive(n);
        return (
          <div key={n.id} role="button" onClick={() => goPage(n.page, n.tab)} style={{ cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, padding: "6px 10px", borderRadius: theme.radius.md, background: active ? theme.fill.secondary : "transparent" }}>
            <span style={{ ...theme.font.body2, color: active ? theme.text.primary : theme.text.secondary, fontWeight: active ? theme.weight.medium : theme.weight.regular }}>{n.label}</span>
            <span style={{ display: "flex", gap: 6, alignItems: "center" }}>
              {n.badge ? <Status tone="danger">{n.badge}</Status> : null}
              <span style={mono}>{n.key}</span>
            </span>
          </div>
        );
      })}
      {needsCount > 0 ? (
        <div style={{ ...card, padding: 10, gap: 8, marginTop: 8 }}>
          <div style={small}>Needs you now</div>
          {waiting ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={body}>release-rc-{g.rcN} is validated</div>
              <div style={row}><Button label="Add promote-approved" variant="primary" onClick={approvePromote} /></div>
            </div>
          ) : null}
          {openBriefs.map((b: Brief) => (
            <div key={b.id} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={body}>#{b.issue} needs an answer</div>
              <div style={row}><Button label="Answer" onClick={() => { setNeedView("open"); goPage("needs"); }} /></div>
            </div>
          ))}
        </div>
      ) : null}
      <div style={{ ...small, marginTop: 8 }}>Keys: 1–8 sidebar · F R C tabs · J K feed · P pause. Click the app first.</div>
    </div>
  );

  // ----- top bar and tabs -----
  const topBar = (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", justifyContent: "space-between", padding: "10px 16px", borderBottom: "1px solid " + theme.border.subtle }}>
      <div style={{ ...theme.font.body2, color: theme.text.secondary }}>
        {REPO} / <span style={{ color: theme.text.primary, fontWeight: theme.weight.medium }}>{pageLabel}</span>
      </div>
      <div style={row}>
        <span style={{ display: "inline-block", width: 8, height: 8, borderRadius: 4, background: live ? theme.text.success : theme.text.tertiary, opacity: live && !pulse ? 0.35 : 1, transition: "opacity 0.6s" }} />
        <span style={small}>{live ? "Live (simulated)" : "Paused"} · example data · {fmt(sim.sec)} UK</span>
        <Button label={live ? "Pause" : "Resume"} onClick={() => setLive((v: boolean) => !v)} icon={live ? undefined : "play"} />
      </div>
    </div>
  );
  const TABS: { id: TabId; label: string; key: string }[] = [
    { id: "feed", label: "Feed", key: "F" },
    { id: "repo", label: "Repo trees", key: "R" },
    { id: "c2", label: "C2 architecture", key: "C" },
  ];
  const tabBar = (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 4, padding: "0 12px", borderBottom: "1px solid " + theme.border.default }}>
      {TABS.map((t) => {
        const active = page === "project" && tab === t.id;
        return (
          <div key={t.id} role="button" onClick={() => goPage("project", t.id)} style={{ cursor: "pointer", padding: "10px 12px", borderBottom: "2px solid " + (active ? theme.text.primary : "transparent"), marginBottom: -1, display: "flex", gap: 8, alignItems: "center" }}>
            <span style={{ ...theme.font.body2, color: active ? theme.text.primary : theme.text.secondary, fontWeight: active ? theme.weight.medium : theme.weight.regular }}>{t.label}</span>
            <span style={mono}>{t.key}</span>
          </div>
        );
      })}
    </div>
  );

  // ----- FEED -----
  const counts = sim.counts;
  const feedView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(118px, 1fr))", gap: 8 }}>
        {LABELS.map((l) => {
          const flashed = sim.flash.indexOf(l.label) >= 0;
          return (
            <div key={l.label} style={{ border: "1px solid " + (flashed ? theme.border.focus : theme.border.subtle), borderRadius: theme.radius.md, padding: "6px 10px", background: flashed ? theme.fill.secondary : theme.bg.base, transition: "background 0.6s" }}>
              <div style={{ ...theme.font.heading3, color: theme.text.primary }}>{counts[l.label] ?? 0}</div>
              <div style={body}>{l.label}</div>
              <div style={small}>{l.role}</div>
            </div>
          );
        })}
      </div>
      <Segmented
        options={[
          { value: "all", label: "All", count: sim.events.length },
          { value: "signals", label: "Signals and claims" },
          { value: "gates", label: "Gates and telemetry" },
          { value: "merges", label: "Merges" },
          { value: "briefs", label: "Briefs" },
        ]}
        value={filter}
        onChange={(v: string) => setFilter(v)}
      />
      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, alignItems: "flex-start" }}>
        <div style={{ flex: "3 1 420px", minWidth: 0, border: "1px solid " + theme.border.default, borderRadius: theme.radius.lg, maxHeight: 460, overflowY: "auto" }}>
          {visibleEvents.map((ev: Ev) => {
            const isSel = selected !== undefined && ev.id === selected.id;
            const fresh = ev.t === fmt(sim.sec) && sim.step > 0;
            return (
              <div key={ev.id} onClick={() => setSelId(ev.id)} style={{ cursor: "pointer", display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", padding: "6px 10px", borderBottom: "1px solid " + theme.border.subtle, borderLeft: "2px solid " + (fresh ? cat[0] : "transparent"), background: isSel ? theme.fill.secondary : "transparent" }}>
                <span style={mono}>{ev.t}</span>
                <Status tone={ev.tone}>{kindLabel(ev.kind)}</Status>
                {ev.issue ? <span style={{ ...body, color: theme.text.secondary }}>#{ev.issue}</span> : null}
                <span style={{ ...body, flex: "1 1 200px" }}>{ev.text}</span>
                <span style={small}>{ev.role}</span>
              </div>
            );
          })}
        </div>
        {selected ? (
          <div style={{ ...card, flex: "1 1 220px", minWidth: 0 }}>
            <div style={small}>Selected event · J and K move</div>
            <div style={body}>{selected.text}</div>
            <Properties items={[
              { label: "Time (UK)", value: selected.t },
              { label: "Kind", value: <Status tone={selected.tone}>{kindLabel(selected.kind)}</Status> },
              { label: "Role", value: selected.role },
              { label: "Issue", value: selected.issue ? "#" + selected.issue : "none" },
              { label: "Branch", value: selected.branch ?? "none" },
            ]} />
            <div style={small}>Agents never message each other. This stream is the labels, claims, checks and merges they leave in GitHub.</div>
          </div>
        ) : null}
      </div>
    </div>
  );

  // ----- REPO TREES -----
  const xmin = g.x - 23;
  const gx = (x: number): number => 170 + (Math.max(x, xmin - 0.5) - xmin) * 33;
  const LANE_Y: Record<Lane, number> = { main: 40, ci: 100, rc: 160, f1: 220, f2: 270 };
  const edgeColor = (k: EdgeKind): string => (k === "merge-feature" ? cat[0] : k === "rc-fix" ? cat[1] : k === "promote" ? cat[2] : k === "branch" ? theme.border.strong : theme.text.tertiary);
  const nodeColor = (k: NodeKind): string => (k === "merge" ? cat[0] : k === "rc-fix" ? cat[1] : k === "promote" ? cat[2] : theme.text.secondary);
  const laneActive: Record<Lane, boolean> = { main: true, ci: true, rc: g.last.rc >= 0, f1: g.last.f1 >= 0, f2: g.last.f2 >= 0 };
  const laneName: Record<Lane, string> = { main: "main", ci: "ci", rc: "release-rc-" + g.rcN, f1: g.names.f1, f2: g.names.f2 };
  const lanes: Lane[] = ["main", "ci", "rc", "f1", "f2"];
  const edgePath = (e: GEdge): string => {
    const x1 = gx(e.x1);
    const x2 = gx(e.x2);
    const y1 = LANE_Y[e.l1];
    const y2 = LANE_Y[e.l2];
    if (y1 === y2) return "M" + x1 + "," + y1 + " L" + x2 + "," + y2;
    const xm = (x1 + x2) / 2;
    return "M" + x1 + "," + y1 + " C" + xm + "," + y1 + " " + xm + "," + y2 + " " + x2 + "," + y2;
  };
  const lastCi = g.nodes.filter((n: GNode) => n.lane === "ci" && n.label).slice(-1)[0];
  const graphCard = (
    <div style={card}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ ...theme.font.heading3, color: theme.text.primary }}>Branch graph</div>
        <div style={small}>Release: {releaseState(g, sim.approved)}</div>
      </div>
      <svg viewBox="0 0 1000 310" width="100%" role="img" aria-label="Git branch graph of main, ci, a release branch and feature branches">
        {lanes.map((l: Lane) => (
          <g key={l}>
            <line x1={160} x2={985} y1={LANE_Y[l]} y2={LANE_Y[l]} stroke={theme.border.subtle} strokeWidth={1} />
            <text x={10} y={LANE_Y[l] + 4} fontSize={11} fontFamily={theme.font.family} fill={theme.text.primary} opacity={laneActive[l] ? 1 : 0.4}>{laneName[l].length > 24 ? laneName[l].slice(0, 23) + "…" : laneName[l]}</text>
          </g>
        ))}
        {g.edges.map((e: GEdge) => (
          <path key={e.id} d={edgePath(e)} fill="none" stroke={edgeColor(e.kind)} strokeWidth={e.kind === "commit" ? 2 : 2.5} strokeDasharray={e.kind === "branch" ? "4 3" : undefined} />
        ))}
        {g.nodes.map((n: GNode) => {
          const newest = n.x === g.x;
          const r = newest ? (pulse ? 8 : 5.5) : 5;
          return (
            <g key={n.id}>
              <circle cx={gx(n.x)} cy={LANE_Y[n.lane]} r={r} fill={theme.bg.base} stroke={nodeColor(n.kind)} strokeWidth={2.5} />
              {n.label || n.tag ? (
                <text x={gx(n.x)} y={LANE_Y[n.lane] - 12} fontSize={10} textAnchor="middle" fontFamily={theme.font.family} fill={theme.text.secondary}>{n.tag ?? n.label}</text>
              ) : null}
            </g>
          );
        })}
        <line x1={gx(g.x)} x2={gx(g.x)} y1={14} y2={296} stroke={theme.border.weak} strokeDasharray="2 4" />
        <text x={gx(g.x)} y={10} fontSize={10} textAnchor="middle" fontFamily={theme.font.family} fill={theme.text.tertiary}>now</text>
      </svg>
      <div style={row}>
        {[
          { c: cat[0], t: "feature into ci (--no-ff)" },
          { c: cat[1], t: "validated rc fix into ci" },
          { c: cat[2], t: "rc into ci and main (promote-approved)" },
          { c: theme.border.strong, t: "branch cut" },
        ].map((i: { c: string; t: string }) => (
          <span key={i.t} style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <span style={{ display: "inline-block", width: 18, height: 3, background: i.c, borderRadius: 2 }} />
            <span style={small}>{i.t}</span>
          </span>
        ))}
        <span style={small}>✕ main into ci: never drawn; a hook refuses it</span>
      </div>
      {waiting ? (
        <div style={row}>
          <Button label="Add promote-approved" variant="primary" onClick={approvePromote} />
          <span style={small}>You add the label. The orchestrator does both merges and the tag.</span>
        </div>
      ) : null}
    </div>
  );
  const dirHeat = (p: string): number => LEAVES.filter((l: string) => l === p || l.indexOf(p + "/") === 0).reduce((a: number, l: string) => a + (sim.heat[l] ?? 0), 0);
  const maxHeat = Math.max(1, ...TREE_PATHS.map((p: string) => dirHeat(p)));
  const treeCard = (
    <div style={card}>
      <div style={{ ...theme.font.heading3, color: theme.text.primary }}>Hot spots by path</div>
      <div style={small}>Gate fails per path, last 14 days (example). Three fails opens a Hot spot issue.</div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        {TREE_PATHS.map((p: string) => {
          const isLeaf = LEAVES.indexOf(p) >= 0;
          const h = dirHeat(p);
          const seg = p.split("/");
          const frac = h / maxHeat;
          return (
            <div key={p} style={{ display: "flex", gap: 8, alignItems: "center", padding: "3px 0", paddingLeft: (seg.length - 1) * 14 }}>
              <span style={{ ...body, flex: "1 1 120px", color: isLeaf ? theme.text.primary : theme.text.secondary, wordBreak: "break-all" }}>{seg[seg.length - 1] + (isLeaf ? "" : "/")}</span>
              <span style={{ flex: "1 1 60px", height: 8, borderRadius: 4, background: theme.fill.secondary, overflow: "hidden" }}>
                <span style={{ display: "block", height: 8, width: Math.round(frac * 100) + "%", background: seq[Math.min(seq.length - 1, Math.round(frac * (seq.length - 1)))], transition: "width 0.6s" }} />
              </span>
              <span style={{ ...mono, width: 20, textAlign: "right" }}>{h}</span>
              {isLeaf && h >= 3 ? <Status tone="warning">hot spot</Status> : null}
            </div>
          );
        })}
      </div>
    </div>
  );
  const branchRows: string[][] = [
    ["main", mainTag(g), "orchestrator, after promote-approved"],
    ["ci", lastCi ? lastCi.label + " merged last" : "integration", "orchestrator"],
    ["release-rc-" + g.rcN, g.last.rc >= 0 ? "open" : "merged; next cut from ci", "implementer fixes, orchestrator merges"],
    [g.names.f1, g.last.f1 >= 0 ? "open" : "merged into ci, kept", "implementer"],
    [g.names.f2, g.last.f2 >= 0 ? "open" : "merged into ci, kept", "implementer"],
  ];
  const repoView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {graphCard}
      <Grid columns={2}>
        <Table columns={["Branch", "Tip or state", "Written by"]} rows={branchRows} />
        {treeCard}
      </Grid>
    </div>
  );

  // ----- C2 ARCHITECTURE -----
  const envKey = (env === "CI" ? "CI" : env === "RC" ? "RC" : "Prod-parity") as Env;
  const envConts = sim.conts.filter((c: Cont) => c.env === envKey);
  const cont = (id: string): Cont | undefined => envConts.find((c: Cont) => c.id === id);
  const isProd = envKey === "Prod-parity";
  const box = (id: string, x: number, y: number) => {
    const c = cont(id);
    if (!c) return null;
    const bad = c.status !== "healthy";
    const col = sc(c.status);
    return (
      <g key={id}>
        <rect x={x} y={y} width={170} height={96} rx={10} fill={theme.bg.subtle} stroke={bad ? col : theme.border.strong} strokeWidth={bad ? 2 : 1} />
        <circle cx={x + 154} cy={y + 18} r={pulse ? 9 : 6} fill={col} opacity={0.25} />
        <circle cx={x + 154} cy={y + 18} r={4} fill={col} />
        <text x={x + 12} y={y + 24} fontSize={14} fontWeight={600} fontFamily={theme.font.family} fill={theme.text.primary}>{NAME[id]}</text>
        <text x={x + 12} y={y + 42} fontSize={11} fontFamily={theme.font.family} fill={theme.text.secondary}>{WHAT[id]}</text>
        <text x={x + 12} y={y + 60} fontSize={11} fontFamily={theme.font.family} fill={theme.text.tertiary}>{":" + CPORT[id] + (hostPort(envKey, id) === "internal" ? " internal" : " → host :" + hostPort(envKey, id))}</text>
        <text x={x + 12} y={y + 80} fontSize={12} fontFamily={theme.font.family} fill={theme.text.primary}>{c.status === "restarting" ? "restarting" : c.status + " · " + c.lat + " ms"}</text>
      </g>
    );
  };
  const arrow = (d: string, key: string, dashed?: boolean) => (
    <path key={key} d={d} fill="none" stroke={theme.text.tertiary} strokeWidth={1.5} strokeDasharray={dashed ? "5 4" : undefined} markerEnd="url(#c2arrow)" />
  );
  const edgeText = (x: number, y: number, t: string) => (
    <text key={t + x} x={x} y={y} fontSize={10} fontFamily={theme.font.family} fill={theme.text.tertiary}>{t}</text>
  );
  const c2Card = (
    <div style={card}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "space-between", alignItems: "center" }}>
        <div style={{ ...theme.font.heading3, color: theme.text.primary }}>Containers, {envKey} ({envKey === "CI" ? ":ci" : envKey === "RC" ? ":rc" : ":prod"})</div>
        <div style={small}>C4 level 2 · health and latency update live (example data)</div>
      </div>
      <svg viewBox="0 0 1000 500" width="100%" role="img" aria-label="C4 container diagram of the software factory stack">
        <defs>
          <marker id="c2arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill={theme.text.tertiary} />
          </marker>
        </defs>
        <rect x={165} y={15} width={640} height={470} rx={14} fill="none" stroke={theme.border.default} strokeDasharray="6 5" />
        <text x={180} y={34} fontSize={12} fontFamily={theme.font.family} fill={theme.text.secondary}>{"Software factory stack · " + envKey + " · compose project factory-" + (envKey === "CI" ? "ci" : envKey === "RC" ? "rc" : "prod")}</text>
        <rect x={10} y={60} width={130} height={76} rx={10} fill={theme.bg.base} stroke={theme.border.strong} />
        <text x={22} y={90} fontSize={14} fontWeight={600} fontFamily={theme.font.family} fill={theme.text.primary}>User</text>
        <text x={22} y={108} fontSize={11} fontFamily={theme.font.family} fill={theme.text.secondary}>of the built app</text>
        {arrow("M140,98 H190", "a1")}
        {arrow("M360,98 H405", "a2")}
        {arrow("M575,98 H620", "a3")}
        {arrow("M490,146 V200", "a4")}
        {arrow("M430,146 L340,208", "a5")}
        {arrow("M640,146 L575,222", "a6")}
        {edgeText(366, 90, "HTTP")}
        {edgeText(588, 90, "jobs")}
        {edgeText(497, 176, "SQL")}
        {edgeText(352, 172, "objects")}
        {isProd ? null : arrow("M705,146 V200", "a7")}
        {isProd ? null : edgeText(711, 176, "model calls")}
        {isProd ? arrow("M790,130 L880,200", "a8") : null}
        {isProd ? edgeText(852, 160, "model calls") : null}
        {arrow("M190,120 H178 V462 H490 V446", "o1", true)}
        {arrow("M405,125 H382 V398 H405", "o2", true)}
        {arrow("M790,110 H798 V462 H490 V446", "o3", true)}
        {edgeText(200, 478, "OTLP :4317")}
        {isProd ? arrow("M575,398 H620", "g1") : null}
        {isProd ? edgeText(580, 390, "metrics") : null}
        {box("web", 190, 50)}
        {box("api", 405, 50)}
        {box("worker", 620, 50)}
        {box("minio", 190, 200)}
        {box("postgres", 405, 200)}
        {isProd ? null : box("llm", 620, 200)}
        {box("otel", 405, 350)}
        {isProd ? box("grafana", 620, 350) : null}
        {isProd ? (
          <g>
            <rect x={830} y={200} width={160} height={96} rx={10} fill="none" stroke={theme.border.strong} strokeDasharray="5 4" />
            <text x={842} y={226} fontSize={13} fontWeight={600} fontFamily={theme.font.family} fill={theme.text.primary}>Upstream model API</text>
            <text x={842} y={246} fontSize={11} fontFamily={theme.font.family} fill={theme.text.secondary}>the real endpoint,</text>
            <text x={842} y={262} fontSize={11} fontFamily={theme.font.family} fill={theme.text.secondary}>not the stub</text>
          </g>
        ) : null}
      </svg>
    </div>
  );
  const contRows: (string | { text: string; tone?: "success" | "warning" | "danger" })[][] = envConts.map((c: Cont) => [
    NAME[c.id],
    { text: c.status, tone: c.status === "healthy" ? ("success" as const) : c.status === "degraded" ? ("warning" as const) : ("danger" as const) },
    c.status === "restarting" ? "—" : c.lat + " ms",
    c.cpu + "%",
    String(c.rps),
    hostPort(envKey, c.id),
  ]);
  const gateRows: (string | { text: string; tone?: "success" | "warning" | "danger" })[][] = sim.gates
    .filter((gt: Gate) => gt.env === envKey)
    .map((gt: Gate) => [gt.name, { text: gt.status, tone: gt.status === "pass" ? ("success" as const) : gt.status === "fail" ? ("danger" as const) : undefined }]);
  const c2View = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <Segmented
        options={[{ value: "CI", label: "CI · :ci" }, { value: "RC", label: "RC · :rc" }, { value: "Prod-parity", label: "Prod-parity · :prod" }]}
        value={env}
        onChange={(v: string) => setEnv(v)}
      />
      {c2Card}
      <Grid columns={2}>
        <Table columns={["Container", "Status", "Latency", "CPU", "Req/s", "Host port"]} rows={contRows} />
        <Table columns={["Gate", "Status"]} rows={gateRows} />
      </Grid>
    </div>
  );

  // ----- NEEDS YOU -----
  const needsView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <Segmented options={[{ value: "open", label: "Open", count: needsCount }, { value: "done", label: "Handled", count: sim.handled.length }]} value={needView} onChange={(v: string) => setNeedView(v)} />
      {needView === "open" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          {waiting ? (
            <div style={card}>
              <div style={row}><Status tone="warning">promote-approved missing</Status><span style={small}>release-rc-{g.rcN} · rc-fix-validated</span></div>
              <div style={{ ...theme.font.heading3, color: theme.text.primary }}>Approve promotion of release-rc-{g.rcN}</div>
              <div style={body}>The :rc image build, end-to-end suite and telemetry assertion are green, and the fixes are already in ci. Adding the label is the product decision. The orchestrator then merges the branch into ci and into main and tags {"v0." + g.rcN + ".0"}. You do not merge.</div>
              <div style={row}><Button label="Add promote-approved" variant="primary" onClick={approvePromote} /></div>
            </div>
          ) : null}
          {g.waiting && sim.approved ? (
            <div style={card}>
              <div style={row}><Status tone="success">promote-approved</Status><span style={small}>release-rc-{g.rcN}</span></div>
              <div style={body}>Label added. The orchestrator merges on its next release step.</div>
            </div>
          ) : null}
          {openBriefs.map((b: Brief) => (
            <div key={b.id} style={card}>
              <div style={row}><Status tone="danger">needs-human</Status><span style={small}>#{b.issue} · escalation wrote the brief</span></div>
              <div style={{ ...theme.font.heading3, color: theme.text.primary }}>{b.title}</div>
              <div style={body}>Question: {b.question}</div>
              <div style={{ ...body, color: theme.text.secondary }}>Facts: {b.facts}</div>
              <div style={{ ...body, color: theme.text.secondary }}>Not decided: {b.notDecided}</div>
              <textarea style={textarea} value={drafts[b.id] ?? ""} onChange={(e: ChangeEvent<HTMLTextAreaElement>) => { const v = e.target.value; setDrafts((d: Record<number, string>) => ({ ...d, [b.id]: v })); }} placeholder="Your answer, posted on the issue" />
              <div style={row}>
                <Button label="Answer and set ready" variant="primary" disabled={(drafts[b.id] ?? "").trim().length === 0} onClick={() => answerBrief(b.id)} />
              </div>
            </div>
          ))}
          {needsCount === 0 && !(g.waiting && sim.approved) ? <Text>Nothing is waiting on you. New briefs and release approvals show up here.</Text> : null}
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {sim.handled.length === 0 ? <Text>Nothing handled yet in this session.</Text> : null}
          {sim.handled.map((h: Handled, i: number) => (
            <div key={i} style={card}>
              <div style={row}><Status tone="success">done</Status><span style={small}>{h.at} UK</span></div>
              <div style={{ ...theme.font.heading3, color: theme.text.primary }}>{h.title}</div>
              <div style={body}>{h.detail}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  // ----- NEW REQUEST -----
  const critCount = form.criteria.split("\n").filter((x: string) => x.trim().length > 0).length;
  const field = (label: string, key: "outcome" | "criteria" | "notes", ph: string) => (
    <div key={key} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <div style={small}>{label}</div>
      <textarea style={textarea} value={form[key]} onChange={(e: ChangeEvent<HTMLTextAreaElement>) => { const v = e.target.value; setForm((f) => ({ ...f, [key]: v })); }} placeholder={ph} />
    </div>
  );
  const newView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <Text>The Work form. It files a GitHub issue labelled needs-triage. This mock-up only adds an event to the example feed; nothing is filed.</Text>
      <div style={card}>
        {field("Outcome (required)", "outcome", "What is true when the work is done")}
        {field("Acceptance criteria, one checkable statement per line", "criteria", "Each line must be testable\nExport includes every visible column")}
        {field("Notes", "notes", "Constraints, examples, and anything that must not change")}
        <div style={row}>
          <Button label="File issue (example)" variant="primary" disabled={form.outcome.trim().length < 4} onClick={fileIssue} />
          <span style={small}>{critCount > 0 ? critCount + " criteria written" : "Triage can write the criteria"} · first label: needs-triage</span>
        </div>
      </div>
    </div>
  );

  // ----- TELEMETRY -----
  const total = sim.gateRuns.pass + sim.gateRuns.fail;
  const hist = sim.spendHist;
  const histPoints = hist.map((v: number, i: number) => ({ label: i === 0 ? "older" : i === hist.length - 1 ? "now" : "", value: v }));
  const hotRows: (string | { text: string; tone?: "success" | "warning" | "danger" })[][] = LEAVES
    .slice()
    .sort((a: string, b: string) => (sim.heat[b] ?? 0) - (sim.heat[a] ?? 0))
    .slice(0, 6)
    .map((p: string) => [p, String(sim.heat[p] ?? 0), (sim.heat[p] ?? 0) >= 3 ? { text: "Hot spot issue opened", tone: "warning" as const } : "watching"]);
  const collRows: (string | { text: string; tone?: "success" | "warning" | "danger" })[][] = ENVS.map((e: Env) => {
    const c = sim.conts.find((x: Cont) => x.env === e && x.id === "otel");
    const st = c ? c.status : "healthy";
    return [e, { text: st, tone: st === "healthy" ? ("success" as const) : ("warning" as const) }, c ? String(c.rps) : "0", e === "CI" ? "not required" : "api, web, worker spans; no ERROR; factory.errors is 0"];
  });
  const telemetryView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <Metrics metrics={[
        { value: "$" + sim.spend.toFixed(2), label: "Spend", detail: "sum of reported cost, example" },
        { value: Math.round((sim.gateRuns.pass / total) * 100) + "%", label: "Gate pass rate", detail: total + " gate runs" },
        { value: Math.round(sim.spans / 1000) + "k", label: "Spans exported", detail: "api, web, worker" },
        { value: "2.4 d", label: "Median cycle time", detail: "first event to merge into main" },
      ]} />
      <Grid columns={2}>
        <LineChart points={histPoints} ceiling={Math.ceil(sim.spend + 2)} floor={Math.floor(hist[0] - 1)} unit="$" format={(v: number) => "$" + v} labels={["Cumulative spend"]} />
        <Bars
          bars={ROLES.map((r: string) => ({ label: r, value: Math.round(sim.agents[r].cost * 100) / 100, display: "$" + sim.agents[r].cost.toFixed(2) })).sort((a: { value: number }, b: { value: number }) => b.value - a.value)}
          emphasis={0}
        />
      </Grid>
      <Grid columns={2}>
        <Table columns={["Path", "Fails", "Feedback"]} rows={hotRows} />
        <Table columns={["Environment", "Collector", "Spans/s", "Assertion"]} rows={collRows} />
      </Grid>
    </div>
  );

  // ----- AGENTS -----
  const agentRows: (string | { text: string; tone?: "success" | "warning" | "danger" })[][] = ROLES.map((r: string) => {
    const a = sim.agents[r];
    const working = sim.step - a.lastTick <= 2;
    return [r, ROLE_ACTS[r], working ? { text: "working", tone: "success" as const } : "idle", working && a.issue ? "#" + a.issue : "—", String(a.runs), "$" + a.cost.toFixed(2)];
  });
  const agentsView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <Table columns={["Role", "Acts on", "State", "Issue", "Runs", "Spend"]} rows={agentRows} />
      <Text>Each signal maps to one role and one next step. Roles never message each other; they read and leave labels, claims, checks and merges in GitHub. Only the orchestrator branches, merges and tags.</Text>
    </div>
  );

  // ----- SETTINGS -----
  const settingsView = (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div style={card}>
        <div style={{ ...theme.font.heading3, color: theme.text.primary }}>Simulation</div>
        <Toggle label="Live updates" value={live} onChange={(v: boolean) => setLive(v)} />
        <Select label="Replay speed" options={["1x", "2x", "4x"]} value={speedKey} onChange={(v: string) => setSpeedKey(v)} />
      </div>
      <Properties items={[
        { label: "Claim expiry", value: "2 hours with no commit" },
        { label: "Priority age job", value: "one step up after 48 hours" },
        { label: "Hot spot threshold", value: "3 fails in one area" },
        { label: "Wake-ups", value: "GitHub events; polling is the manual fallback" },
        { label: "Merges and tags", value: "orchestrator only; main never merges into ci" },
        { label: "Your two actions", value: "write issues, add promote-approved (plus answering needs-human briefs)" },
      ]} />
      <Text>These values are read-only examples. In the real repo they live in protocol/ and scripts/, not in an app.</Text>
    </div>
  );

  const content = page === "needs" ? needsView : page === "new" ? newView : page === "telemetry" ? telemetryView : page === "agents" ? agentsView : page === "settings" ? settingsView : tab === "feed" ? feedView : tab === "repo" ? repoView : c2View;

  return (
    <Page title="Software factory: control room" summary="A mock-up of the control room as an app. Every view streams simulated example data on a timer; nothing is connected to GitHub or the telemetry log." width="full">
      <div tabIndex={0} onKeyDown={onKey} style={{ display: "flex", flexWrap: "wrap", border: "1px solid " + theme.border.default, borderRadius: theme.radius.lg, overflow: "hidden", background: theme.bg.base, outline: "none" }}>
        {sidebar}
        <div style={{ flex: "3 1 520px", minWidth: 0, display: "flex", flexDirection: "column" }}>
          {topBar}
          {tabBar}
          <div style={{ padding: 16 }}>{content}</div>
        </div>
      </div>
      <Text>Example data only. Light or dark follows your viewer; a Page cannot force dark. Live data would need a real app connected to GitHub and the factory telemetry log, which a Page cannot be.</Text>
    </Page>
  );
}
