"""Standalone Local MLflow Tracking Server & UI Explorer for Stage 3.

Uses the official `mlflow.server` Flask WSGI application backed by
`backend/mlruns` so all MLflow Tracking REST endpoints (`/health`, `/version`,
`/api/2.0/mlflow/*`, `/ajax-api/2.0/mlflow/*`, `/get-artifact`) work natively.

Because `mlflow-skinny` omits the pre-built `js/build` static React UI (and
full `mlflow` cannot import on Windows hosts whose Application Control policy
blocks newly downloaded Cython `.pyd` extensions in `pandas`/`sqlalchemy`),
this wrapper also provides:
  - `GET /api/stage3/overview` returning structured live MLflow store data
  - `GET /` rendering an interactive MLflow Experiment & Model Registry UI
    when `mlflow/server/js/build/index.html` is absent.
"""

from __future__ import annotations

import html
import os
import sys
from pathlib import Path

from flask import Response, jsonify

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

MLRUNS_DIR = BACKEND_DIR / "mlruns"
TRACKING_URI = MLRUNS_DIR.resolve().as_uri()

os.environ.setdefault("_MLFLOW_SERVER_FILE_STORE", TRACKING_URI)
os.environ.setdefault("_MLFLOW_SERVER_REGISTRY_STORE", TRACKING_URI)

from mlflow.server import app as mlflow_app  # noqa: E402
from training.mlflow_registry import build_mlflow_overview  # noqa: E402

