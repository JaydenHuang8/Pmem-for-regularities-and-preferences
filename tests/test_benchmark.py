import json

import benchmark as bm
from config import user_config


def test_plan_arithmetic():
    speed = {"short": 1.0, "same_situation": 10.0, "full_history": 60.0, "train_step": 5.0}
    plan = dict(users=2, adapters=1, nights=10, teacher=10, steps=20, checkpoints=1, short_conditions=1,
                history_conditions=1, full_items=10, full_checkpoints=1)
    hours = bm.plan_hours(speed, plan)
    assert round(hours["training"] * 3600) == 2 * 10 * (10 * 10 + 20 * 5)
    assert round(hours["testing"] * 3600) == 2 * (3 * 66 + 66 * (1 + 10) + 10 * 60)


def test_gpu_names():
    assert bm.gpu_name("Tesla T4", 16) == "T4" and bm.gpu_name("NVIDIA L4", 24) == "L4"
    assert bm.gpu_name("NVIDIA A100-SXM4-40GB", 42) == "A100 40GB"
    assert bm.gpu_name("NVIDIA A100-SXM4-80GB", 85) == "A100 80GB"
    assert bm.gpu_name("NVIDIA RTX PRO 6000 Blackwell Server Edition", 102) == "G4"


def test_tables(tmp_path):
    cfg = user_config("dev0", output_root=str(tmp_path))
    bm.folder(cfg).mkdir(parents=True)
    for gpu, factor in [("A100 40GB", 1), ("T4", 6)]:
        speed = {k: v * factor for k, v in dict(short=.2, same_situation=2, full_history=10, train_step=1.5).items()}
        (bm.folder(cfg) / f"{gpu}.json").write_text(json.dumps({"gpu": gpu, "speed": speed}))
    speeds, plans = bm.tables(cfg)
    assert list(speeds.index) == ["T4", "A100 40GB"]
    assert plans.loc[("smaller plan", "T4"), "total (h)"] > 5 * plans.loc[("smaller plan", "A100 40GB"), "total (h)"]
    assert (plans.loc["original plan", "total (h)"] > plans.loc["smaller plan", "total (h)"]).all()
