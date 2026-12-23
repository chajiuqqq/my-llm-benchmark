# GLM-5.3-NVFP4 单卡 SGLang 专家卸载参数推理

本文记录 `logging/gb300-glm5.3-nvfp4-vllm-tp1-pp1/` 下 SGLang 方案的卸载参数推导过程。
数值均来自 `/data/GLM-5.3-NVFP4/model.safetensors.index.json` 与各张量 safetensors header 的实际字节数，
不是估算权重形状。

## 背景

vLLM 方案（`deployment/glm53-nvfp4-gb300-tp1-start.sh`）用 UVA `--cpu-offload-gb 245`
做**非选择性**卸载：`cpu_offload_params` 为空，按模块遍历顺序填字节预算，实测停在 layer 47 内部。
热专家与冷专家一视同仁，且每次前向直接读 CPU 内存，无延迟掩盖。

SGLang 的卸载由 `python/sglang/srt/layers/offloader.py` 实现，`create_offloader()` 二选一：

- `cpu_offload_gb > 0` → `OffloaderV1`（与 vLLM 同类的字节预算模式）
- `offload_group_size > 0` → `OffloaderV2`（层组 + 异步预取，**本方案采用**）

两者互斥（`V2 offload does not support cpu_offload_gb yet`）。

## 参数语义

`--offload-group-size G --offload-num-in-group N` 在 `offloader.py` 的 `OffloaderV2.wrap_modules`
里只有一行选择规则：

```python
if module_index % self.group_size >= self.group_size - self.num_in_group:
```

- `group_size`：把本 rank 的解码层每 G 层编成一组
- `num_in_group`：每组**最后** N 层卸载专家权重
- `module_index`：来自 `make_layers`（`layers/utils/layer_list.py`）的本 rank 层序号，
  TP1/PP1 下等于层号 0–77

**选择只看层号取模，与专家冷热无关。** 这两个参数控制「哪几层的专家走 CPU」，
不是「哪些专家走 CPU」。SGLang 侧不存在按专家热度选择性常驻的实现：
`ExecOffload` 的全部字段只有 `cpu_offload_gb` / `offload_group_size` /
`offload_num_in_group` / `offload_prefetch_step` / `offload_mode`；
`ExecMoe` 中与热度相关的 `enable_eplb` 需要 expert parallel（`config/parallel.py`
要求 `TP × PCP × DP > 1`），单卡不可用；`expert_distribution_recorder_mode` 只记录、不搬权重。

### 卸载对象

`models/deepseek_v2.py` 的 `DeepseekV2Model` 通过 `offloader_kwargs` 把卸载绑定到专家子模块：

```python
submodule_accessor=lambda layer: (
    layer.mlp.experts if isinstance(layer.mlp, DeepseekV2MoE) else layer.mlp
),
whitelist_param_names_creator=lambda module: (
    ["w13_weight", "w2_weight",
     # only for nvfp4
     *(["w13_blockscale_swizzled", "w2_blockscale_swizzled"]
       if isinstance(getattr(module, "w13_blockscale_swizzled", None), torch.nn.Parameter)
       else [])]
    if isinstance(module, FusedMoE) else []
),
```

即**只有** `layer.mlp.experts` 下的 `w13_weight` / `w2_weight` 可卸载；
专家 scale 张量、attention、shared experts、dense MLP、embed / lm_head 全部留在 GPU。

checkpoint 磁盘上存的是未融合命名 `gate_proj.weight` / `up_proj.weight` / `down_proj.weight`，
加载时融合为 `w13_weight`（gate+up）与 `w2_weight`（down），正是白名单匹配对象。

### 搬运方式

`_hook_module_forward_for_offloader`（`offloader.py`）的时序：

```python
def _on_forward_end():
    offloaders[(index + prefetch_step) % len(offloaders)].start_onload()
    offloaders[index].offload()
```

每层前向结束同时做两件事：把 `prefetch_step`（默认 1）层之后的权重在独立 stream 上
`.to("cuda", non_blocking=True)` 并记 CUDA Event，把本层权重丢弃；下层前向用
`wait_and_get_device_tensors()` 等 Event。**搬运与计算重叠**，这是相对 vLLM UVA 的核心优势。

## 显存账

### 张量分类（实测字节）

| 项 | 体积 | SGLang 去向 |
| --- | ---: | --- |
| 融合后 `w13_weight`（gate+up） | 237.00 GiB | 白名单，可卸载 |
| 融合后 `w2_weight`（down） | 118.50 GiB | 白名单，可卸载 |
| 专家 scale 张量 | 42.19 GiB | 不在白名单，必驻 GPU |
| attn / shared / dense / embed / lm_head | 34.55 GiB | 必驻 GPU |
| **白名单可卸载上限** | **355.50 GiB** | |
| **必须常驻** | **76.74 GiB** | |

主干 0–77 共 410.16 GiB：白名单 337.50 GiB + 非白名单 72.66 GiB。
每层专家 `w13+w2` = 4.5 GiB；**layer 0–2 是 dense（`first_k_dense_replace=3`），无专家**。

