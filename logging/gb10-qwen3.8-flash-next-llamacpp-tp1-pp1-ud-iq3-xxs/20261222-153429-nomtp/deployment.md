# Qwen3.8 Flash Next UD-IQ3_XXS 无 MTP 冒烟

GB10 统一内存，显存读数 N/A，另记系统可用内存。退出码 rc 为 0 表示对话验证通过。

 - **start** 2026-12-22T15:34:29+08:00
 - **end** 2026-12-22T15:35:30+08:00
 - **host** spark-189a
 - **ip** 10.10.10.13
 - **driver** 580.196.07
 - **commit** a1798caa4710c4e0a59bdad63f2e8aae69e1b65f
 - **HF_HUB_OFFLINE** 1
 - **pid** 3690134
 - **ready_seconds** 58
 - **models_ok** yes
 - **rc** 0
 - **method** native llama-server, no container/image, local weights
 - **gpu** 1 x NVIDIA GB10, single device, no NVLink
 - **parallel** single GPU TP1 PP1
 - **mtp** False
 - **ple** native model, lazy off
 - **memory_fraction** None
 - **kv** []
 - **maintenance** no eviction or restoration needed
 - **cleanup** see gpu-memory.log, service retained after successful smoke

```
/home/devv/qwen38-nomtp/llama.cpp/build/bin/llama-server -m /home/devv/models/Qwen3.8-Flash-Next-GGUF/UD-IQ3_XXS/Qwen3.8-Flash-Next-UD-IQ3_XXS-00001-of-00004.gguf -a qwen38-flash-next-iq3 --host 127.0.0.1 --port 18080 -ngl 999 --split-mode none --fit off --load-mode none --lazy-mode off -c 8192 -np 1 -b 512 -ub 256 -ctk f16 -ctv f16 --spec-type none --reasoning off
```

详见 response.json 和 gpu-memory.log。
