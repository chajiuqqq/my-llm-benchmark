# cfkydev：Qwen4-35B-A3B-NVFP4-DGX-Spark

来源：[Hugging Face 模型仓库](https://huggingface.co/cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark)。
整理日期：2026-12-14。**作者自报，未在本仓库复现。**

## 定位

这是一套**混合精度 checkpoint + SM121 运行期优化包**，不是单纯部署配置。目标模型为
`Qwen/Qwen4-35B-A3B`，checkpoint 派生自 `RadixArk/Qwen4-35B-A3B-NVFP4`，支持：

- 1× DGX Spark，TP=1，完整 1M 上下文。
- 2× DGX Spark，TP=2，双轨 200GbE RoCE v2 + 自定义 AllReduce。
- SGLang + DFlash2 speculative decoding。

## Checkpoint

| 项目 | 内容 |
|---|---|
| 模型仓库 | [`cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark`](https://huggingface.co/cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark) |
| 抓取时 revision | `b848e058ef171cec788077c2e2ea15556aa21397` |
| 抓取时 lastModified | `2026-12-12T17:33:46Z` |
| 基线 | `Qwen/Qwen4-35B-A3B` → `RadixArk/Qwen4-35B-A3B-NVFP4` → 本仓库 |
| 权重 | 约 43 GB，11 个 safetensors shards |
| routed experts | 保留 NVFP4 W4A4；PLE 保留 FP8 |
| dense 层 | 131 个大型 linear（GDN、self-attention、`lm_head`）从 3.58 GB BF16 转为 1.79 GB `FP8_BLOCK_SCALES [128,128]` |
| 保持原精度 | shared experts、hyper-connections、GDN `in_proj_a/b` 与 `conv1d`、routers、QSA indexer、norms、embeddings |
| KV / GDN state | **BF16 KV cache、FP32 GDN state**；不是 FP8/NVFP4 KV 方案 |
| drafter | [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)，DFlash2 block size 8 |
| 附带运行期代码 | `kernels/`、`patches/`、`serve.sh`、`serve_1x_spark.sh`、`draft_vocab_ids.json` |

### 优化组成

1. **SM121 kernels**：NVFP4 W4A4 CUTLASS prefill MoE（M≥256）与 Marlin W4A16 decode MoE（M<256）；
   `hc_mix` 的 BF16 Triton / INT8 split-K 路径；QSA SMEM split；融合 GDN RMSNorm 与 small-M BF16 GEMM。
2. **Screened `lm_head`**：4-bit group-128 shadow 做 Cauchy-Schwarz 上界筛选，仅对少量行计算精确 FP8；
   作者报告 `argmax_id`、`max_logit` bitwise identical，`lm_head` 1.82×，每步约省 1.05 ms。
   采样请求（T>0）回退到精确 FP8。
3. **SGLang lossless pack**：ReplaySSM、GDN verify warps/stages、延迟 FP32 state fold、PE1/EG1 图执行、
   SWA fast prefill plan、QSA in-place gather、MS1/SK1 MoE 融合、SP1/GA1/SMP2、SS1/VL1/VL3。
4. **RoCEnante（TP=2）**：≤2 MB 的 AllReduce 走双轨 ConnectX-7 RDMA，超过阈值回退 NCCL。
5. **CPU/缓存**：Cortex-X925 P-core 绑定 `5-9,15-19`、hybrid cache checkpoints level 3、
   `mamba-track-interval=1024`、idle sleep。

## 镜像与运行环境

| 项目 | 内容 |
|---|---|
| 镜像 | `lmsysorg/sglang:qwen4`，来源未固定 digest |
| 本次额外核验 | 2026-12-14 查询 Docker Hub，该 tag 的 arm64 manifest digest 为 `sha256:ee7b5f2e97a68a122f172f26bbb6bc76f7f3e505999f302059364fd4d44eefaf`；这是 tag 当前指向，不是作者测试时的 digest 证明 |
| 主机 | 1× 或 2× NVIDIA DGX Spark，GB10 / SM121，每节点 128 GB unified memory |
| 驱动 | NVIDIA 580.178.04 |
| 双机网络 | 200GbE RoCE v2；HCA `rocep1s0f0,roceP2p1s0f0`；dist port 25000 |
| 离线 | launcher 固定 `HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1` |

## 部署配置

模型路径必须在双机保持一致；缓存目录必须是节点本地路径。

### 1× DGX Spark 默认

```bash
cd /models/Qwen4-35B-A3B-NVFP4-DGX-Spark
MODEL_DIR=/models/Qwen4-35B-A3B-NVFP4-DGX-Spark \
DRAFT_MODEL_DIR=/models/Qwen4-35B-A3B-Dflash2 \
./serve_1x_spark.sh start
```

| 参数 | 默认值 |
|---|---|
| TP / PP | TP=1；未显式设置 PP（按默认 1） |
| context / total tokens | 65,536 / 524,288 |
| mem fraction static | 0.82 |
| mamba cache size | 128 |
| max running requests | 16 |
| CUDA graph max bs | decode 16 / prefill 64 |
| chunked prefill | 4,096 |
| speculative | DFLASH，block size 8，draft KV BF16，block verification |
| CPU set | `5-9,15-19` |
| 服务 | `0.0.0.0:8888`；模型名 `Qwen4-35B-A3B-NVFP4` |

完整 1M：

```bash
CONTEXT_LENGTH=1048576 MAX_TOTAL_TOKENS=1064960 MAX_MAMBA_CACHE_SIZE=64 \
MEM_FRACTION_STATIC=0.80 ./serve_1x_spark.sh start
```

### 2× DGX Spark 默认

```bash
cp .env.example .env
# 编辑 HEAD_IP、WORKER_IP、MODEL_DIR、DRAFT_MODEL_DIR、网络与 HCA
./serve.sh start
```

| 参数 | 默认值 |
|---|---|
| TP / nodes | TP=2，2 nodes |
| context / total tokens | 65,536 / 786,432 |
| mem fraction static | 0.86 |
| mamba cache size | 256 |
| max running requests | 32 |
| CUDA graph max bs | decode 32 / prefill 128 |
| NCCL | `NCCL_PROTO=LL,Simple`，2–4 channels，buffer 2 MiB |
| 服务 | head 节点 `0.0.0.0:8888` |

完整 1M：

```bash
CONTEXT_LENGTH=1048576 MAX_TOTAL_TOKENS=1179648 MAX_MAMBA_CACHE_SIZE=256 ./serve.sh start
```

## 实测性能（作者自报）

### Decode 与并发

| 配置 | Code | Math | JSON | Prose | Sampled Code / Prose | C4 合计 | C8 合计 | C16 合计 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2× stock FP8，无 speculation | ~46 | ~46 | ~46 | ~46 | ~46 / ~46 | 137 | 203 | 200 |
| 1× TP=1，本仓库 | 219.5 | 169.0 | 144.0 | 93.1 | 197.9 / 100.3 | 317.1 | 503.3 | 未公布 |
| 2× TP=2，RoCEnante | 280.6 | 254.4 | 201.0 | 142.8 | 244.8 / 127.3 | 469.5 | 847.9 | 1,111.5 |

- 单位均为输出 tok/s。Decode 列为 768-token 输出；并发列为 code、512 tok/req、**合计**吞吐。
- stock FP8 行的各项 workload 均写为约 46，应视为作者的概括，不应当作分 workload 精确测量。
- 未给出足够信息计算 Preston/Tony 与这些数字的严格加速比。

### 长上下文冷 prefill

| Prompt | 1× prefill tok/s | 1× 耗时 | 2× prefill tok/s | 2× 耗时 |
|---|---:|---:|---:|---:|
| 64K | 3,827 | 18.5 s | 5,968 | 11.8 s |
| 128K | 3,979 | 34.7 s | 6,028 | 22.9 s |
| 256K | 3,770 | 74.3 s | 5,686 | 49.3 s |
| 512K | 3,259 | 168.2 s | 4,775 | 114.8 s |
| ~1M | 2,586 | 386.5 s | 3,636 | 275.0 s |

1M 测试使用 999,635 / 999,636 tokens，而非精确的 1,048,576 输入；服务 context 配置为 1,048,576。
post-TTFT decode 分别为 100.4 / 103.8 tok/s。

## 实测质量与保真度

### Teacher-forced fidelity

对照为未修改的 `RadixArk/Qwen4-35B-A3B-NVFP4`，不是 Qwen BF16：

| 路径 | Median KLD | Mean KLD | Top-1 | Top-5 | PPL ratio |
|---|---:|---:|---:|---:|---:|
| Decode，256 个 M=1 steps | 0.00278 | 0.0297 | 94.53% | 99.22% | 0.979×（1.970 vs 2.011） |
| Prefill，3,723 tokens，hybrid CUTLASS NVFP4 | 0.00890 | 未公布 | 未公布 | 97.90% | 0.99975×（4.3072 vs 4.3083） |

这能说明运行期/量化路径与指定 NVFP4 对照的分布接近程度，**不能替代 MMLU、GPQA、代码或数学 benchmark**。

### 长上下文行为测试

- 1× 与 2× 的 ~1M SWE-trace 测试均为 **5/5 PASS**，包含 needle + port recall。
- 未公布公开评测集分数、完整评分脚本、随机种子或每项独立原始日志。

## 风险与复现注意事项

- 运行期 patch 会直接写入容器内 SGLang 源码，需确保目标版本可 apply；模型卡没有固定镜像 digest。
- `QWEN4_HYBRID_CUTLASS_PREFILL_MOE` 默认在 1× 关闭、2× 开启，两档性能不是仅 TP 数量的差异。
- 模型卡称 BF16 KV / FP32 GDN，显存与长上下文代价高于 FP8 KV 方案。
- 建议先固定 HF revision 与 arm64 镜像 digest，保存 `git apply --check` 与服务启动日志，再开始压测。
