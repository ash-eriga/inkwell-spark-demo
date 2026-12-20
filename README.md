# [HER Hack-Astron #9] [Spark × SkillHub] Inkwell silent prompt overwrite: fix choice with 32.5% less reasoning

**Published entry:** [Hugging Face Discussion](https://huggingface.co/Ash-Eriga/Spark-X2.6-4B-Thinkingless/discussions/1) · [GitHub registration comment](https://github.com/XHToken/Spark-X2.6/discussions/35#discussioncomment-20576444)

## Project and track

On-device deployment. A developer wrapping [Inkwell](https://github.com/ash-eriga/inkwell/tree/4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44) in a script can accidentally supply both a positional question and a default `-p` prompt. Instead of failing, the original CLI silently discarded the first question, ran a 35B model and returned success. A script could accept the wrong answer.

## User and task

I used two deliberately distinct markers to make the real bug visible. The command must reject conflicting inputs, not overwrite the first prompt. A single positional, short or long prompt should still work. The regression also checks a missing flag value. These expectations were tested before Spark ran.

For the model comparison, each checkpoint received the actual `parse_run_opts` code and the bug report, and had to choose the smallest correct fix among four candidate statements. The correct option (A) rejects a second `--prompt`/`-p` when `prompt.is_some()` before assigning it; the three distractors each break a working single-prompt case or leave the overwrite intact. I also ran a targeted fill-in patch test for the same bug, reported below with its negative result for Thinkingless.

## Illustrated demo

Items 1–4 are terminal screenshots replaying saved real results, not a live stream; item 5 is generated from a new live GPU capture. The GPU activity and answers came from real local executions. Common model and sampling flags are omitted on screen; see `src/trace.py`, `src/capture_gpu.py` and `src/report.py`.

![Wrong answer and real GPU usage](demo/before.png)

1. The ambiguous request returned **BETA** with exit 0 in 15.84 s. NVIDIA reported up to 3,924 MiB for this process. Reversing the arguments already caused an error. This difference points to parsing, not sampling.

![Real bug fix decision and Thinkingless reduction](demo/models.png)

2. Same real bug, same code context, three fixed seeds, high effort. Thinkingless reached the same correct fix with fewer reasoning tokens on every seed: mean **888.7 vs 1,317.3 reasoning tokens (32.5% fewer)**, total tokens **939.7 vs 1,372.0 (31.5% fewer)**, and generation time **419.2 s vs 607.7 s (31.0% faster)**. Per-seed reasoning reductions were 27%, 64% and 9%. All six replies chose A. Times include prompt processing and exclude model load.

![Rejection and working single prompt](demo/after.png)

3. The same ambiguous command now exits 2 in 3 ms. The guard runs before backend loading. One valid prompt still produces **ALPHA**, with 3,914 MiB observed. This control matters: breaking GPU inference would also make the memory trace disappear.

![Targeted fill-in patch result](demo/codefix.png)

4. In a targeted fill-in patch test, Spark base wrote a complete guard that compiled and passed validation. Thinkingless wrote a shorter guard but omitted `.to_string()`, so its output failed to compile. This is not a paired patch-generation gain.

![Live GPU capture of Spark Thinkingless](demo/gpu-live.png)

5. New live run on the physical GTX 1060: `capture_gpu.py` sampled `nvidia-smi` every 1 s while Thinkingless ran seed 1235 at high effort. PID 3202334 exited 0 after 375.0 s; sampled peaks were 4,034 MiB for the process, 5,149 MiB GPU memory and 98% GPU utilization (349 process samples, 357 GPU samples). The run reproduced the saved seed-1235 result exactly: 505 reasoning and 562 total tokens, answer A. Raw logs: `results/live-thinkingless-1235.gpu.json` and `results/live-thinkingless-1235.json`.

## SkillHub and Spark

Factory Droid used [SkillHub systematic-debugging](https://skill.xfyun.cn/space/global/systematic-debugging), global version 20261124.144430 (receipt in `results/skill.json`). Its `root-cause-tracing.md` guided a backward check from the wrong answer through `load_backend`, `resolve_prompt` and `configured_opts` to `parse_run_opts`. The second assignment overwrote the same Option before the final source count. The agent isolated the cause and wrote the regression. The two Spark checkpoints then ran locally for the bug-fix choice comparison.

The local checkpoints were [Thinkingless](https://huggingface.co/Ash-Eriga/Spark-X2.6-4B-Thinkingless/tree/3f018105b6b5778276f29278284d61b2c53a7f4f) and its [Spark-X2.6-4B parent](https://huggingface.co/XHToken/Spark-X2.6-4B/tree/12ccdad6047e5a42fc84915b73ec854b50b6cba5), loaded locally in FP16 via Transformers 4.57.1 and Accelerate 1.16.0. No cloud inference was used. In a separate thinking-off greedy control (`src/patch_prompt.txt`, `results/thinkingless-direct.json`, `results/base-direct.json`), both models emitted the identical 65-token replacement match arm (31.05 s vs 33.18 s generation with the corrected dispatch), which was compiled and tested after removing the code fence.

In a targeted high-effort fill-in test (`src/codefix_prompt.txt`, seed 1234), the base model produced a guard that compiled, passed 112 tests, rejected a duplicate prompt with exit 2 and kept a single prompt working. Thinkingless produced a shorter guard that omitted `.to_string()` and failed to compile with `E0308`. An earlier unhinted guard attempt also failed: Thinkingless emitted `*prompt.is_some()`, which is a type error, and the base run exhausted the 1,536-token cap. The fill-in prompt gave the function frame and an `is_some()` hint, so it measures targeted completion, not open-ended diagnosis.

A configuration trap found during local testing: with `device_map="auto"` and `max_memory={0: "4GiB", "cpu": "7GiB"}`, Accelerate marks CPU-assigned layers as offloaded to the main GPU and copies their weights from CPU to GPU and back on every forward. Patching the dispatch to `main_device="cpu"` keeps 20 layers resident on CPU and 16 plus the tied embedding/lm_head on the GTX 1060. With the corrected dispatch, seed 1234 reproduced the same token counts (697/956 reasoning tokens) while cutting wall time by about 38%. All reported Spark timings use the corrected `src/infer.py`; the JSON records the hook layout for inspection.

## Results and limitations

One real Inkwell bug, three seeds (1234–1236), one sample per seed at temperature 1.0, top-p 0.95, top-k 0, `reasoning_effort="high"`. Thinkingless ran first in each pair. Reasoning tokens are tokens before the `</think>` token; generation time includes prompt processing and excludes model load.

| Seed | Arm | Reasoning tokens | Total tokens | Time | Answer |
|---|---|---:|---:|---:|---|
| 1234 | Thinkingless | 697 | 751 | 333.56 s | A |
| 1234 | Spark base | 956 | 1,008 | 462.17 s | A |
| 1235 | Thinkingless | 505 | 562 | 255.63 s | A |
| 1235 | Spark base | 1,387 | 1,433 | 637.63 s | A |
| 1236 | Thinkingless | 1,464 | 1,506 | 668.31 s | A |
| 1236 | Spark base | 1,609 | 1,675 | 723.23 s | A |

For seed 1236, `results/base-1236.json` is the original base run truncated at the 1,536-token cap without closing its think block. `results/base-1236-3072.json` is the retry with a 3,072-token cap and the same seed, which completed at 1,675 tokens with the identical first 1,536 generated token IDs. That completed retry is the value shown in the table. Thinkingless stopped within the original 1,536-token cap.

### Targeted fill-in patch (negative for Thinkingless)

Seed 1234, temperature 1.0, top-p 0.95, top-k 0, `reasoning_effort="high"`. The prompt showed the `parse_run_opts` arm with a `/* INSERT */` placeholder and the hint that the Option can be tested with `prompt.is_some()`.

| Arm | Reasoning tokens | Total tokens | Time | Generated guard | Validation |
|---|---:|---:|---:|---|---|
| Thinkingless | 411 | 435 | 156.83 s | `CliError::Usage("duplicate prompt")` | compile error `E0308`, expected `String`, found `&str` |
| Spark base | 939 | 973 | 374.13 s | message with `.to_string()` | 112 passed, 2 ignored; duplicate exit 2 in 7 ms; single prompt `ALPHA`, exit 0 |

Thinkingless used 56.2% fewer reasoning tokens here, but its output did not compile. The base output was applied to an isolated Inkwell checkout (`src/base-fix.patch`), built with the CUDA feature, tested, and exercised against Qwen4. Thinkingless output was compiled as-is and failed; no corrected version is counted as a model success.

The main comparison is a fix-choice decision over the real bug, not a general code benchmark. It used one bug and three seeds with sampling, so per-seed variation is wide (9–64% reasoning reduction); the 32.5% mean is a description of these runs, not a population benchmark or a claim about code tasks generally. A separate 3-pair arithmetic diagnostic showed 47% fewer reasoning tokens but is not used as evidence because it is not this real bug. Direct greedy thinking-off patch generation produced identical valid patches for both models, but that changes the thinking setting and is reported as a control. Reverse-order CLI rejection retains the original imperfect “unknown flag” message.

The hardware figures are individual process wall times and sampled maxima, not throughput or exact peak allocation. `nvidia-smi` was queried after each communication timeout; no sample in 3 ms is not a measurement of zero VRAM. The new live seed-1235 capture reproduced the saved token counts and answer but its generation time (287.47 s) was longer than the saved run (255.63 s), so it is not used in the table. The two Spark runs were separate from Qwen4 validation. No physical network disconnect was tested. The original Inkwell checkout was not modified.

## Reproduction

Linux, Intel i7-6700, 16 GB RAM, GTX 1060 6 GB, driver 580.196.11. Original Hugging Face BF16 weights loaded locally in FP16 via Transformers 4.57.1, Accelerate 1.16.0, Python 3.12 and PyTorch 2.6.0+cu124. `src/infer.py` splits 16 layers to GPU and 20 layers to CPU, with the tied embedding/lm_head on GPU and `main_device="cpu"` so CPU layers stay resident in RAM instead of being copied every token. The JSON files record the device map and hooks. `src/infer.py` uses the prompt in `src/prompt.txt` by default.

```sh
npx -y @astron-team/skillhub@0.3.3 install global/systematic-debugging --version 20261124.144430 --dir /tmp/hack-astron-skills
hf download Ash-Eriga/Spark-X2.6-4B-Thinkingless --revision 3f018105b6b5778276f29278284d61b2c53a7f4f
hf download XHToken/Spark-X2.6-4B --revision 12ccdad6047e5a42fc84915b73ec854b50b6cba5
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --seed 1234 --max-new-tokens 1536
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --prompt src/codefix_prompt.txt --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --prompt src/codefix_prompt.txt --seed 1234 --max-new-tokens 1536
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --prompt src/patch_prompt.txt --direct --max-new-tokens 128
python src/infer.py XHToken/Spark-X2.6-4B --prompt src/patch_prompt.txt --direct --max-new-tokens 128
python src/capture_gpu.py --interval 1.0 --out results/live-thinkingless-1235.gpu.json \
  --stdout results/live-thinkingless-1235.json --stderr /tmp/live.err -- \
  python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1235 --max-new-tokens 1536
python src/make_gpu_demo.py --gpu-json results/live-thinkingless-1235.gpu.json \
  --infer-json results/live-thinkingless-1235.json --out-svg /tmp/gpu-live.svg --out-png demo/gpu-live.png
python src/report.py
```

Seed 1236 base needs `--max-new-tokens 3072` to complete. Set `MODEL` to an existing [Qwen4 v3-12GB EXL3 checkpoint](https://huggingface.co/Mia-AiLab/Qwen4-35B-A3B-EXL3-v3-12GB). In a disposable checkout of the linked Inkwell revision with Rust 1.99.1 and CUDA 12.6 configured, run separately:

```sh
cat "$ENTRY/src/regression.rs" >> inkwell-cli/src/cmd/tests.rs
cargo test --locked -p inkwell-cli --no-default-features --features server cmd::tests
# Expected failure above. Record the original GPU run before applying the patch.
cargo build --release --locked -p inkwell-cli --features server
python "$ENTRY/src/trace.py" ./target/release/inkwell "$MODEL" duplicate
git apply "$ENTRY/src/fix.patch"
cargo test --locked -p inkwell-cli --no-default-features --features server -- --test-threads=1
cargo build --release --locked -p inkwell-cli --features server
for case in duplicate reverse single; do
  python "$ENTRY/src/trace.py" ./target/release/inkwell "$MODEL" "$case"
done
```

To validate the base model's generated guard, restore `args.rs` to the original and run:

```sh
git apply "$ENTRY/src/base-fix.patch"
cargo test --locked -p inkwell-cli --no-default-features --features server -- --test-threads=1
cargo build --release --locked -p inkwell-cli --features server
python "$ENTRY/src/trace.py" ./target/release/inkwell "$MODEL" duplicate
python "$ENTRY/src/trace.py" ./target/release/inkwell "$MODEL" single
```

The Thinkingless output fails at compile time; its exact cargo error is saved in `results/codefix-thinkingless-compile.txt`.

## Contributors and disclosure

Individual: [Ash-Eriga](https://huggingface.co/Ash-Eriga), Thinkingless creator, selected Inkwell and provided the hardware. Factory Droid assisted with investigation, prompting, test design, execution, review and writing. The two Spark models supplied the bug-fix choice and the direct greedy patch. Spark base also produced the targeted guard that compiled and passed validation; Thinkingless produced an invalid guard in that test. Inkwell excerpts are MIT-licensed (see LICENSE). Local GPU traces and demonstration inputs were generated for this entry. No weights are redistributed.
