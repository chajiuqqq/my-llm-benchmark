"""Homepage entries and their source references within the deployment archive."""
PRO6000 = 'ds4-flash-0731'
ORIGINAL = 'ds41-flash-pro5000-tp8'
NVFP4 = 'ds41-flash-nvfp4-pro5000-tp8'
UNCENSORED = 'ds41-flash-tp8'
VISION1 = 'ds4-vision-gpu45'
VISION2 = 'ds4-vision-gpu01'
GB10 = 'qwen36-gb10'

# Map archive names to the original deployment directories during import.
DEPLOYMENTS = {
    PRO6000: 'ds4-flash-10.10.80.30-48000',
    ORIGINAL: ORIGINAL,
    NVFP4: NVFP4,
    UNCENSORED: UNCENSORED,
    VISION1: 'ds4-vision-tp2-45-48010',
    VISION2: 'ds4-vision-tp2-01-48000',
    GB10: 'qwen36-35b-a3b-gb10-192.168.39.82-8000',
    'benchmark': 'benchmark',
}

# Values reflect the named run, in aggregate output tok/s.
# Two values in one tuple are individual rounds, not an uncertainty interval.
REPORTS = [
    dict(id='pro6000-tp2', family='pro6000', tp=2, hardware='2 × RTX PRO 6000',
         model='DeepSeek-V4-Flash-0731', variant='v10 · B12X 默认档', date='2026-10-11',
         topology='GPU 0/1 · 同 NUMA', kv=1145270,
         note='短提示有效窗口中位数，C1/C2/C4/C8 分别有 6/5/5/4 个样本。另验证了 999,975-token 实际输入。',
         values={1: 182.1, 2: 270.6, 4: 396.1, 8: 598.3},
         docs=[f'{PRO6000}/v10/reports/performance-20261011-tp2-u965.md', f'{PRO6000}/v10/README.md',
               f'{PRO6000}/README.md', f'{PRO6000}/comparisons/tp2-vs-tp3.md'],
         configs=[f'{PRO6000}/v10/config.json'], images=['tp234-html', 'tp23', 'community']),
    dict(id='pro5000-original', family='pro5000', tp=8, hardware='8 × RTX PRO 5000',
         model='DeepSeek-V4.1-Flash', variant='原始权重 · v6 · oneshot off', date='2026-10-13',
         topology='TP8 / DCP1 · 双路跨 UPI', kv=5244362,
         note='短提示五轮中位数，约 91 个输入 tokens。原始报告另含独立的 oneshot 受控 A/B。',
         values={1: 185.36, 2: 330.68, 4: 464.36, 8: 631.67, 16: 784.49, 32: 1252.36},
         docs=[f'{ORIGINAL}/README.md', f'{ORIGINAL}/performance-oneshot-off-tp8-20261013.md',
               f'{ORIGINAL}/performance-oneshot-ab-20261013.md'],
         configs=[f'{ORIGINAL}/compose.yaml'], images=['three-way', 'tp8-overview', 'tp8-dual']),
    dict(id='gb10', family='gb10', tp=1, hardware='1 × NVIDIA GB10',
         model='Qwen3.6-35B-A3B', variant='NVFP4-Fast · MTP2 · seq16', date='2026-11-18',
         topology='TP1 · 128 GB 统一内存', kv=3932160,
         note='77-token 短提示单轮。报告同时记录了 248,180-token 实际输入的 Decode 与独立冷 Prefill。',
         values={1: 72.43, 2: 116.02, 4: 181.79, 8: 302.36},
         docs=[f'{GB10}/REPORT.md', f'{GB10}/results/run-20261118-seq16/summary.md'], configs=[], images=['gb10']),
    dict(id='pro6000-tp3', family='pro6000', tp=3, hardware='3 × RTX PRO 6000',
         model='DeepSeek-V4-Flash-0731', variant='v1 · 旧 r27 基线', date='2026-10-10',
         topology='GPU 0/1/2 · PYNCCL 回退', kv=1658649,
         note='短提示单轮。原档 C32 有效并发约 16，详情中保留原始记录及容量受限标记。',
         values={1: 172.1, 2: 228.0, 4: 429.1, 8: 619.4, 16: 890.9},
         docs=[f'{PRO6000}/v1/reports/performance-20261010.md', f'{PRO6000}/v1/README.md',
               f'{PRO6000}/comparisons/tp2-vs-tp3.md'],
         configs=[f'{PRO6000}/v1/config.json'], images=['tp3', 'tp23', 'tp234-html']),
    dict(id='pro6000-tp4', family='pro6000', tp=4, hardware='4 × RTX PRO 6000',
         model='DeepSeek-V4-Flash-0731', variant='v4/v5/v7 · B12X 与 PYNCCL', date='2026-10-11',
         topology='GPU 0/1/2/3 或 3/4/5/6 · 跨 NUMA／同 NUMA', kv=7372544,
         note='摘要取 v5 PYNCCL 单轮，C4 未测。报告含跨 NUMA B12X（v4）和同 NUMA B12X（v7），以及启动失败记录。',
         values={1: 211.4, 2: 321.0, 4: None, 8: 684.7},
         docs=[f'{PRO6000}/reports/tp-sweep.md', f'{PRO6000}/v5/README.md',
               f'{PRO6000}/v7/README.md', f'{PRO6000}/README.md'],
         configs=[f'{PRO6000}/v{v}/config.json' for v in (4, 5, 6, 7)], images=['tp234-html', 'tp234-poster']),
    dict(id='pro5000-nvfp4', family='pro5000', tp=8, hardware='8 × RTX PRO 5000',
         model='DeepSeek-V4.1-Flash', variant='NVFP4 · oneshot off', date='2026-10-13',
         topology='TP8 / DCP1 · 双路跨 UPI', kv=7450435,
         note='短提示五轮中位数。C4 汇总含一个容量受限窗口，按共享 runner 的严格规则该格无效。',
         values={1: 203.04, 2: 343.04, 4: 471.90, 8: 644.93, 16: 799.09, 32: 1260.11},
         flagged=[4], docs=[f'{NVFP4}/README.md', f'{NVFP4}/reports/performance-oneshot-off-20261013.md',
                           f'{NVFP4}/reports/performance-context-20261013.md'],
         configs=[f'{NVFP4}/compose.yaml'], images=['three-way', 'original-nvfp4']),
    dict(id='pro5000-1017', family='pro5000', tp=8, hardware='8 × RTX PRO 5000',
         model='DeepSeek-V4.1-Flash-1017', variant='UNCENSORED-FP8 · 128K / 32 槽', date='2026-11-11',
         topology='TP8 / DCP1 / PP1 · 双路跨 UPI', kv=5218026,
         note='固定 128 输入 / 512 输出，保留两轮读数。另有 1M / 8 槽配置的启动及短请求验证。',
         values={1: (164.1, 166.4), 8: (398.8, 425.4), 32: (827.6, 858.2)},
         docs=[f'{UNCENSORED}/REPORT.md', f'{UNCENSORED}/README.md'],
         configs=[f'{UNCENSORED}/compose.yaml'], images=[]),
    dict(id='vision-numa0', family='pro6000', tp=2, hardware='2 × RTX PRO 6000',
         model='DeepSeek-V4-Flash-Vision-Exp', variant='v2 · 8 槽 · 输出上限 16,384', date='2026-11-03',
         topology='GPU 0/1 · NUMA0', kv=1104453,
         note='单轮快测，短提示约 144 tokens。128K C8 因 KV 预算跳过，详见完整矩阵。',
         values={1: 164.7, 2: 269.2, 4: 369.0, 8: 549.5},
         docs=[f'{VISION2}/README.md', f'{VISION2}/results/quick-20261103/summary.md'],
         configs=[f'{VISION2}/config.json'], images=[]),
    dict(id='vision-gpu45', family='pro6000', tp=2, hardware='2 × RTX PRO 6000',
         model='DeepSeek-V4-Flash-Vision-Exp', variant='v1 · 4 槽 · GPU4 有同卡负载', date='2026-11-03',
         topology='GPU 4/5 · NUMA1', kv=814460,
         note='单轮快测。C4 是本配置的调度上限，C8 未测。',
         values={1: 175.2, 2: 266.1, 4: 323.3},
         docs=[f'{VISION1}/README.md', f'{VISION1}/results/quick-20261103/summary.md'],
         configs=[f'{VISION1}/config.json'], images=[]),
]

