#!/usr/bin/env python3
import argparse
import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("result_json")
parser.add_argument("--checkout", default="/tmp/hack-inkwell-baseline")
parser.add_argument("--out-log", required=True)
args = parser.parse_args()

result = json.loads(Path(args.result_json).read_text())
text = result["output"]
if "</think>" in text:
    text = text.split("</think>")[-1]
text = text.replace("<｜end▁of▁sentence｜>", "").strip()
fence = re.search(r"```(?:rust|rs)?\s*(.*?)```", text, re.S)
code = fence.group(1).strip() if fence else text
if "is_some" not in code or "CliError::Usage" not in code:
    raise SystemExit("missing required logic: " + code[:500])

if '"--prompt" | "-p"' in code:
    code = code[code.find('"--prompt" | "-p"'):]
    brace = code.find("{")
    if brace >= 0:
        depth = 0
        end = None
        for i, ch in enumerate(code[brace:], start=brace):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end is None:
            raise SystemExit("unbalanced arm braces")
        code = code[:end].strip()
    arm = textwrap.indent(textwrap.dedent(code), "            ")
else:
    guard = textwrap.indent(textwrap.dedent(code), "                ")
    arm = ('            "--prompt" | "-p" => {\n' + guard +
           '\n                *prompt = Some(next_val(args, &mut index, arg)?);\n'
           '            }')

checkout = Path(args.checkout)
args_rs = checkout / "inkwell-cli/src/cmd/args.rs"
backup = args_rs.read_text()
canonical_start = backup.index('            "--prompt" | "-p" => {')
canonical_end = backup.index('            "--prompt-file" =>', canonical_start)
candidate = backup[:canonical_start] + arm + "\n" + backup[canonical_end:]
proc_code = None
try:
    args_rs.write_text(candidate)
    proc = subprocess.run(
        ["cargo", "test", "--locked", "-p", "inkwell-cli", "--no-default-features", "--features", "server", "--", "--test-threads=1"],
        cwd=checkout, text=True, capture_output=True, timeout=180,
        env={**os.environ, "CARGO_TERM_COLOR": "never"},
    )
    log = proc.stdout + proc.stderr
    proc_code = proc.returncode
finally:
    args_rs.write_text(backup)
Path(args.out_log).write_text(log)
result_lines = [line for line in log.splitlines() if line.startswith("test result:")]
test_names = [line for line in log.splitlines() if line.startswith("test cmd::tests::reject_duplicate_prompt") or line.startswith("test cmd::tests::valid_single_prompt")]
print(json.dumps({
    "result_json": args.result_json,
    "extracted_arm": arm,
    "exit": proc_code,
    "test_result": result_lines[-1] if result_lines else None,
    "regression_tests": test_names,
    "log": args.out_log,
}, indent=2))
