// Loopback bridge: Anthropic Messages (Claude Code / Agent SDK) -> OpenAI chat completions.
import http from "node:http";
import { appendFileSync } from "node:fs";
const UP = "http://127.0.0.1:8799/v1/chat/completions", LOG = process.argv[2] ?? "bridge.log";
const text = (c) => typeof c === "string" ? c : (c ?? []).filter((b) => b.type === "text").map((b) => b.text).join("\n");
function toOpenAI(b) {
  const messages = b.system ? [{ role: "system", content: text(b.system) }] : [];
  for (const m of b.messages) {
    const bl = typeof m.content === "string" ? [{ type: "text", text: m.content }] : m.content;
    for (const r of bl.filter((x) => x.type === "tool_result")) messages.push({ role: "tool", tool_call_id: r.tool_use_id, content: text(r.content) });
    const calls = bl.filter((x) => x.type === "tool_use").map((t) => ({ id: t.id, type: "function", function: { name: t.name, arguments: JSON.stringify(t.input) } }));
    const t = text(bl);
    if (t || calls.length) messages.push({ role: m.role, content: t, ...(calls.length && { tool_calls: calls }) });
  }
  const tools = (b.tools ?? []).filter((t) => t.input_schema).map((t) => ({ type: "function", function: { name: t.name, description: t.description, parameters: t.input_schema } }));
  return { model: "gpt-4o-mini", messages, max_tokens: b.max_tokens, ...(tools.length && { tools }) };
}
http.createServer(async (q, s) => {
  let raw = ""; for await (const c of q) raw += c;
  const json = (code, o) => { s.writeHead(code, { "content-type": "application/json" }); s.end(JSON.stringify(o)); };
  if (q.method !== "POST" || !q.url.startsWith("/v1/messages")) return json(q.method === "HEAD" ? 200 : 404, {});
  if (q.url.includes("count_tokens")) return json(200, { input_tokens: Math.ceil(raw.length / 4) });
  const b = JSON.parse(raw), t0 = Date.now();
  const r = await fetch(UP, { method: "POST", headers: { "content-type": "application/json", authorization: "Bearer sk-local" }, body: JSON.stringify(toOpenAI(b)) });
  const o = await r.json().catch(() => ({}));
  appendFileSync(LOG, JSON.stringify({ t: new Date().toISOString(), ms: Date.now() - t0, status: r.status, asked: b.model, tools: b.tools?.length ?? 0, usage: o.usage }) + "\n");
  if (!r.ok) return json(r.status, { type: "error", error: { type: "api_error", message: JSON.stringify(o) } });
  const m = o.choices[0].message, content = [];
  if (m.content) content.push({ type: "text", text: m.content });
  for (const c of m.tool_calls ?? []) content.push({ type: "tool_use", id: c.id, name: c.function.name, input: JSON.parse(c.function.arguments || "{}") });
  const usage = { input_tokens: o.usage?.prompt_tokens ?? 0, output_tokens: o.usage?.completion_tokens ?? 0 };
  const stop_reason = m.tool_calls?.length ? "tool_use" : "end_turn";
  const msg = { id: "msg_" + Date.now(), type: "message", role: "assistant", model: b.model, content, stop_reason, stop_sequence: null, usage };
  if (!b.stream) return json(200, msg);
  s.writeHead(200, { "content-type": "text/event-stream" });
  const ev = (type, d) => s.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...d })}\n\n`);
  ev("message_start", { message: { ...msg, content: [], stop_reason: null } });
  content.forEach((c, index) => {
    const isT = c.type === "text";
    ev("content_block_start", { index, content_block: isT ? { type: "text", text: "" } : { ...c, input: {} } });
    ev("content_block_delta", { index, delta: isT ? { type: "text_delta", text: c.text } : { type: "input_json_delta", partial_json: JSON.stringify(c.input) } });
    ev("content_block_stop", { index });
  });
  ev("message_delta", { delta: { stop_reason, stop_sequence: null }, usage }); ev("message_stop", {}); s.end();
}).listen(Number(process.env.BRIDGE_PORT ?? 28811), "127.0.0.1");
