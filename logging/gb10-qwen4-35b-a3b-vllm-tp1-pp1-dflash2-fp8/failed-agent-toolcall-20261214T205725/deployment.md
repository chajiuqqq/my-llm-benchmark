# Qwen4-35B-A3B-FP8 + DFlash2 · GB10 单卡 · full-20261214

本文件由 `bench-full.sh` 的 trap 收尾流程生成；时间、显存、镜像与启动参数均来自本轮现场证据。

## 测试时间

- 脚本起跑：`2026-12-14T20:57:25+08:00`
- 全部轮次结束：`2026-12-14T21:06:15+08:00`
- 工作退出码：`130`，退出阶段：`main_workflow`

## 部署方式

- `docker compose`，服务容器 `qwen4-35b-a3b-dflash2-spark189a`，客户端容器 `qwen4-35b-a3b-dflash2-bench-spark189a`
- 镜像：`vllm/vllm-openai@sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67`
- 镜像 ID：`sha256:b20a53a612d55298b1c4fe27af64c9e41216928120adce6166129fbd0cfb56a2`
- vLLM：`0.1.dev26393+gf247de72b`
- 端口：`127.0.0.1:48190`

## 主机与硬件

- 主机 `spark-189a`（`10.10.20.79`）
- 卡型 `NVIDIA GB10`，index `0`，驱动 `580.196.07`
- 统一内存（OS MemTotal）：`121.69 GiB`
- NVLink：不适用（单卡 SoC）

## 权重与离线

- Target：`/home/devv/models/Qwen4-35B-A3B-FP8`，固定 revision `4d35041fcd017a5608bd83bb65388757919d029c`，只读挂载 `/model`
- Drafter：`/home/devv/models/Qwen4-35B-A3B-Dflash2`，固定 revision `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`，只读挂载 `/dflash-model`
- `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`

## 关键启动参数（取自本轮 server.log）

| 参数 | 实际值 |
|---|---|
| `tensor_parallel_size` | `1` |
| `pipeline_parallel_size` | `1` |
| `max_model_len` | `262144` |
| `gpu_memory_utilization` | `0.6` |
| `kv_cache_dtype` | `fp8` |
| `indexer_kv_dtype` | `fp8` |
| `enable_prefix_caching` | `True` |
| `moe_backend` | `marlin` |
| `speculative_config` | `{'method': 'dflash', 'model': '/dflash-model', 'num_speculative_tokens': 3, 'draft_sample_method': 'probabilistic', 'rejection_sample_method': 'block', 'draft_lm_head_quantization': 'fp8', 'quantization_config': {'targets': {'re:.*\\.mlp\\.(gate_up_proj|down_proj)$': 'fp8_per_block', 're:.*\\.fc$': 'fp8_per_block'}}}, 'attention_config': AttentionConfig(backend=None, minimax_m3_msa_decode_backend='cutlass', backend_per_kind={}, flash_attn_version=None, flash_attn_max_num_splits_for_cuda_graph=32, tokenspeed_mla_min_split_kv=1, tq_max_kv_splits_for_cuda_graph=32, use_trtllm_attention=None, disable_flashinfer_q_quantization=False, mla_prefill_backend=None, use_prefill_query_quantization=False, trtllm_ragged_backend='trtllm-gen', indexer_kv_dtype='fp8', indexer_decode_cp=False, indexer_sparse_logits=None, indexer_logits_dtype='auto', sparse_mla_shard_q=True, sparse_mla_shard_q_min_tokens=1024, minimax_m3_indexer_cp=False, hisparse_config=None, use_non_causal=False, sparse_mla_force_mqa=False, sparse_mla_prefill_workspace_factor=None, flex_attn_block_m=None, flex_attn_block_n=None, flex_attn_q_block_size=None, flex_attn_kv_block_size=None), 'engram_config': EngramConfig(cpu_offload=True, disk_offload=True, embedding_across_dp=False, dp_shared_memory=None, use_thp=False, peer_group_size=0, peer_group_transport='nvlink', peer_group_fetch='sync', peer_group_rdma_inflight=8, peer_group_thp_dir=None, peer_group_store=None)}` |
| `quantization_config` | `{'targets': {'re:.*\\.mlp\\.(gate_up_proj|down_proj)$': 'fp8_per_block', 're:.*\\.fc$': 'fp8_per_block'}}}, 'attention_config': AttentionConfig(backend=None, minimax_m3_msa_decode_backend='cutlass', backend_per_kind={}, flash_attn_version=None, flash_attn_max_num_splits_for_cuda_graph=32, tokenspeed_mla_min_split_kv=1, tq_max_kv_splits_for_cuda_graph=32, use_trtllm_attention=None, disable_flashinfer_q_quantization=False, mla_prefill_backend=None, use_prefill_query_quantization=False, trtllm_ragged_backend='trtllm-gen', indexer_kv_dtype='fp8', indexer_decode_cp=False, indexer_sparse_logits=None, indexer_logits_dtype='auto', sparse_mla_shard_q=True, sparse_mla_shard_q_min_tokens=1024, minimax_m3_indexer_cp=False, hisparse_config=None, use_non_causal=False, sparse_mla_force_mqa=False, sparse_mla_prefill_workspace_factor=None, flex_attn_block_m=None, flex_attn_block_n=None, flex_attn_q_block_size=None, flex_attn_kv_block_size=None), 'engram_config': EngramConfig(cpu_offload=True, disk_offload=True, embedding_across_dp=False, dp_shared_memory=None, use_thp=False, peer_group_size=0, peer_group_transport='nvlink', peer_group_fetch='sync', peer_group_rdma_inflight=8, peer_group_thp_dir=None, peer_group_store=None)}` |
| `engram` | `EngramConfig(cpu_offload=True, disk_offload=True, embedding_across_dp=False, dp_shared_memory=False, use_thp=False, peer_group_size=0, peer_group_transport='nvlink', peer_group_fetch='sync', peer_group_rdma_inflight=8, peer_group_thp_dir=None, peer_group_store=None)` |
| `dflash_trim_vocab` | `65536` |
| `dflash_trim_quant` | `fp8` |
| `vllm_use_rust_frontend` | `1` |
| `vllm_disabled_kernels` | `FlashInferFp8DeepGEMMDynamicBlockScaledKernel,DeepGemmFp8BlockScaledMMKernel,CutlassFp8BlockScaledMMKernel,B12xFp8BlockScaledMMKernel,MarlinFP8ScaledMMLinearKernel QWEN4_DFLASH_TRIM_VOCAB=65536 QWEN4_DFLASH_TRIM_QUANT=fp8 VLLM_MARLIN_USE_ATOMIC_ADD=0` |
| `marlin_atomic_add` | `0` |

## 服务就绪情况

- 启动到就绪：`116` 秒
- `/v1/models`：通过
- Preston 9 项功能检查：通过
- 公共 smoke：未通过
- KV cache tokens：`1290307`

## 显存占用

四个时点的完整 `nvidia-smi` 与 `free -g` 见 `gpu-memory.log`。

## 腾退与恢复

- 本轮未停用或缩容任何集群 deployment / 版本。
- 容器清理退出码：`0`

## 基准口径

- 主流程 smoke → quick → baseline，`3` 轮，`max_tokens=512`
- Baseline：上下文 `0,4k,32k,128k,256k`，并发 `1,2,4,8,16,32`，256K 输入目标 260608 tokens
- Peak：8K，上限并发阶梯 `1,2,4,8,16,32,48,64`，每档至少跑到拐点后一档
- INVALID 不降低并发、不缩短输出；原始值保留在各自 samples.csv。
