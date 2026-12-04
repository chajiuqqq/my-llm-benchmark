#!/usr/bin/env python3
"""Check native quantization dispatch against both actual checkpoint configs."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import vllm.models.deepseek_v4_1.quant_config as native


def config(path):
    data = json.loads(Path(path).read_text())
    return native.DeepseekV41FP8Config.from_config(data["quantization_config"])


nvfp4 = config("/nvfp4/config.json")
original = config("/original/config.json")
assert nvfp4.get_name() == "deepseek_v41_fp8"
assert nvfp4.weight_block_size == original.weight_block_size == [32, 32]
assert nvfp4.is_scale_e8m0 and original.is_scale_e8m0
assert len(nvfp4.nvfp4_expert_targets) == 40
for index in range(40):
    prefix = f"language_model.model.layers.{index}.ffn.experts.routed_experts"
    assert nvfp4.uses_nvfp4_experts(prefix), prefix
    assert not original.uses_nvfp4_experts(prefix), prefix
for prefix in ("model.layers.40.ffn.experts.routed_experts",
               "model.layers.41.ffn.experts.routed_experts",
               "model.layers.42.ffn.experts.routed_experts",
               "model.mtp.0.ffn.experts.routed_experts",
               "model.layers.0.ffn.shared_experts"):
    assert not nvfp4.uses_nvfp4_experts(prefix), prefix

# Exercise the quantization dispatcher without allocating model weights.
class Experts:
    moe_config = SimpleNamespace()


with patch.object(native, "RoutedExperts", Experts), \
        patch.object(native, "Mxfp4MoEMethod", return_value="mxfp4") as mx, \
        patch("vllm.model_executor.layers.quantization.modelopt.ModelOptNvFp4FusedMoE",
              return_value="nvfp4") as nv:
    layer = Experts()
    assert nvfp4.get_quant_method(layer, "model.layers.0.ffn.experts") == "nvfp4"
    assert nv.call_args.kwargs["quant_config"].group_size == 16
    assert nv.call_args.kwargs["quant_config"].is_checkpoint_nvfp4_serialized
    assert nvfp4.get_quant_method(layer, "model.layers.40.ffn.experts") == "mxfp4"
    assert original.get_quant_method(layer, "model.layers.0.ffn.experts") == "mxfp4"
    assert mx.call_count == 2 and nv.call_count == 1
print("PASS: all 40 NVFP4 target layers, all three MXFP4 DSpark layers, "
      "original checkpoint dispatch, and native MXFP8 linears.")
