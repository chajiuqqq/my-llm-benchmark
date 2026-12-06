# DeepSeek V4.1 Flash UNCENSORED FP8 / RTX PRO 5000 TP8

**部署完成，性能与 smoke 测试已完成。完整报告见 [REPORT.md](REPORT.md)。**

- 日期：2026-11-11（Asia/Taipei）。远程入口：`devv@100.110.78.23`；原地址 `10.10.43.130:22` 在 SSH 密钥交换前断开。
- 模型：`/data/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8`，来源 https://huggingface.co/dealignai/DeepSeek-V4.1-Flash-1017-UNCENSORED-FP8 。只读挂载。
- 8 × RTX PRO 5000 72GB，595.99.02 驱动，双路 Xeon 6515P，1 TiB RAM。
- 48 分片、475.250845 GiB。读取所有 safetensors header，实际文件大小与 header data_offsets 一致；未做全文件哈希校验。
- 仓库 `registry.i.soliside.com/base/vllm/vllm-openai` 可从目标主机访问，Docker 已配置 insecure registry，认证成功。仅发现 `v0.27.0`，其源码缺少 DS4.1 模型与 Engram 集成（DSpark 通用/V4 支持已存在但不覆盖本配方），故改用参考指南社区镜像。
- 社区镜像固定为 `ghcr.io/local-inference-lab/vllm:karmic-kraken-beta-20260922-3221ccacf71002ea`，manifest `sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522`。
- 当前配置（2026-11-11 调整）：TP8、DCP1、1048576（1M）总上下文、8 slots、4096 prefill budget、RAM Engram、DSpark K7 adaptive cost scale 0.5、B12X autotune、PCIe oneshot 两阈值为 0。
- 新配置已就绪，健康检查 200，模型列表上限 1048576，短请求返回 703，重启次数 0。新 KV 预算为 11,371,288 逻辑 tokens，1M 满长请求的引擎估算并发容量为 10.84×；未实测完整 1M 输入或 8 路满长请求。
- 下述性能数据来自调整前的 131072 上下文 / 32 slots 配置；不能当作当前配置的复测结果。
- API：`http://100.110.78.23:8000/v1`，模型 `DeepSeek-V4.1-Flash-UNCENSORED`。
- 远程配置目录：`/home/devv/ds41-uncensored-tp8`；持久缓存：`/data/ds41-uncensored-tp8/cache`。

## 实测要点

- 启动到就绪约 2614 秒（首次 B12X autotune 占主要时间）；容器重启 0 次，无 OOM。
- 每卡权重 50.14 GiB，稳态显存约 70.1 GiB / 73.4 GiB；KV 每卡 12.71 GiB，合计 5,218,026 tokens。
- 输出吞吐（128 输入 / 512 输出，两轮）：C1 164.1 / 166.4，C8 398.8 / 425.4，C32 827.6 / 858.2 tok/s，失败数 0。
- 单请求 prefill：8K 9191 tok/s，32K 9971 tok/s。
- smoke：11 项功能/边界样例 + 流式检查全部无 API 错误；见 REPORT.md 第 7 节及其边界说明。

## 文件

| 文件 | 内容 |
|---|---|
| [REPORT.md](REPORT.md) | 完整部署与测试报告 |
| [compose.yaml](compose.yaml) | 实际使用的 Compose 配置 |
| [smoke.py](smoke.py) | 功能与边界 smoke 脚本 |
| [bench.sh](bench.sh) | `vllm bench serve` 性能测试脚本 |
| [start-and-check.sh](start-and-check.sh) | 就绪检测 + smoke 自动化 |
| [inspect-image.py](inspect-image.py) | 镜像 CUDA 与模型注册核查 |
| [results/](results/) | 原始基准 JSON、启动日志、smoke 响应 |
| [hardware.txt](hardware.txt) | GPU 与 Docker 版本快照 |
