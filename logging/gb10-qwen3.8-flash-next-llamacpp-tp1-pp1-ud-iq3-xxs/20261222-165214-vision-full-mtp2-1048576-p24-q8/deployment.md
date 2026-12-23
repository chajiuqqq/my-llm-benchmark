# Qwen3.8 Flash Next UD-IQ3_XXS F16 视觉 MTP 2 共享 KV 扩容 24 槽 Q8_0 KV 验证

GB10 统一内存，显存读数 N/A，另记系统可用内存。退出码 rc 为 0 表示对话验证通过。

 - **start** 2026-12-22T16:52:14+08:00
 - **end** 2026-12-22T16:54:05+08:00
 - **host** spark-189a
 - **ip** 10.10.10.13
 - **driver** 580.196.07
 - **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
 - **name** qwen38-iq3-mtp2-1048576-p24-q8
 - **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
 - **HF_HUB_OFFLINE** 1
 - **pid** 3843835
 - **ready_seconds** 84
 - **models_ok** yes
 - **rc** 0
 - **method** docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights
 - **gpu** 1 x NVIDIA GB10, single device, no NVLink
 - **parallel** single GPU TP1 PP1
 - **vision** True
 - **slots** 24
 - **unified_kv** True
 - **n_ctx** 1048576
 - **per_slot_limit** 262144
 - **mtp** True
 - **draft_max** 2
 - **previous** 20261222-164608-vision-full-mtp2-256k-p24-q8
 - **ple** native model, lazy off
 - **requested_kv** q8_0
 - **memory_fraction** None
 - **kv** ['1.17.439.450 I llama_context: n_ctx                 = 1048576', '1.18.330.803 I llama_kv_cache:      CUDA0 KV buffer size = 13056.00 MiB', '1.18.330.815 I llama_kv_cache: size = 13056.00 MiB (1048576 cells,  12 layers, 24/1 seqs), K (q8_0): 6528.00 MiB, V (q8_0): 6528.00 MiB', '1.18.501.937 I llama_memory_recurrent: size = 2887.70 MiB (    24 cells,  48 layers, 24 seqs  2 rs_seq replay), R (f32):  202.50 MiB, S (f32): 2673.95 MiB, P (f32):   11.25 MiB', '1.18.696.762 I llama_kv_cache:      CUDA0 KV buffer size =  3264.00 MiB', '1.18.696.773 I llama_kv_cache: size = 3264.00 MiB (1048576 cells,  12 layers, 24/1 seqs), K (q8_0): 3264.00 MiB, V (q8_0):    0.00 MiB', '1.22.456.340 I llama_context: n_ctx                 = 1048576', '1.22.593.725 I llama_kv_cache:      CUDA0 KV buffer size =  1088.00 MiB', '1.22.593.734 I llama_kv_cache: size = 1088.00 MiB (1048576 cells,   1 layers, 24/1 seqs), K (q8_0):  544.00 MiB, V (q8_0):  544.00 MiB', '1.22.594.051 I llama_memory_recurrent: size =    0.00 MiB (    24 cells,  48 layers, 24 seqs  0 rs_seq), R (f32):    0.00 MiB, S (f32):    0.00 MiB, P (f32):    0.00 MiB', '1.22.623.978 I llama_kv_cache:      CUDA0 KV buffer size =   272.00 MiB', '1.22.623.984 I llama_kv_cache: size =  272.00 MiB (1048576 cells,   1 layers, 24/1 seqs), K (q8_0):  272.00 MiB, V (q8_0):    0.00 MiB', '1.22.957.513 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 262144', '1.22.957.521 I slot   load_model: id  1 | task -1 | new slot, n_ctx = 262144', '1.22.957.521 I slot   load_model: id  2 | task -1 | new slot, n_ctx = 262144', '1.22.957.522 I slot   load_model: id  3 | task -1 | new slot, n_ctx = 262144', '1.22.957.522 I slot   load_model: id  4 | task -1 | new slot, n_ctx = 262144', '1.22.957.523 I slot   load_model: id  5 | task -1 | new slot, n_ctx = 262144', '1.22.957.523 I slot   load_model: id  6 | task -1 | new slot, n_ctx = 262144', '1.22.957.524 I slot   load_model: id  7 | task -1 | new slot, n_ctx = 262144', '1.22.957.524 I slot   load_model: id  8 | task -1 | new slot, n_ctx = 262144', '1.22.957.524 I slot   load_model: id  9 | task -1 | new slot, n_ctx = 262144', '1.22.957.525 I slot   load_model: id 10 | task -1 | new slot, n_ctx = 262144', '1.22.957.525 I slot   load_model: id 11 | task -1 | new slot, n_ctx = 262144', '1.22.957.526 I slot   load_model: id 12 | task -1 | new slot, n_ctx = 262144', '1.22.957.526 I slot   load_model: id 13 | task -1 | new slot, n_ctx = 262144', '1.22.957.527 I slot   load_model: id 14 | task -1 | new slot, n_ctx = 262144', '1.22.957.527 I slot   load_model: id 15 | task -1 | new slot, n_ctx = 262144', '1.22.957.528 I slot   load_model: id 16 | task -1 | new slot, n_ctx = 262144', '1.22.957.528 I slot   load_model: id 17 | task -1 | new slot, n_ctx = 262144', '1.22.957.528 I slot   load_model: id 18 | task -1 | new slot, n_ctx = 262144', '1.22.957.529 I slot   load_model: id 19 | task -1 | new slot, n_ctx = 262144', '1.22.957.529 I slot   load_model: id 20 | task -1 | new slot, n_ctx = 262144', '1.22.957.530 I slot   load_model: id 21 | task -1 | new slot, n_ctx = 262144', '1.22.957.530 I slot   load_model: id 22 | task -1 | new slot, n_ctx = 262144', '1.22.957.530 I slot   load_model: id 23 | task -1 | new slot, n_ctx = 262144']
 - **maintenance** prior service stopped to resize shared KV, see maintenance.log
 - **cleanup** see gpu-memory.log, service retained after successful smoke

```
docker run -d --name qwen38-iq3-mtp2-1048576-p24-q8 --gpus all -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s -v /home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf:/mtp.gguf:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f --mmproj /mmproj.gguf -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 1048576 -np 24 --kv-unified --kv-unified-per-slot 262144 --cache-ram 0 --ctx-checkpoints 0 --metrics -b 512 -ub 256 -ctk q8_0 -ctv q8_0 -ctkd q8_0 -ctvd q8_0 --spec-type draft-mtp --spec-draft-model /mtp.gguf --spec-draft-ngl 999 --spec-draft-n-max 2 --reasoning off
```

详见 response.json 和 gpu-memory.log。
