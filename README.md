# Inkwell silent prompt overwrite

HER Hack-Astron #9 entry (Spark × SkillHub, On-device deployment track).

Inkwell accepted both a positional prompt and `-p`/`--prompt`, silently dropped the first prompt, answered the second with a local 35B model on GPU, and exited 0.

This repo contains the root-cause trace, minimal Rust patch, regression tests, local scripts, and raw JSON logs comparing `Ash-Eriga/Spark-X2.6-4B-Thinkingless` against `XHToken/Spark-X2.6-4B` on a GTX 1060 6 GB. Across three fixed seeds, Thinkingless chose the same correct fix (option A) with **32.5% fewer reasoning tokens**, **31.5% fewer total tokens**, and **31.0% less generation time**.

- **Hugging Face entry:** https://huggingface.co/Ash-Eriga/Spark-X2.6-4B-Thinkingless/discussions/1
- **Submission registration:** https://github.com/XHToken/Spark-X2.6/discussions/35#discussioncomment-20576444
- **SkillHub skill:** `global/systematic-debugging` v`20261124.144430` (`results/skill.json`)
- **Models:** `Ash-Eriga/Spark-X2.6-4B-Thinkingless` (`3f018105b6b5778276f29278284d61b2c53a7f4f`) and `XHToken/Spark-X2.6-4B` (`12ccdad6047e5a42fc84915b73ec854b50b6cba5`)

## Main result

Prompt: `src/prompt.txt`. Settings: FP16, `main_device="cpu"`, `reasoning_effort="high"`, T=1.0, top-p=0.95, top-k=0. Reasoning tokens are tokens before `</think>`; generation time excludes model load.

| Seed | Model | Reasoning | Total | Generation | Answer | Reasoning cut |
|---|---|---:|---:|---:|:---:|---:|
| 1234 | Thinkingless | 697 | 751 | 333.56 s | A | 27.1% |
| 1234 | Spark base | 956 | 1,008 | 462.17 s | A | |
| 1235 | Thinkingless | 505 | 562 | 255.63 s | A | 63.6% |
| 1235 | Spark base | 1,387 | 1,433 | 637.63 s | A | |
| 1236 | Thinkingless | 1,464 | 1,506 | 668.31 s | A | 9.0% |
| 1236 | Spark base | 1,609 | 1,675 | 723.23 s | A | |
| **Mean** | **Thinkingless vs base** | **888.7 vs 1,317.3** | **939.7 vs 1,372.0** | **419.2 vs 607.7 s** | **6/6 A** | **32.5%** |

Seed 1236 base hit the 1,536-token cap without closing `</think>` (`results/base-1236.json`); retrying at cap 3,072 (`results/base-1236-3072.json`) matched the first 1,536 token IDs identically and closed at 1,675 tokens.

A separate live `nvidia-smi` capture of Thinkingless seed 1235 (`results/live-thinkingless-1235.gpu.json`, `demo/gpu-live.png`) reproduced 505 reasoning / 562 total / answer A in 375.0 s total (287.47 s generation, exit 0, 4,034 MiB process VRAM peak, 5,149 MiB GPU peak, 98% utilization).

## Files

- `publication/HF_DISCUSSION.md`: published Hugging Face Discussion text.
- `demo/before.png`, `demo/models.png`, `demo/gpu-live.png`, `demo/after.png`: walkthrough images used in the entry.
- `src/infer.py`: local FP16 Spark runner (`main_device="cpu"` so CPU layers stay resident instead of offloading per token).
- `src/capture_gpu.py`: live `nvidia-smi` process and GPU sampler.
- `src/report.py`: prints the 3-seed table and averages from `results/`.
- `src/fix.patch`, `src/regression.rs`: minimal fix for `inkwell-cli/src/cmd/args.rs:181` and its regression tests.
- `src/trace.py`: runs Inkwell CLI cases against a local Qwen4 backend.
- `src/prompt.txt`, `src/codefix_prompt.txt`, `src/fix_prompt.txt`: prompts for the main comparison and follow-up code-gen probes.
- `results/`: raw JSON outputs, compile logs, test logs, GPU traces, and SkillHub receipt.

## Reproduce

```sh
python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1234 --max-new-tokens 1536
python src/infer.py XHToken/Spark-X2.6-4B --seed 1234 --max-new-tokens 1536
# Repeat for seeds 1235 and 1236 (use --max-new-tokens 3072 for seed 1236 base)

python src/capture_gpu.py --interval 1.0 --out results/live.gpu.json --stdout results/live.json --stderr /tmp/live.err -- \
  python src/infer.py Ash-Eriga/Spark-X2.6-4B-Thinkingless --seed 1235 --max-new-tokens 1536
python src/report.py
```

In a disposable checkout of Inkwell `4abacdee2f6ef9e0ccfd02ee3b8f3245606a1c44`:

```sh
cat "$ENTRY/src/regression.rs" >> inkwell-cli/src/cmd/tests.rs
cargo test --locked -p inkwell-cli --no-default-features --features server cmd::tests
git apply "$ENTRY/src/fix.patch"
cargo test --locked -p inkwell-cli --no-default-features --features server -- --test-threads=1
cargo build --release --locked -p inkwell-cli --features server
```

Expected after the patch: 112 passed, 0 failed, 2 ignored. Duplicate prompt exits 2 in 3 ms (`prompt already supplied`); single prompt answers `ALPHA` with exit 0.

## License

Inkwell is MIT-licensed; see `LICENSE`. No model weights, credentials, or private data are included.
