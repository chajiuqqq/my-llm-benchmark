# Qwen3.8 Flash Next · GB10 · baseline

复用当前容器，启动前及就绪采样见同一 CID 的原始部署记录。本轮测试后保留服务。128K 输入加 512 输出在 C8 超过 1M KV 预算，最高测 C4。

- start = `2026-12-22T17:11:44+08:00`
- end = `2026-12-22T17:13:19+08:00`
- host = `spark-189a`
- ip = `10.10.10.13`
- driver = `580.196.07`
- commit = `version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64`
- name = `qwen38-iq3-mtp2-1048576-p24-q8`
- image = `ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f`
- HF_HUB_OFFLINE = `1`
- pid = `3843835`
- ready_seconds = `84`
- models_ok = `True`
- rc = `1`
- method = `docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights`
- gpu = `1 x NVIDIA GB10, single device, no NVLink`
- argv = `['docker', 'run', '-d', '--name', 'qwen38-iq3-mtp2-1048576-p24-q8', '--gpus', 'all', '-p', '127.0.0.1:18080:8080', '--health-start-period=5m', '--health-interval=10s', '-v', '/home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache', '-e', 'HF_HUB_OFFLINE=1', '-v', '/home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro', '-v', '/home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro', '-v', '/home/devv/models/Qwen3.8-Flash-Next-GGUF/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf:/mtp.gguf:ro', 'ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f', '--mmproj', '/mmproj.gguf', '-lv', '4', '-m', '/models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf', '-a', 'qwen38-flash-next-iq3', '--host', '0.0.0.0', '--port', '8080', '-ngl', '999', '--split-mode', 'none', '--fit', 'off', '--load-mode', 'none', '--lazy-mode', 'off', '-c', '1048576', '-np', '24', '--kv-unified', '--kv-unified-per-slot', '262144', '--cache-ram', '0', '--ctx-checkpoints', '0', '--metrics', '-b', '512', '-ub', '256', '-ctk', 'q8_0', '-ctv', 'q8_0', '-ctkd', 'q8_0', '-ctvd', 'q8_0', '--spec-type', 'draft-mtp', '--spec-draft-model', '/mtp.gguf', '--spec-draft-ngl', '999', '--spec-draft-n-max', '2', '--reasoning', 'off']`
- parallel = `single GPU TP1 PP1`
- vision = `True`
- slots = `24`
- unified_kv = `True`
- n_ctx = `1048576`
- per_slot_limit = `262144`
- mtp = `True`
- draft_max = `2`
- previous = `20261222-164608-vision-full-mtp2-256k-p24-q8`
- ple = `native model, lazy off`
- requested_kv = `q8_0`
- memory_fraction = `None`
- maintenance = `Existing running container. No eviction, restart or restoration.`
- cleanup = `Service retained. Pre-launch and readiness samples in original startup record for this CID.`
- cid = `4ad464498863c1628197d8d7ae339242df70cb8f6c8eb536e00b57f173d2c670`
- startup_record = `20261222-165214-vision-full-mtp2-1048576-p24-q8`
- modes = `['baseline']`
- rounds = `3`
- max_tokens = `512`
- duration_seconds = `30`
- warmup_seconds = `15`
- concurrency = `{'0,4k,32k': [1, 2, 4, 8, 16, 24], '128k': [1, 2, 4]}`
- result_manifests = `['round2-128k/manifest.json', 'round3-128k/manifest.json', 'results/manifest.json', 'round1-128k/manifest.json', 'round2-32k/manifest.json', 'round3-32k/manifest.json', 'round1-32k/manifest.json']`
- stream_probe_ok = `True`

原始采样见 gpu-memory.log，启动日志及 KV 分配见 server.log。
