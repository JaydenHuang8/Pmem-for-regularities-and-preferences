"""All settings and seeds. One Config object per run."""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Config:
    run_name: str = "dev0"
    user_id: str = "dev0"
    seed: int = 0
    use_stubs: bool = False  # True = fake models: free, instant, meaningless scores

    # Models
    base_model: str = "Qwen/Qwen3-4B-Instruct-2507"   # chosen Dec 23, 2026 (compare_models.py)
    embed_model: str = "BAAI/bge-small-en-v1.5"
    generator_model: str = "claude-sonnet-5-6"  # writes conversations (few calls)
    judge_model: str = "claude-haiku-5-5"       # judges and tags (many calls)

    # Data (plan section 5)
    n_days: int = 10
    episodes_per_day: int = 6
    checkpoints: tuple[int, ...] = (4, 7, 10)

    one_off_share: float = 0.15
    max_same_one_off: int = 2         # asked for more often, it is no longer a one-off
    min_stable_signals: int = 6       # per dimension
    min_tone_signals: int = 4         # per situation, for the conditional dimension
    min_drift_signals: int = 3        # for the drifting dimension, before and after the change
    drift_day: int = 6

    # Inference (plan sections 8 and 10)
    conditions: tuple[str, ...] = (
        "no_memory", "oracle_profile", "text_profile", "retrieval", "retrieval_unfiltered",
        "same_situation_history", "same_situation_no_one_offs", "full_history",
        "ours_all", "ours_rep_grader", "ours_rep_grader_pre", "ours_rep_grader_hybrid",
    )
    max_new_tokens: int = 600         # at 400, most Qwen3-4B answers were cut off
    full_history_days: tuple[int, ...] = (10,)    # slow, so only here...
    full_history_per_situation: int | None = 4    # ...and only this many standard questions (None = all)
    profile_max_words: int = 150      # for text_profile

    # Nightly training (plan section 9; used from M4 on)
    gate_full_count: int = 3          # a pattern counts fully once it was seen this often
    gate_no_pattern: float = 0.1      # weight of a conversation that shows no pattern
    train_examples: int = 80
    replay_share: float = 0.3         # about situations from earlier days
    anchor_share: float = 0.2         # unrelated to the user; the rest is about today
    teacher_max_tokens: int = 600     # the plan said 300, but then 4 in 10 coding answers have no code yet
    teacher_temperature: float = 0.7
    train_steps: int = 30             # 100 was no better on dev0 and only memorized the examples
    train_batch: int = 8
    learning_rate: float = 1e-4
    lora_rank: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    context_limit: int = 32768
    context_reserve: int = 1000
    retrieval_k: int = 3
    episode_max_tokens: int = 400
    near_tie_cos: float = 0.02
    hybrid_k: int = 2
    teacher_budget: int = 6000        # tokens of history the teacher sees (plan section 9.4)

    # Synthetic users live in the repo (data/), so git carries them to Colab.
    # Results and the cache go to outputs/, or to Google Drive when PMEM_OUTPUT_ROOT is set.
    data_root: str = str(ROOT / "data")
    output_root: str = field(
        default_factory=lambda: os.environ.get("PMEM_OUTPUT_ROOT") or str(ROOT / "outputs"))

    @property
    def data_dir(self) -> Path:
        return Path(self.data_root) / self.run_name

    @property
    def out_dir(self) -> Path:
        return Path(self.output_root) / self.run_name

    @property
    def cache_dir(self) -> Path:
        return Path(self.output_root) / "cache"

    def to_dict(self) -> dict:
        return asdict(self)


def dry_run_config(**overrides) -> Config:
    """1 day, 2 episodes, 3 eval items, stub models."""
    values = dict(
        run_name="dry_run", user_id="dry0", use_stubs=True,
        n_days=1, episodes_per_day=2, checkpoints=(1,), full_history_days=(1,),
        full_history_per_situation=None,
        conditions=("no_memory", "retrieval", "retrieval_unfiltered",
                    "full_history", "oracle_profile", "ours_all"),
    )
    return Config(**{**values, **overrides})


USER_SEEDS = {"dev0": 0, "test1": 1, "test2": 2, "test3": 3, "test4": 4}

# FROZEN on Dec 24, 2026 (Jayden): the quick settings above are final for the test users. tests/test_m7.py
# fails if one of them, or a prompt, changes.
# "quick" is what we run now (Jayden, Dec 23, 2026). "full" is the original plan, for later.
SCALES: dict[str, dict] = {
    "quick": {},        # the defaults above
    "full": dict(
        checkpoints=(2, 4, 6, 8, 10), train_examples=200, train_steps=150,
        full_history_days=(2, 4, 6, 8, 10), full_history_per_situation=None,
        conditions=Config.conditions + ("ours_rep", "ours_rep_grader_oracletag")),
}
TEST_USERS = {"quick": ("test1", "test2", "test3"), "full": ("test1", "test2", "test3", "test4")}


def user_config(user_id: str, scale: str = "quick", **overrides) -> Config:
    """Settings for a real user. Each user has its own seed."""
    return Config(**{"run_name": user_id, "user_id": user_id, "seed": USER_SEEDS[user_id],
                     **SCALES[scale], **overrides})