# Gallery includes accepted variants with different content, not resolution duplicates.
IMAGES = {
    'tp234-html': ('RTX PRO 6000 · TP2 / TP3 / TP4', f'{PRO6000}/comparisons/cards/tp2-vs-tp3-vs-tp4-html.png', '历史批次与不同通信路径'),
    'tp234-poster': ('RTX PRO 6000 · 三种拓扑海报', f'{PRO6000}/comparisons/cards/tp2-vs-tp3-vs-tp4-b12x-rtx-pro-6000.png', '原始对比图'),
    'tp23': ('TP2 与 TP3 · v3 修正版', f'{PRO6000}/comparisons/cards/tp2-vs-tp3-v3.png', '不同镜像与采样轮数'),
    'tp3': ('RTX PRO 6000 · TP3 基线', f'{PRO6000}/v1/cards/performance-card-tp3-pro6000.png', '旧 r27 归档'),
    'community': ('TP2 与社区参考配置', f'{PRO6000}/comparisons/cards/tp2-vs-community-tp2.png', '含社区数据'),
    'three-way': ('RTX PRO 5000 · 三组 oneshot 对照', f'{ORIGINAL}/cards/oneshot-three-way/three-way-comparison.png', '原始权重与 NVFP4'),
    'tp8-overview': ('RTX PRO 5000 · TP8 调优概览', f'{ORIGINAL}/cards/chart-overview-portrait/ds41-tp8-chart-overview.png', '原始权重的历史调参'),
    'tp8-dual': ('RTX PRO 5000 · TP8 双轴图', f'{ORIGINAL}/cards/chart-overview-portrait/ds41-tp8-chart-overview-dual-axis.png', '历史调参的双轴版'),
    'original-nvfp4': ('DeepSeek V4.1 · 原始权重与 NVFP4', f'{NVFP4}/archive/original-comparison/original-vs-nvfp4.png', '早期配置归档'),
    'gb10': ('GB10 · Qwen3.6-35B-A3B', f'{GB10}/cards/qwen36-35b-a3b-gb10-performance-card.png', '吞吐、上下文、遥测'),
    'kv': ('模型权重与 KV 容量', 'cards/model-weight-kv-size-comparison.png', '容量参考'),
}
