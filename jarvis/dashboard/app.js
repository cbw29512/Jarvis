"use strict";
const $ = (id) => document.getElementById(id);
let pending = null;
let refreshing = false;
const node = (tag, value) => {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
};
async function api(path, options = {}) {
  const response = await fetch(path, {cache:"no-store", ...options,
    headers: {"Authorization":"Bearer "+$("token").value, "Content-Type":"application/json"}});
  if (!response.ok) throw Error("Coordinator request failed: HTTP "+response.status);
  return response.json();
}
async function refresh() {
  if (refreshing || !$("token").value) return;
  refreshing = true;
  try {
    const [tasks, workers] = await Promise.all([api("/v1/tasks"), api("/v1/workers")]);
    $("workers").replaceChildren(...workers.map(w=>node("p",w.id+" · "+(w.online?(w.available?"ready":"busy/unavailable"):"offline")+" · "+w.capabilities.join(", "))));
    if (!workers.length) $("workers").textContent="No registered workers.";
    const rows = await Promise.all(tasks.map(async t=>{
      const article = document.createElement("article");
      article.append(node("strong",t.state.toUpperCase()+" · "+t.capability),node("p",t.request));
      if(t.result || t.error) article.append(node("pre",t.result || t.error));
      const events = await api("/v1/tasks/"+t.id+"/events");
      article.append(node("p",events.map(e=>e.actor+" — "+e.action+" ("+e.outcome+")").join("\n")));
      return article;
    }));
    $("tasks").replaceChildren(...rows);
  } catch(e) { $("message").textContent=e.message; }
  finally { refreshing=false; }
}
$("submit").addEventListener("click",async()=>{
  const text=$("request").value.trim();
  if (!text || !$("token").value) return;
  if (pending && (pending.request!==text || pending.capability!==$("cap").value)) {
    $("message").textContent="Retry the unacknowledged request unchanged before sending another.";return;
  }
  pending ||= {request:text,capability:$("cap").value,idempotency_key:crypto.randomUUID()};
  $("submit").disabled=true;
  try {
    const row=await api("/v1/tasks",{method:"POST",body:JSON.stringify(pending)});
    $("message").textContent="Accepted task "+row.id;pending=null;$("request").value="";
    await refresh();
  } catch(e) {$("message").textContent=e.message+" — retry unchanged.";}
  finally {$("submit").disabled=false;}
});
$("refresh").addEventListener("click",refresh);
$("token").addEventListener("change",()=>{ $("tasks").replaceChildren();$("workers").replaceChildren();refresh();});
setInterval(refresh,3000);
fetch("/health").then(r=>r.json()).then(h=>{$("health").textContent="Coordinator "+h.status+" · "+h.version+(h.execution_enabled?" · worker grants configured":" · execution disabled");}).catch(()=>{$("health").textContent="Coordinator unavailable";});
