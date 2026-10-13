import json
from pathlib import Path
from datetime import datetime

import sys
sys.path.append("/home/aseps/MCP/core/mcp-unified")
from integrations.whatsapp.interaction_logger import InteractionLogger
from integrations.whatsapp.tools import _aggregate_activity_logs

def generate_dashboard():
    logger = InteractionLogger()
    # Load past 30 days
    entries = logger.load_recent_interactions(days=30)
    stats = _aggregate_activity_logs(entries)
    
    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SATRIA Observability Dashboard</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background-color: #f4f7f6; color: #333; margin: 0; padding: 20px; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{ text-align: center; margin-bottom: 30px; }}
        .card {{ background: #fff; border-radius: 8px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); margin-bottom: 20px; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }}
        .metric-title {{ font-size: 14px; color: #666; text-transform: uppercase; letter-spacing: 1px; }}
        .metric-value {{ font-size: 36px; font-weight: bold; color: #2c3e50; margin-top: 10px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th, td {{ text-align: left; padding: 12px; border-bottom: 1px solid #eee; }}
        th {{ background-color: #f9f9f9; font-weight: 600; color: #555; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>SATRIA Observability Dashboard</h1>
            <p>Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        
        <div class="grid">
            <div class="card">
                <div class="metric-title">Total Interactions</div>
                <div class="metric-value">{stats.get('total_interactions', 0)}</div>
            </div>
            <div class="card">
                <div class="metric-title">Unique Users</div>
                <div class="metric-value">{stats.get('unique_users_masked', 0)}</div>
            </div>
            <div class="card">
                <div class="metric-title">Avg Latency (ms)</div>
                <div class="metric-value">{stats.get('response_time_ms', dict()).get('avg', 'N/A')}</div>
            </div>
            <div class="card">
                <div class="metric-title">Fallback Used</div>
                <div class="metric-value">{stats.get('fallback_count', 0)}</div>
            </div>
        </div>

        <div class="grid">
            <div class="card">
                <h3>Intent Distribution</h3>
                <table>
                    <tr><th>Intent</th><th>Count</th></tr>
                    {''.join([f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in stats.get('by_intent', dict()).items()])}
                </table>
            </div>
            <div class="card">
                <h3>Tool Usage</h3>
                <table>
                    <tr><th>Tool</th><th>Calls</th></tr>
                    {''.join([f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in stats.get('tool_usage', dict()).items()])}
                </table>
            </div>
        </div>
        
        <div class="card">
            <h3>Recent Latency Breakdown (p50 / p95)</h3>
            <p><strong>P50:</strong> {stats.get('response_time_ms', dict()).get('p50', 'N/A')} ms</p>
            <p><strong>P95:</strong> {stats.get('response_time_ms', dict()).get('p95', 'N/A')} ms</p>
        </div>
    </div>
</body>
</html>
"""
    
    out_dir = Path("/home/aseps/MCP/storage/reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "satria_dashboard.html"
    with open(out_file, "w") as f:
        f.write(html)
    
    # Also create the artifact
    artifact_dir = Path("/home/aseps/.gemini/antigravity-ide/brain/30169764-577b-4867-8f04-64ac7bfb4140/")
    if artifact_dir.exists():
        with open(artifact_dir / "satria_dashboard.md", "w") as f:
            f.write(f"---\nUserFacing: true\n---\n# SATRIA Observability Dashboard\n\n[Buka Dashboard HTML](file://{out_file.absolute()})")
            
    print(f"Dashboard generated at {out_file}")

if __name__ == "__main__":
    generate_dashboard()
