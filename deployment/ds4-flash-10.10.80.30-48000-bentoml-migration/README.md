# DS4 Flash：从 LIL 镜像迁移到 BentoML

核查日期：2026-11-25。证据来自 pindev@10.10.80.30 已拉取的镜像，未启动 GPU 推理或修改已有服务。

固定基础镜像：

```text
ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
```

镜像 revision `338546b0e79ff765dd3031b671bef5e476b4e883`；vLLM `0.1.dev21691+g622912b9b.cu134`；PyTorch `2.14.0a0+4fdf77b940.nv26.8.63802676`。这是定制构建，B12X、DSpark、DeepSeek V4 parser、instanttensor 等能力依赖它已安装的包。Bento 构建中不要用普通 PyPI vllm/torch 替换它们；确保最终服务使用 `/opt/venv` 的解释器及 site-packages。继承基础镜像的 ENV、CUDA 工具链和已安装包。

## 实际调用链与入口增加的内容

```text
/usr/local/bin/lil-entrypoint
  exec /opt/venv/bin/python -m runtime.entrypoint
    verify_contract()：检查 runtime/profiles 等文件哈希
    清除空 NCCL_GRAPH_FILE
    /opt/venv/bin/python -m runtime.launcher
      合并 platform → common → ds4-flash → rtx-pro-6000-pcie
      应用显式环境/CLI 覆盖；展开 DSpark 和 CUDA Graph 参数
      绑定 runtime lock + profile 的 JIT 缓存路径
      清除已消费的包装器环境别名；合并 native 环境
      /opt/venv/bin/lil-runtime-bootstrap
        验证 CUDA toolkit，设置 include/lib/bin 路径
        定位并 LD_PRELOAD 定制 NCCL，设置 VLLM_NCCL_SO_PATH
        exec /opt/venv/bin/python -m vllm.entrypoints.cli.main serve ...
```

当前脚本默认 `cache-mode=vram`，展开结果 `cache_service=null`。没有 LMCache sidecar，没有运行时下载/安装依赖，没有在入口代码中发现向 vLLM 打 monkeypatch。底层 vLLM/B12X 本身已是定制构建，这不代表它们和上游版本相同。构建时安装的 Python `.pth` 导入路径继续由基础镜像提供，不需要在 Bento 中重新打补丁。

显式命令是另一个分支，例如 `lil-entrypoint bentoml serve ...` 只执行 bootstrap + 这个命令，**不会应用 PROFILE 对应的模型/硬件参数和环境**。同样，完全覆盖原 ENTRYPOINT 后，设置 `PROFILE=ds4-flash`、`TP=4` 本身不会让原配置解析器运行。

## 最后 vLLM 命令

脚本无额外环境覆盖时为 TP=4、GPU 3,4,5,6、port=48001、util=0.975。不要把注释中的 TP2 48000 示例当成默认值。本次 `docker ps` 未发现使用该 digest 的运行中容器，因此这里描述脚本默认配置，不声称是当前线上配置。

完整环境及命令见 [final-vllm-command.sh](./final-vllm-command.sh)。下面只列末端命令，**执行时仍须先应用环境**：

```bash
/opt/venv/bin/lil-runtime-bootstrap \
  /opt/venv/bin/python -m vllm.entrypoints.cli.main serve /model \
  --async-scheduling \
  --attention-backend B12X \
  --block-size 256 \
  --compilation-config '{"cudagraph_mode":"FULL_AND_PIECEWISE","custom_ops":["all"]}' \
  --decode-context-parallel-size 1 \
  --default-chat-template-kwargs '{"thinking":true,"reasoning_effort":"high"}' \
  --dtype bfloat16 \
  --enable-auto-tool-choice \
  --enable-chunked-prefill \
  --enable-flashinfer-autotune \
  --enable-force-include-usage \
  --enable-prefix-caching \
  --enable-prompt-tokens-details \
  --enable-request-id-headers \
  --gpu-memory-utilization 0.975 \
  --host 0.0.0.0 \
  --kv-cache-dtype fp8 \
  --load-format instanttensor \
  --max-cudagraph-capture-size 48 \
  --max-model-len 1048576 \
  --max-num-batched-tokens 4096 \
  --max-num-seqs 8 \
  --moe-backend b12x \
  --override-generation-config '{"temperature":1.0,"top_p":1.0}' \
  --pipeline-parallel-size 1 \
  --port 48001 \
  --prefix-cache-retention-interval 4096 \
  --reasoning-parser deepseek_v4 \
  --no-scheduler-reserve-full-isl \
  --served-model-name DeepSeek-V4-Flash-0731 \
  --speculative-config '{"method":"dspark","draft_sample_method":"probabilistic","rejection_sample_method":"standard","num_speculative_tokens":5,"model":"/model"}' \
  --tensor-parallel-size 4 \
  --tokenizer-mode deepseek_v4 \
  --tool-call-parser deepseek_v4 \
  --trust-remote-code
```

