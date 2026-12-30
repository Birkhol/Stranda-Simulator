"""Refresh the metrics table in docs/accuracy-report.md from validation/metrics.json."""
import json, re, pathlib, sys; sys.stdout.reconfigure(encoding="utf-8")
m = json.loads(pathlib.Path("validation/metrics.json").read_text()); its = [k for k in m if k.startswith("iter")]; views = sorted({v for i in its for v in m[i]}); mean = lambda i, k: sum(q[k] for q in m[i].values())/len(m[i])
t = ["| Iteration | Colour difference ΔE | Brightness offset | Structural similarity | Fine detail (1 = photo) |", "|---|---|---|---|---|"] + [f"| {i[4:]} | {mean(i,'dE'):.1f} | {mean(i,'dL'):+.1f} | {mean(i,'ssim'):.3f} | {mean(i,'detail'):.2f} |" for i in its]
t += ["", "Colour difference per viewpoint:", "", "| Viewpoint | " + " | ".join(i[4:] for i in its) + " |", "|---|" + "---|"*len(its)] + [f"| {v} | " + " | ".join(f"{m[i][v]['dE']:.1f}" for i in its) + " |" for v in views]
f = pathlib.Path("docs/accuracy-report.md"); s = f.read_text("utf8"); f.write_text(re.sub(r"<!-- metrics -->.*<!-- /metrics -->", lambda _: "<!-- metrics -->\n" + "\n".join(t) + "\n<!-- /metrics -->", s, flags=re.S), "utf8", newline="\n"); print("\n".join(t))
