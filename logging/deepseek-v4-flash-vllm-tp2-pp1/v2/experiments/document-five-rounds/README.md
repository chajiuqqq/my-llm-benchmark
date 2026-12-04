# DeepSeek-V4-Flash-0731 文档配置 TP2 复测

目标：`pindev@10.10.80.30`，API `http://10.10.80.30:48000`。

五轮复测结果与结论见上级目录的
[`../../reports/performance-20261011-tp2.md`](../../reports/performance-20261011-tp2.md)：
C1 中位数 182.3 tok/s、C8 600.1 tok/s、32K 冷预填 11,131 tok/s，
分别比文档 KK 低 14.2% / 10.1% / 2.3%；差距与文档记录的
Server Edition 直连机 vs Workstation+PCIe switch 主机差异吻合。

原容器 `ds4-0731-r27` 已执行 `docker stop`，没有删除，原挂载和缓存保留。
新容器 `ds4-0731-kk-tp2-20261010` 使用 GPU0/1，独立缓存卷
`ds4-0731-kk-tp2-20261010-runtime`。其他 GPU 的工作负载未停止。

## 镜像与权重

- 文档固定标签：`ghcr.io/local-inference-lab/vllm:karmic-kraken-beta-20260922-3221ccacf71002ea`。
- 本次实际拉取的 digest：`sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`。
- 远端拉取 45 秒未完成，改为本机 `docker pull`，随后 `docker save | pigz -1 -p 4 | ssh ... docker load`，传输约 11.9GiB。
- 实际 vLLM：`0.1.dev21691+g622912b9b`；加载 NCCL 2.31.2。
- 原有权重：`/data2/DeepSeek-V4-Flash-0731`，只读挂载为 `/model`。
- config、generation_config 和 safetensors index 的 SHA256 与仓库文档样本一致；未单独对全部权重做历史版本逐字节比对。下载记录的 repository SHA 为 `7872f01b1d1fe23eabc4c98b48bffcef5a386062`，与文档 profile revision `9e165c30e2704aec5d9d593cce3eebd58bbef1cb` 不同，不能仅凭元数据匹配声称 checkpoint revision 完全一致。

## 参数与实际执行

TP2/DCP1、DSpark K5、probabilistic proposals / standard rejection、B12X attention/MoE、FP8 KV、prefix cache、async scheduling。
`max_num_seqs=8`、`max_num_batched_tokens=4096`、`max_model_len=1048576`、`gpu_memory_utilization=0.975`、启动 block size 256、graph cap 48。
测速采样：temperature 1、top_p 1、thinking=true / reasoning_effort=high。

TP2 日志确认 TP 组使用 `['B12X_PCIE', 'PYNCCL']`；原 TP3 记录明确显示 `unsupported world size 3`，回退 `PYNCCL`。
当前镜像虽接收 `FULL_AND_PIECEWISE`，但运行时因模型不支持 compiled submodule / breakable graphs，实际降为 `FULL_DECODE_ONLY`。
启动记录还包含可选 Triton、DeepSelect 扩展缺失提示；B12X 权重和内核准备继续执行。

硬件为 RTX PRO 6000 Blackwell Server Edition 96GB，GPU0/1 在 NUMA0，拓扑 NODE；驱动 580.178.04，每卡功耗上限 600W。
本次不修改时钟、驱动或 P2P 模块参数。文档测表使用显存 +6000 的 Max-Q 325W 卡，不能当作相同硬件条件。

## 复现与回滚

`deploy.sh` 在目标机执行，拒绝覆盖同名新容器，要求旧容器已停止；复现需固定上面的实际 digest，以免标签内容变化。
`resolved-profile.json` 保存了启动前完整参数解析，`image-contract.json` / `image-labels.json` 保存镜像构建记录。

`bench.sh` 在当前工作机执行，需要 `KV_BUDGET` 为新服务实际报告值。每轮 C1/C8 分别预热后测 30 秒，冷 32K prefill 测约 30 秒，共五轮，取窗口中位数。
`summarize.py` 汇总五轮并检查错误、循环、容量受限与预热超时；不丢弃失败样本。

如需恢复旧服务，在目标机执行：

```bash
docker stop ds4-0731-kk-tp2-20261010
docker start ds4-0731-r27
```

这两个操作都保留容器和卷；两套服务共用端口和部分 GPU，不能同时启动。