`--mode`、`--draft-tokens` 属于 LIL 包装器，不是这里需要再传给原生 vLLM 的参数。DSpark 被展开为 speculative-config；捕获上限 `max(6, max_num_seqs × (draft_tokens + 1)) = 48`。

## 不能只放进 service.py 的 bootstrap

bootstrap 在 serving Python 启动前执行：

```bash
export CUDA_HOME=/usr/local/cuda
export CUDA_PATH=/usr/local/cuda
export PATH="/usr/local/cuda/bin:/opt/venv/bin:${PATH}"
export CPATH="/usr/local/cuda/include${CPATH:+:${CPATH}}"
export LIBRARY_PATH="/usr/local/cuda/lib64${LIBRARY_PATH:+:${LIBRARY_PATH}}"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
nccl_so=$(local-inference-nccl-path)
export LD_PRELOAD="${nccl_so}${LD_PRELOAD:+:${LD_PRELOAD}}"
export VLLM_NCCL_SO_PATH="${nccl_so}"
exec "$@"
```

实测 NCCL 路径 `/opt/venv/lib/python3.12/site-packages/local_inference_nccl/lib/libnccl.so.2.31.2`。NGC 基础环境声明的 NCCL 版本为 2.30.7，但原启动路径实际预加载此 2.31.2 库。不要漏掉这一步，也不要把 CUDA 驱动目录直接覆盖掉。

在 service.py 里设置 `os.environ['LD_PRELOAD']` 不能让已经启动的 Python 重新加载这套库。最直接的迁移方式是保留这个很小的 ABI bootstrap，覆盖掉原模型入口：

```dockerfile
FROM ghcr.io/local-inference-lab/vllm@sha256:bf2c8f5da6f1de82b345367102b528692231a23eadc1b49c180c82c397c77522
# 用你的固定版本把 BentoML 安装到 /opt/venv；保留已有 torch/vllm 版本。
WORKDIR /app
COPY service.py ds4_runtime.py engine-kwargs.json runtime-environment.json /app/
ENTRYPOINT ["/opt/venv/bin/lil-runtime-bootstrap", "/opt/venv/bin/bentoml"]
CMD ["serve", "service:DS4Service", "--port", "3000"]
```

上面是构建接入片段，BentoML 安装/版本锁由你的 Bento 项目提供。如果使用 Bento 自动生成 Dockerfile，也须核对生成的最终 ENTRYPOINT、PATH、Python 环境；最终启动命令应等价于：

```bash
/opt/venv/bin/lil-runtime-bootstrap /opt/venv/bin/bentoml serve service:DS4Service --port 3000
```

完全不调用此 bootstrap 也可以，但必须在容器 ENTRYPOINT 或更早的环境配置中等价完成其所有设置，尤其动态确定的 NCCL preload。

## service.py 中直接初始化引擎

[engine-kwargs.json](./engine-kwargs.json) 是已检查的完整 AsyncEngineArgs kwargs，不含 LIL 控制参数和纯 HTTP 前端设置。[runtime-environment.json](./runtime-environment.json) 是需要补上的模型/硬件/平台/JIT 环境默认值；基础镜像原本已有的 CUDA/torch ENV 不重复复制。

可将以下初始化接到你已有的服务生命周期中：

```python
from ds4_runtime import prepare_environment, engine_kwargs
prepare_environment()  # 早于应用导入 torch/vllm；进程必须已走 bootstrap

# 在单个 Bento worker 的启动钩子中调用：
from vllm.engine.arg_utils import AsyncEngineArgs
from vllm.v1.engine.async_llm import AsyncLLM
engine = AsyncLLM.from_engine_args(AsyncEngineArgs(**engine_kwargs()))
# 退出时 engine.shutdown()
```

