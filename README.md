# [HER Hack-Astron #9] [Spark × SkillHub] Inkwell silent prompt overwrite: same bug fix, same tests, 225 reasoning tokens

**Published entry:** [Hugging Face Discussion](https://huggingface.co/Ash-Eriga/Spark-X2.6-4B-Thinkingless/discussions/1) · [GitHub registration comment](https://github.com/XHToken/Spark-X2.6/discussions/35#discussioncomment-20576444)

## Project and track

**Project:** Inkwell silent prompt overwrite — small real bug fix on Spark-X2.6  
**Track:** On-device deployment (local edge PC: Intel i7-6700, 16 GB RAM, NVIDIA GeForce GTX 1060 6 GB)

Inkwell is a local LLM CLI written in Rust. If a caller supplies both a positional prompt and a `--prompt`/`-p` value, the original CLI silently discarded the first prompt, loaded a 35B model, answered the second prompt and exited 0. I reproduced the bug at `inkwell-cli/src/cmd/args.rs:181`, wrote regression tests and ran the same small bug-fix prompt on Thinkingless and the Spark base model locally on the same GTX 1060.

## User and task

A developer wrapping Inkwell in a script can accidentally pass a positional question while a default `-p` prompt is still present. The CLI then answers the wrong question and reports success, so the script accepts a wrong answer without any error.

**Input:** `inkwell run 'Reply only ALPHA' -p 'Reply only BETA'`  
**Acceptance:** duplicate prompt returns `CliError::Usage` before loading the backend; one positional, `-p` or `--prompt` input still works; a missing flag value is an error. Spark's step was to write the Rust guard for `parse_run_opts`; each generated guard was applied to the same Inkwell checkout and checked with the same Rust test suite.

## SkillHub skill and the Spark-X2.6 model used

- **Skill:** `global/systematic-debugging`, version `20261124.144430` — https://skill.xfyun.cn/space/global/systematic-debugging. Installed with `npx -y @astron-team/skillhub@0.3.3 install global/systematic-debugging --version 20261124.144430 --dir /tmp/hack-astron-skills`; receipt in `results/skill.json`.
- **Agent host and skill-guided steps:** Factory Droid on the local Linux desktop. The skill's `root-cause-tracing.md` guided the trace backward from the wrong answer through `load_backend`, `resolve_prompt` and `configured_opts` to `parse_run_opts`, isolating the overwriting assignment before the final source count.
- **Spark models:** `Ash-Eriga/Spark-X2.6-4B-Thinkingless` revision `3f018105b6b5778276f29278284d61b2c53a7f4f` (derivative of `XHToken/Spark-X2.6-4B`) and the base `XHToken/Spark-X2.6-4B` revision `12ccdad6047e5a42fc84915b73ec854b50b6cba5`, both local FP16 on the GTX 1060.
- **Step performed by Spark:** generate the missing Rust guard from the same prompt (`src/fix_prompt.txt`) and same settings; additionally a three-seed fix-choice comparison on the same real bug provided supporting reasoning-token data.
- **Other models/tools:** `Mia-AiLab/Qwen4-35B-A3B-EXL3-v3-12GB` was used only as the local Inkwell backend to demonstrate the CLI bug and patched control. Rust/Cargo 1.99.1, CUDA 12.6, Python 3.12.15, PyTorch 2.6.0+cu124, Transformers 4.57.1, Accelerate 1.16.0, `nvidia-smi`. No cloud inference.

## Demo (required: video or illustrated walkthrough)

![Original Inkwell bug: wrong answer and real GPU usage](./demo/before.png)

1. **Original bug — saved real run.** The ambiguous command returned `BETA` with exit 0 in 15.84 s; PID-matched `nvidia-smi` sampling observed up to 3,924 MiB. Reversing the arguments already failed with `unknown flag`, isolating parsing/overwrite rather than sampling. This image is a replay rendered from the saved real run.

![Same real bug fix: both Spark patches pass tests](./demo/fix-work.png)

2. **Same small bug fix, same prompt and settings, same tests.** Prompt: `src/fix_prompt.txt`; high effort, temperature 1.0, top-p 0.95, top-k 0, seed 1234, max new tokens 1536 (base retry 3072), FP16 on the GTX 1060. **Thinkingless produced a completed final patch in 225 reasoning / 258 total tokens and 99.77 s of generation; the patch passed 112 tests (2 ignored).** The **Spark base did not close `</think>` within either the 1,536- or 3,072-token cap** (1,293.75 s to the 3,072 cap). It emitted a syntactically valid guard inside its unfinished reasoning; extracting that guard and applying it to the same checkout also passed the same **112 tests (2 ignored)**. A separate thinking-off greedy control gave the identical valid patch for both: 65 tokens, 31.05 s vs 33.18 s, both passing the same tests. Raw files: `results/working-thinkingless-1234.json`, `results/working-base-1234-3072.json`, `results/thinkingless-direct.json`, `results/base-direct.json`, with test logs `results/fix-*-tests.txt`.

![Spark fix-choice results over three seeds](./demo/models.png)

3. **Supporting three-seed comparison on the same real bug.** With high effort, temperature 1.0, top-p 0.95, top-k 0 and fixed seeds 1234–1236, Thinkingless used a mean of 888.7 reasoning tokens vs 1,317.3 for the base model (**32.5% fewer**), 939.7 vs 1,372.0 total tokens (**31.5% fewer**) and 419.2 s vs 607.7 s generation time (**31.0% faster**). All six replies chose the correct fix choice A. Seed 1236 base completed on a 3,072-token retry with the same first 1,536 generated token IDs.

![Targeted fill-in guard results](./demo/codefix.png)

4. **Earlier target guard probe (honest negative for Thinkingless).** With a less explicit prompt, Thinkingless emitted a shorter guard in 411 reasoning / 435 total tokens and 156.83 s but omitted `.to_string()`; Rust rejected it with `E0308`. Spark base emitted a guard with `.to_string()` in 939 reasoning / 973 total tokens and 374.13 s; it compiled, passed 112 tests, rejected a duplicate prompt with exit 2 in 7 ms, and answered a single prompt `ALPHA` with exit 0.

![Patched CLI and working control](./demo/after.png)

5. **Patched CLI — saved real run.** The ambiguous command now exits 2 in 3 ms with `prompt already supplied`, before loading the backend. A single valid prompt still answers `ALPHA` with exit 0 and 3,914 MiB observed.

![Live GPU capture of local Spark Thinkingless run](./demo/gpu-live.png)

6. **Live GPU capture — new run on the physical GTX 1060.** Thinkingless ran seed 1235 at high effort while `nvidia-smi` sampled the process every 1 s: PID 3202334 exited 0 after 375.0 s; sampled peaks were **4,034 MiB** for the process, **5,149 MiB** GPU memory and **98%** utilization (349 process samples, 357 GPU samples). It reproduced the saved seed-1235 result (505 reasoning / 562 total tokens, answer A). This image is generated from that live capture, not from previously saved results.

**From input to result:** prompt `src/fix_prompt.txt` → raw generated tokens/output in `results/` → extracted Rust arm applied to the same Inkwell checkout → Rust tests (112 passed, 2 ignored) and CLI traces. Human review: inspected the generated code, compiler/tests, raw token IDs, device map, layer hooks and GPU sampling.

## Reproduction

```sh
npx -y @astron-team/skillhub@0.3.3 install global/systematic-debugging --version 20261124.144430 --dir /tmp/hack-astron-skills
hf download Ash-Eriga/Spark-X2.6-4B-Thinkingless --revision 3f018105b6b5778276f29278284d61b2c53a7f4f
hf download XHToken/Spark-X2.6-4B --revision 12ccdad6047e5a42fc84915b73ec854b50b6cba5
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --prompt src/fix_prompt.txt --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --prompt src/fix_prompt.txt --seed 1234 --max-new-tokens 1536
python src/validate_fix.py results/working-thinkingless-1234.json --out-log results/fix-thinkingless-tests.txt
python src/validate_fix.py results/working-base-1234-3072.json --out-log results/fix-base-tests.txt
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --seed 1234 --max-new-tokens 1536
python src/capture_gpu.py --interval 1.0 --out results/live.gpu.json --stdout results/live.json --stderr /tmp/live.err -- python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1235 --max-new-tokens 1536
```

Seed 1236 base needs `--max-new-tokens 3072`. For the CLI bug, set `MODEL` to an existing Qwen4 v3-12GB EXL3 checkpoint and use a disposable checkout of Inkwell revision `4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44` with Rust 1.99.1 and CUDA 12.6; apply `src/fix.patch` and `src/regression.rs` (expected: 112 passed, 2 ignored).

**Device and data path:** Intel i7-6700, 16 GB RAM, NVIDIA GeForce GTX 1060 6 GB (6144 MiB), driver 580.196.11, CUDA 12.6. Local terminal → Python/Transformers or Inkwell process → layers 0–15 plus tied embedding/lm_head on `cuda:0`, layers 16–35 resident on CPU → answer returned to the terminal. `main_device="cpu"` keeps CPU layers resident instead of copying them every token; JSON files record device map and per-module hooks. No remote inference service was used.

**Weights, runtime, settings:** Spark weights reused from the local Hugging Face cache at the revisions above, loaded locally in FP16; no weights redistributed. Python 3.12.15, PyTorch 2.6.0+cu124, Transformers 4.57.1, Accelerate 1.16.0. Main comparison: `reasoning_effort="high"`, temperature 1.0, top-p 0.95, top-k 0, seed 1234, max new tokens 1536 (base retry 3072). Supporting three-seed comparison: seeds 1234–1236 with the same sampling settings. Prompts: `src/fix_prompt.txt`, `src/prompt.txt`, `src/codefix_prompt.txt`, `src/patch_prompt.txt`.

**Code and raw results:** https://github.com/ash-eriga/inkwell-spark-demo

Thinkingless generated arm (compiled and tested):

```rust
"--prompt" | "-p" => {
    if prompt.is_some() {
        return Err(CliError::Usage("duplicate prompt specified".to_string()));
    }
    *prompt = Some(next_val(args, &mut index, arg)?);
}
```

Spark base generated arm (extracted from unfinished reasoning; compiled and passed the same tests):

```rust
"--prompt" | "-p" => {
    if prompt.is_some() {
        return Err(CliError::Usage("Duplicate prompt".to_string()));
    }
    *prompt = Some(next_val(args, &mut index, arg)?);
}
```

## Results and limitations

| Arm | Completed final patch | Reasoning tokens | Total tokens | Generation time | Same Rust tests |
|---|---|---:|---:|---:|---|
| Thinkingless | Yes | 225 | 258 | 99.77 s | 112 passed, 2 ignored |
| Spark base | No — `</think>` not closed within cap | not available | 1,536 truncated / 3,072 truncated | 1,293.75 s to 3,072 cap | 112 passed, 2 ignored on extracted guard |
| Direct greedy control | Yes, both models | thinking disabled | 65 | 31.05 s vs 33.18 s | 112 passed, 2 ignored on both |

Supporting three-seed comparison on the same real bug:

| Seed | Arm | Reasoning | Total | Time | Answer |
|---|---|---:|---:|---:|---|
| 1234 | Thinkingless | 697 | 751 | 333.56 s | A |
| 1234 | Spark base | 956 | 1,008 | 462.17 s | A |
| 1235 | Thinkingless | 505 | 562 | 255.63 s | A |
| 1235 | Spark base | 1,387 | 1,433 | 637.63 s | A |
| 1236 | Thinkingless | 1,464 | 1,506 | 668.31 s | A |
| 1236 | Spark base | 1,609 | 1,675 | 723.23 s | A |

**What this shows:** on this matched high-effort small bug fix, Thinkingless completed a working patch with **225 reasoning tokens in 99.77 s**, while the Spark base model did not finish its reasoning within 1,536 or 3,072 tokens; both generated guards nevertheless passed the same tests. With thinking disabled, both models completed the identical valid patch in 65 tokens (31.05 s vs 33.18 s). The three-seed comparison additionally showed 32.5% mean reasoning reduction with all six answers correct.

**Limitations and failures:** the matched bug fix is one real bug, one short prompt, one seed and one paired sample — not a general coding benchmark. The prompt is a targeted completion with hints (`prompt.is_some()`, `.to_string()`); open-ended attempts were less reliable. The base model's extracted guard passing tests is not a completed final answer, and no reasoning-count claim is made for it. Hardware figures are process wall times and sampled maxima, not throughput. Original Inkwell traces ran on Qwen4, separately from Spark. Demo images 1–5 are replays from saved real runs; image 6 and its GPU JSON come from a live capture (seed 1235; 287.47 s vs 255.63 s saved, so not used in the tables). No physical network-disconnect test was performed; reverse-order rejection retains the original imperfect `unknown flag` message. The original Inkwell checkout was not modified.

## Contributors and disclosure

- **Contributor:** Ash-Eriga (https://huggingface.co/Ash-Eriga) — selected Inkwell, provided the local hardware and model access, reviewed the submission; author of the Thinkingless checkpoint. Individual entry; no team members claimed.
- **AI assistance:** Factory Droid assisted with investigation, prompting, test design, local execution, measurement, image documentation, review and drafting. Outputs were checked against the repository, Rust compiler/tests and saved local results.
- **Sources and permissions:** Inkwell revision `4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44`, MIT license (see `LICENSE`). Spark-X2.6 checkpoints from Hugging Face; weights are not redistributed. SkillHub skill `global/systematic-debugging` version `20261124.144430`, receipt in `results/skill.json`. No private data, credentials or personal information are included.
