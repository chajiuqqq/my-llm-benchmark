# 根因分析：Engram 形状不匹配（换镜像无效）

## 结论

方案 2（换网络环境拉取镜像）已执行完成，**镜像不是根因**。换到
`karmic-kraken-beta-20261008.2`（`sha256:cf8e8721…`，与旧 TP8 记录同一 digest）后，
启动仍在同一处失败：

```
ValueError: Engram source must be the unpadded global checkpoint table
  vllm/models/deepseek_v4_1/common/engram.py:386 in _load_table
```

## 根因：权重 revision 差异

旧 TP8 记录（`logging/pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1`）用的是
`nvidia/DeepSeek-V4.1-Flash-NVFP4` revision `3431dde3247c13b5957f682b1e3c6fcae2566079`。
本轮新下载的权重是 **10/14 更新版**，README 明确写着：

> Updated 10/14/2026: Engram lookup tables stored as MXFP4.
> The previous revision is `3431dde3247c13b5957f682b1e3c6fcae2566079`.

Engram embed 表的实际形状（读 safetensors header 得到）：

| 张量 | 本轮权重（10/14 版） | 镜像期望 |
|---|---|---|
| `layers.1.engram.embed.weight` | `[384006168, 128]` U8 | `[rows, 256]` F8_E4M3 |
| `layers.1.engram.embed.scale` | `[384006168, 8]` F8_E8M0 | `[rows, 8]` |
| `layers.14.engram.embed.weight` | `[384016682, 128]` U8 | 同上 |

`config.json` 中 `engram_embed_quant = mxfp4`、`engram_embed_block_size = 32`。

镜像侧 `engram.py:422` 把宽度硬编码为 256：

```python
self.weight_shape = (self.shard_rows, 256)          # engram.py:422
self.weight_shape, torch.float8_e4m3fn, caps.device  # engram.py:448
```

`engram.py:384` 的形状校验因此必然失败。日志中每卡按 E4M3 分配
`23.60 GiB mapped-host RAM (packed E4M3 weights and E8M0 scales)`，
与 MXFP4 实际布局不符。

## 已验证：更新的镜像同样不支持

registry `ghcr.io/local-inference-lab/vllm` 共 342 个 tag，最新到
`karmic-kraken-beta-20261020`（11–12 月无新 tag）。只下载差异层（1.46 GiB）
解包核对 `engram.py`：

| 镜像 | `weight_shape` | 支持 MXFP4 Engram |
|---|---|---|
| `karmic-kraken-beta-20261008.2` | `(shard_rows, 256)` | 否 |
| `karmic-kraken-beta-20261014` | `(shard_rows, 256)` | 否 |
| `karmic-kraken-beta-20261020` | `(shard_rows, 256)` | 否 |

三版仅 1 个层不同（vLLM 代码层），Engram 加载逻辑完全一致。

## 本轮已确认可用的事实

- 镜像 digest `sha256:cf8e87217901a88a258beeb545a52e893323671735b926cd25bd3879e48e965e`
  已加载到 aiserver03，全部 52 个唯一层 + config + manifest 的 SHA256 校验通过。
- vLLM 版本 `0.1.dev21823+g19f2c20ed`，与旧 TP8 记录一致。
- `triton_kernels.matmul_ogs` 在该镜像中仍不存在（已用
  `importlib.util.find_spec` 核实），shim 仍需保留。
- 权重加载阶段显存峰值：GPU 2-5 各约 30.9 GiB 后失败，未进入 KV 分配。
- Engram 走主机 RAM：映射 188.83 GiB / TP4，主机 1433.62 GiB 可用。

## 可选后续方向

1. **改用 revision `3431dde3` 的权重**（Engram 为 FP8 E4M3，256 列），与现有镜像直接兼容。
2. **打 Engram MXFP4 补丁**：改 `engram.py` 的 `weight_shape`/`_load_table`，
   按 `engram_embed_quant` 分派 128 列 U8 + E8M0 scale 路径；风险是运行时查表 kernel
   是否支持 MXFP4 打包格式，需额外验证。
3. **等 NVIDIA 发布支持 MXFP4 Engram 的镜像**。

## 现场状态

`restore_exit=0`。4 个 singlenodedeployment 全部恢复 enabled，
GPU 回到基线（0: 86799 / 2,3: 24397 / 1,4,5: 0 MiB）。
