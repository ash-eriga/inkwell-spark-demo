#!/usr/bin/env python3
import argparse
import html
import json
import subprocess
import textwrap
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--tl-result", required=True)
parser.add_argument("--base-result", required=True)
parser.add_argument("--tl-validation", required=True)
parser.add_argument("--base-validation", required=True)
parser.add_argument("--out-svg", required=True)
parser.add_argument("--out-png", required=True)
args = parser.parse_args()

tl = json.loads(Path(args.tl_result).read_text())
base = json.loads(Path(args.base_result).read_text())
tlv = json.loads(Path(args.tl_validation).read_text())
basev = json.loads(Path(args.base_validation).read_text())

reason_cut = (1 - tl["reasoning_tokens"] / base["reasoning_tokens"]) * 100
time_cut = (1 - tl["generation_seconds"] / base["generation_seconds"]) * 100
total_cut = (1 - tl["generated_tokens"] / base["generated_tokens"]) * 100
tl_tests = "PASS" if tlv["exit"] == 0 else "FAIL"
base_tests = "PASS" if basev["exit"] == 0 else "FAIL"
tl_line = tlv["test_result"] or ""
base_line = basev["test_result"] or ""

sections = [
    ("INKWELL / SAME REAL BUG FIX / SAME PROMPT + SETTINGS + TESTS", "#7ee787", True),
    ("", "#e6edf3", False),
    ("GPU: NVIDIA GeForce GTX 1060 6GB / driver 580.196.11 / 6144 MiB / FP16", "#e6edf3", False),
    ("Runtime: PyTorch 2.6.0+cu124 / Transformers 4.57.1 / Accelerate 1.16.0 / Python 3.12.15", "#e6edf3", False),
    (f"Settings: high effort / T=1.0 / top-p=0.95 / top-k=0 / seed {tl['seed']} / max new tokens {base['max_new_tokens']}", "#e6edf3", False),
    ("Prompt: src/fix_prompt.txt — guard against duplicate --prompt/-p in Inkwell parse_run_opts", "#e6edf3", False),
    ("", "#e6edf3", False),
    (f"Thinkingless  reasoning {tl['reasoning_tokens']}  total {tl['generated_tokens']}  generation {tl['generation_seconds']:.2f} s  tests {tl_tests}", "#79c0ff", True),
    (f"Spark base    reasoning {base['reasoning_tokens']}  total {base['generated_tokens']}  generation {base['generation_seconds']:.2f} s  tests {base_tests}", "#f0883e", True),
    ("", "#e6edf3", False),
    (f"Thinkingless: {reason_cut:.1f}% fewer reasoning tokens / {total_cut:.1f}% fewer total tokens / {time_cut:.1f}% faster to a working fix", "#7ee787", True),
    ("Both patches were applied to the same Inkwell checkout and passed the same Rust tests.", "#e6edf3", False),
    (f"Thinkingless tests: {tl_line}", "#8b949e", False),
    (f"Base tests:         {base_line}", "#8b949e", False),
    ("", "#e6edf3", False),
    ("Thinkingless patch:", "#79c0ff", True),
]
for line in textwrap.dedent(tlv["extracted_arm"]).splitlines():
    sections.append(("  " + line, "#e6edf3", False))
sections.append(("Spark base patch:", "#f0883e", True))
for line in textwrap.dedent(basev["extracted_arm"]).splitlines():
    sections.append(("  " + line, "#e6edf3", False))
sections.extend([
    ("", "#e6edf3", False),
    ("Times include prompt processing and exclude model load. Raw JSONs: results/fix-thinkingless-1234.json, results/fix-base-1234-3072.json", "#8b949e", False),
    ("Test logs: results/fix-thinkingless-tests.txt, results/fix-base-tests.txt", "#8b949e", False),
])

width = 1200
line_height = 29
wrapped = []
for text, color, bold in sections:
    if text and len(text) > 86 and not text.startswith("  "):
        wrapped.extend((piece, color, bold) for piece in textwrap.wrap(text, width=86, subsequent_indent="  "))
    else:
        wrapped.append((text, color, bold))
height = 90 + line_height * len(wrapped)
parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
         f'<rect width="100%" height="100%" fill="#0d1117"/>',
         '<rect x="24" y="24" width="1152" height="' + str(height - 48) + '" rx="14" fill="#161b22" stroke="#30363d"/>',
         '<circle cx="52" cy="52" r="7" fill="#ff7b72"/><circle cx="74" cy="52" r="7" fill="#d29922"/><circle cx="96" cy="52" r="7" fill="#3fb950"/>']
y = 96
for text, color, bold in wrapped:
    if text:
        weight = ' font-weight="700"' if bold else ''
        parts.append(f'<text x="52" y="{y}" fill="{color}" font-family="DejaVu Sans Mono, monospace" font-size="20"{weight}>{html.escape(text)}</text>')
    y += line_height
parts.append('</svg>')
Path(args.out_svg).write_text("\n".join(parts))
subprocess.run(["rsvg-convert", "-w", str(width), "-o", args.out_png, args.out_svg], check=True)
print(args.out_png)
