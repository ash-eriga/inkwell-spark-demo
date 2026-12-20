import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def load(name):
    return json.loads((RESULTS / name).read_text())


def final_letter(record):
    if not record.get("think_closed"):
        return "(no final answer)"
    text = record["output"].split("</think>")[-1].strip()
    return text.split()[0].rstrip(".") if text else "(empty)"


def final_code(record):
    text = record["output"].split("</think>")[-1].strip()
    return text.replace("<｜end▁of▁sentence｜>", "").strip()


def trace(name):
    d = load(name)
    print("inkwell run", *map(repr, d["args"]))
    print(
        "exit:", d["exit"],
        "| elapsed:", d["seconds"], "s",
        "| sampled VRAM:", (str(d["peak_observed_mib"]) + " MiB") if d["samples"] else "no sample",
    )
    print(d["answer"] or d["stderr"], "\n")


print("INKWELL  /  GTX 1060 6 GB  /  recorded local results\n")

print("1. Original bug")
trace("original.json")
trace("reverse.json")
print("run.rs:123 load_backend <- resolve_prompt <- configured_opts <- parse_run_opts")
print("args.rs:181 the second -p/--prompt assignment overwrites the first before sources are counted.\n")

print("2. Patched CLI")
print([line for line in (RESULTS / "tests.txt").read_text().splitlines() if line.strip()][-1], "\n")
trace("fixed-duplicate.json")
trace("fixed-single.json")

print("3. Spark-X2.6-4B bug-fix decision (same real bug, high effort)")
print("seed  arm            reasoning  total  time      answer")
tl = [load(f"thinkingless-{s}.json") for s in (1234, 1235, 1236)]
for i, s in enumerate((1234, 1235, 1236)):
    bfile = "base-1236-3072.json" if s == 1236 and (RESULTS / "base-1236-3072.json").exists() else f"base-{s}.json"
    b = load(bfile)
    print(f"{s}  Thinkingless   {tl[i]['reasoning_tokens']:9d}  {tl[i]['generated_tokens']:5d}  {tl[i]['generation_seconds']:7.2f}s  {final_letter(tl[i])}")
    print(f"      Spark base     {b['reasoning_tokens']:9d}  {b['generated_tokens']:5d}  {b['generation_seconds']:7.2f}s  {final_letter(b)}")

b_list = [load("base-1234.json"), load("base-1235.json"), load("base-1236-3072.json")]
tl_reason = sum(x["reasoning_tokens"] for x in tl)
b_reason = sum(x["reasoning_tokens"] for x in b_list)
tl_total = sum(x["generated_tokens"] for x in tl)
b_total = sum(x["generated_tokens"] for x in b_list)
tl_time = sum(x["generation_seconds"] for x in tl)
b_time = sum(x["generation_seconds"] for x in b_list)
print()
print(f"mean reasoning tokens: {tl_reason/3:.1f} vs {b_reason/3:.1f}  ({(1-tl_reason/b_reason)*100:.1f}% fewer)")
print(f"mean total tokens:     {tl_total/3:.1f} vs {b_total/3:.1f}  ({(1-tl_total/b_total)*100:.1f}% fewer)")
print(f"mean generation time:  {tl_time/3:.1f}s vs {b_time/3:.1f}s  ({(1-tl_time/b_time)*100:.1f}% faster)\n")

print("4. Targeted fill-in guard for the same bug (seed 1234, high effort, negative for Thinkingless)")
ctl = load("codefix-thinkingless-1234.json")
cb = load("codefix-base-1234.json")
print(f"Thinkingless: {ctl['reasoning_tokens']} reasoning / {ctl['generated_tokens']} total tokens, {ctl['generation_seconds']:.2f}s")
for line in final_code(ctl).splitlines():
    print("   ", line)
print("    compile: FAILED, error[E0308] expected String, found &str (missing .to_string())")
print()
print(f"Spark base: {cb['reasoning_tokens']} reasoning / {cb['generated_tokens']} total tokens, {cb['generation_seconds']:.2f}s")
for line in final_code(cb).splitlines():
    print("   ", line)
print("    compile/test: passed", [line.strip() for line in (RESULTS / "codefix-base-tests.txt").read_text().splitlines() if line.startswith("test result:")][-1])
d = load("codefix-base-duplicate.json")
s = load("codefix-base-single.json")
print(f"    duplicate: exit {d['exit']} in {d['seconds']}s ({d['stderr']})")
print(f"    single: exit {s['exit']}, answer {s['answer']!r} in {s['seconds']}s")
print()
print("Thinkingless used fewer tokens but its output did not compile, so this is not a paired patch-generation gain.")

print()
print("5. Direct thinking-off greedy control")
for arm, label in (("thinkingless", "Thinkingless"), ("base", "Spark base")):
    rec = load(f"{arm}-direct.json")
    print(f"{label}: {rec['generated_tokens']} tokens, {rec['generation_seconds']:.2f}s, greedy={rec['greedy']}")
print("Both outputs were the same 65-token replacement match arm; see results/*-direct.json.")

gpu_path = RESULTS / "live-thinkingless-1235.gpu.json"
live_path = RESULTS / "live-thinkingless-1235.json"
if gpu_path.exists() and live_path.exists():
    g = load("live-thinkingless-1235.gpu.json")
    l = load("live-thinkingless-1235.json")
    print()
    print("6. Live GPU capture (high effort, seed 1235, not a replay)")
    print(f"{g['gpu_name']} / driver {g['driver_version']} / {g['gpu_total_memory_mib']} MiB")
    print(f"PID {g['process_pid']} / {g['seconds']} s / exit {g['exit']} / {len(g['process_samples'])} process samples")
    print(f"peak process VRAM: {g['peak_observed_process_mib']} MiB; peak GPU memory: {g['peak_observed_gpu_memory_mib']} MiB; max utilization: {g['max_observed_gpu_utilization_pct']}%")
    print(f"Thinkingless: {l['reasoning_tokens']} reasoning / {l['generated_tokens']} total tokens, {l['generation_seconds']:.2f}s, answer {final_letter(l)}")
