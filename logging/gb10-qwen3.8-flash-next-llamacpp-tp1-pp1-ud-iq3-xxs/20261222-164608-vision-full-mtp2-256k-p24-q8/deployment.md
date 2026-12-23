# Qwen3.8 Flash Next UD-IQ3_XXS F16 视觉 MTP 2 256K 24 槽 Q8_0 KV 验证

GB10 统一内存，显存读数 N/A，另记系统可用内存。退出码 rc 为 0 表示对话验证通过。

 - **start** 2026-12-22T16:46:08+08:00
 - **end** 2026-12-22T16:47:37+08:00
 - **host** spark-189a
 - **ip** 10.10.10.13
 - **driver** 580.196.07
 - **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
 - **name** qwen38-iq3-mtp2-256k-p24-q8
 - **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
 - **HF_HUB_OFFLINE** 1
 - **pid** 3832311
 - **ready_seconds** 84
 - **models_ok** yes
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
 - **previous** 20261222-162951-vision-full-mtp2-256k-p24
 - **ple** native model, lazy off
 - **requested_kv** q8_0
 - **memory_fraction** None
 - **kv** ['1.16.715.357 I llama_context: n_ctx                 = 262144', '1.16.985.809 I llama_kv_cache:      CUDA0 KV buffer size =  3264.00 MiB', '1.16.985.821 I llama_kv_cache: size = 3264.00 MiB (262144 cells,  12 layers, 24/1 seqs), K (q8_0): 1632.00 MiB, V (q8_0): 1632.00 MiB', '1.17.180.819 I llama_memory_recurrent: size = 2887.70 MiB (    24 cells,  48 layers, 24 seqs  2 rs_seq replay), R (f32):  202.50 MiB, S (f32): 2673.95 MiB, P (f32):   11.25 MiB', '1.17.236.014 I llama_kv_cache:      CUDA0 KV buffer size =   816.00 MiB', '1.17.236.021 I llama_kv_cache: size =  816.00 MiB (262144 cells,  12 layers, 24/1 seqs), K (q8_0):  816.00 MiB, V (q8_0):    0.00 MiB', '1.22.856.929 I llama_context: n_ctx                 = 262144', '1.22.893.791 I llama_kv_cache:      CUDA0 KV buffer size =   272.00 MiB', '1.22.893.805 I llama_kv_cache: size =  272.00 MiB (262144 cells,   1 layers, 24/1 seqs), K (q8_0):  136.00 MiB, V (q8_0):  136.00 MiB', '1.22.894.211 I llama_memory_recurrent: size =    0.00 MiB (    24 cells,  48 layers, 24 seqs  0 rs_seq), R (f32):    0.00 MiB, S (f32):    0.00 MiB, P (f32):    0.00 MiB', '1.22.900.382 I llama_kv_cache:      CUDA0 KV buffer size =    68.00 MiB', '1.22.900.396 I llama_kv_cache: size =   68.00 MiB (262144 cells,   1 layers, 24/1 seqs), K (q8_0):   68.00 MiB, V (q8_0):    0.00 MiB', '1.23.195.561 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 262144', '1.23.195.569 I slot   load_model: id  1 | task -1 | new slot, n_ctx = 262144', '1.23.195.569 I slot   load_model: id  2 | task -1 | new slot, n_ctx = 262144', '1.23.195.570 I slot   load_model: id  3 | task -1 | new slot, n_ctx = 262144', '1.23.195.570 I slot   load_model: id  4 | task -1 | new slot, n_ctx = 262144', '1.23.195.570 I slot   load_model: id  5 | task -1 | new slot, n_ctx = 262144', '1.23.195.571 I slot   load_model: id  6 | task -1 | new slot, n_ctx = 262144', '1.23.195.571 I slot   load_model: id  7 | task -1 | new slot, n_ctx = 262144', '1.23.195.571 I slot   load_model: id  8 | task -1 | new slot, n_ctx = 262144', '1.23.195.572 I slot   load_model: id  9 | task -1 | new slot, n_ctx = 262144', '1.23.195.572 I slot   load_model: id 10 | task -1 | new slot, n_ctx = 262144', '1.23.195.573 I slot   load_model: id 11 | task -1 | new slot, n_ctx = 262144', '1.23.195.573 I slot   load_model: id 12 | task -1 | new slot, n_ctx = 262144', '1.23.195.574 I slot   load_model: id 13 | task -1 | new slot, n_ctx = 262144', '1.23.195.574 I slot   load_model: id 14 | task -1 | new slot, n_ctx = 262144', '1.23.195.574 I slot   load_model: id 15 | task -1 | new slot, n_ctx = 262144', '1.23.195.575 I slot   load_model: id 16 | task -1 | new slot, n_ctx = 262144', '1.23.195.575 I slot   load_model: id 17 | task -1 | new slot, n_ctx = 262144', '1.23.195.576 I slot   load_model: id 18 | task -1 | new slot, n_ctx = 262144', '1.23.195.576 I slot   load_model: id 19 | task -1 | new slot, n_ctx = 262144', '1.23.195.576 I slot   load_model: id 20 | task -1 | new slot, n_ctx = 262144', '1.23.195.577 I slot   load_model: id 21 | task -1 | new slot, n_ctx = 262144', '1.23.195.577 I slot   load_model: id 22 | task -1 | new slot, n_ctx = 262144', '1.23.195.578 I slot   load_model: id 23 | task -1 | new slot, n_ctx = 262144']
 - **maintenance** prior FP16 KV service stopped for Q8_0 KV, see maintenance.log
 - **cleanup** see gpu-memory.log, service retained after successful smoke

```
docker run -d --name qwen38-iq3-mtp2-256k-p24-q8 --gpus all -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s -v /home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/MTP/mtp-Qwen3.8-Flash-Next-Q4_K_M.gguf:/mtp.gguf:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f --mmproj /mmproj.gguf -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 262144 -np 24 --kv-unified --metrics -b 512 -ub 256 -ctk q8_0 -ctv q8_0 -ctkd q8_0 -ctvd q8_0 --spec-type draft-mtp --spec-draft-model /mtp.gguf --spec-draft-ngl 999 --spec-draft-n-max 2 --reasoning off
```

详见 response.json 和 gpu-memory.log。