已提供现代 BentoML SDK 的最小 [service.py](./service.py) 示例。它是 raw prompt 的 generate 接口，便于接入/验证模型初始化；未在本次核查中安装 BentoML 或启动 GPU，因此不能视作已完成最终 Bento 镜像验收。

[ds4_runtime.py](./ds4_runtime.py) 用 setdefault 应用 native 环境默认值，允许显式环境覆盖；实现 `ALLREDUCE_MODE` 三模式及常用 `MODEL_PATH/TP/DCP/MAX_MODEL_LEN/MAX_NUM_SEQS/MAX_NUM_BATCHED_TOKENS/GPU_MEMORY_UTILIZATION` 别名。亦可调用 `engine_kwargs(model='/weights', tensor_parallel_size=2)`；改 model 时自动同步 DSpark draft model，改并发时重算图捕获上限。这只是当前 DS4/DSpark/VRAM 配方的提取，不是完整替代 LIL resolver；切换 MTP、LMCache、多节点或其他 profile 时应重新展开配置。

Bento worker 必须保持 1 个引擎实例/GPU 组，不能让多个 worker 各自占满同一组 TP GPU。首次编译原脚本提示可能约 35 分钟，持久化 `/cache`，相应增加平台启动/readiness 宽限；`traffic.timeout` 是请求超时，不等于模型启动超时。

### 环境中特别容易漏的设置

| 用途 | 提取的值 |
| --- | --- |
| Blackwell 架构 | `CUTE_DSL_ARCH=sm_120a` |
| PCIe allreduce | `VLLM_ENABLE_PCIE_ALLREDUCE=1`、`VLLM_PCIE_ALLREDUCE_BACKEND=b12x`、`VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=64KB` |
| NCCL | `NCCL_NET_PLUGIN=spcx`、`NCCL_IB_DISABLE=1`、`NCCL_P2P_LEVEL=SYS`、`NCCL_PROTO=LL,LL128,Simple`、MIN/MAX_NCHANNELS=16、BUFFSIZE=2097152 |
| 模型加载 | `INSTANTTENSOR_BACKEND=URING,AIO`、`SAFETENSORS_FAST_GPU=1` |
| 进程/内存 | `VLLM_WORKER_MULTIPROC_METHOD=spawn`、`VLLM_USE_V2_MODEL_RUNNER=1`、`OMP_NUM_THREADS=2`、`PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` |
| B12X/AOT/采样 | `VLLM_B12X_MOE_FP4_FORCE_A16=0`、`VLLM_USE_AOT_COMPILE=1`、`VLLM_USE_MEGA_AOT_ARTIFACT=1`、`VLLM_USE_BREAKABLE_CUDAGRAPH=0`、`VLLM_USE_FLASHINFER_SAMPLER=1` |
| profiling/稠密 GEMM | `VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=1`、`VLLM_MULTI_STREAM_GEMM_TOKEN_THRESHOLD=1024` |
| JIT 持久缓存 | CUDA、Triton、Inductor、CuTe、B12X、vLLM 分别指向 runtime lock + profile 的 `/cache/jit/...` 路径，完整值见环境 JSON |

### ALLREDUCE_MODE

| 模式 | 对默认环境的修改 |
| --- | --- |
| default | 保留 B12X PCIe 与 64KB band |
| band0 | 两个变量 `VLLM_PCIE_ONESHOT_ALLREDUCE_MAX_SIZE=0KB`、`VLLM_PCIE_ONESHOT_FUSED_ADD_RMS_NORM_MAX_SIZE=0KB`，**保留** `VLLM_ENABLE_PCIE_ALLREDUCE=1` |
| off | `VLLM_ENABLE_PCIE_ALLREDUCE=0` |

band0 与 off 不等价。原脚本特别记录 TP2 在 off 路径曾通过 legacy custom allreduce 崩溃，不应把 band0 简化成 disable allreduce。三种完整展开分别保存在 [resolved-default.json](./resolved-default.json)、[resolved-band0.json](./resolved-band0.json)、[resolved-off.json](./resolved-off.json)。

