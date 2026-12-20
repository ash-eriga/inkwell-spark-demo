import json
import subprocess
import sys
import time

binary, model, case = sys.argv[1:]
first, second = "Reply only ALPHA", "Reply only BETA"
args = {"duplicate": [first, "-p", second], "single": [first],
        "reverse": ["-p", second, first]}[case]
cmd = [binary, "run", "--model", model, "--temperature", "0", "--max-tokens", "6", *args]
samples = []
start = time.monotonic()
with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
    try:
        while True:
            try:
                answer, error = child.communicate(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() - start > 120:
                    raise TimeoutError("CLI timeout")
                rows = subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid,used_memory",
                                                "--format=csv,noheader,nounits"], text=True, timeout=5)
                for row in rows.splitlines():
                    pid, memory = row.split(",", 1)
                    if int(pid) == child.pid:
                        samples.append([round(time.monotonic() - start, 3), int(memory)])
    finally:
        if child.poll() is None:
            child.kill()
print(json.dumps(dict(case=case, args=args, exit=child.returncode, answer=answer.strip(),
                      stderr=error.strip(), seconds=round(time.monotonic() - start, 3),
                      peak_observed_mib=max((m for _, m in samples), default=None),
                      samples=samples), indent=2))
