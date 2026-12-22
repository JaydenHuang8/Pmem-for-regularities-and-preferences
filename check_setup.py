"""Checks this computer.   python3 check_setup.py [--ping-api] [--test-models]

--ping-api     sends one tiny request to Claude to test your key (costs far less than a cent)
--test-models  loads Qwen and bge-small on the GPU and times one answer
"""
import importlib.util
import shutil
import subprocess
import sys

print(f"Python {sys.version.split()[0]} on {sys.platform}")

smi = (shutil.which("nvidia-smi") or shutil.which("nvidia-smi", path="/usr/lib/wsl/lib")
       or shutil.which("nvidia-smi.exe"))
if smi:
    r = subprocess.run([smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                       capture_output=True, text=True)
    print("GPU:", r.stdout.strip() or r.stderr.strip())
else:
    print("GPU: nvidia-smi not found")

for name in ["anthropic", "dotenv", "pandas", "pyarrow"]:
    print(f"{name}: {'installed' if importlib.util.find_spec(name) else 'MISSING. Run: bash setup.sh'}")
for name in ["torch", "transformers", "peft", "sentence_transformers"]:
    print(f"{name}: {'installed' if importlib.util.find_spec(name) else 'not here (fine: only Colab needs it)'}")

if importlib.util.find_spec("torch"):
    import torch
    print("PyTorch sees the GPU:", torch.cuda.is_available())

if importlib.util.find_spec("dotenv"):
    from llm_clients import ClaudeHelper, get_api_key
    try:
        get_api_key()
        print("API key: found")   # never print the key itself
        if "--ping-api" in sys.argv:
            from config import Config
            text, usage = ClaudeHelper(Config().judge_model).call("Reply with: ok", "ping", 20)
            print("API replied:", text.strip(), usage)
    except Exception as e:
        print("API:", e)
else:
    print("API key: not checked, because packages are missing. Run: bash setup.sh")

if "--test-models" in sys.argv:
    import time

    import torch
    from config import Config
    from llm_clients import HFBaseModel
    from store import BgeEmbedder
    cfg = Config()
    model = HFBaseModel(cfg.base_model)
    start = time.time()
    answer = model.generate([{"role": "user", "content": "Explain how batteries work."}],
                            cfg.max_new_tokens)
    seconds, n = time.time() - start, model.count_tokens(answer)
    print(f"Qwen answered: {answer[:80]!r}...")
    print(f"Speed: {n} tokens in {seconds:.1f}s ({n / seconds:.0f} per second)")
    print("bge-small vector size:", len(BgeEmbedder(cfg.embed_model).embed("hello")))
    print(f"Peak GPU memory: {torch.cuda.max_memory_allocated() / 1e9:.1f} GB")
