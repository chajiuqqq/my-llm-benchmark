# Smoke + Quick 各一轮，C1，512 tokens

沿用原容器，启动与就绪采样见同一容器的部署记录。测试后继续运行。

- **start** 2026-12-22T16:02:43+08:00
- **end** 2026-12-22T16:04:28+08:00
- **host** spark-189a
- **ip** 10.10.10.13
- **driver** 580.196.07
- **commit** version: 1.2.0-dev (build 13597, commit cbaade73f)
built with GNU 14.2.0 for Linux aarch64
- **name** qwen38-iq3-nomtp
- **image** ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f
- **HF_HUB_OFFLINE** 1
- **pid** 3746963
- **ready_seconds** 76
- **models_ok** True
- **rc** 1
- **method** docker run, official ghcr.io/ggml-org/llama.cpp:server-cuda, read-only weights
- **gpu** 1 x NVIDIA GB10, single device, no NVLink
- **parallel** single GPU TP1 PP1
- **vision** True
- **mtp** False
- **ple** native model, lazy off
- **memory_fraction** None
- **kv** ['1.14.653.513 I llama_context: n_ctx                 = 8192', '1.14.671.073 I llama_kv_cache:      CUDA0 KV buffer size =   192.00 MiB', '1.14.671.122 I llama_kv_cache: size =  192.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   96.00 MiB, V (f16):   96.00 MiB', '1.14.680.286 I llama_memory_recurrent: size =  112.57 MiB (     1 cells,  48 layers,  1 seqs  0 rs_seq), R (f32):    4.22 MiB, S (f32):  108.00 MiB, P (f32):    0.35 MiB', '1.14.690.648 I llama_kv_cache:      CUDA0 KV buffer size =    48.00 MiB', '1.14.690.661 I llama_kv_cache: size =   48.00 MiB (  8192 cells,  12 layers,  1/1 seqs), K (f16):   48.00 MiB, V (f16):    0.00 MiB', '1.16.187.822 I slot   load_model: id  0 | task -1 | new slot, n_ctx = 8192']
- **maintenance** Same running container. No eviction, restart or restoration.
- **cleanup** Service retained. Original startup samples in startup record.
- **startup_record** 20261222-160111-vision
- **cid** 14a781a7fcc7b3a8dbdf5ca4309d6276fa496c0cbcad205c244f8fd88ff6671e
- **smoke_rc** 1
- **quick_rc** 1
- **modes** ['smoke', 'quick']
- **rounds** 1

```
docker run -d --name qwen38-iq3-nomtp --gpus all -p 127.0.0.1:18080:8080 --health-start-period=5m --health-interval=10s -v /home/devv/qwen38-nomtp/cuda-cache:/root/.nv/ComputeCache -e HF_HUB_OFFLINE=1 -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS:/models:ro -v /home/devv/models/Qwen3.8-Flash-Next-GGUF/mmproj-F16.gguf:/mmproj.gguf:ro ghcr.io/ggml-org/llama.cpp@sha256:6d5152a83933fc808dc5e89f34839ad3fb3da41372d764382dafd2cb2e23565f --mmproj /mmproj.gguf -lv 4 -m /models/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 0.0.0.0 --port 8080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 8192 -np 1 -b 512 -ub 256 -ctk f16 -ctv f16 --spec-type none --reasoning off
```
