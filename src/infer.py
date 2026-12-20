import argparse
import json
from pathlib import Path
import time

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer
import transformers.modeling_utils as modeling_utils

# With device_map="auto", Accelerate normally treats "cpu" modules as offloaded
# to the main GPU, copying each layer's weights over PCIe every forward.
# Keeping main_device="cpu" runs those layers on the CPU instead.
_original_dispatch = modeling_utils.dispatch_model
def _dispatch_cpu_main(model, device_map=None, **kwargs):
    kwargs.setdefault("main_device", "cpu")
    return _original_dispatch(model, device_map=device_map, **kwargs)
modeling_utils.dispatch_model = _dispatch_cpu_main

# Sixteen layers plus the tied embedding/lm_head fit the GTX 1060.
# Keep the final norm on GPU so lm_head receives a GPU tensor when tied weights live there.
DEVICE_MAP = {
    "model.embedding": 0,
    **{f"model.layers.{i}": (0 if i < 16 else "cpu") for i in range(36)},
    "model.norm": 0,
    "lm_head": 0,
}

parser = argparse.ArgumentParser()
parser.add_argument("model")
parser.add_argument("--prompt", default=None)
parser.add_argument("--pilot", action="store_true")
parser.add_argument("--direct", action="store_true")
parser.add_argument("--reasoning-effort", choices=("high", "low"), default="high")
parser.add_argument("--max-new-tokens", type=int, default=1536)
parser.add_argument("--seed", type=int, default=1234)
args = parser.parse_args()

prompt_path = Path(args.prompt) if args.prompt else Path(__file__).with_name("prompt.txt")
prompt = prompt_path.read_text()
start = time.monotonic()
tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    args.model,
    trust_remote_code=True,
    local_files_only=True,
    torch_dtype=torch.float16,
    device_map=DEVICE_MAP,
)
model.eval()
loaded = time.monotonic()
hooks = {}
for name in ("model.embedding", "model.layers.0", "model.layers.15", "model.layers.16", "model.layers.35", "model.norm", "lm_head"):
    module = model
    for part in name.split("."):
        module = getattr(module, part)
    hook = getattr(module, "_hf_hook", None)
    hooks[name] = {
        "weight_device": str(next(module.parameters()).device),
        "execution_device": None if hook is None else str(hook.execution_device),
        "offload": None if hook is None else bool(hook.offload),
    }
inputs = tokenizer.apply_chat_template(
    [{"role": "user", "content": prompt}],
    tokenize=True,
    add_generation_prompt=True,
    enable_thinking=not args.direct,
    reasoning_effort=args.reasoning_effort,
    return_dict=True,
    return_tensors="pt",
).to(model.device)
torch.manual_seed(args.seed)
with torch.inference_mode():
    output = model.generate(
        **inputs,
        do_sample=not args.direct,
        **({} if args.direct else dict(temperature=1.0, top_p=0.95, top_k=0)),
        max_new_tokens=8 if args.pilot else args.max_new_tokens,
    )
finished = time.monotonic()
generated = output[0, inputs["input_ids"].shape[-1]:].tolist()
text = tokenizer.decode(generated, skip_special_tokens=False)
end_think = tokenizer.convert_tokens_to_ids("</think>")
reasoning_tokens = generated.index(end_think) if end_think in generated else None
print(json.dumps({
    "model": args.model,
    "prompt": prompt,
    "seed": args.seed,
    "temperature": None if args.direct else 1.0,
    "top_p": None if args.direct else 0.95,
    "greedy": args.direct,
    "reasoning_effort": args.reasoning_effort,
    "max_new_tokens": 8 if args.pilot else args.max_new_tokens,
    "dtype": "float16",
    "placement": "main_device=cpu, CPU layers resident on CPU",
    "device_map": {k: str(v) for k, v in model.hf_device_map.items()},
    "hooks": hooks,
    "torch": torch.__version__,
    "transformers": transformers.__version__,
    "load_seconds": loaded - start,
    "generation_seconds": finished - loaded,
    "generated_tokens": len(generated),
    "reasoning_tokens": reasoning_tokens,
    "thinking_enabled": not args.direct,
    "think_closed": end_think in generated,
    "generated_ids": generated,
    "output": text,
}, ensure_ascii=False, indent=2))
