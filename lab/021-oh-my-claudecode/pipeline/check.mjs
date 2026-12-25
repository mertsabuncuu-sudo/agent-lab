// Checker node: take the last writer output from the graph journal, compare it with fixtures/, emit a route.
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
const rows = readFileSync(".omc/graph-runs/glossary-roas/journal.jsonl", "utf8").trim().split("\n").map((l) => JSON.parse(l).transition);
const draft = rows.filter((t) => t.node_id === "writer" && t.outcome === "succeeded").at(-1).output_summary;
writeFileSync("work/draft.md", draft + "\n");
await new Promise((r) => setTimeout(r, Number(process.env.GRAPH_CHECK_DELAY_MS ?? 0))); // window for the kill test
const grams = (s) => { const w = s.toLowerCase().match(/[a-z0-9]+/g) ?? []; return new Set(w.slice(2).map((_, i) => w.slice(i, i + 3).join(" "))); };
const sim = (a, b) => { const A = grams(a), B = grams(b); return [...A].filter((g) => B.has(g)).length / Math.min(A.size, B.size); };
const [score, file] = readdirSync("fixtures").map((f) => [sim(draft, readFileSync(`fixtures/${f}`, "utf8")), f]).sort((a, b) => b[0] - a[0])[0];
const ok = score < 0.5;
writeFileSync("work/feedback.md", ok ? "none\n" : `Rejected: ${score.toFixed(2)} trigram overlap with fixtures/${file}. Use different wording and numbers.\n`);
console.log(`ROUTE: ${ok ? "pass" : "revise"}\nsimilarity ${score.toFixed(2)} vs ${file}`);
