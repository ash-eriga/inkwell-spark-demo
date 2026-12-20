#!/usr/bin/env python3
"""Render demo/models.png with aligned table columns from saved 3-seed JSON logs."""
import html
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT_SVG = ROOT / "demo" / "models.svg"
OUT_PNG = ROOT / "demo" / "models.png"


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text())


rows = []
for seed in (1234, 1235, 1236):
    tl = load(f"thinkingless-{seed}.json")
    b = load(f"base-{seed}-3072.json" if seed == 1236 else f"base-{seed}.json")
    cut = (b["reasoning_tokens"] - tl["reasoning_tokens"]) / b["reasoning_tokens"] * 100.0
    rows.append((str(seed), "Thinkingless", tl["reasoning_tokens"], tl["generated_tokens"], tl["generation_seconds"], "A", f"-{cut:.1f}%", "#7ee787"))
    rows.append(("", "Spark base", b["reasoning_tokens"], b["generated_tokens"], b["generation_seconds"], "A", "", "#e6edf3"))

tl_r = [load(f"thinkingless-{s}.json")["reasoning_tokens"] for s in (1234, 1235, 1236)]
b_r = [load(f"base-{s}-3072.json" if s == 1236 else f"base-{s}.json")["reasoning_tokens"] for s in (1234, 1235, 1236)]
tl_t = [load(f"thinkingless-{s}.json")["generated_tokens"] for s in (1234, 1235, 1236)]
b_t = [load(f"base-{s}-3072.json" if s == 1236 else f"base-{s}.json")["generated_tokens"] for s in (1234, 1235, 1236)]
tl_s = [load(f"thinkingless-{s}.json")["generation_seconds"] for s in (1234, 1235, 1236)]
b_s = [load(f"base-{s}-3072.json" if s == 1236 else f"base-{s}.json")["generation_seconds"] for s in (1234, 1235, 1236)]

pct = lambda a, b: (sum(b) - sum(a)) / sum(b) * 100.0

W, H = 1040, 620
parts = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
    '<rect width="100%" height="100%" fill="#0d1117"/>',
    f'<rect x="24" y="24" width="{W - 48}" height="{H - 48}" rx="14" fill="#161b22" stroke="#30363d"/>',
    '<circle cx="52" cy="52" r="7" fill="#ff7b72"/>',
    '<circle cx="74" cy="52" r="7" fill="#d29922"/>',
    '<circle cx="96" cy="52" r="7" fill="#3fb950"/>',
    '<text x="122" y="57" fill="#8b949e" font-family="DejaVu Sans Mono, monospace" font-size="16">inkwell-thinkingless / 3-seed local comparison</text>',
    '<line x1="24" y1="74" x2="1016" y2="74" stroke="#30363d"/>',
    '<text x="52" y="114" fill="#7ee787" font-family="DejaVu Sans Mono, monospace" font-size="21" font-weight="700">Inkwell duplicate-prompt bug · Spark-X2.6-4B vs Thinkingless</text>',
    '<text x="52" y="142" fill="#8b949e" font-family="DejaVu Sans Mono, monospace" font-size="16">FP16 · GTX 1060 6 GB · high effort · T=1.0 · top-p=0.95 · top-k=0</text>',
]

cols = {
    "seed": (52, "start"),
    "model": (132, "start"),
    "reason": (430, "end"),
    "total": (555, "end"),
    "time": (715, "end"),
    "ans": (810, "middle"),
    "cut": (965, "end"),
}


def cell(key: str, y: int, text: str, color: str = "#e6edf3", size: int = 18, bold: bool = False) -> str:
    x, anchor = cols[key]
    weight = ' font-weight="700"' if bold else ""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-family="DejaVu Sans Mono, monospace" font-size="{size}"{weight}>{html.escape(text)}</text>'


hy = 184
parts.extend([
    cell("seed", hy, "SEED", "#8b949e", 15, True),
    cell("model", hy, "MODEL", "#8b949e", 15, True),
    cell("reason", hy, "REASONING", "#8b949e", 15, True),
    cell("total", hy, "TOTAL", "#8b949e", 15, True),
    cell("time", hy, "GENERATION", "#8b949e", 15, True),
    cell("ans", hy, "ANS", "#8b949e", 15, True),
    cell("cut", hy, "CUT", "#8b949e", 15, True),
    f'<line x1="52" y1="{hy + 12}" x2="988" y2="{hy + 12}" stroke="#30363d"/>',
])

y = 226
for idx, (seed, model, r, t, s, ans, cut, color) in enumerate(rows):
    if idx % 2 == 0 and idx > 0:
        parts.append(f'<line x1="52" y1="{y - 24}" x2="988" y2="{y - 24}" stroke="#21262d"/>')
    parts.extend([
        cell("seed", y, seed, "#8b949e", 18),
        cell("model", y, model, color, 18, idx % 2 == 0),
        cell("reason", y, f"{r:,}", color, 18, idx % 2 == 0),
        cell("total", y, f"{t:,}", "#e6edf3", 18),
        cell("time", y, f"{s:.2f} s", "#e6edf3", 18),
        cell("ans", y, ans, "#7ee787", 18, True),
        cell("cut", y, cut, "#79c0ff", 18, True),
    ])
    y += 32
    if idx % 2 == 1:
        y += 10

parts.extend([
    f'<line x1="52" y1="{y - 16}" x2="988" y2="{y - 16}" stroke="#30363d"/>',
    f'<text x="52" y="{y + 18}" fill="#7ee787" font-family="DejaVu Sans Mono, monospace" font-size="18" font-weight="700">Mean across seeds 1234–1236  (all 6/6 chose option A)</text>',
    f'<text x="52" y="{y + 48}" fill="#e6edf3" font-family="DejaVu Sans Mono, monospace" font-size="17">Reasoning tokens:   {sum(tl_r)/3:6.1f} vs {sum(b_r)/3:6.1f}   ({pct(tl_r, b_r):.1f}% fewer)</text>',
    f'<text x="52" y="{y + 74}" fill="#e6edf3" font-family="DejaVu Sans Mono, monospace" font-size="17">Total tokens:       {sum(tl_t)/3:6.1f} vs {sum(b_t)/3:6.1f}   ({pct(tl_t, b_t):.1f}% fewer)</text>',
    f'<text x="52" y="{y + 100}" fill="#e6edf3" font-family="DejaVu Sans Mono, monospace" font-size="17">Generation time:   {sum(tl_s)/3:6.1f} s vs {sum(b_s)/3:6.1f} s  ({pct(tl_s, b_s):.1f}% faster)</text>',
    f'<text x="52" y="{y + 134}" fill="#8b949e" font-family="DejaVu Sans Mono, monospace" font-size="14">Seed 1236 base used cap 3,072; first 1,536 token IDs match results/base-1236.json.</text>',
    "</svg>",
])

OUT_SVG.write_text("\n".join(parts))
subprocess.run(["rsvg-convert", "-w", str(W), "-o", str(OUT_PNG), str(OUT_SVG)], check=True)
print(OUT_PNG)
