# H3 视频热稳定性实验部署记录

- 测试开始：`2026-12-18T09:16:47.940+00:00`
- 测试结束：`2026-12-18T09:17:26.929+00:00`
- 状态：`failed`
- 失败：`RuntimeError('three consecutive task failures')`
- 部署方式：沿用现有用户级 `comfyui.service`；本机单卡、非容器、非分布式。
- 服务变更：未修改模型、服务、驱动、启动参数或他人任务；未执行腾退。
- 容器、NVLink、TP/PP、KV dtype、推测解码、Engram：均不适用。
- 服务就绪耗时：服务在实验前已运行，无法取得本轮启动到就绪耗时。
- `/v1/models`：ComfyUI 不提供；使用 `/system_stats`、`/queue`、节点信息、WebSocket 和首条解码视频校验。
- 进风室温、室温和外置风扇状态：现场未确认，均标为未知；未臆测、未改动。
- 离线环境变量：未更改，继承现有服务，未独立确认。
- Turbo LoRA：工作流未引用，关闭。
- 选档：`null`
- 热身后执行时间中位数 T0：`None` 秒
- 任务数：`3`；成功：`0`

## 四阶段快照

- `2026-12-18T09:16:47.942+00:00` 测试前：现有服务空闲，实验脚本启动后
- `2026-12-18T09:17:26.826+00:00` 异常退出：当前现场状态

## 证据

- `gpu-memory.log`：四阶段完整 `nvidia-smi`、统一内存、swap、磁盘、服务、队列和进程快照。
- `server.log`：本轮 ComfyUI journal。
- `maintenance.log`：队列与保护检查。
- `config.json`：服务、工作流、节点和系统配置。
- `model-hashes.json`：四个实际权重文件的大小和 SHA-256。
- `tasks.jsonl`：逐任务提交、节点事件、完成、文件与解码结果。
- `phases.jsonl`：阶段切换。
- `gpu-samples.jsonl`：约 2 秒间隔 GPU 样本。

原始视频保留在远端 ComfyUI output 目录，未全部复制到本地。
