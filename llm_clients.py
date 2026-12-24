"""Helper LLM (Claude) and base model (Qwen) behind small interfaces, plus stubs."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from config import ROOT, Config


def stable_int(text: str) -> int:
    """Same number every run (Python's own hash() changes between runs)."""
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:12], 16)


def get_api_key() -> str:
    load_dotenv(ROOT / ".env")
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("No API key found. Paste it after ANTHROPIC_API_KEY= in .env")
    return key


# ---------------------------------------------------------------- helper LLM

class StoppedEarly(RuntimeError):
    """The reply is incomplete, usually because it ran into max_tokens."""

    def __init__(self, message: str, text: str = "", usage: dict | None = None):
        super().__init__(message)
        self.text, self.usage = text, usage or {}


class ClaudeHelper:
    """One Claude model. These models reject temperature, so it is never sent."""

    def __init__(self, model: str):
        self.model = model
        self._client = None
        self._lock = threading.Lock()

    def params(self, max_tokens: int) -> dict:
        p: dict = {"max_tokens": max_tokens}
        if "haiku" in self.model:
            p["thinking"] = {"type": "disabled"}     # cheaper for judging and tagging
        else:
            p["output_config"] = {"effort": "low"}   # Sonnet 5.6 can't turn thinking off
        return p

    def call(self, prompt: str, task: str, max_tokens: int) -> tuple[str, dict]:
        with self._lock:
            if self._client is None:
                import anthropic
                self._client = anthropic.Anthropic(api_key=get_api_key(), max_retries=10)
        r = self._client.messages.create(
            model=self.model, messages=[{"role": "user", "content": prompt}],
            **self.params(max_tokens))
        text = "".join(b.text for b in r.content if b.type == "text")
        usage = {"input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens}
        if r.stop_reason != "end_turn":
            raise StoppedEarly(f"{self.model} stopped early on '{task}': {r.stop_reason}", text, usage)
        return text, usage


class StubHelper:
    """Fake helper: canned, deterministic answers in the right format."""
    model = "stub-helper-v3"   # bump when canned answers change, so old cache entries are ignored

    def params(self, max_tokens: int) -> dict:
        return {"max_tokens": max_tokens}

    def call(self, prompt: str, task: str, max_tokens: int) -> tuple[str, dict]:
        if task == "tag":
            text = prompt.split("<text>")[1].lower()
            rules = [("coding", ("function", "script", "code")), ("work_email", ("email",)),
                     ("learning", ("explain", "how does")), ("planning", ("plan",))]
            out = next((s for s, words in rules if any(w in text for w in words)), "casual_chat")
        elif task == "judge":
            options = json.loads(re.search(r"<options>(.*?)</options>", prompt, re.S)[1])
            out = json.dumps({
                "dims": {d: {"evidence": "stub", "value": values[stable_int(prompt + d) % len(values)]}
                         for d, values in options.items()}, "quality_1to5": 3})
        elif task == "profile":
            out = f"Stub profile {stable_int(prompt) % 1000}."
        elif task == "quality":
            out = json.dumps({"reason": "stub", "quality_1to5": 3})
        elif task in ("requests", "conversation", "cue_check", "patterns", "grade", "match"):
            import stubs
            out = getattr(stubs, task)(prompt)
        else:
            raise ValueError(f"StubHelper has no canned answer for task '{task}'")
        return out, {"input_tokens": 0, "output_tokens": 0}


class InvalidReply(RuntimeError):
    """The model kept answering in the wrong format. `reply` is its last answer."""
    reply = ""


# USD per million tokens (input, output), from the Claude pricing page, Dec 22, 2026
PRICES = {"claude-sonnet-5-6": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}


class CachedHelper:
    """Saves every valid reply to disk. The same request is never paid for twice.

    Key = hash of model + parameters + prompt + sample number. Use a different
    `sample` to deliberately get a second answer to the same prompt.
    """

    def __init__(self, backend, cache_dir: Path):
        self.backend, self.cache_dir = backend, Path(cache_dir)
        self.hits = self.misses = 0
        self.tokens = [0, 0]             # input, output; new calls only
        self._lock = threading.Lock()    # calls may come from several threads
        self._key_locks: dict[str, threading.Lock] = {}

    @property
    def cost(self) -> float:
        """USD spent on new calls. Cached answers are free."""
        price = PRICES.get(self.backend.model, (0.0, 0.0))
        return sum(t * p for t, p in zip(self.tokens, price)) / 1e6

    def complete(self, prompt: str, task: str, max_tokens: int = 1000, sample: int = 0,
                 validate: Callable[[str], object] | None = None, tries: int = 3) -> str:
        """`validate` raises ValueError on a bad reply. Bad and incomplete replies are asked for again,
        and never cached."""
        request = {"model": self.backend.model, "params": self.backend.params(max_tokens),
                   "prompt": prompt, "sample": sample}
        key = hashlib.sha256(json.dumps(request, sort_keys=True).encode("utf-8")).hexdigest()
        with self._lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:      # identical requests wait for the first one instead of paying twice
            return self._complete(request, key, prompt, task, max_tokens, validate, tries)

    def _complete(self, request, key, prompt, task, max_tokens, validate, tries) -> str:
        path = self.cache_dir / key[:2] / f"{key}.json"
        if path.exists():
            with self._lock:
                self.hits += 1
            return json.loads(path.read_text(encoding="utf-8"))["response"]

        error: Exception | None = None
        for _ in range(tries):
            early = None
            try:
                text, usage = self.backend.call(prompt, task, max_tokens)
            except StoppedEarly as e:
                early, text, usage = e, e.text, e.usage
            with self._lock:
                self.misses += 1
                self.tokens[0] += usage.get("input_tokens", 0)
                self.tokens[1] += usage.get("output_tokens", 0)
            try:
                if early:
                    raise early
                if validate:
                    validate(text)
            except (ValueError, StoppedEarly) as e:
                error = e
                self._log_rejected(task, prompt, text, str(e))
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")   # write then rename: no half-written entries
            tmp.write_text(json.dumps({**request, "task": task, "response": text,
                                       "usage": usage}, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
            return text
        failed = InvalidReply(str(error))
        failed.reply = text
        raise failed

    def _log_rejected(self, task: str, prompt: str, text: str, error: str) -> None:
        """Keeps rejected replies, so a failure can be understood afterwards."""
        with self._lock:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            with open(self.cache_dir / "rejected.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"task": task, "model": self.backend.model, "error": error,
                                    "response": text, "prompt": prompt}, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- base model

class StubBaseModel:
    """Fake Qwen. 'Training' only records that it happened."""

    def __init__(self):
        self.adapters: dict[str, int] = {}

    def generate(self, messages: list[dict], max_new_tokens: int,
                 adapter: str | None = None) -> str:
        if adapter and adapter not in self.adapters:
            raise ValueError(f"Adapter '{adapter}' has not been trained yet")
        tag = f"{adapter or 'base'}:{stable_int(json.dumps(messages)) % 10000}"
        return f"[stub answer {tag}] {messages[-1]['content']}"

    def generate_many(self, batch: list[list[dict]], max_new_tokens: int,
                      adapter: str | None = None) -> list[str]:
        return [self.generate(m, max_new_tokens, adapter) for m in batch]

    def sample_many(self, batch, max_new_tokens, temperature, seed) -> list[tuple[str, bool]]:
        return [(a, True) for a in self.generate_many(batch, max_new_tokens)]

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def count_prompt_tokens(self, messages: list[dict]) -> int:
        return sum(self.count_tokens(m["content"]) for m in messages)

    def truncate(self, text: str, n: int) -> str:
        return " ".join(text.split()[:n]) if self.count_tokens(text) > n else text

    def train_adapter(self, adapter: str, examples: list[tuple], cfg: Config, seed: int) -> dict:
        self.adapters[adapter] = self.adapters.get(adapter, 0) + 1
        return {"steps": 0, "loss_first": None, "loss_last": None, "gpu_seconds": 0.0, "n_parameters": 0}

    def save_adapter(self, adapter: str, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{adapter}.json").write_text(json.dumps(self.adapters[adapter]))

    def load_adapter(self, adapter: str, folder: Path) -> None:
        self.adapters[adapter] = json.loads((folder / f"{adapter}.json").read_text())


class HFBaseModel:
    """Qwen on the local GPU, with any number of LoRA adapters on top. Qwen itself never changes."""

    def __init__(self, name: str, device: str = "cuda"):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("PyTorch can't see a GPU. In Colab: Runtime > Change runtime type "
                               "> a GPU")
        self.device = device
        # Newer GPUs (L4, A100, G4) support bf16, the format Qwen was trained in. The T4 doesn't.
        bf16 = device == "cuda" and torch.cuda.is_bf16_supported(including_emulation=False)
        self.dtype = torch.float32 if device != "cuda" else torch.bfloat16 if bf16 else torch.float16
        self.name = name + ("|bf16" if bf16 else "")   # keeps saved answers from the two formats apart
        self.tok = AutoTokenizer.from_pretrained(name, padding_side="left")
        self.model = AutoModelForCausalLM.from_pretrained(
            name, dtype=self.dtype).to(device).eval()
        self.peft = None            # holds the adapters, once there is one
        self.micro = 4              # training examples on the GPU at once; halved when they don't fit
        if device == "cuda":    # bigger models leave less room for long prompts
            c = self.model.config
            head = getattr(c, "head_dim", None) or c.hidden_size // c.num_attention_heads
            per_token = c.num_hidden_layers * c.num_key_value_heads * head * 2 * 2   # keys + values, 2 bytes
            free, total = torch.cuda.mem_get_info()
            bigger = max(1.0, total / 16e9)     # than a T4
            self.MAX_BATCH = int(self.MAX_BATCH * bigger)
            self.MAX_BATCH_TOKENS = min(int(self.MAX_BATCH_TOKENS * bigger), int(0.6 * free / per_token))

    MAX_BATCH = 32               # for a T4; larger GPUs get proportionally more
    MAX_BATCH_TOKENS = 40_000    # prompt + answer tokens across the batch

    def generate(self, messages: list[dict], max_new_tokens: int,
                 adapter: str | None = None) -> str:
        return self.generate_many([messages], max_new_tokens, adapter)[0]

    def generate_many(self, batch: list[list[dict]], max_new_tokens: int,
                      adapter: str | None = None) -> list[str]:
        """Answers several prompts at once, which is much faster than one by one."""
        with self._use(adapter):
            return [text for text, _ in self._answer(batch, max_new_tokens)]

    def sample_many(self, batch: list[list[dict]], max_new_tokens: int, temperature: float,
                    seed: int) -> list[tuple[str, bool]]:
        """The teacher's answers: varied instead of always the likeliest words, and never with an adapter.
        Also says whether each answer finished, or was cut off at the limit."""
        with self._use(None):
            return self._answer(batch, max_new_tokens, temperature, seed)

    def _use(self, adapter: str | None):
        """Switches to this adapter, or to plain Qwen."""
        if adapter and (self.peft is None or adapter not in self.peft.peft_config):
            raise ValueError(f"Adapter '{adapter}' has not been trained yet")
        if self.peft is None:
            return nullcontext()
        if adapter is None:
            return self.peft.disable_adapter()
        self.peft.set_adapter(adapter)
        return nullcontext()

    def _answer(self, batch, max_new_tokens: int, temperature: float = 0.0, seed: int = 0
                ) -> list[tuple[str, bool]]:
        prompts = [self._render(m) for m in batch]
        length = [self.count_tokens(p) + max_new_tokens for p in prompts]
        order = sorted(range(len(prompts)), key=lambda i: length[i])   # similar lengths together
        groups: list[list[int]] = []
        for i in order:
            if (groups and len(groups[-1]) < self.MAX_BATCH
                    and (len(groups[-1]) + 1) * length[i] <= self.MAX_BATCH_TOKENS):
                groups[-1].append(i)
            else:
                groups.append([i])
        answers = [("", False)] * len(prompts)
        for g in groups:
            for i, a in zip(g, self._generate_group([prompts[i] for i in g], max_new_tokens, temperature, seed)):
                answers[i] = a
        return answers

    def _generate_group(self, prompts: list[str], *settings) -> list[tuple[str, bool]]:
        import torch
        try:
            return self._run(prompts, *settings)
        except torch.cuda.OutOfMemoryError:
            if len(prompts) == 1:
                raise
        torch.cuda.empty_cache()     # too big for the GPU: try two halves
        half = len(prompts) // 2
        return self._generate_group(prompts[:half], *settings) + self._generate_group(prompts[half:], *settings)

    def _run(self, prompts: list[str], max_new_tokens: int, temperature: float, seed: int
             ) -> list[tuple[str, bool]]:
        import torch
        inputs = self.tok(prompts, return_tensors="pt", padding=True,
                          add_special_tokens=False).to(self.device)
        # Qwen's own settings add a repetition penalty. It would penalize words from pasted
        # history, which is unfair to the retrieval conditions, so it is switched off.
        how = dict(do_sample=False, temperature=None, top_p=None, top_k=None)
        if temperature:
            torch.manual_seed(seed)
            how = dict(do_sample=True, temperature=temperature, top_p=0.8, top_k=20)    # as Qwen recommends
        with torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens, repetition_penalty=1.0, **how)
        new = out[:, inputs["input_ids"].shape[1]:]
        end = self.model.generation_config.eos_token_id
        end = torch.tensor(end if isinstance(end, list) else [end], device=new.device)
        return list(zip(self.tok.batch_decode(new, skip_special_tokens=True),
                        torch.isin(new, end).any(dim=1).tolist()))

    def _render(self, messages: list[dict]) -> str:
        return self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    def count_tokens(self, text: str) -> int:
        return len(self.tok(text, add_special_tokens=False)["input_ids"])

    def count_prompt_tokens(self, messages: list[dict]) -> int:
        return self.count_tokens(self._render(messages))

    def truncate(self, text: str, n: int) -> str:
        ids = self.tok(text, add_special_tokens=False)["input_ids"]
        return self.tok.decode(ids[:n]) if len(ids) > n else text

    def train_adapter(self, adapter: str, examples: list[tuple], cfg: Config, seed: int) -> dict:
        """Continues training this adapter (or starts it) on (messages, answer, finished) examples.
        Only the adapter's numbers change, and only the answer's words count towards the loss."""
        import torch
        from peft import LoraConfig, get_peft_model
        start = time.time()
        torch.manual_seed(seed)
        if self.peft is None or adapter not in self.peft.peft_config:
            lora = LoraConfig(r=cfg.lora_rank, lora_alpha=cfg.lora_alpha, lora_dropout=cfg.lora_dropout,
                              task_type="CAUSAL_LM", target_modules=self.LORA_TARGETS)
            if self.peft is None:
                self.peft = get_peft_model(self.model, lora, adapter_name=adapter)
            else:
                self.peft.add_adapter(adapter, lora)
        net = self.peft
        net.set_adapter(adapter)
        cuda = self.device == "cuda"
        if cuda:
            torch.cuda.empty_cache()
            if torch.cuda.mem_get_info()[1] < 30e9:     # slower, but needs far less memory
                net.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
                net.enable_input_require_grads()
        weights = [p for p in net.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(weights, lr=cfg.learning_rate)
        scaler = torch.amp.GradScaler(self.device, enabled=self.dtype == torch.float16)
        rows = [self._training_row(*e) for e in examples]
        order, rng = [], random.Random(seed)
        while len(order) < cfg.train_steps * cfg.train_batch:       # go through all examples, reshuffled
            order += rng.sample(range(len(rows)), len(rows))
        losses, step = [], 0
        net.train()
        while step < cfg.train_steps:
            batch = [rows[i] for i in order[step * cfg.train_batch:(step + 1) * cfg.train_batch]]
            total, loss_sum = sum(len(answer) for _, answer in batch), 0.0
            try:
                for i in range(0, len(batch), self.micro):
                    part = batch[i:i + self.micro]
                    with torch.autocast(self.device, dtype=self.dtype, enabled=cuda):
                        loss = net(**self._tensors(part), use_cache=False).loss
                    share = sum(len(answer) for _, answer in part) / total      # every word counts equally
                    scaler.scale(loss * share).backward()
                    loss_sum += loss.item() * share
            except torch.cuda.OutOfMemoryError:
                optimizer.zero_grad(set_to_none=True)
                if self.micro == 1:
                    raise
                self.micro //= 2
                torch.cuda.empty_cache()
                continue        # the same step again, in smaller pieces
            if loss_sum != loss_sum:
                raise RuntimeError(f"Training broke down at step {step + 1}: the loss is not a number")
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(weights, 1.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
            losses.append(loss_sum)
            step += 1
        net.eval()
        if cuda:
            torch.cuda.empty_cache()
        once = max(1, min(len(rows) // cfg.train_batch, len(losses)))   # steps to see every example once
        return {"gpu": torch.cuda.get_device_name(0) if cuda else self.device, "steps": step, "loss_first": sum(losses[:once]) / once, "loss_last": sum(losses[-once:]) / once,
                "gpu_seconds": round(time.time() - start, 1), "n_parameters": sum(p.numel() for p in weights)}

    LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]

    def _training_row(self, messages: list[dict], answer: str, finished: bool) -> tuple[list[int], list[int]]:
        """(prompt tokens, answer tokens). A cut-off answer gets no end mark, or the adapter would learn
        to stop in the middle."""
        def ids(text):
            return self.tok(text, add_special_tokens=False)["input_ids"]
        return ids(self._render(messages)), ids(answer) + ([self.tok.eos_token_id] if finished else [])

    def _tensors(self, rows: list[tuple[list[int], list[int]]]) -> dict:
        import torch
        width = max(len(p) + len(a) for p, a in rows)
        gap = [width - len(p) - len(a) for p, a in rows]
        columns = {
            "input_ids": [p + a + [self.tok.pad_token_id] * g for (p, a), g in zip(rows, gap)],
            "attention_mask": [[1] * (width - g) + [0] * g for g in gap],
            "labels": [[-100] * len(p) + a + [-100] * g for (p, a), g in zip(rows, gap)]}   # -100 = ignore
        return {k: torch.tensor(v, device=self.device) for k, v in columns.items()}

    def save_adapter(self, adapter: str, folder: Path) -> None:
        """Saves to folder/<adapter>. About 130 MB for Qwen3-4B."""
        self.peft.save_pretrained(str(folder), selected_adapters=[adapter], save_embedding_layers=False)

    def load_adapter(self, adapter: str, folder: Path) -> None:
        from peft import PeftModel
        path = str(Path(folder) / adapter)
        if self.peft is None:
            self.peft = PeftModel.from_pretrained(self.model, path, adapter_name=adapter, is_trainable=True)
        else:
            self.peft.load_adapter(path, adapter_name=adapter, is_trainable=True)
        self.peft.eval()


class CachedBase:
    """Saves answers from the plain base model (the teacher's too), so an interrupted Colab run can
    continue. Adapter answers are not saved here, because the adapter changes every night."""

    CHUNK = 64                # save and report progress after this many answers...
    CHUNK_TOKENS = 40_000     # ...or this many prompt tokens, so slow long prompts report often too

    def __init__(self, base, cache_dir: Path):
        self.base, self.path = base, Path(cache_dir) / "generations.jsonl"
        self.saved: dict[str, dict] = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").split("\n"):
                try:
                    row = json.loads(line)
                    self.saved[row["key"]] = {"answer": row["answer"], "finished": row.get("finished")}
                except (ValueError, KeyError):
                    continue    # blank, or cut off when a session died

    def __getattr__(self, name):    # everything else goes straight to the base model
        return getattr(self.base, name)

    def generate(self, messages, max_new_tokens, adapter=None) -> str:
        return self.generate_many([messages], max_new_tokens, adapter)[0]

    def generate_many(self, batch, max_new_tokens, adapter=None) -> list[str]:
        if adapter:
            return self.base.generate_many(batch, max_new_tokens, adapter)
        keys = [self._key(m, max_new_tokens) for m in batch]
        todo = [i for i, k in enumerate(keys) if k not in self.saved]
        parts, size = [], 0
        for i in todo:
            n = self.base.count_prompt_tokens(batch[i])
            if not parts or len(parts[-1]) == self.CHUNK or size + n > self.CHUNK_TOKENS:
                parts.append([])
                size = 0
            parts[-1].append(i)
            size += n
        done, start = 0, time.time()
        for part in parts:
            answers = self.base.generate_many([batch[i] for i in part], max_new_tokens)
            self._save({keys[i]: {"answer": a} for i, a in zip(part, answers)})
            done += len(part)
            minutes = (time.time() - start) / 60
            print(f"  {done} of {len(todo)} answers generated in {minutes:.1f} min, about "
                  f"{minutes / done * (len(todo) - done):.0f} min left", flush=True)
        return [self.saved[k]["answer"] for k in keys]

    def sample_many(self, batch, max_new_tokens, temperature, seed) -> list[tuple[str, bool]]:
        keys = [self._key(m, max_new_tokens, temperature, seed) for m in batch]
        todo = {k: i for i, k in enumerate(keys) if k not in self.saved}    # identical requests once
        if todo:
            answers = self.base.sample_many([batch[i] for i in todo.values()], max_new_tokens, temperature, seed)
            self._save({k: {"answer": a, "finished": done} for k, (a, done) in zip(todo, answers)})
        return [(self.saved[k]["answer"], self.saved[k]["finished"]) for k in keys]

    def _key(self, messages, *settings) -> str:
        return hashlib.sha256(json.dumps([self.base.name, messages, *settings]).encode("utf-8")).hexdigest()

    def _save(self, rows: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            for key, row in rows.items():
                self.saved[key] = row
                f.write("\n" + json.dumps({"key": key, **row}, ensure_ascii=False))


def make_generator(cfg: Config) -> tuple[CachedHelper, CachedHelper]:
    """Returns (writer, checker) for data_gen."""
    if cfg.use_stubs:
        return (CachedHelper(StubHelper(), cfg.cache_dir), CachedHelper(StubHelper(), cfg.cache_dir))
    return (CachedHelper(ClaudeHelper(cfg.generator_model), cfg.cache_dir),
            CachedHelper(ClaudeHelper(cfg.judge_model), cfg.cache_dir))


def make_models(cfg: Config):
    """Returns (base model, judge/tagger helper)."""
    if cfg.use_stubs:
        return StubBaseModel(), CachedHelper(StubHelper(), cfg.cache_dir)
    return CachedBase(HFBaseModel(cfg.base_model), cfg.cache_dir), CachedHelper(ClaudeHelper(cfg.judge_model), cfg.cache_dir)
