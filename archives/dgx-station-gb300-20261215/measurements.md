# DGX Station 测量明细

每格为整机 / 单路 tok/s，取各轮中位数。† 表示至少一轮未通过检查，仅留作诊断。空档用 — 表示。C 为目标并发。

A 表示 DeepSeek-V4.1-Flash，B 表示 DeepSeek-V4-Flash-0731。数字通常为 MTP 长度，0 表示关闭。B64 和 B256 分别代表 MTP=3 的 64、256 槽阶梯。B 后缀 14、15 表示 12 月的测试日期。gb300、pro6000、gb10 是 Qwen3.6，gb300-peak 为三轮并发阶梯。

## A0

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205/deployment.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/full-20261205/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 82.82 / 83.06 | 5 / 5 | ok |
| 0 | 2 | 110.93 / 55.74 | 5 / 5 | ok |
| 0 | 4 | 145.20 / 36.70 | 5 / 5 | ok |
| 0 | 8 | 190.25 / 24.41 | 5 / 5 | ok |
| 0 | 16 | 243.31 / 16.01 | 5 / 5 | ok |
| 0 | 24 | 286.25 / 12.66 | 5 / 5 | ok |
| 4K | 1 | 82.70 / 82.69 | 5 / 5 | ok |
| 4K | 2 | 112.40 / 56.39 | 5 / 5 | ok |
| 4K | 4 | 145.52 / 36.71 | 5 / 5 | ok |
| 4K | 8 | 187.25 / 23.86 | 5 / 5 | ok |
| 4K | 16 | 243.15 / 15.70 | 5 / 5 | ok |
| 4K | 24 | 291.68 / 12.65 | 5 / 5 | ok |
| 32K | 1 | 82.38 / 82.36 | 5 / 5 | ok |
| 32K | 2 | 111.52 / 55.66 | 5 / 5 | ok |
| 32K | 4 | 144.05 / 36.28 | 5 / 5 | ok |
| 32K | 8 | 185.59 / 23.54 | 5 / 5 | ok |
| 32K | 16 | 243.37 / 15.75 | 5 / 5 | ok |
| 32K | 24 | 289.25 / 12.55 | 5 / 5 | ok |
| 128K | 1 | 82.11 / 82.08 | 5 / 5 | ok |
| 128K | 2 | 110.68 / 55.29 | 5 / 5 | ok |
| 128K | 4 | 144.91 / 36.45 | 5 / 5 | ok |
| 128K | 8 | 189.02 / 24.09 | 5 / 5 | ok |
| 128K | 16 | 247.25 / 15.95 | 5 / 5 | ok |
| 128K | 24 | 291.55 / 12.61 | 5 / 5 | ok |
| 256K | 1 | 81.84 / 81.83 | 5 / 5 | ok |
| 256K | 2 | 109.87 / 54.89 | 5 / 5 | ok |
| 256K | 4 | 145.28 / 36.53 | 5 / 5 | ok |
| 256K | 8 | 185.10 / 23.59 | 5 / 5 | ok |
| 256K | 16 | 245.04 / 15.91 | 5 / 5 | ok |
| 256K | 24 | 290.16 / 12.65 | 5 / 5 | ok |

## A2

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/deployment.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/results-mtp2/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 93.43 / 93.55 | 5 / 5 | ok |
| 0 | 8 | 192.74 / 25.11 | 5 / 5 | ok |
| 0 | 24 | 307.38 / 13.84 | 5 / 5 | ok |

## A4

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/deployment.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/results-mtp4/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 81.71 / 82.27 | 5 / 5 | ok |
| 0 | 8 | 168.05 / 21.99 | 5 / 5 | ok |
| 0 | 24 | 267.71 / 12.19 | 5 / 5 | ok |

## A6

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/deployment.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark-20261207/results-mtp6/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 69.98 / 70.21 | 5 / 5 | ok |
| 0 | 8 | 140.73 / 19.05 | 5 / 5 | ok |
| 0 | 24 | 224.96 / 10.39 | 5 / 5 | ok |

## A3-perf

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/deployment-perf.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/results-perf/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 88.43 / 96.36 | 3 / 3 | ok |
| 0 | 8 | 184.23 / 24.53 | 3 / 3 | ok |
| 0 | 24 | 294.33 / 13.15 | 3 / 3 | ok |

