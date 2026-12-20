#!/usr/bin/env python3
"""Run a command while sampling nvidia-smi for that process and the whole GPU."""
import argparse
import json
import subprocess
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--out", required=True)
parser.add_argument("--stdout", required=True)
parser.add_argument("--stderr", required=True)
parser.add_argument("--interval", type=float, default=0.25)
parser.add_argument("cmd", nargs=argparse.REMAINDER)
args = parser.parse_args()
cmd = args.cmd[1:] if args.cmd and args.cmd[0] == "--" else args.cmd
if not cmd:
    raise SystemExit("missing command after --")

gpu = subprocess.check_output(
    ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"],
    text=True, timeout=10,
).strip()
gpu_name, driver, total_mib = [part.strip() for part in gpu.split(",", 2)]

samples = []
gpu_samples = []
start = time.monotonic()
out_path = Path(args.stdout)
err_path = Path(args.stderr)
out_path.parent.mkdir(parents=True, exist_ok=True)
err_path.parent.mkdir(parents=True, exist_ok=True)

with out_path.open("w") as out, err_path.open("w") as err:
    child = subprocess.Popen(cmd, stdout=out, stderr=err)
    try:
        while True:
            returncode = child.poll()
            elapsed = round(time.monotonic() - start, 3)
            try:
                rows = subprocess.check_output(
                    ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                    text=True, timeout=5,
                )
                for row in rows.splitlines():
                    parts = [p.strip() for p in row.split(",")]
                    if len(parts) >= 2 and parts[0].isdigit() and int(parts[0]) == child.pid:
                        samples.append({"t": elapsed, "pid": child.pid, "used_memory_mib": int(parts[1])})
            except (subprocess.SubprocessError, ValueError):
                pass
            try:
                gpu_row = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                    text=True, timeout=5,
                ).strip()
                parts = [p.strip() for p in gpu_row.split(",")]
                if len(parts) >= 2:
                    gpu_samples.append({"t": elapsed, "memory_used_mib": int(parts[0]), "utilization_pct": int(parts[1])})
            except (subprocess.SubprocessError, ValueError):
                pass
            if returncode is not None:
                break
            if time.monotonic() - start > 1800:
                child.kill()
                raise TimeoutError("command exceeded 1800 s")
            time.sleep(args.interval)
    finally:
        if child.poll() is None:
            child.kill()

seconds = round(time.monotonic() - start, 3)
result = {
    "command": cmd,
    "gpu_name": gpu_name,
    "driver_version": driver,
    "gpu_total_memory_mib": int(total_mib),
    "process_pid": child.pid,
    "exit": returncode,
    "seconds": seconds,
    "interval_seconds": args.interval,
    "peak_observed_process_mib": max((s["used_memory_mib"] for s in samples), default=None),
    "peak_observed_gpu_memory_mib": max((s["memory_used_mib"] for s in gpu_samples), default=None),
    "max_observed_gpu_utilization_pct": max((s["utilization_pct"] for s in gpu_samples), default=None),
    "process_samples": samples,
    "gpu_samples": gpu_samples,
    "stdout": str(out_path),
    "stderr": str(err_path),
}
Path(args.out).write_text(json.dumps(result, indent=2))
print(json.dumps({k: result[k] for k in ("gpu_name", "driver_version", "gpu_total_memory_mib", "process_pid", "exit", "seconds", "peak_observed_process_mib", "peak_observed_gpu_memory_mib", "max_observed_gpu_utilization_pct")}, indent=2))
print("stdout:", out_path.read_text()[:1200])
