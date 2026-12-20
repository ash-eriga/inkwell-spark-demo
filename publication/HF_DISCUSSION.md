# [HER Hack-Astron #9] [Spark × SkillHub] Inkwell duplicate-prompt bug: 32.5% fewer reasoning tokens with Thinkingless

## Project and track

**Project:** Inkwell silent prompt overwrite  
**Track:** On-device deployment

Inkwell is a local LLM CLI in Rust. Passing both a positional prompt and `-p`/`--prompt` made it silently drop the first prompt, load a 35B model on GPU, answer the second prompt, and exit 0.

I traced the bug to `inkwell-cli/src/cmd/args.rs:181`, patched it with regression tests, and compared `Ash-Eriga/Spark-X2.6-4B-Thinkingless` against `XHToken/Spark-X2.6-4B` locally on a GTX 1060 6 GB. Across three fixed seeds, Thinkingless reached the same correct fix choice with **32.5% fewer reasoning tokens**, **31.5% fewer total tokens**, and **31.0% less generation time**.

## User and task

Scripts or agents wrapping Inkwell can supply a positional question while a default `-p` flag is still set. Before the fix, Inkwell answered the wrong question and returned success.

- **Repro input:** `inkwell run 'Reply only ALPHA' -p 'Reply only BETA'`
- **Acceptance criteria (set before the runs):**
  - Duplicate prompts fail with exit 2 (`CliError::Usage`) before loading the backend.
  - A single positional, `-p`, or `--prompt` input still works.
  - Missing flag values return an error.
  - In the Spark comparison, pick the smallest correct fix among options A through D (correct answer: A, return `CliError::Usage` when `prompt.is_some()` before overwriting).

## SkillHub skill and the Spark-X2.6 model used

