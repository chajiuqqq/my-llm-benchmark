# MiMo-V2.5 NVFP4 能力与稳定性记录

## 长上下文输出异常

`MiMo-V2.5-0703-NVFP4` 使用 FP8 KV Cache，在 32K 长上下文中出现连续重复 `!`。该记录中，关闭 MTP 后仍复现。矩阵暂未收录 C1 / C8 吞吐。

## 能力测试

| GPQA Diamond | AIME 2025 |
|---:|---:|
| 75.7% | 76.6% |

知识库来源《MiMo-V2.5-NVFP4.md》。
