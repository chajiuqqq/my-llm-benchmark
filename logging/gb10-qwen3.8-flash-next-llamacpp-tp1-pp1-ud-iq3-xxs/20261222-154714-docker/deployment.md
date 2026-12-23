# Qwen3.8 Flash Next UD-IQ3_XXS 无 MTP 冒烟

GB10 统一内存，显存读数 N/A，另记系统可用内存。退出码 rc 为 0 表示对话验证通过。

 - **start** 2026-12-22T15:47:14+08:00
 - **end** 2026-12-22T15:50:02+08:00
 - **host** spark-189a
 - **ip** 10.10.10.13
 - **driver** 580.196.07
 - **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
 - **name** qwen38-iq3-nomtp
 - **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
 - **HF_HUB_OFFLINE** 1
 - **pid** 3715503
 - **ready_seconds** 130
 - **models_ok** yes
 - **rc** 0
 - **method** docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights
 - **gpu** 1 x NVIDIA GB10, single device, no NVLink
 - **parallel** single GPU TP1 PP1
 - **mtp** False
 - **ple** native model, lazy off
 - **memory_fraction** None
 - **kv** ['1.17.719.689 I llama_context: n_ctx                 = 8192', '1.17.729.208 I llama_kv_cache:      CUDA0 KV buffer size =   192.00 MiB', '1.17.729.219 I llama_kv_cache: size =  192.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   96.00 MiB, V (f16):   96.00 MiB', '1.17.734.062 I llama_memory_recurrent: size =  112.57 MiB (     1 cells,  48 layers,  1 seqs  0 rs_seq), R (f32):    4.22 MiB, S (f32):  108.00 MiB, P (f32):    0.35 MiB', '1.17.737.013 I llama_kv_cache:      CUDA0 KV buffer size =    48.00 MiB', '1.17.737.017 I llama_kv_cache: size =   48.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   48.00 MiB, V (f16):    0.00 MiB', '2.08.468.244 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 8192']
 - **maintenance** native llama-server replaced by Docker on same port; no other workload stopped
 - **cleanup** see gpu-memory.log, service retained after successful smoke

```
docker run -d --name qwen38-iq3-nomtp --gpus all -p 127.0.0.1:18080:18080 -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 18080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 8192 -np 1 -b 512 -ub 256 -ctk f16 -ctv f16 --spec-type none --reasoning off
```

详见 response.json 和 gpu-memory.log。