- **Skill:** `global/systematic-debugging` v`20261124.144430` ([SkillHub page](https://skill.xfyun.cn/space/global/systematic-debugging), receipt in `results/skill.json`).
- **Host and skill steps:** Factory Droid on local Linux. Using `root-cause-tracing.md`, it traced the wrong answer back through `load_backend`, `resolve_prompt`, and `configured_opts` to `parse_run_opts`, finding the overwrite before the final source count.
- **Primary model:** `Ash-Eriga/Spark-X2.6-4B-Thinkingless` (`3f018105b6b5778276f29278284d61b2c53a7f4f`), a derivative of `XHToken/Spark-X2.6-4B`.
- **Base comparison:** `XHToken/Spark-X2.6-4B` (`12ccdad6047e5a42fc84915b73ec854b50b6cba5`).
- **Spark's step:** Choose the smallest correct fix for the real bug from the `parse_run_opts` logic (`src/prompt.txt`). Both checkpoints ran locally in FP16 on the GTX 1060 with no cloud inference.
- **Other tools:** `Mia-AiLab/Qwen4-35B-A3B-EXL3-v3-12GB` served only as the Inkwell backend to reproduce the CLI bug and verify the patched control. Stack: Rust 1.99.1, CUDA 12.6, Python 3.12.15, PyTorch 2.6.0+cu124, Transformers 4.57.1, Accelerate 1.16.0, `nvidia-smi`.

## Demo (required: video or illustrated walkthrough)

Images 1, 2, and 4 are terminal renders replayed from saved local JSON logs. Image 3 comes from a separate live `nvidia-smi` capture.

![Original Inkwell bug trace](https://raw.githubusercontent.com/ash-eriga/inkwell-spark-demo/main/demo/before.png)

1. **Bug reproduced.** `inkwell run 'Reply only ALPHA' -p 'Reply only BETA'` returned `BETA` with exit 0 in 15.84 s (3,924 MiB peak sampled on the PID). Reversing the arguments already failed with `unknown flag`, pointing to argument parsing rather than sampling.

![Three-seed Spark-X2.6 comparison](https://raw.githubusercontent.com/ash-eriga/inkwell-spark-demo/main/demo/models.png)

2. **Spark comparison (3 seeds, high effort).** Same prompt, same settings (T=1.0, top-p=0.95, top-k=0), Thinkingless first in each pair. All six runs picked **A**. Thinkingless averaged **888.7 vs 1,317.3 reasoning tokens (-32.5%)**, **939.7 vs 1,372.0 total tokens (-31.5%)**, and **419.2 s vs 607.7 s (-31.0%)**.

![Live GPU capture of Thinkingless seed 1235](https://raw.githubusercontent.com/ash-eriga/inkwell-spark-demo/main/demo/gpu-live.png)

3. **Live GPU capture.** Fresh Thinkingless run (seed 1235, high effort) sampled once per second with `nvidia-smi`. PID 3202334 ran 375.0 s and exited 0, peaking at **4,034 MiB** process VRAM, **5,149 MiB** total GPU memory, and **98%** GPU utilization (349 process samples, 357 GPU samples). It reproduced the exact saved token counts: 505 reasoning, 562 total, answer A.

![Patched CLI trace](https://raw.githubusercontent.com/ash-eriga/inkwell-spark-demo/main/demo/after.png)

4. **Patched CLI.** The duplicate prompt now exits 2 in 3 ms before loading the backend. A single prompt still answers `ALPHA` with exit 0 and 3,914 MiB sampled. All 112 tests pass (2 ignored).

**Pipeline:** `src/prompt.txt` -> local Spark FP16 output (`results/*.json`) -> verified canonical patch (`src/fix.patch`) and regression tests (`src/regression.rs`) -> Rust tests and Qwen4 GPU check. Human review checked the patch, compiler output, raw token IDs, layer placement hooks, and GPU samples.

## Reproduction

Code, prompts, and raw JSON logs: https://github.com/ash-eriga/inkwell-spark-demo

**Hardware and runtime:** Intel i7-6700, 16 GB RAM, GTX 1060 6 GB (6,144 MiB), driver 580.196.11, CUDA 12.6. Cached Hugging Face weights loaded in FP16 with PyTorch 2.6.0+cu124, Transformers 4.57.1, and Accelerate 1.16.0. No weights are redistributed.

**Placement note:** With `device_map="auto"`, Accelerate offloaded CPU-assigned layers to the GPU on every forward pass. `src/infer.py` sets `main_device="cpu"` so layers 0 to 15 plus tied embedding/`lm_head` stay on `cuda:0` and layers 16 to 35 stay resident on CPU. This cut seed 1234 wall time without changing token counts; every JSON records its `device_map` and hooks.

```sh
npx -y @astron-team/skillhub@0.3.3 install global/systematic-debugging --version 20261124.144430 --dir /tmp/hack-astron-skills
hf download Ash-Eriga/Spark-X2.6-4B-Thinkingless --revision 3f018105b6b5778276f29278284d61b2c53a7f4f
hf download XHToken/Spark-X2.6-4B --revision 12ccdad6047e5a42fc84915b73ec854b50b6cba5

python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --seed 1234 --max-new-tokens 1536
# Repeat for seeds 1235 and 1236 (seed 1236 base needs --max-new-tokens 3072)

python src/capture_gpu.py --interval 1.0 --out results/live.gpu.json --stdout results/live.json --stderr /tmp/live.err -- \
  python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1235 --max-new-tokens 1536
python src/report.py
```

To verify the Inkwell fix in a disposable checkout of revision `4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44` (with `MODEL` set to a Qwen4 v3-12GB EXL3 checkpoint):

```sh
cat "$ENTRY/src/regression.rs" >> inkwell-cli/src/cmd/tests.rs
cargo test --locked -p inkwell-cli --no-default-features --features server cmd::tests   # fails before patch
git apply "$ENTRY/src/fix.patch"
cargo test --locked -p inkwell-cli --no-default-features --features server -- --test-threads=1
cargo build --release --locked -p inkwell-cli --features server
for case in duplicate reverse single; do
  python "$ENTRY/src/trace.py" ./target/release/inkwell "$MODEL" "$case"
done
```

Expected: 112 passed, 2 ignored.

```diff
--- a/inkwell-cli/src/cmd/args.rs
+++ b/inkwell-cli/src/cmd/args.rs
@@ -178,7 +178,12 @@
                     .map_err(|error| CliError::Usage(error.to_string()))?;
             }
             "--system" => opts.system = Some(next_val(args, &mut index, arg)?),
-            "--prompt" | "-p" => *prompt = Some(next_val(args, &mut index, arg)?),
+            "--prompt" | "-p" => {
+                if prompt.is_some() {
+                    return Err(CliError::Usage("prompt already supplied".to_string()));
+                }
+                *prompt = Some(next_val(args, &mut index, arg)?);
+            }
             "--prompt-file" => opts.prompt_file = Some(next_val(args, &mut index, arg)?),
```

## Results and limitations

### Main comparison (fix choice on the real bug, FP16, high effort, T=1.0, top-p=0.95, top-k=0)

Reasoning tokens are tokens before `</think>`. Generation time includes prompt prefill and excludes model load.

| Seed | Model | Reasoning | Total | Generation | Answer | Reasoning cut |
|---|---|---:|---:|---:|:---:|---:|
| 1234 | Thinkingless | 697 | 751 | 333.56 s | A | 27.1% |
| 1234 | Spark base | 956 | 1,008 | 462.17 s | A | |
| 1235 | Thinkingless | 505 | 562 | 255.63 s | A | 63.6% |
| 1235 | Spark base | 1,387 | 1,433 | 637.63 s | A | |
| 1236 | Thinkingless | 1,464 | 1,506 | 668.31 s | A | 9.0% |
| 1236 | Spark base | 1,609 | 1,675 | 723.23 s | A | |
| **Mean** | **Thinkingless vs base** | **888.7 vs 1,317.3** | **939.7 vs 1,372.0** | **419.2 vs 607.7 s** | **6/6 A** | **32.5%** |

Seed 1236 base hit the 1,536-token cap without closing `</think>` (`results/base-1236.json`). A retry at cap 3,072 (`results/base-1236-3072.json`) produced the exact same first 1,536 token IDs and finished at 1,675 tokens; that completed run is used above.

### Additional code-generation checks (same bug, seed 1234)

| Test | Thinkingless | Spark base | Outcome |
|---|---|---|---|
| Direct patch (`--direct`, thinking off, greedy) | 65 tok, 31.05 s | 65 tok, 33.18 s | Identical valid arm; both pass 112 tests |
| Fill-in guard (`src/codefix_prompt.txt`, high effort) | 411 reasoning, 156.83 s | 939 reasoning, 374.13 s | Thinkingless failed `E0308` (missing `.to_string()`); base passed 112 tests |
| Explicit fill-in (`src/fix_prompt.txt`, high effort) | 225 reasoning, 99.77 s | No `</think>` in 1,536 or 3,072 tok | Thinkingless completed and passed 112 tests; base emitted a valid guard mid-reasoning that passed 112 tests |

### Limitations

- One real bug and three seeds with sampling (9% to 64% per-seed cut). This is not a general coding benchmark.
- The main table tests choosing the smallest correct fix, not open-ended patch writing. Code-generation behavior varied by prompt (see table above); raw logs for every probe are in `results/`.
- Timings are per-process wall times, not throughput. The live seed 1235 capture reproduced the exact token counts (505/562) but took 287.47 s vs 255.63 s saved, so it is kept separate from the table.
- VRAM figures are polled `nvidia-smi` maxima, not exact allocator peaks. No sample in a 3 ms CLI exit does not mean zero VRAM.
- Qwen4 validation ran separately from Spark. No physical network disconnect was tested. Reverse-order CLI rejection still prints `unknown flag`. The original Inkwell checkout was not modified.

## Contributors and disclosure

- **Contributor:** [Ash-Eriga](https://huggingface.co/Ash-Eriga) (individual entry). Selected Inkwell, ran on local hardware, reviewed results, and authored the Thinkingless checkpoint.
- **AI assistance:** Factory Droid helped with root-cause tracing, prompts, scripts, test runs, figures, and drafting. Results were verified against the repo, compiler, test suite, and saved logs.
- **Sources and licenses:** Inkwell `4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44` (MIT, see `LICENSE`). SkillHub `global/systematic-debugging` v`20261124.144430`. No weights, credentials, or private data are redistributed.
