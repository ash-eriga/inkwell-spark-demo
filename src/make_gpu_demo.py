#!/usr/bin/env python3
import argparse
import html
import json
import subprocess
import textwrap
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--gpu-json", required=True)
parser.add_argument("--infer-json", required=True)
parser.add_argument("--out-svg", required=True)
parser.add_argument("--out-png", required=True)
args = parser.parse_args()

gpu = json.loads(Path(args.gpu_json).read_text())
inf = json.loads(Path(args.infer_json).read_text())
answer_line = inf["output"].split("</think>")[-1].strip().replace("\n", " ")
answer_line = answer_line.replace("<｜end▁of▁sentence｜>", "").strip()
phase = "high effort" if not inf.get("greedy", False) else "direct greedy"
seed = inf.get("seed")
lines = [
    ("INKWELL / LIVE GPU CAPTURE (not a replay)", "#7ee787", True),
    ("", "#e6edf3", False),
    (f"GPU: {gpu['gpu_name']} / driver {gpu['driver_version']} / {gpu['gpu_total_memory_mib']} MiB", "#e6edf3", False),
    (f"Model: {inf['model']}", "#e6edf3", False),
    (f"Run: seed {seed} / {phase} / FP16 / main_device=cpu", "#e6edf3", False),
    (f"Process PID {gpu['process_pid']} / {gpu['seconds']:.1f} s / exit {gpu['exit']}", "#e6edf3", False),
    (f"nvidia-smi peak for this process: {gpu['peak_observed_process_mib']} MiB", "#79c0ff", False),
    (f"GPU memory peak: {gpu['peak_observed_gpu_memory_mib']} MiB / max utilization: {gpu['max_observed_gpu_utilization_pct']}%", "#79c0ff", False),
    (f"Samples: {len(gpu['process_samples'])} process / {len(gpu['gpu_samples'])} GPU at {gpu['interval_seconds']} s interval", "#8b949e", False),
    ("", "#e6edf3", False),
    (f"Tokens: {inf['generated_tokens']} total / {inf.get('reasoning_tokens')} reasoning / generation {inf['generation_seconds']:.2f} s", "#e6edf3", False),
    (f"Answer: {answer_line}", "#7ee787", True),
    ("", "#e6edf3", False),
    ("Raw trace: results/live-thinkingless-1235.gpu.json", "#8b949e", False),
    ("Device path: local terminal -> Python/Transformers -> GTX 1060 + CPU layers", "#8b949e", False),
    ("This image is generated from the live capture JSON, not from a replayed recording.", "#8b949e", False),
]

width = 1120
line_height = 28
wrapped = []
for text, color, bold in lines:
    if text and len(text) > 84:
        pieces = textwrap.wrap(text, width=84, subsequent_indent="  ")
        wrapped.extend((piece, color, bold) for piece in pieces)
    else:
        wrapped.append((text, color, bold))
top_pad = 92
bottom_pad = 54
height = top_pad + line_height * len(wrapped) + bottom_pad
parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
         f'<rect width="100%" height="100%" fill="#0d1117"/>',
         '<rect x="24" y="24" width="' + str(width - 48) + '" height="' + str(height - 48) + '" rx="14" fill="#161b22" stroke="#30363d"/>',
         '<circle cx="52" cy="52" r="7" fill="#ff7b72"/><circle cx="74" cy="52" r="7" fill="#d29922"/><circle cx="96" cy="52" r="7" fill="#3fb950"/>']
y = top_pad
for text, color, bold in wrapped:
    if text:
        esc = html.escape(text)
        weight = ' font-weight="700"' if bold else ''
        parts.append(f'<text x="52" y="{y}" fill="{color}" font-family="DejaVu Sans Mono, monospace" font-size="18"{weight}>{esc}</text>')
    y += line_height
parts.append('</svg>')
svg = "\n".join(parts)
Path(args.out_svg).write_text(svg)
subprocess.run(["rsvg-convert", "-w", str(width), "-o", args.out_png, args.out_svg], check=True)
print(args.out_png)
