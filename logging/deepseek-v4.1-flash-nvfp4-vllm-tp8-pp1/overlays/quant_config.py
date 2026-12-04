# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: Copyright contributors to the vLLM project
"""DeepSeek V4.1 checkpoint quantization configuration."""

import re

from vllm.model_executor.layers.fused_moe import RoutedExperts
from vllm.model_executor.layers.linear import LinearBase
from vllm.model_executor.layers.quantization.fp8 import Fp8Config
from vllm.model_executor.layers.quantization.mxfp4 import Mxfp4MoEMethod
from vllm.model_executor.layers.quantization.utils.quant_utils import is_layer_skipped
from vllm.model_executor.layers.vocab_parallel_embedding import VocabParallelEmbedding


class DeepseekV41FP8Config(Fp8Config):
    is_scale_e8m0 = True

    @classmethod
    def get_name(cls):
        return "deepseek_v41_fp8"

    @classmethod
    def from_config(cls, config):
        result = super().from_config(config)
        result.moe_quant_algo = str(config.get("moe_quant_algo", "")).upper()
        result.nvfp4_expert_targets = frozenset(
            name for name, options in config.get("quantized_layers", {}).items()
            if options.get("quant_algo") == "NVFP4"
        )
        return result

    @classmethod
    def override_quantization_method(cls, hf_quant_cfg, user_quant, hf_config=None):
        if getattr(hf_config, "model_type", None) in (
            "deepseek_v41",
            "deepseek_v41_text",
        ) and hf_quant_cfg.get("quant_method") in ("fp8", "deepseek_v41_fp8"):
            return cls.get_name()
        return None

    def uses_nvfp4_experts(self, prefix):
        # NVIDIA converts ordinary target experts; the embedded DSpark stays MXFP4.
        if getattr(self, "moe_quant_algo", "") != "NVFP4":
            return False
        if "mtp" in prefix.split("."):
            return False
        match = re.search(r"(?:^|\.)(layers\.\d+\.ffn\.experts)(?:\.|$)", prefix)
        return bool(match and match.group(1) in self.nvfp4_expert_targets)

    def get_quant_method(self, layer, prefix):
        if isinstance(layer, LinearBase):
            from .b12x_layers import B12xFP8LinearMethod, B12xLinearMethod

            if is_layer_skipped(
                prefix=prefix,
                ignored_layers=self.ignored_layers,
                fused_mapping=self.packed_modules_mapping,
                match_mode=self.ignored_layers_match_mode,
            ):
                return B12xLinearMethod()
            return B12xFP8LinearMethod(self)
        if isinstance(layer, VocabParallelEmbedding):
            from .b12x_layers import B12xEmbeddingMethod

            return B12xEmbeddingMethod()
        if isinstance(layer, RoutedExperts):
            if self.uses_nvfp4_experts(prefix):
                from vllm.model_executor.layers.quantization.modelopt import (
                    ModelOptNvFp4Config,
                    ModelOptNvFp4FusedMoE,
                )

                return ModelOptNvFp4FusedMoE(
                    quant_config=ModelOptNvFp4Config(
                        is_checkpoint_nvfp4_serialized=True,
                        kv_cache_quant_algo=None,
                        exclude_modules=[],
                        group_size=16,
                    ),
                    moe_config=layer.moe_config,
                )
            return Mxfp4MoEMethod(layer.moe_config)
        return None
