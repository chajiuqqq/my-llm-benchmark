# 来源、版本与证据索引

整理日期：2026-12-14。revision 和 digest 是报告的可复现性锚点，不代表作者测试时一定使用相同版本。

## 固定版本

| 来源 | 抓取版本 | 日期 | 说明 |
|---|---|---|---|
| cfkydev HF | `b848e058ef171cec788077c2e2ea15556aa21397` | lastModified `2026-12-12T17:33:46Z` | README、启动脚本、`.env.example` 已按固定 revision 核对 SHA-256 |
| Preston FP8 | `a58e86815e862d7aecbb29b45403b79da3627299` | 2026-12-05 | release/v1.1 |
| Preston NVFP4 | `5509c884b65fa7b12868db143a758c9ba4d4b0eb` | 2026-12-10 | release/v1.8.1 |
| Tony | `d7c3e1bf7fcf55a54570e03f47ed7ad4f0d4e986` | 2026-12-05 | 含 `fast-plus` / `head` |

## 镜像

| 镜像 | 来源固定 digest | 本次查询 |
|---|---|---|
| `vllm/vllm-openai:qwen4-arm64-cu132` | `sha256:d835af2c76ac370346ada7d8e8e61152fbf0a401b03f7732be3039fb49951d67`（Preston FP8/NVFP4） | 未额外查询 |
| `vllm/vllm-openai:qwen4` | `sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286`（Tony） | 未额外查询 |
| `lmsysorg/sglang:qwen4` | 来源未固定 | arm64 manifest `sha256:ee7b5f2e97a68a122f172f26bbb6bc76f7f3e505999f302059364fd4d44eefaf` |

SGLang digest 来自 2026-12-14 的 Docker Hub manifest index，只用于说明 tag 当前指向；不能据此断言 cfkydev
作者使用的就是该 digest。

## Checkpoint revision

| 模型 | 作者固定 revision | 2026-12-14 HF HEAD |
|---|---|---|
| `Qwen/Qwen4-35B-A3B-FP8` | `4d35041fcd017a5608bd83bb65388757919d029c` | `96ea0a8503cae69ab63ba4710bce595e50d2998e` |
| `RadixArk/Qwen4-35B-A3B-NVFP4` | `7d83fac3c8f038eebf69d6373e332853fb5001a7`（Preston） | `b5e5f103d0413640b83981af5b9cb932fd0e6d53` |
| `RadixArk/Qwen4-35B-A3B-Dflash2` | `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`（Preston） | `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8` |
| `cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark` | 未在卡片中固定 | `b848e058ef171cec788077c2e2ea15556aa21397` |

官方 FP8 与 RadixArk checkpoint 的 HEAD 在抓取日已不同于 Preston 的固定 revision。复现 Preston 数字时应
使用固定 revision，而不是默认 HEAD。

## 原始证据与快照

### cfkydev

- [模型卡](https://huggingface.co/cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark/blob/b848e058ef171cec788077c2e2ea15556aa21397/README.md)
- [1× launcher](https://huggingface.co/cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark/blob/b848e058ef171cec788077c2e2ea15556aa21397/serve_1x_spark.sh)
- [2× launcher](https://huggingface.co/cfkydev/Qwen4-35B-A3B-NVFP4-DGX-Spark/blob/b848e058ef171cec788077c2e2ea15556aa21397/serve.sh)
- 本地快照：[`sources/cfkydev/`](sources/cfkydev/)。模型卡未附逐项性能 JSON，当前只能引用汇总表和图片。

### Preston FP8

- [README](https://github.com/prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark/blob/a58e86815e862d7aecbb29b45403b79da3627299/README.md)
- [Compose](https://github.com/prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark/blob/a58e86815e862d7aecbb29b45403b79da3627299/compose.yaml)
- [Bench status](https://github.com/prestonlogan/Qwen4-35B-FP8-Single-DGX-Spark/blob/a58e86815e862d7aecbb29b45403b79da3627299/bench/STATUS.md)
- 本地快照：[`sources/preston-fp8/`](sources/preston-fp8/)。

### Preston NVFP4

- [README](https://github.com/prestonlogan/Qwen4-35B-Single-DGX-Spark/blob/5509c884b65fa7b12868db143a758c9ba4d4b0eb/README.md)
- [Compose](https://github.com/prestonlogan/Qwen4-35B-Single-DGX-Spark/blob/5509c884b65fa7b12868db143a758c9ba4d4b0eb/compose.yaml)
- [Bench status](https://github.com/prestonlogan/Qwen4-35B-Single-DGX-Spark/blob/5509c884b65fa7b12868db143a758c9ba4d4b0eb/bench/STATUS.md)
- 本地快照：[`sources/preston-nvfp4/`](sources/preston-nvfp4/)。

### Tony

- [README](https://github.com/tonyd2wild/Qwen4-35B-A3B-DGX-Spark/blob/d7c3e1bf7fcf55a54570e03f47ed7ad4f0d4e986/README.md)
- [TensorFold RESULTS](https://github.com/tonyd2wild/Qwen4-35B-A3B-DGX-Spark/blob/d7c3e1bf7fcf55a54570e03f47ed7ad4f0d4e986/tensorfold/RESULTS.md)
- [TensorFold LOG](https://github.com/tonyd2wild/Qwen4-35B-A3B-DGX-Spark/blob/d7c3e1bf7fcf55a54570e03f47ed7ad4f0d4e986/tensorfold/LOG.md)
- 本地快照：[`sources/tony/`](sources/tony/)，包含 `bench/results/` A/B JSON、TensorFold `raw/` JSON、实验日志、
  vLLM/SGLang/TensorFold launchers 与许可证。

## 快照校验

cfkydev 固定 revision 文件：

| 文件 | SHA-256 |
|---|---|
| `README.md` | `a4e035201d5b9666d9827609345909ec389fb1620d3e0297919946774c8d94d8` |
| `serve_1x_spark.sh` | `5c4171a68f6a6ff1d7e2caa7d1dd78ae5e337f17e093a4dabc55cb4c08618e6a` |
| `serve.sh` | `2053b8dc6e54bb0812c47849a7712e7a7da13a7f9e781b40495dc1b8bb620196` |
| `.env.example` | `2b56f3d5244e0bee28561ab50472e8e62e9b3e301bf8f52116444ea8181087c3` |

快照只用于留证，不是部署脚本；部署请使用上游仓库并固定 revision。
