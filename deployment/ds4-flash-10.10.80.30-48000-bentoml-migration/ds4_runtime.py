"""Configuration extracted from pinned LIL image bf2c8f5d...; import before vLLM.

Keep engine-kwargs.json and runtime-environment.json next to this module.
Start BentoML through lil-runtime-bootstrap; this module cannot preload a library
into an already running Python process. No model/CUDA imports occur here.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def prepare_environment() -> None:
    """Apply profile defaults, preserving explicit native environment overrides."""
    defaults = json.loads((ROOT / "runtime-environment.json").read_text())
    # Allow a different persistent cache root without changing the runtime identity.
    old_root = defaults["XDG_CACHE_HOME"]
    new_root = os.environ.get("XDG_CACHE_HOME", old_root)
    for key, value in defaults.items():
        if value == old_root or value.startswith(old_root + "/"):
            value = new_root + value[len(old_root):]
        os.environ.setdefault(key, value)
    mode = os.environ.get("ALLREDUCE_MODE", "default")
    if mode == "band0":
        os.environ["VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE"] = "0KB"
        os.environ["VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE"] = "0KB"
    elif mode == "off":
        os.environ["VLLM_ENABLE_PCIE_ALLREDUCE"] = "0"
    elif mode != "default":
        raise ValueError("ALLREDUCE_MODE must be default, band0 or off")
    if os.environ.get("NCCL_GRAPH_FILE") == "":
        os.environ.pop("NCCL_GRAPH_FILE")
    # Detect a missing bootstrap early, before importing torch/vLLM.
    nccl = os.environ.get("VLLM_NCCL_SO_PATH")
    if not nccl or nccl not in os.environ.get("LD_PRELOAD", "").split(":"):
        raise RuntimeError(
            "Start the BentoML process via /opt/venv/bin/lil-runtime-bootstrap "
            "so the pinned NCCL is preloaded before Python starts."
        )


def engine_kwargs(**overrides) -> dict:
    """Native AsyncEngineArgs kwargs; selected deployment env aliases are supported.

    Overrides use Python names, for example tensor_parallel_size=2.
    This is intentionally limited to the extracted DS4 / DSpark / VRAM recipe.
    """
    values = json.loads((ROOT / "engine-kwargs.json").read_text())
    aliases = {
        "MODEL_PATH": ("model", str),
        "TP": ("tensor_parallel_size", int),
        "DCP": ("decode_context_parallel_size", int),
        "MAX_MODEL_LEN": ("max_model_len", int),
        "MAX_NUM_SEQS": ("max_num_seqs", int),
        "MAX_NUM_BATCHED_TOKENS": ("max_num_batched_tokens", int),
        "GPU_MEMORY_UTILIZATION": ("gpu_memory_utilization", float),
    }
    for alias, (key, convert) in aliases.items():
        if alias in os.environ:
            values[key] = convert(os.environ[alias])
    values.update(overrides)
    # Both target and DSpark draft refer to the same checkpoint in this recipe.
    if "speculative_config" not in overrides:
        values["speculative_config"]["model"] = values["model"]
    if "max_cudagraph_capture_size" not in overrides:
        width = values["speculative_config"]["num_speculative_tokens"] + 1
        values["max_cudagraph_capture_size"] = max(6, values["max_num_seqs"] * width)
    return values
