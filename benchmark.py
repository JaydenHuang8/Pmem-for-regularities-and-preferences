"""How fast is this GPU for our experiment?   python3 benchmark.py     (run it in Colab)

Times the four things the experiment is made of, on real dev0 prompts, then works out how long the
whole plan would take. Needs no API key: nothing is judged.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from conditions import SYSTEM, build_context
from config import Config, user_config
from schemas import EvalItem, load_items, load_user

# Compute units per hour. Colab publishes no list: these are averages of what users measured in 2026.
# The real rate is in Colab under Resources.
UNITS = {"T4": 1.2, "L4": 1.7, "A100 40GB": 5.4, "A100 80GB": 8.0, "G4": 9.5}
SIZES = {"short": 64, "same_situation": 24, "full_history": 4}
WARMUP_STEPS, TIMED_STEPS, BATCH = 2, 6, 8

# nights x adapters x (teacher answers, steps), then the tests
PLANS = {
    "original plan": dict(users=5, adapters=4, nights=10, teacher=160, steps=150, checkpoints=5,
                          short_conditions=6, history_conditions=3, full_items=66, full_checkpoints=5),
    "smaller plan": dict(users=4, adapters=2, nights=10, teacher=64, steps=60, checkpoints=3,
                         short_conditions=4, history_conditions=4, full_items=20, full_checkpoints=1),
}


def gpu_name(name: str, total_gb: float) -> str:
    if "A100" in name:
        return "A100 80GB" if total_gb > 50 else "A100 40GB"
    if "6000" in name:
        return "G4"
    return next((k for k in ("T4", "L4") if k in name), name)


def plan_hours(speed: dict, plan: dict) -> dict[str, float]:
    """speed: seconds per answer (short, same_situation, full_history) and per training step."""
    p, items = SimpleNamespace(**plan), 66
    training = p.adapters * p.nights * (p.teacher * speed["same_situation"] + p.steps * speed["train_step"])
    testing = 3 * items * speed["short"]        # no_memory once, true profile before and after day 6
    testing += p.checkpoints * items * (p.short_conditions * speed["short"]
                                        + p.history_conditions * speed["same_situation"])
    early = 0.6 if p.full_checkpoints > 1 else 1.0      # the history is shorter at early checkpoints
    testing += p.full_checkpoints * p.full_items * speed["full_history"] * early
    return {"training": p.users * training / 3600, "testing": p.users * testing / 3600}


def time_answers(model, prompts: list[list[dict]], max_new_tokens: int) -> tuple[float, list[str]]:
    start = time.time()
    answers = model.generate_many(prompts, max_new_tokens)
    return (time.time() - start) / len(prompts), answers


def time_training(model, prompts: list[str], answers: list[str], checkpointing: bool) -> tuple[float, int]:
    """Seconds per LoRA step of 8 examples, with the settings planned for M4 (section 9.5)."""
    import torch
    from peft import LoraConfig, get_peft_model
    cuda = model.device == "cuda"
    net = get_peft_model(model.model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    net.train()
    if checkpointing:       # slower, but needs far less memory
        net.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        net.enable_input_require_grads()
    optimizer = torch.optim.AdamW([p for p in net.parameters() if p.requires_grad], lr=1e-4)
    scaler = torch.amp.GradScaler("cuda", enabled=model.dtype == torch.float16)

    def batch(rows):
        ids = []
        for prompt, answer in rows:
            head = model.tok(model._render([{"role": "system", "content": SYSTEM},
                                            {"role": "user", "content": prompt}]), add_special_tokens=False)["input_ids"]
            tail = model.tok(answer, add_special_tokens=False)["input_ids"] + [model.tok.eos_token_id]
            ids.append((head, tail))
        width = max(len(h) + len(t) for h, t in ids)
        pad = model.tok.pad_token_id
        x = [h + t + [pad] * (width - len(h) - len(t)) for h, t in ids]
        y = [[-100] * len(h) + t + [-100] * (width - len(h) - len(t)) for h, t in ids]   # answers only
        mask = [[1] * (len(h) + len(t)) + [0] * (width - len(h) - len(t)) for h, t in ids]
        return {k: torch.tensor(v, device=model.device) for k, v in
                [("input_ids", x), ("labels", y), ("attention_mask", mask)]}

    rows, micro = list(zip(prompts, answers)), BATCH
    while True:
        try:
            for step in range(WARMUP_STEPS + TIMED_STEPS):
                if step == WARMUP_STEPS:
                    if cuda:
                        torch.cuda.synchronize()
                    start = time.time()
                chosen = [rows[(step * BATCH + i) % len(rows)] for i in range(BATCH)]
                for i in range(0, BATCH, micro):
                    with torch.autocast(model.device, dtype=model.dtype, enabled=cuda):
                        loss = net(**batch(chosen[i:i + micro]), use_cache=False).loss
                    scaler.scale(loss * micro / BATCH).backward()
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
            if cuda:
                torch.cuda.synchronize()
            return (time.time() - start) / TIMED_STEPS, micro
        except torch.cuda.OutOfMemoryError:
            optimizer.zero_grad(set_to_none=True)
            if micro == 1:
                raise
        micro //= 2
        torch.cuda.empty_cache()


def run(cfg: Config, model, gpu: str, total_gb: float, sizes: dict = SIZES) -> dict:
    profile, episodes = load_user(cfg.data_dir)
    items = load_items(cfg.data_dir / "eval_items.jsonl", EvalItem)
    store, day = SimpleNamespace(episodes=episodes), cfg.checkpoints[-1]

    def prompts(condition, n):
        return [build_context(condition, i, day, store, profile, model, cfg).messages(i.prompt)
                for i in items[:n]]
    speed = {}
    model.generate_many(prompts("no_memory", 2), 8)     # warm up
    for name, condition in [("short", "no_memory"), ("same_situation", "same_situation_history"),
                            ("full_history", "full_history")]:
        speed[name], answers = time_answers(model, prompts(condition, sizes[name]), cfg.max_new_tokens)
        print(f"{name}: {speed[name]:.1f}s per answer ({sizes[name]} answers)", flush=True)
        if name == "short":
            targets = answers
    speed["train_step"], micro = time_training(model, [i.prompt for i in items[:sizes["short"]]], targets,
                                               checkpointing=total_gb < 30)
    print(f"training: {speed['train_step']:.1f}s per step of {BATCH} examples", flush=True)
    return {"gpu": gpu, "memory_gb": round(total_gb), "speed": speed, "micro_batch": micro}


def folder(cfg: Config) -> Path:
    return Path(cfg.output_root) / "benchmark"


def tables(cfg: Config | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(seconds for each kind of work, hours and compute units for each plan), one row per GPU."""
    results = [json.loads(p.read_text(encoding="utf-8")) for p in folder(cfg or user_config("dev0")).glob("*.json")]
    speeds, plans = [], []
    for r in sorted(results, key=lambda r: UNITS.get(r["gpu"], 99)):
        s = r["speed"]
        speeds.append({"GPU": r["gpu"], "short answer (s)": s["short"], "same-situation answer (s)": s["same_situation"],
                       "full-history answer (s)": s["full_history"], "training step (s)": s["train_step"],
                       "peak memory (GB)": r.get("peak_gb"), "minutes": r.get("minutes")})
        for name, plan in PLANS.items():
            h = plan_hours(s, plan)
            total = h["training"] + h["testing"]
            plans.append({"plan": name, "GPU": r["gpu"], "training (h)": h["training"], "testing (h)": h["testing"],
                          "total (h)": total, "units per hour": UNITS.get(r["gpu"]),
                          "units needed": total * UNITS.get(r["gpu"], float("nan"))})
    return (pd.DataFrame(speeds).set_index("GPU").round(1),
            pd.DataFrame(plans).set_index(["plan", "GPU"]).sort_index().round(1))


def main() -> None:
    parser = argparse.ArgumentParser(description="Time the experiment's work on this GPU.")
    parser.add_argument("--model", default="Qwen/Qwen3-4B-Instruct-2507")
    args = parser.parse_args()
    import torch
    from llm_clients import HFBaseModel
    started = time.time()
    cfg = user_config("dev0", base_model=args.model)
    model = HFBaseModel(args.model)
    total = torch.cuda.get_device_properties(0).total_memory / 1e9
    gpu = gpu_name(torch.cuda.get_device_name(0), total)
    print(f"{gpu}, {total:.0f} GB, {model.dtype}, up to {model.MAX_BATCH} prompts at once", flush=True)
    result = run(cfg, model, gpu, total)
    result |= {"model": args.model, "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 1),
               "minutes": round((time.time() - started) / 60, 1)}
    folder(cfg).mkdir(parents=True, exist_ok=True)
    (folder(cfg) / f"{gpu.replace(' ', '_')}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print("Saved:", result)


if __name__ == "__main__":
    main()