## 引擎启动成功与聊天 API 等价是两件事

[http-settings.json](./http-settings.json) 保存需要由前端处理的参数：host/port、tool-call-parser、enable-auto-tool-choice、default-chat-template-kwargs、usage/request headers 等。直接引擎模式不能把它们全部传给 AsyncEngineArgs。

- `tokenizer_mode='deepseek_v4'` 和 `reasoning_parser='deepseek_v4'` 是此镜像支持的引擎字段，已保留；后者还关联引擎的 reasoning/structured outputs 设置。
- `tool_call_parser='deepseek_v4'`、auto tool choice 和 OpenAI 流式 tool-call 格式由原 OpenAI 前端实现。仅初始化 engine 不会自动产生同样的 HTTP 响应。
- `default_chat_template_kwargs={'thinking': True, 'reasoning_effort': 'high'}` 应在聊天模板渲染阶段传入。raw prompt 示例不会自动套聊天模板，也不会自动剥离 reasoning 文本。
- `override_generation_config` 已保留为引擎字段，但直接构造 SamplingParams 时仍应按请求/模型默认值明确传入 temperature/top_p 等参数。示例显式使用原脚本的 1.0/1.0。
- 原 served-model-name 在引擎 kwargs 中保留；Bento 的路由、模型名校验、usage/request-id header 仍由你的 HTTP 层实现。

如果要求原 `/v1/chat/completions` 包括 reasoning、工具调用和流式行为完整一致，优先 BentoML 启动并代理独立 vLLM serve 子进程；可调用原 `runtime.launcher` 保留配置契约，也可用本次导出的环境 + 末端命令。Bento 侧需要实现子进程 readiness、流式转发、请求断开、退出回收。若仅需嵌入引擎，使用上面的 kwargs 和环境，按业务实现请求处理。

## 容器运行条件

这些属于部署层，service.py 不能补齐：GPU 可见性与 TP 数一致；权重只读挂载到 `/model`（或同步修改 target/draft model）；`/cache` 可写且持久化；HF_HOME 可写/可读；按原脚本保留 `--ipc=host`、`--shm-size=32g`、`--ulimit memlock=-1`、`--ulimit stack=67108864:67108864`。使用 host IPC 时共享内存实际来自宿主机，不能将 shm-size 当成隔离的私有 /dev/shm 容量保证。原脚本 host 网络可按部署方式换成端口映射，但 Bento 端口与原 vLLM 48001 是不同层的配置。

## 本次验证范围和证据

1. 对远端该 digest 做 `docker image inspect`，读取实际 ENTRYPOINT、ENV 和包内源码，保存在 [image-inspect.json](./image-inspect.json) 与 [image-sources](./image-sources/)。
2. 镜像自身入口 CPU-only `--print-config`，分别展开三种 allreduce 模式，image contract 哈希校验通过。
3. 用原 bootstrap 启动该镜像的 Python，核对 AsyncEngineArgs dataclass 字段并实际构造 `AsyncEngineArgs(**kwargs)`，全部通过；结果见 [engine-validation.json](./engine-validation.json)。未调用 create_engine_config/from_engine_args，未挂载模型、未分配 GPU。CPU-only 导入产生无 CUDA/Triton 内核警告，不能据此判断 GPU serving 是否成功。
4. 本地检查通过：Python 与 shell 语法；提取 helper 与三种原生展开环境逐项相等；engine kwargs 与远端验证值相等；自定义模型路径同步 draft model、TP 覆盖、并发改变时图捕获上限推导正确。原 runtime 的默认 VRAM 路径未发现额外 sidecar 或服务进程前置操作。底层模型加载/编译仍由镜像包执行。
5. 本次未验证 Bento SDK 的最终依赖组合、真实权重加载、TP 通信、DSpark decoding 或最终镜像接口；应在构建完成后用同一 GPU 组/权重路径执行一次真实启动和 generate/chat smoke。本文参数提取已核实，最终启动保证需由该次运行给出。

参考 Bento 官方接口说明（本次搜索可定位，页面抓取因 DNS 失败，示例未据此宣称运行验证）：https://docs.bentoml.com/en/latest/examples/vllm.html 、https://docs.bentoml.com/en/bentocloud/build-with-bentoml/lifecycle-hooks.html 。