_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MarketMind MLflow Tracking & Model Registry</title>
  <style>
    :root { --bg:#0f172a; --card:#1e293b; --muted:#94a3b8; --text:#f8fafc; --accent:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --border:#334155; }
    * { box-sizing:border-box; }
    body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.5; }
    header { padding:20px 28px; border-bottom:1px solid var(--border); display:flex; flex-wrap:wrap; gap:12px; justify-content:space-between; align-items:center; background:#0b1222; }
    h1 { margin:0; font-size:20px; font-weight:700; }
    .sub { color:var(--muted); font-size:13px; margin-top:4px; }
    main { max-width:1240px; margin:0 auto; padding:24px; display:grid; gap:20px; }
    .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px 20px; }
    .banner { border-left:4px solid var(--warn); background:rgba(245,158,11,0.1); padding:12px 16px; border-radius:8px; font-size:13.5px; }
    table { width:100%; border-collapse:collapse; font-size:13.5px; margin-top:10px; }
    th, td { text-align:left; padding:10px 12px; border-bottom:1px solid var(--border); vertical-align:top; }
    th { color:var(--muted); font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:0.04em; }
    .pill { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; background:rgba(56,189,248,0.16); color:var(--accent); }
    .pill.ok { background:rgba(34,197,94,0.16); color:var(--ok); }
    code { background:#0b1222; padding:2px 6px; border-radius:4px; font-size:12px; color:#e2e8f0; }
    pre { background:#0b1222; padding:12px; border-radius:8px; overflow:auto; font-size:12px; border:1px solid var(--border); }
    .grid-2 { display:grid; grid-template-columns:repeat(auto-fit, minmax(340px, 1fr)); gap:16px; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>MarketMind MLflow Experiment Tracking &amp; Model Registry</h1>
      <div class="sub">Tracking URI: <code>__TRACKING_URI__</code> &middot; MLflow <code>__MLFLOW_VER__</code></div>
    </div>
    <div>
      <a href="/api/2.0/mlflow/experiments/search?max_results=20" style="color:#38bdf8;margin-right:14px;font-size:13px;">REST Experiments API</a>
      <a href="/api/2.0/mlflow/registered-models/search" style="color:#38bdf8;margin-right:14px;font-size:13px;">Model Registry API</a>
      <a href="/api/stage3/overview" style="color:#38bdf8;font-size:13px;">Stage 3 JSON</a>
    </div>
  </header>
  <main id="app">Loading MLflow tracking store...</main>
  <script>
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
    fetch('/api/stage3/overview').then(r => r.json()).then(data => {
      const root = document.getElementById('app');
      const exp = (data.experiments || [])[0];
      const reg = (data.registered_models || [])[0];
      let html = `<div class="banner"><strong>Synthetic Benchmark Scope:</strong> ${esc(data.synthetic_benchmark_note)}</div>`;
      if (exp) {
        html += `<section class="card"><h2 style="margin:0 0 4px 0;font-size:17px;">Experiment: ${esc(exp.name)} <span class="pill">ID ${esc(exp.experiment_id)}</span></h2>
          <div class="sub">Artifacts: <code>${esc(exp.artifact_location)}</code></div>
          <table><thead><tr><th>Run Name</th><th>Status</th><th>Method</th><th>Trainable / Total Params</th><th>Test Loss</th><th>Test Acc</th><th>Macro F1</th><th>Artifacts</th></tr></thead><tbody>`;
        for (const run of exp.runs) {
          const m = run.metrics || {}; const p = run.params || {};
          html += `<tr>
            <td><strong>${esc(run.run_name)}</strong><br/><code>${esc(run.run_id)}</code></td>
            <td><span class="pill ok">${esc(run.status)}</span></td>
            <td><code>${esc(p.training_method || '')}</code></td>
            <td>${esc(p.trainable_params || 0)} / ${esc(p.total_params || 0)}</td>
            <td>${m.test_loss ?? '-'}</td>
            <td><strong>${m.test_accuracy ?? '-'}</strong></td>
            <td>${m.test_macro_f1 ?? '-'}</td>
            <td>${(run.artifacts || []).map(a => `<code>${esc(a.path)}</code>`).join(' ')}</td>
          </tr>`;
        }
        html += `</tbody></table></section>`;
        html += `<div class="grid-2">`;
        for (const run of exp.runs) {
          if (run.confusion_matrix || Object.keys(run.metric_histories || {}).length) {
            const histRows = (run.metric_histories?.val_accuracy || []).map((pt, idx) => {
              const tl = run.metric_histories.train_loss?.[idx]?.value ?? '-';
              const vl = run.metric_histories.val_loss?.[idx]?.value ?? '-';
              const vf = run.metric_histories.val_macro_f1?.[idx]?.value ?? '-';
              return `Epoch ${pt.step}: train_loss=${tl}, val_loss=${vl}, val_acc=${pt.value}, val_f1=${vf}`;
            }).join('\\n');
            html += `<section class="card"><h3 style="margin:0 0 8px 0;font-size:15px;">${esc(run.run_name)} Details</h3>
              ${histRows ? `<div class="sub">Epoch Metric History</div><pre>${esc(histRows)}</pre>` : ''}
              ${run.confusion_matrix ? `<div class="sub">Confusion Matrix (${esc((run.confusion_matrix.labels || []).join(', '))})</div><pre>${esc(JSON.stringify(run.confusion_matrix.matrix))}</pre>` : ''}
              ${run.classification_report ? `<div class="sub">Classification Report</div><pre>${esc(run.classification_report)}</pre>` : ''}
            </section>`;
          }
        }
        html += `</div>`;
      }
      if (reg) {
        html += `<section class="card"><h2 style="margin:0 0 6px 0;font-size:17px;">Registered Model: ${esc(reg.name)}</h2>
          <p class="sub" style="margin:0 0 10px 0;">${esc(reg.description || '')}</p>
          <table><thead><tr><th>Version</th><th>Aliases</th><th>Status</th><th>Model URI</th><th>Description</th></tr></thead><tbody>`;
        for (const v of reg.versions || []) {
          html += `<tr>
            <td><strong>v${esc(v.version)}</strong></td>
            <td>${(v.aliases || []).map(a => `<span class="pill ok">@${esc(a)}</span>`).join(' ') || '-'}</td>
            <td>${esc(v.status)}</td>
            <td><code>${esc(v.model_uri)}</code></td>
            <td>${esc(v.description || '')}</td>
          </tr>`;
        }
        html += `</tbody></table></section>`;
      }
      root.innerHTML = html;
    }).catch(err => { document.getElementById('app').textContent = 'Failed to load MLflow overview: ' + err; });
  </script>
</body>
</html>
"""


@mlflow_app.route("/api/stage3/overview", methods=["GET"])
def stage3_overview():
    return jsonify(build_mlflow_overview(MLRUNS_DIR))


def _register_fallback_ui_if_needed() -> None:
    static_index = Path(mlflow_app.static_folder or "") / "index.html"
    if not static_index.is_file():
        def _stage3_ui_index():
            rendered = (
                _HTML_TEMPLATE
                .replace("__TRACKING_URI__", html.escape(TRACKING_URI))
                .replace("__MLFLOW_VER__", html.escape(os.environ.get("MLFLOW_VERSION", "2.22.5")))
            )
            return Response(rendered, mimetype="text/html")

        mlflow_app.view_functions["serve"] = _stage3_ui_index


_register_fallback_ui_if_needed()
app = mlflow_app


def run_ui_server(host: str = "127.0.0.1", port: int = 5000) -> None:
    from waitress import serve

    print(f"Serving MarketMind MLflow Tracking UI & REST API at http://{host}:{port} (store: {TRACKING_URI})")
    serve(app, host=host, port=port)


if __name__ == "__main__":
    host_arg = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port_arg = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
    run_ui_server(host=host_arg, port=port_arg)