### layer 78 是 NextN 头，不计入

`config.json` 的 `num_hidden_layers=78`（主干 0–77），但 checkpoint 含 `model.layers.78.*`
共 791 个张量，特征为 `eh_proj` / `enorm` / `hnorm`；`num_nextn_predict_layers=1`。
该层专家为 **BF16 未量化**（`quantization_config.ignore` 含 `model.layers.78*`），
体积 18.00 GiB，是普通层的 4 倍。

按 `configs/model_config.py`，`GlmMoeDsaForCausalLM` 仅在 `is_draft_model` 时改写为
`GlmMoeDsaForCausalLMNextN`。本方案**不启用推测解码**，因此不加载 layer 78，
显存账只算主干 78 层。

### 参数扫描

可用显存 222.69 GiB（两次失败容器泄漏约 27 GiB 后的实测值，
见 `attempts-20261221/`）。非权重开销按 14 GiB 估（vLLM 实测约 10 GiB：激活 2.15 +
CUDA graph 4.70 + torch 预留 3.23）。KV 密度沿用 vLLM 实测 22,504 tokens/GiB。

| gs / nig | 卸载层数 | 卸载 GiB | GPU 常驻 GiB | KV 余量 GiB | KV tokens | 131072 并发 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `8 / 2` | 18 | 81.00 | 329.16 | −106.47 | — | **OOM** |
| `8 / 4` | 38 | 171.00 | 239.16 | −16.47 | — | **OOM** |
| `4 / 2` | 38 | 166.50 | 243.66 | −20.97 | — | **OOM** |
| `2 / 1` | 39 | 171.00 | 239.16 | −16.47 | — | **OOM** |
| `16 / 2` | 8 | 36.00 | 374.16 | −151.47 | — | **OOM** |
| `8 / 6` | 58 | 256.50 | 153.66 | 55.03 | 1,238,444 | 9.45x |
| `4 / 3` | 58 | 252.00 | 158.16 | 50.53 | 1,137,176 | 8.68x |
| `5 / 4` | 62 | 270.00 | 140.16 | 68.53 | 1,542,248 | 11.77x |
| `6 / 5` | 65 | 283.50 | 126.66 | 82.03 | 1,846,052 | 14.08x |
| `8 / 7` | 68 | 297.00 | 113.16 | 95.53 | 2,149,856 | 16.40x |
| `8 / 8` | 78 | 337.50 | 72.66 | 136.03 | 3,061,268 | 23.36x |

### 结论：初版 `8/2` 不可行

最初按「每 8 层卸 2 层」给出的 A 方案参数需要常驻 **329.16 GiB**，
超过可用 222.69 GiB 约 **106 GiB**，必然 OOM。
卸载比例必须拉到约 75% 才够。

**采用 `--offload-group-size 8 --offload-num-in-group 6`** 作为起点：

- 卸载层（58 层）：`2–7, 10–15, 18–23, 26–31, 34–39, 42–47, 50–55, 58–63, 66–71, 74–77`
- 常驻层（20 层）：`0, 1, 8, 9, 16, 17, 24, 25, 32, 33, 40, 41, 48, 49, 56, 57, 64, 65, 72, 73`
- 卸载专家 256.50 GiB，GPU 常驻 153.66 GiB，KV 余量约 55 GiB（约 124 万 tokens）

`8/8`（全部专家卸载、其余全驻）KV 可到约 300 万 tokens，但每 token 都要搬 8/256 个专家的
全部权重，速度代价最大。`8/6` 是较平衡的起点。

## 与 vLLM 方案对照

| 维度 | vLLM UVA（已实测） | SGLang `8/6`（待实测） |
| --- | --- | --- |
| 卸载对象 | 按遍历顺序填字节预算，停在 layer 47 内部 | 只卸专家白名单，其余必驻 GPU |
| 搬运方式 | 零拷贝，每次前向直读 CPU 内存 | 独立 stream 异步预取 + CUDA Event |
| 延迟掩盖 | 无 | 有（`prefetch_step` 提前 N 层） |
| GPU 常驻 | 168.1 GiB | 153.66 GiB（估） |
| KV tokens | 180,032（实测） | 约 1,238,444（估） |

## 待验证项

本文的显存账与参数扫描是**静态推导**，以下均未实测：

- `lmsysorg/sglang:v1.0.1` arm64 镜像是否注册 `glm_moe_dsa`（主干 `is_glm_moe_dsa` 存在，
  但 main 分支源码不等于 tag 镜像内容；`glm-5.3-flash-arm64` 等 tag 是 Flash 变体，
  本机权重是完整 753B，不可用）
- `--offload-group-size` 与 GLM-5.3 DSA 稀疏注意力的兼容性
- 非权重开销 14 GiB 与 KV 密度 22,504 tokens/GiB 在 SGLang 下是否仍成立
- 泄漏 27 GiB 后 `--mem-fraction-static` 的安全取值
- 首次 FlashInfer 调优约 80 分钟，vLLM 落盘的 winners 不通用
