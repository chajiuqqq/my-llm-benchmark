# Smoke + Quick 各一轮，C1，512 tokens

沿用原容器，启动与就绪采样见同一容器的部署记录。测试后继续运行。

- **start** 2026-12-22T16:31:20+08:00
- **end** 2026-12-22T16:32:33+08:00
- **host** spark-189a
- **ip** 10.10.10.13
- **driver** 580.196.07
- **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
- **name** qwen38-iq3-mtp2-256k-p24
- **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
- **HF_HUB_OFFLINE** 1
- **pid** 3808765
- **ready_seconds** 84
- **models_ok** True
- **rc** 0
- **method** docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights
- **gpu** 1 x NVIDIA GB10, single device, no NVLink
- **parallel** single GPU TP1 PP1
- **vision** True
- **slots** 24
- **unified_kv** True
- **n_ctx** 262144
- **mtp** True
- **draft_max** 2
- **previous** 20261222-162047-vision-full-mtp2-scan
- **ple** native model, lazy off
- **memory_fraction** None
- **kv** ['1.18.397.629 I llama_context: n_ctx                 = 262144', '1.18.903.952 I llama_kv_cache:      CUDA0 KV buffer size =  6144.00 MiB', '1.18.903.964 I llama_kv_cache: size = 6144.00 MiB (262144 cells,  12 layers, 24/1 seqs), K (f16): 3072.00 MiB, V (f16): 3072.00 MiB', '1.19.114.778 I llama_memory_recurrent: size = 2887.70 MiB (    24 cells,  48 layers, 24 seqs  2 rs_seq replay), R (f32):  202.50 MiB, S (f32): 2673.95 MiB, P (f32):   11.25 MiB', '1.19.217.160 I llama_kv_cache:      CUDA0 KV buffer size =  1536.00 MiB', '1.19.217.170 I llama_kv_cache: size = 1536.00 MiB (262144 cells,  12 layers, 24/1 seqs), K (f16): 1536.00 MiB, V (f16):    0.00 MiB', '1.22.568.927 I llama_context: n_ctx                 = 262144', '1.22.600.836 I llama_kv_cache:      CUDA0 KV buffer size =   512.00 MiB', '1.22.600.851 I llama_kv_cache: size =  512.00 MiB (262144 cells,   1 layers, 24/1 seqs), K (f16):  256.00 MiB, V (f16):  256.00 MiB', '1.22.600.871 I llama_memory_recurrent: size =    0.00 MiB (    24 cells,  48 layers, 24 seqs  0 rs_seq), R (f32):    0.00 MiB, S (f32):    0.00 MiB, P (f32):    0.00 MiB', '1.22.612.522 I llama_kv_cache:      CUDA0 KV buffer size =   128.00 MiB', '1.22.612.535 I llama_kv_cache: size =  128.00 MiB (262144 cells,   1 layers, 24/1 seqs), K (f16):  128.00 MiB, V (f16):    0.00 MiB', '1.22.876.979 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 262144', '1.22.876.987 I slot   load_model: id  1 | task -1 | new slot, n_ctx = 262144', '1.22.876.988 I slot   load_model: id  2 | task -1 | new slot, n_ctx = 262144', '1.22.876.988 I slot   load_model: id  3 | task -1 | new slot, n_ctx = 262144', '1.22.876.988 I slot   load_model: id  4 | task -1 | new slot, n_ctx = 262144', '1.22.876.989 I slot   load_model: id  5 | task -1 | new slot, n_ctx = 262144', '1.22.876.989 I slot   load_model: id  6 | task -1 | new slot, n_ctx = 262144', '1.22.876.990 I slot   load_model: id  7 | task -1 | new slot, n_ctx = 262144', '1.22.876.990 I slot   load_model: id  8 | task -1 | new slot, n_ctx = 262144', '1.22.876.990 I slot   load_model: id  9 | task -1 | new slot, n_ctx = 262144', '1.22.876.991 I slot   load_model: id 10 | task -1 | new slot, n_ctx = 262144', '1.22.876.991 I slot   load_model: id 11 | task -1 | new slot, n_ctx = 262144', '1.22.876.992 I slot   load_model: id 12 | task -1 | new slot, n_ctx = 262144', '1.22.876.992 I slot   load_model: id 13 | task -1 | new slot, n_ctx = 262144', '1.22.876.992 I slot   load_model: id 14 | task -1 | new slot, n_ctx = 262144', '1.22.876.993 I slot   load_model: id 15 | task -1 | new slot, n_ctx = 262144', '1.22.876.993 I slot   load_model: id 16 | task -1 | new slot, n_ctx = 262144', '1.22.876.994 I slot   load_model: id 17 | task -1 | new slot, n_ctx = 262144', '1.22.876.994 I slot   load_model: id 18 | task -1 | new slot, n_ctx = 262144', '1.22.876.994 I slot   load_model: id 19 | task -1 | new slot, n_ctx = 262144', '1.22.876.995 I slot   load_model: id 20 | task -1 | new slot, n_ctx = 262144', '1.22.876.995 I slot   load_model: id 21 | task -1 | new slot, n_ctx = 262144', '1.22.876.996 I slot   load_model: id 22 | task -1 | new slot, n_ctx = 262144', '1.22.876.996 I slot   load_model: id 23 | task -1 | new slot, n_ctx = 262144']
- **maintenance** Same running container. No eviction, restart or restoration.
- **cleanup** Service retained. Original startup samples in startup record.
- **startup_record** 20261222-162951-vision-full-mtp2-256k-p24
- **cid** 0bdbf0940c2b87116354c216bf7a72291315d822f48d566bc749de6718af07d3
- **smoke_rc** 0
- **quick_rc** 0
- **modes** ['smoke', 'quick']
- **rounds** 1

```
docker run -d --name qwen38-iq3-mtp2-256k-p24 --gpus all -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s -v /home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf:/mtp.gguf:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f --mmproj /mmproj.gguf -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 262144 -np 24 --kv-unified --metrics -b 512 -ub 256 -ctk f16 -ctv f16 --spec-type draft-mtp --spec-draft-model /mtp.gguf --spec-draft-ngl 999 --spec-draft-n-max 2 --reasoning off
```