## B0-perf

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/baseline-20261214/deployment-perf.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/baseline-20261214/results-perf/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 176.94 / 180.17 | 3 / 3 | ok |
| 0 | 8 | 962.40 / 123.57 † | 0 / 3 | capacity_limited=True; underfilled=True; effective concurrency <95% of target, underfilled=True |
| 0 | 24 | 2086.42 / 93.05 † | 0 / 3 | capacity_limited=True; underfilled=True; effective concurrency <95% of target, underfilled=True |

## A3-peak

[部署](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/deployment-peak.md) · [样本](sources/logging/deepseek-v4.1-flash-nvfp4-vllm-tp1-pp1-gb300/dspark3-20261214/results-peak/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 91.78 / 96.17 | 3 / 3 | ok |
| 0 | 2 | 110.51 / 57.36 | 3 / 3 | ok |
| 0 | 4 | 144.87 / 37.80 | 3 / 3 | ok |
| 0 | 8 | 184.28 / 24.54 | 3 / 3 | ok |
| 0 | 12 | 214.42 / 20.28 | 3 / 3 | ok |
| 0 | 16 | 236.33 / 17.18 | 3 / 3 | ok |
| 0 | 20 | 268.18 / 14.73 | 3 / 3 | ok |
| 0 | 24 | 291.17 / 13.05 | 3 / 3 | ok |

## B0-peak

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/baseline-20261214/deployment-peak.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/baseline-20261214/results-peak/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 176.98 / 180.17 | 3 / 3 | ok |
| 0 | 2 | 318.53 / 165.66 † | 1 / 3 | underfilled=True |
| 0 | 4 | 559.36 / 143.67 | 3 / 3 | ok |
| 0 | 8 | 965.63 / 124.08 † | 0 / 3 | capacity_limited=True; underfilled=True; effective concurrency <95% of target, underfilled=True |
| 0 | 12 | 1305.66 / 111.45 † | 2 / 3 | underfilled=True |
| 0 | 16 | 1586.79 / 101.04 † | 1 / 3 | underfilled=True |
| 0 | 20 | 1835.56 / 94.07 † | 2 / 3 | underfilled=True |
| 0 | 24 | 2079.30 / 93.86 † | 1 / 3 | underfilled=True |

## B1-14

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/deployment-mtp1.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/results-mtp1/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 245.63 / 253.57 | 3 / 3 | ok |

## B2-14

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/deployment-mtp2.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/results-mtp2/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 294.85 / 305.28 † | 1 / 3 | effective concurrency <95% of target |

## B3-14

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/deployment-mtp3.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-20261214/results-mtp3/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 308.77 / 322.35 † | 1 / 3 | effective concurrency <95% of target |

## B2-15

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/deployment-mtp2.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/results-mtp2/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 295.17 / 304.92 | 1 / 1 | ok |

## B3-15

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/deployment-mtp3.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/results-mtp3/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 309.92 / 322.38 † | 0 / 1 | effective concurrency <95% of target |

## B4-15

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/deployment-mtp4.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/results-mtp4/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 305.91 / 320.84 | 1 / 1 | ok |

## B6-15

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/deployment-mtp6.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/results-mtp6/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 291.88 / 304.55 | 1 / 1 | ok |

## B64

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/deployment-peak-mtp3.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/dspark-scan-20261215/results-peak-mtp3/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 309.53 / 322.31 † | 0 / 1 | effective concurrency <95% of target |
| 0 | 2 | 506.88 / 264.20 | 1 / 1 | ok |
| 0 | 4 | 813.36 / 211.35 † | 0 / 1 | underfilled=True |
| 0 | 8 | 1254.05 / 162.62 † | 0 / 1 | underfilled=True |
| 0 | 12 | 1640.28 / 141.38 † | 0 / 1 | underfilled=True |
| 0 | 16 | 1922.60 / 126.40 | 1 / 1 | ok |
| 0 | 24 | 2460.71 / 106.14 | 1 / 1 | ok |
| 0 | 32 | 2750.09 / 95.45 † | 0 / 1 | underfilled=True |
| 0 | 48 | 3645.75 / 81.96 † | 0 / 1 | underfilled=True |
| 0 | 64 | 4235.80 / 72.31 † | 0 / 1 | underfilled=True |

## B256-0

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx0.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/results-peak-3-ctx0/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 310.14 / 322.79 † | 0 / 1 | effective concurrency <95% of target |
| 0 | 2 | 507.17 / 264.42 | 1 / 1 | ok |
| 0 | 4 | 819.82 / 213.94 | 1 / 1 | ok |
| 0 | 8 | 1256.09 / 164.32 † | 0 / 1 | underfilled=True |
| 0 | 12 | 1626.97 / 140.61 † | 0 / 1 | underfilled=True |
| 0 | 16 | 1941.34 / 126.06 † | 0 / 1 | underfilled=True |
| 0 | 24 | 2443.53 / 107.92 | 1 / 1 | ok |
| 0 | 32 | 2870.11 / 95.30 † | 0 / 1 | underfilled=True |
| 0 | 48 | 3678.01 / 82.40 | 1 / 1 | ok |
| 0 | 64 | 4479.21 / 75.85 | 1 / 1 | ok |
| 0 | 96 | 5454.00 / 61.60 † | 0 / 1 | underfilled=True |
| 0 | 128 | 7017.75 / 58.12 | 1 / 1 | ok |
| 0 | 160 | 7729.88 / 50.73 | 1 / 1 | ok |
| 0 | 192 | 9244.01 / 50.84 | 1 / 1 | ok |
| 0 | 256 | 10604.99 / 44.31 | 1 / 1 | ok |

## B256-1k

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx1k.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/results-peak-3-ctx1k/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 1K | 1 | 310.53 / 336.44 | 1 / 1 | ok |
| 1K | 2 | 523.94 / 273.88 | 1 / 1 | ok |
| 1K | 4 | 829.01 / 217.14 † | 0 / 1 | underfilled=True |
| 1K | 8 | 1278.59 / 167.31 † | 0 / 1 | underfilled=True |
| 1K | 12 | 1595.12 / 139.61 | 1 / 1 | ok |
| 1K | 16 | 1920.46 / 126.73 † | 0 / 1 | underfilled=True |
| 1K | 24 | 2466.30 / 109.02 | 1 / 1 | ok |
| 1K | 32 | 2884.80 / 96.52 | 1 / 1 | ok |
| 1K | 48 | 3682.37 / 80.77 | 1 / 1 | ok |
| 1K | 64 | 4563.35 / 75.93 | 1 / 1 | ok |
| 1K | 96 | 5649.32 / 61.52 | 1 / 1 | ok |
| 1K | 128 | 6773.79 / 56.12 | 1 / 1 | ok |
| 1K | 160 | 7325.36 / 47.36 | 1 / 1 | ok |
| 1K | 192 | 8425.52 / 45.96 | 1 / 1 | ok |
| 1K | 256 | 10056.37 / 41.32 † | 0 / 1 | capacity_limited=True |

## B256-4k

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx4k.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/results-peak-3-ctx4k/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 4K | 1 | 303.83 / 326.71 † | 0 / 1 | effective concurrency <95% of target |
| 4K | 2 | 487.95 / 257.77 | 1 / 1 | ok |
| 4K | 4 | 781.80 / 207.29 | 1 / 1 | ok |
| 4K | 8 | 1165.73 / 154.16 † | 0 / 1 | underfilled=True |
| 4K | 12 | 1462.79 / 129.21 † | 0 / 1 | underfilled=True |
| 4K | 16 | 1701.04 / 113.27 | 1 / 1 | ok |
| 4K | 24 | 2080.42 / 92.84 | 1 / 1 | ok |
| 4K | 32 | 2381.90 / 78.14 † | 0 / 1 | underfilled=True |
| 4K | 48 | 2761.94 / 62.42 † | 0 / 1 | capacity_limited=True |
| 4K | 64 | 3282.58 / 56.63 † | 0 / 1 | capacity_limited=True |
| 4K | 96 | 3633.48 / 41.33 † | 0 / 1 | capacity_limited=True |
| 4K | 128 | 3850.20 / 33.47 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 4K | 160 | 4082.89 / 26.78 † | 0 / 1 | capacity_limited=True |
| 4K | 192 | 4417.29 / 25.36 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 4K | 256 | 4945.10 / 21.06 † | 0 / 1 | capacity_limited=True |

## B256-8k

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx8k.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/results-peak-3-ctx8k/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 8K | 1 | 299.17 / 337.71 † | 0 / 1 | effective concurrency <95% of target |
| 8K | 2 | 472.63 / 265.08 | 1 / 1 | ok |
| 8K | 4 | 694.68 / 190.54 | 1 / 1 | ok |
| 8K | 8 | 1010.50 / 135.93 † | 0 / 1 | underfilled=True |
| 8K | 12 | 1199.96 / 108.21 † | 0 / 1 | underfilled=True |
| 8K | 16 | 1388.91 / 95.82 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 24 | 1613.44 / 77.24 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 32 | 1743.29 / 60.49 † | 0 / 1 | capacity_limited=True |
| 8K | 48 | 1902.88 / 44.80 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 64 | 2226.18 / 39.63 † | 0 / 1 | capacity_limited=True |
| 8K | 96 | 2260.71 / 27.00 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 128 | 2718.56 / 23.11 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 160 | 2721.99 / 18.03 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 8K | 192 | 2904.71 / 15.96 † | 0 / 1 | capacity_limited=True; underfilled=True; warmup_timed_out=True |
| 8K | 256 | 2894.53 / 15.77 † | 0 / 1 | capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target |

## B256-32k

[部署](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/deployment-peak-ctx32k.md) · [样本](sources/logging/gb300-deepseek-v4-flash-0731-nvfp4-vllm-tp1-pp1/ctx-scan-20261215/results-peak-3-ctx32k/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 32K | 1 | 231.17 / 328.37 | 1 / 1 | ok |
| 32K | 2 | 335.82 / 219.50 | 1 / 1 | ok |
| 32K | 4 | 430.17 / 137.60 † | 0 / 1 | capacity_limited=True |
| 32K | 8 | 527.14 / 81.91 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 32K | 12 | 579.06 / 54.07 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 32K | 16 | 600.60 / 44.47 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 32K | 24 | 574.59 / 28.28 † | 0 / 1 | capacity_limited=True; underfilled=True; effective concurrency <95% of target |
| 32K | 32 | 665.68 / 24.46 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 32K | 48 | 753.61 / 17.86 † | 0 / 1 | capacity_limited=True; underfilled=True |
| 32K | 64 | 763.17 / 15.42 † | 0 / 1 | capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target |
| 32K | 96 | 759.52 / 15.49 † | 0 / 1 | capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target |
| 32K | 128 | 739.01 / 15.46 † | 0 / 1 | capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target |

## gb300-peak

[部署](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261208/deployment.md) · [样本](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261208/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 621.53 / 624.72 | 3 / 3 | ok |
| 0 | 2 | 1107.09 / 552.31 | 3 / 3 | ok |
| 0 | 4 | 1899.74 / 483.69 | 3 / 3 | ok |
| 0 | 8 | 3181.49 / 400.52 | 3 / 3 | ok |
| 0 | 16 | 4907.05 / 309.67 | 3 / 3 | ok |
| 0 | 32 | 7326.24 / 233.85 | 3 / 3 | ok |
| 0 | 48 | 8768.44 / 185.05 | 3 / 3 | ok |
| 0 | 64 | 10605.74 / 168.48 | 3 / 3 | ok |
| 0 | 96 | 12260.78 / 129.93 | 3 / 3 | ok |
| 0 | 128 | 13202.79 / 105.56 | 3 / 3 | ok |
| 32K | 1 | 571.84 / 598.68 † | 2 / 3 | effective concurrency <95% of target |
| 32K | 2 | 1007.11 / 521.32 | 3 / 3 | ok |
| 32K | 4 | 1693.64 / 430.22 † | 2 / 3 | capacity_limited=True; underfilled=True |
| 32K | 8 | 2555.46 / 319.68 † | 0 / 3 | capacity_limited=True, capacity_limited=True; underfilled=True |
| 32K | 16 | 3791.87 / 181.17 † | 0 / 3 | capacity_limited=True |
| 32K | 32 | 6319.53 / 164.62 | 3 / 3 | ok |
| 32K | 48 | 7324.26 / 117.68 | 3 / 3 | ok |
| 32K | 64 | 8521.13 / 96.89 | 3 / 3 | ok |
| 32K | 96 | 9272.25 / 64.53 | 3 / 3 | ok |
| 32K | 128 | 9933.76 / 48.93 | 3 / 3 | ok |

## gb300

[部署](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261208/deployment.md) · [样本](sources/logging/gb300-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261208/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 624.94 / 626.75 | 5 / 5 | ok |
| 0 | 2 | 1103.90 / 555.03 | 5 / 5 | ok |
| 0 | 4 | 1915.09 / 486.15 | 5 / 5 | ok |
| 0 | 8 | 3185.92 / 400.91 † | 4 / 5 | num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target |
| 0 | 16 | 4935.12 / 310.93 | 5 / 5 | ok |
| 0 | 32 | 7325.54 / 234.77 † | 4 / 5 | num_errors=32; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target |
| 4K | 1 | 622.52 / 630.23 | 5 / 5 | ok |
| 4K | 2 | 1109.39 / 561.36 † | 4 / 5 | underfilled=True |
| 4K | 4 | 1870.01 / 483.56 | 5 / 5 | ok |
| 4K | 8 | 3080.30 / 390.65 | 5 / 5 | ok |
| 4K | 16 | 4619.08 / 287.67 | 5 / 5 | ok |
| 4K | 32 | 7335.15 / 226.50 | 5 / 5 | ok |
| 32K | 1 | 586.71 / 617.06 | 5 / 5 | ok |
| 32K | 2 | 986.97 / 521.68 † | 4 / 5 | capacity_limited=True |
| 32K | 4 | 1700.13 / 434.08 | 5 / 5 | ok |
| 32K | 8 | 2532.48 / 319.32 † | 1 / 5 | capacity_limited=True |
| 32K | 16 | 3779.15 / 178.89 † | 1 / 5 | capacity_limited=True |
| 32K | 32 | 6329.81 / 164.26 | 5 / 5 | ok |
| 128K | 1 | 493.99 / 541.00 † | 4 / 5 | effective concurrency <95% of target |
| 128K | 2 | 768.67 / 425.49 † | 1 / 5 | capacity_limited=True, capacity_limited=True; underfilled=True, underfilled=True |
| 128K | 4 | 1062.61 / 265.56 † | 1 / 5 | capacity_limited=True; underfilled=True |
| 128K | 8 | 1831.71 / 166.70 † | 0 / 5 | capacity_limited=True; underfilled=True |
| 128K | 16 | 3303.25 / 148.42 | 5 / 5 | ok |
| 128K | 32 | 4290.58 / 79.20 | 5 / 5 | ok |
| 256K | 1 | 401.55 / 493.52 | 5 / 5 | ok |
| 256K | 2 | 529.70 / 333.04 † | 0 / 5 | capacity_limited=True; underfilled=True; effective concurrency <95% of target |
| 256K | 4 | 944.98 / 203.23 † | 0 / 5 | capacity_limited=True; underfilled=True, capacity_limited=True; underfilled=True; effective concurrency <95% of target |
| 256K | 8 | 1816.45 / 164.07 † | 0 / 5 | capacity_limited=True; underfilled=True |
| 256K | 16 | 2507.59 / 88.49 | 5 / 5 | ok |
| 256K | 32 | 3083.26 / 43.57 | 5 / 5 | ok |

## pro6000

[部署](sources/logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261207-gpu2-mtp3-nopc/deployment.md) · [样本](sources/logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261207-gpu2-mtp3-nopc/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 327.97 / 326.94 | 5 / 5 | ok |
| 0 | 2 | 614.70 / 305.24 | 5 / 5 | ok |
| 0 | 4 | 1030.26 / 261.11 | 5 / 5 | ok |
| 0 | 8 | 1603.39 / 202.59 † | 4 / 5 | num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target |
| 0 | 16 | 2420.39 / 153.87 | 5 / 5 | ok |
| 0 | 32 | 3459.94 / 111.21 | 5 / 5 | ok |
| 4K | 1 | 328.03 / 330.03 | 5 / 5 | ok |
| 4K | 2 | 602.49 / 304.84 † | 4 / 5 | underfilled=True |
| 4K | 4 | 1015.35 / 258.81 | 5 / 5 | ok |
| 4K | 8 | 1585.02 / 199.76 | 5 / 5 | ok |
| 4K | 16 | 2354.85 / 147.25 | 5 / 5 | ok |
| 4K | 32 | 3387.02 / 103.78 | 5 / 5 | ok |
| 32K | 1 | 305.11 / 322.94 | 5 / 5 | ok |
| 32K | 2 | 540.20 / 275.80 † | 4 / 5 | underfilled=True |
| 32K | 4 | 949.27 / 228.23 | 5 / 5 | ok |
| 32K | 8 | 1368.68 / 155.49 † | 4 / 5 | num_errors=8; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance |
| 32K | 16 | 1937.05 / 99.66 | 5 / 5 | ok |
| 32K | 32 | 2553.19 / 56.07 | 5 / 5 | ok |
| 128K | 1 | 289.44 / 290.57 | 5 / 5 | ok |
| 128K | 2 | 472.98 / 212.50 | 5 / 5 | ok |
| 128K | 4 | 702.53 / 129.93 | 5 / 5 | ok |
| 128K | 8 | 930.90 / 66.28 | 5 / 5 | ok |
| 128K | 16 | 1161.89 / 30.46 | 5 / 5 | ok |
| 128K | 32 | 1338.20 / 13.43 | 5 / 5 | ok |
| 256K | 1 | 256.71 / 257.29 † | 4 / 5 | effective concurrency <95% of target |
| 256K | 2 | 393.80 / 149.07 | 5 / 5 | ok |
| 256K | 4 | 540.02 / 72.67 | 5 / 5 | ok |
| 256K | 8 | 658.14 / 30.05 | 5 / 5 | ok |
| 256K | 16 | 760.08 / 12.16 | 5 / 5 | ok |
| 256K | 32 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |

## gb10

[部署](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/deployment.md) · [样本](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/full-20261206/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 105.49 / 106.94 | 5 / 5 | ok |
| 0 | 2 | 164.44 / 84.29 | 5 / 5 | ok |
| 0 | 4 | 243.77 / 62.38 | 5 / 5 | ok |
| 0 | 8 | 351.23 / 45.23 | 5 / 5 | ok |
| 0 | 16 | 490.51 / 32.06 | 5 / 5 | ok |
| 0 | 32 | 658.90 / 21.93 | 5 / 5 | ok |
| 4K | 1 | 99.47 / 100.70 | 5 / 5 | ok |
| 4K | 2 | 162.58 / 82.05 | 5 / 5 | ok |
| 4K | 4 | 229.71 / 58.06 | 5 / 5 | ok |
| 4K | 8 | 319.07 / 40.01 | 5 / 5 | ok |
| 4K | 16 | 400.06 / 24.28 | 5 / 5 | ok |
| 4K | 32 | 442.73 / 12.60 | 5 / 5 | ok |
| 32K | 1 | 65.70 / 66.01 | 5 / 5 | ok |
| 32K | 2 | 109.30 / 52.42 | 5 / 5 | ok |
| 32K | 4 | 138.67 / 30.42 | 5 / 5 | ok |
| 32K | 8 | 178.06 / 16.70 | 5 / 5 | ok |
| 32K | 16 | 153.56 / 6.21 | 5 / 5 | ok |
| 32K | 32 | 108.36 / 2.36 | 5 / 5 | ok |
| 128K | 1 | 31.62 / 32.18 | 5 / 5 | ok |
| 128K | 2 | 53.80 / 20.77 | 5 / 5 | ok |
| 128K | 4 | 58.14 / 8.39 | 5 / 5 | ok |
| 128K | 8 | 67.18 / 3.50 | 5 / 5 | ok |
| 128K | 16 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 128K | 32 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 256K | 1 | 18.10 / 18.52 | 5 / 5 | ok |
| 256K | 2 | 31.34 / 10.39 | 5 / 5 | ok |
| 256K | 4 | 34.52 / 3.76 | 5 / 5 | ok |
| 256K | 8 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 256K | 16 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 256K | 32 | — / — † | 0 / 5 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |

## gb10-peak

[部署](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207/deployment.md) · [样本](sources/logging/gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 102.71 / 106.08 | 3 / 3 | ok |
| 0 | 2 | 171.28 / 86.07 | 3 / 3 | ok |
| 0 | 4 | 246.70 / 62.96 | 3 / 3 | ok |
| 0 | 8 | 350.12 / 45.00 | 3 / 3 | ok |
| 0 | 16 | 493.76 / 32.27 | 3 / 3 | ok |
| 0 | 32 | 665.07 / 22.17 | 3 / 3 | ok |
| 0 | 48 | 763.47 / 17.10 | 3 / 3 | ok |
| 0 | 64 | 833.09 / 14.06 | 3 / 3 | ok |
| 0 | 96 | -4.00 / 0.00 † | 0 / 3 | num_errors=32; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target |
| 0 | 128 | -3.00 / 0.00 † | 0 / 3 | num_errors=128; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target, num_errors=64; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target |
| 32K | 1 | 62.24 / 63.95 | 3 / 3 | ok |
| 32K | 2 | 110.68 / 52.36 | 3 / 3 | ok |
| 32K | 4 | 138.09 / 30.47 | 3 / 3 | ok |
| 32K | 8 | 175.91 / 16.72 | 3 / 3 | ok |
| 32K | 16 | 153.83 / 6.21 | 3 / 3 | ok |
| 32K | 32 | 107.95 / 2.32 | 3 / 3 | ok |
| 32K | 48 | -4.00 / 0.00 † | 0 / 3 | num_errors=4; failure_reason=ReadTimeout; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance |
| 32K | 64 | — / — † | 0 / 3 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 32K | 96 | — / — † | 0 / 3 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |
| 32K | 128 | — / — † | 0 / 3 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |

## pro6000-peak

[部署](sources/logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207-gpu2-mtp3-nopc/deployment.md) · [样本](sources/logging/pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1/peak-20261207-gpu2-mtp3-nopc/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 325.51 / 324.19 | 3 / 3 | ok |
| 0 | 2 | 609.36 / 301.97 | 3 / 3 | ok |
| 0 | 4 | 1024.81 / 259.53 | 3 / 3 | ok |
| 0 | 8 | 1614.12 / 204.13 | 3 / 3 | ok |
| 0 | 16 | 2418.27 / 153.61 | 3 / 3 | ok |
| 0 | 32 | 3456.50 / 110.51 | 3 / 3 | ok |
| 0 | 48 | 4087.87 / 87.51 | 3 / 3 | ok |
| 0 | 64 | 4668.41 / 74.72 | 3 / 3 | ok |
| 0 | 96 | 5218.25 / 55.82 | 3 / 3 | ok |
| 0 | 128 | 5742.15 / 46.19 | 3 / 3 | ok |
| 32K | 1 | 304.95 / 322.87 | 3 / 3 | ok |
| 32K | 2 | 532.89 / 272.52 | 3 / 3 | ok |
| 32K | 4 | 931.73 / 224.99 | 3 / 3 | ok |
| 32K | 8 | 1364.32 / 154.94 | 3 / 3 | ok |
| 32K | 16 | 1941.77 / 99.94 | 3 / 3 | ok |
| 32K | 32 | 2565.32 / 56.27 | 3 / 3 | ok |
| 32K | 48 | 2855.99 / 37.67 | 3 / 3 | ok |
| 32K | 64 | 3107.10 / 28.34 | 3 / 3 | ok |
| 32K | 96 | -3.00 / 0.00 † | 0 / 3 | capacity_limited=True; underfilled=True; warmup_timed_out=True; effective concurrency <95% of target, num_errors=96; loop_detected=True; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency; effective concurrency <95% of target; observed input outside exact-target tolerance |
| 32K | 128 | — / — † | 0 / 3 | missing cell; missing/nonpositive aggregate_tps; missing/nonpositive per_user_tps; missing/nonpositive tpot_avg_ms; missing/nonpositive tpot_p50_ms; missing/nonpositive tpot_p90_ms; missing/nonpositive input_tokens; missing/nonpositive effective_concurrency |

TP2 和 TP8 两组旧版 JSON按原报告取通过检查的样本中位数，分母包含剔除的样本。

## TP2

[部署](sources/logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1/v10/deployment.md) · [样本](sources/logging/pro6000-deepseek-v4-flash-vllm-tp2-pp1/v10/README.md)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 182.12 / 181.97 | 6 / 6 | ok |
| 0 | 2 | 270.56 / 135.71 | 5 / 5 | ok |
| 0 | 4 | 396.12 / 100.46 | 5 / 5 | ok |
| 0 | 8 | 598.27 / 75.48 | 4 / 5 | ok |
| 8K | 1 | 191.44 / 203.70 | 2 / 2 | ok |
| 8K | 2 | 269.38 / 136.16 | 2 / 2 | ok |
| 8K | 4 | 408.44 / 106.65 | 2 / 2 | ok |
| 8K | 8 | 606.93 / 81.03 | 3 / 3 | ok |
| 32K | 1 | 184.46 / 187.11 | 2 / 2 | ok |
| 32K | 2 | 268.31 / 137.73 | 2 / 2 | ok |
| 32K | 4 | 402.19 / 103.03 | 2 / 2 | ok |
| 32K | 8 | 591.39 / 78.19 | 1 / 2 | ok |
| 128K | 1 | 172.41 / 174.91 | 2 / 2 | ok |
| 128K | 2 | 251.03 / 128.21 | 2 / 2 | ok |
| 128K | 4 | 370.87 / 101.54 | 2 / 2 | ok |
| 256K | 1 | 159.01 / 167.00 | 4 / 4 | ok |
| 256K | 4 | 344.77 / 88.67 | 2 / 3 | ok |
| 512K | 1 | 164.99 / 169.29 | 3 / 3 | ok |

## TP8

[部署](sources/logging/pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/evidence/oneshot-off/deployment.md) · [样本](sources/logging/pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1/reports/performance-oneshot-off-20261013.md)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 203.04 / 203.38 | 5 / 5 | ok |
| 0 | 2 | 343.04 / 170.19 | 5 / 5 | ok |
| 0 | 4 | 469.62 / 119.31 | 4 / 5 | ok |
| 0 | 8 | 644.93 / 81.78 | 5 / 5 | ok |
| 0 | 16 | 799.09 / 51.46 | 5 / 5 | ok |
| 0 | 32 | 1260.11 / 40.56 | 5 / 5 | ok |
| 4K | 1 | 197.73 / 199.39 | 5 / 5 | ok |
| 4K | 2 | 335.40 / 170.40 | 5 / 5 | ok |
| 4K | 4 | 465.42 / 116.84 | 4 / 5 | ok |
| 4K | 8 | 649.25 / 82.81 | 5 / 5 | ok |
| 4K | 16 | 804.27 / 51.63 | 5 / 5 | ok |
| 4K | 32 | 1253.94 / 40.17 | 5 / 5 | ok |
| 32K | 1 | 200.32 / 200.03 | 5 / 5 | ok |
| 32K | 2 | 339.84 / 169.05 | 5 / 5 | ok |
| 32K | 4 | 466.54 / 117.28 | 5 / 5 | ok |
| 32K | 8 | 643.01 / 81.59 | 5 / 5 | ok |
| 32K | 16 | 792.88 / 50.94 | 5 / 5 | ok |
| 32K | 32 | 1236.05 / 39.63 | 5 / 5 | ok |
| 119K | 1 | 201.41 / 200.14 | 5 / 5 | ok |
| 119K | 2 | 333.67 / 165.85 | 5 / 5 | ok |
| 119K | 4 | 459.30 / 116.05 | 5 / 5 | ok |
| 119K | 8 | 626.50 / 80.56 | 4 / 5 | ok |
| 119K | 16 | 764.41 / 49.27 | 5 / 5 | ok |
| 119K | 32 | 1187.20 / 38.41 | 5 / 5 | ok |

## TP6

[部署](sources/logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/peak-20261204/deployment.md) · [样本](sources/logging/pro6000-deepseek-v4.1-flash-vllm-tp6-pp1/peak-20261204/results/samples.csv)

| 输入 | 并发 | 整机 / 单路 | 有效轮 / 总轮 | 检查结果 |
|---|---:|---:|---:|---|
| 0 | 1 | 197.94 / 197.91 | 3 / 3 | ok |
| 0 | 2 | 288.84 / 142.61 | 3 / 3 | ok |
| 0 | 4 | 418.44 / 104.47 | 3 / 3 | ok |
| 0 | 8 | 590.80 / 74.20 | 3 / 3 | ok |
| 0 | 16 | 812.06 / 52.03 | 3 / 3 | ok |
| 0 | 32 | 1290.61 / 40.93 | 3 / 3 | ok |
| 0 | 48 | 1517.73 / 32.26 | 3 / 3 | ok |
| 0 | 64 | 1710.64 / 27.29 | 3 / 3 | ok |
| 0 | 96 | 1857.03 / 19.62 | 3 / 3 | ok |
| 0 | 128 | 1781.33 / 14.02 | 3 / 3 | ok |
