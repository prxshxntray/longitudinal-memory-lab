from __future__ import annotations

# ruff: noqa: E501
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .storage import PhantomStore

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Longitudinal Memory Lab</title><style>
:root{color-scheme:dark;--bg:#090b0e;--panel:#12171d;--line:#29333d;--text:#edf2f7;--muted:#96a2ae;--accent:#63e6be;--danger:#ff8787}*{box-sizing:border-box}body{margin:0;font:15px system-ui;background:var(--bg);color:var(--text)}header{padding:24px 32px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:20px;align-items:center}h1{margin:0 0 6px}.mode{padding:8px 12px;border:1px solid var(--accent);border-radius:999px;color:var(--accent)}nav{display:flex;gap:8px;overflow:auto;padding:16px 32px;border-bottom:1px solid var(--line)}button{font:inherit;color:var(--muted);background:transparent;border:1px solid var(--line);padding:8px 12px;border-radius:999px;cursor:pointer;white-space:nowrap}button.active{color:var(--bg);background:var(--accent);border-color:var(--accent)}main{padding:24px 32px 56px;max-width:1400px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}.value{font-size:26px;font-weight:700;margin-top:8px}.muted{color:var(--muted)}.generated{color:var(--danger)}section[hidden]{display:none}table{width:100%;border-collapse:collapse;margin-top:16px}td,th{text-align:left;padding:11px;border-bottom:1px solid var(--line);vertical-align:top}code{word-break:break-all}@media(max-width:700px){header{align-items:flex-start;flex-direction:column}header,nav,main{padding-left:18px;padding-right:18px}table{font-size:12px}}
</style></head><body>
<header><div><h1>Longitudinal Memory Lab</h1><div class="muted">Research and operator view with measured provenance.</div></div><div class="mode">SHADOW MODE · NO DELETION</div></header>
<nav id="nav"></nav><main><div id="summary" class="grid"></div>
<section id="library"><h2>Library</h2><p class="muted">Exact availability is shown separately from reconstruction state.</p><table><thead><tr><th>Source</th><th>Type</th><th>Bytes</th><th>Original</th></tr></thead><tbody id="libraryRows"></tbody></table></section>
<section id="memory-map" hidden><h2>Memory Map</h2><div id="memoryMap" class="grid"></div></section>
<section id="storage" hidden><h2>Storage</h2><div id="storageGrid" class="grid"></div><p class="muted">Physical bytes include content-addressed blobs and the SQLite database.</p></section>
<section id="forgetting-timeline" hidden><h2>Forgetting Timeline</h2><p>No destructive timeline is active. Timewarp changes simulated retention only; originals remain exact and available.</p><div id="timeline" class="grid"></div></section>
<section id="schemas" hidden><h2>Schemas</h2><table><thead><tr><th>Type</th><th>Members</th><th>Bytes</th><th>Description</th></tr></thead><tbody id="schemaRows"></tbody></table></section>
<section id="experiments" hidden><h2>Experiments</h2><table><thead><tr><th>ID</th><th>Status</th><th>Created</th><th>Output</th></tr></thead><tbody id="experimentRows"></tbody></table></section>
<section id="reconstructions" hidden><h2>Reconstructions</h2><div class="card"><div class="generated">Generated output is never presented as an original.</div><p>Every CLI and experiment reconstruction records exact, conventionally compressed, lossy, or generated state. Generated files carry the required notice.</p></div></section>
<section id="models" hidden><h2>Models</h2><div class="card"><b>Integration gate</b><p>Model status is controlled by the pinned registry, license audit, download manifest, and file hashes. No model-backed metric appears here unless it was actually run.</p></div></section>
</main><script>
const views=[['library','Library'],['memory-map','Memory Map'],['storage','Storage'],['forgetting-timeline','Forgetting Timeline'],['schemas','Schemas'],['experiments','Experiments'],['reconstructions','Reconstructions'],['models','Models']];
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n};
const card=(label,value)=>{const n=el('div',undefined,'card');n.append(el('div',label,'muted'),el('div',value,'value'));return n};
const row=(values)=>{const tr=el('tr');values.forEach(value=>tr.append(el('td',value)));return tr};
const nav=document.querySelector('#nav');views.forEach(([id,label],index)=>{const b=el('button',label,index===0?'active':'');b.onclick=()=>{document.querySelectorAll('main section').forEach(s=>s.hidden=s.id!==id);document.querySelectorAll('nav button').forEach(x=>x.classList.remove('active'));b.classList.add('active')};nav.append(b)});
fetch('/api/status').then(r=>r.json()).then(data=>{
 const summary=document.querySelector('#summary');summary.append(card('Memories',data.library.length),card('Exact originals',data.library.filter(x=>x.exact_original_available).length),card('Physical store bytes',data.storage.total_store_bytes),card('Destructive operations','OFF'));
 const library=document.querySelector('#libraryRows');data.library.forEach(x=>library.append(row([x.source_path,x.mime_type,x.original_size_bytes,x.exact_original_available?'exact available':'unavailable'])));
 const map=document.querySelector('#memoryMap');data.library.forEach(x=>map.append(card(x.metadata.suffix||x.mime_type,`${x.tags.length} tags · importance ${x.importance.toFixed(2)}`)));
 const storage=document.querySelector('#storageGrid');storage.append(card('Blob bytes',data.storage.blob_bytes),card('Schema bytes',data.storage.schema_bytes),card('Index + metadata',data.storage.index_and_metadata_bytes),card('Total',data.storage.total_store_bytes));
 const schemas=document.querySelector('#schemaRows');data.schemas.forEach(x=>schemas.append(row([x.schema_type,x.member_count,x.bytes_used,x.semantic_description])));
 const experiments=document.querySelector('#experimentRows');data.experiments.forEach(x=>experiments.append(row([x.id,x.status,x.created_at,x.output_path])));
 const timeline=document.querySelector('#timeline');data.experiments.forEach(x=>timeline.append(card(x.config.timewarp||'unspecified',`step ${x.config.step||'unspecified'} · ${x.status}`)));
}).catch(error=>{document.querySelector('#summary').append(card('Dashboard error',error.message))});
</script></body></html>"""


def status_payload(store: PhantomStore) -> dict[str, Any]:
    return {
        "mode": "shadow",
        "destructive_operations": False,
        "library": [memory.to_dict() for memory in store.list_memories()],
        "schemas": store.list_schemas(),
        "experiments": store.list_experiments(),
        "storage": store.storage_accounting(),
    }


def serve(store: PhantomStore, host: str, port: int) -> None:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Dashboard binds to localhost only")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/api/status":
                body = json.dumps(status_payload(store)).encode()
                content_type = "application/json"
            elif self.path == "/":
                body = HTML.encode()
                content_type = "text/html; charset=utf-8"
            else:
                body = json.dumps({"status": "not_found"}).encode()
                content_type = "application/json"
                self.send_response(404)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    ThreadingHTTPServer((host, port), Handler).serve_forever()
