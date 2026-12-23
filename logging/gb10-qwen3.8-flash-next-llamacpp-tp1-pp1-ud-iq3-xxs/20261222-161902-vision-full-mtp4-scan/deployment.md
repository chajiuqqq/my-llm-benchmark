# Qwen3.8 Flash Next UD-IQ3_XXS F16 视觉MTP 验证

GB10 统一内存，显存读数 N/A，另记系统可用内存。退出码 rc 为 0 表示对话验证通过。

 - **start** 2026-12-22T16:19:02+08:00
 - **end** 2026-12-22T16:20:45+08:00
 - **host** spark-189a
 - **ip** 10.10.10.13
 - **driver** 580.196.07
 - **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
 - **name** qwen38-iq3-mtp4-scan
 - **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
 - **HF_HUB_OFFLINE** 1
 - **pid** 3788464
 - **ready_seconds** 82
 - **models_ok** yes
 - **rc** 0
 - **method** docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights
 - **gpu** 1 x NVIDIA GB10, single device, no NVLink
 - **parallel** single GPU TP1 PP1
 - **vision** True
 - **mtp** True
 - **draft_max** 4
 - **previous** 20261222-161718-vision-full-mtp1-scan
 - **ple** native model, lazy off
 - **memory_fraction** None
 - **kv** ['1.16.981.196 I llama_context: n_ctx                 = 8192', '1.17.008.104 I llama_kv_cache:      CUDA0 KV buffer size =   192.00 MiB', '1.17.008.123 I llama_kv_cache: size =  192.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   96.00 MiB, V (f16):   96.00 MiB', '1.17.022.433 I llama_memory_recurrent: size =  125.49 MiB (     1 cells,  48 layers,  1 seqs  4 rs_seq replay), R (f32):   11.25 MiB, S (f32):  113.69 MiB, P (f32):    0.55 MiB', '1.17.028.739 I llama_kv_cache:      CUDA0 KV buffer size =    48.00 MiB', '1.17.028.751 I llama_kv_cache: size =   48.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   48.00 MiB, V (f16):    0.00 MiB', '1.20.312.839 I llama_context: n_ctx                 = 8192', '1.20.313.839 I llama_kv_cache:      CUDA0 KV buffer size =    16.00 MiB', '1.20.313.845 I llama_kv_cache: size =   16.00 MiB (  8192 cells,   1 layers,  1/1 seqs), K (f16):    8.00 MiB, V (f16):    8.00 MiB', '1.20.313.856 I llama_memory_recurrent: size =    0.00 MiB (     1 cells,  48 layers,  1 seqs  0 rs_seq), R (f32):    0.00 MiB, S (f32):    0.00 MiB, P (f32):    0.00 MiB', '1.20.314.129 I llama_kv_cache:      CUDA0 KV buffer size =     4.00 MiB', '1.20.314.133 I llama_kv_cache: size =    4.00 MiB (  8192 cells,   1 layers,  1/1 seqs), K (f16):    4.00 MiB, V (f16):    0.00 MiB', '1.20.561.185 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 8192']
 - **maintenance** prior service stopped for MTP change, see maintenance.log
 - **cleanup** see gpu-memory.log, service retained after successful smoke

```
docker run -d --name qwen38-iq3-mtp4-scan --gpus all -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s -v /home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf:/mtp.gguf:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f --mmproj /mmproj.gguf -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 8192 -np 1 -b 512 -ub 256 -ctk f16 -ctv f16 --spec-type draft-mtp --spec-draft-model /mtp.gguf --spec-draft-ngl 999 --spec-draft-n-max 4 --reasoning off
```

详见 response.json 和 gpu-memory.log。
