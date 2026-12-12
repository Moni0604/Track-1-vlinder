const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const tag = (t) => `<span class="tag ${esc(t)}">${esc(t)}</span>`;
const fmt = (d) => d ? esc(String(d).replace("T", " ").slice(0, 16)) : "-";

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r.text();
}

async function refresh() {
  const [a, anns, tasks, runs, mails, health] = await Promise.all([
    api("/api/analytics"), api("/api/announcements"), api("/api/tasks"),
    api("/api/runs"), api("/api/outbox"), api("/health")]);
  const v = a.value;

  $("mode").textContent = `${health.llm_enabled ? "Groq LLM" : "Rule-based (no API key)"} · email: ${health.email_mode}`;
  $("cards").innerHTML = [
    [v.items_processed, "notices processed"], [v.success_rate_pct + "%", "success rate"],
    [Object.values(a.tasks_by_status).reduce((x, y) => x + y, 0), "tasks created"],
    [mails.length, "emails sent"], [v.time_saved_hours + " h", "time saved"],
  ].map(([n, l]) => `<div class="card"><b>${esc(n)}</b><small>${l}</small></div>`).join("");

  $("ba").innerHTML = `<div class="ba">
    <div><small>BEFORE (manual)</small><b>${v.manual_time_hours} h</b>${v.items_processed} × ${v.manual_baseline_minutes_per_item} min</div>
    <div><small>AFTER (autopilot)</small><b>${v.agent_time_seconds} s</b>LLM runs: ${v.llm_runs} · fallback: ${v.rule_fallback_runs}</div></div>`;

  const cats = a.announcements_by_category, max = Math.max(1, ...Object.values(cats));
  $("bars").innerHTML = Object.entries(cats).map(([k, n]) =>
    `<div class="bar"><span style="width:80px">${esc(k)}</span><i style="width:${n / max * 200}px"></i>${n}</div>`).join("") || "<small>No data yet</small>";

  $("tasks").innerHTML = "<tr><th>Task</th><th>For</th><th>Due</th><th>Status</th></tr>" + tasks.map(t =>
    `<tr><td>${esc(t.title)}</td><td>${esc(t.assignee)}</td><td>${fmt(t.due_date)}</td>
     <td>${t.status === "done" ? tag("done") : `<button class="ghost" onclick="done(${t.id})">Mark done</button>`}</td></tr>`).join("");
  $("runs").innerHTML = "<tr><th>#</th><th>Status</th><th>Engine</th><th>Secs</th><th>Saved</th></tr>" + runs.map(r =>
    `<tr><td>${r.id}</td><td>${tag(r.status)}${r.error ? "<br><small>" + esc(r.error) + "</small>" : ""}</td>
     <td>${r.used_llm ? "LLM" : "rules"}</td><td>${r.duration_seconds}</td><td>${r.minutes_saved} min</td></tr>`).join("");
  $("anns").innerHTML = "<tr><th>Title</th><th>Category</th><th>Priority</th><th>Audience</th><th>Deadline</th></tr>" + anns.map(n =>
    `<tr><td>${esc(n.title)}</td><td>${esc(n.category)}</td><td>${tag(n.priority || "low")}</td><td>${esc(n.audience)}</td><td>${fmt(n.deadline)}</td></tr>`).join("");
  $("mails").innerHTML = mails.map(m => `<li data-n="${esc(m)}">${esc(m)}</li>`).join("") || "<li>No emails yet</li>";
}

async function busy(btn, fn) {
  btn.disabled = true;
  try { await fn(); } catch (e) { $("result").innerHTML = `<div style="color:var(--bad)">Error: ${esc(e.message)}</div>`; }
  btn.disabled = false;
  refresh();
}

function showResult(r) {
  if (r.status === "duplicate_skipped") { $("result").innerHTML = "<div>Duplicate - already handled, nothing sent.</div>"; return; }
  $("result").innerHTML = `<div>${tag(r.status)} via ${r.used_llm ? "Groq LLM" : "rule fallback"}</div>` + (r.actions || []).map(a => {
    if (a.step === "classified") return `<div>🏷 ${esc(a.category)} · ${esc(a.priority)} · deadline ${fmt(a.deadline)}</div>`;
    if (a.step === "task_created") return `<div>✅ Task created: ${esc(a.title)}</div>`;
    if (a.step === "email_sent") return `<div>✉ Sent to ${esc(a.to.join(", "))}${a.cc.length ? " (cc " + esc(a.cc.join(", ")) + ")" : ""}${a.calendar_invite ? " + calendar invite" : ""}</div>`;
    if (a.step === "sheet_updated") return `<div>📊 Tracker sheet updated</div>`;
    return "";
  }).join("") + (r.errors || []).map(e => `<div style="color:var(--bad)">⚠ ${esc(e)}</div>`).join("");
}

$("send").onclick = () => busy($("send"), async () => {
  const title = $("title").value.trim(), body = $("body").value.trim();
  if (title.length < 3 || body.length < 3) throw new Error("Please enter a title and the announcement text.");
  showResult(await api("/api/announcements", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title, body, source: "dashboard" }) }));
  $("title").value = ""; $("body").value = "";
});
$("sample").onclick = () => busy($("sample"), async () => {
  const r = await api("/api/demo/load", { method: "POST" });
  $("result").innerHTML = `<div>Processed ${r.length} sample notices (${r.filter(x => x.status === "duplicate_skipped").length} duplicates skipped).</div>`;
});
$("scan").onclick = () => busy($("scan"), async () => {
  const r = await api("/api/inbox/scan", { method: "POST" });
  $("result").innerHTML = r.length ? r.map(x => `<div>📄 ${esc(x.file)} → ${esc(x.status)}</div>`).join("") : "<div>inbox/ is empty. Drop .txt files there (line 1 = title).</div>";
});
$("reset").onclick = () => { if (confirm("Delete all demo data?")) busy($("reset"), async () => { await api("/api/reset", { method: "POST" }); $("result").innerHTML = ""; $("mailview").textContent = "Click an email to preview it."; }); };
$("mails").onclick = async (e) => { const n = e.target.dataset.n; if (n) $("mailview").textContent = await api("/api/outbox/" + encodeURIComponent(n)); };
window.done = async (id) => { await api(`/api/tasks/${id}/done`, { method: "PATCH" }); refresh(); };

refresh();
