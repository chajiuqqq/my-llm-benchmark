# GB10 · GPU Burn + stress-ng

原生单卡，无容器和推理参数。时间为 UTC。显存见 gpu-memory.log，GB10 统一内存部分字段为 N/A。

```json
{
  "start": "2026-12-19T08:45:03.702446+00:00",
  "source": "wilicc/gpu-burn 0d19c94dcb2e9b6858b7586a4c327674cd67113b",
  "deployment": "native CUDA 13.0 make COMPUTE=121; no container, port, weights, model, TP/PP, KV or inference server parameters",
  "maintenance": "No changes to ComfyUI, LWS, clocks or fan settings. No restore required.",
  "runs": [
    {
      "stage": "idle",
      "start": "2026-12-19T08:45:03.981270+00:00",
      "seconds": 600,
      "workers": 0,
      "end": "2026-12-19T08:55:03.981717+00:00",
      "samples": 600
    },
    {
      "stage": "gpu",
      "start": "2026-12-19T08:55:03.983603+00:00",
      "seconds": 1800,
      "workers": 0,
      "cmd": [
        "stdbuf",
        "-oL",
        "../gpu_burn",
        "-m",
        "4096",
        "-i",
        "0",
        "-stts",
        "3",
        "6300"
      ],
      "end": "2026-12-19T09:25:03.992530+00:00",
      "samples": 1800
    },
    {
      "stage": "combined5",
      "start": "2026-12-19T09:25:03.993953+00:00",
      "seconds": 900,
      "workers": 5,
      "cmd": [
        "tools/usr/bin/stress-ng",
        "--cpu",
        "5",
        "--cpu-method",
        "matrixprod",
        "--metrics-brief",
        "--timeout",
        "900s"
      ],
      "rc": 0,
      "end": "2026-12-19T09:40:04.066555+00:00",
      "samples": 900
    },
    {
      "stage": "combined10",
      "start": "2026-12-19T09:40:04.068954+00:00",
      "seconds": 900,
      "workers": 10,
      "cmd": [
        "tools/usr/bin/stress-ng",
        "--cpu",
        "10",
        "--cpu-method",
        "matrixprod",
        "--metrics-brief",
        "--timeout",
        "900s"
      ],
      "rc": 0,
      "end": "2026-12-19T09:55:04.140506+00:00",
      "samples": 900
    },
    {
      "stage": "combined15",
      "start": "2026-12-19T09:55:04.142224+00:00",
      "seconds": 900,
      "workers": 15,
      "cmd": [
        "tools/usr/bin/stress-ng",
        "--cpu",
        "15",
        "--cpu-method",
        "matrixprod",
        "--metrics-brief",
        "--timeout",
        "900s"
      ],
      "rc": 0,
      "end": "2026-12-19T10:10:04.214510+00:00",
      "samples": 900
    },
    {
      "stage": "combined20",
      "start": "2026-12-19T10:10:04.216230+00:00",
      "seconds": 900,
      "workers": 20,
      "cmd": [
        "tools/usr/bin/stress-ng",
        "--cpu",
        "20",
        "--cpu-method",
        "matrixprod",
        "--metrics-brief",
        "--timeout",
        "900s"
      ],
      "rc": 0,
      "end": "2026-12-19T10:25:04.280504+00:00",
      "samples": 900
    },
    {
      "stage": "recovery",
      "start": "2026-12-19T10:25:04.282175+00:00",
      "seconds": 900,
      "workers": 0,
      "gpu_rc": 0,
      "end": "2026-12-19T10:40:09.130125+00:00",
      "samples": 900
    },
    {
      "stage": "cooldown",
      "start": "2026-12-19T10:40:09.186313+00:00",
      "seconds": 1800,
      "workers": 0,
      "end": "2026-12-19T11:10:09.187289+00:00",
      "samples": 1800
    }
  ],
  "status": "done",
  "host": "spark-b4fd",
  "ip": "10.100.32.1 10.100.33.1 10.10.20.56 172.17.0.1 10.42.0.0 10.42.0.1",
  "gpu": "name, driver_version\nNVIDIA GB10, 580.178.04",
  "nvlink": "single GPU, no peer",
  "ready": "ID 0: NVIDIA GB10, 130661MB",
  "binary": "131b5aefb67bf309cb71d5bdb168334bea114d28ecdd39a8d74672228bb0d55a  ../gpu_burn\ne00e73dd8dcfb2cc1971dff107239f37e6d1746d21a1139dcfd7b412c1719371  compare.fatbin\ne9f93f13ebac78562b78cd92a97c3e07a67cc55532c6f35979f902932c9edb15  tools/usr/bin/stress-ng",
  "cpu": "stress-ng, version 0.17.06 (gcc 13.2.0, aarch64 Linux 7.0.0-1025-nvidia)\n",
  "cores": "20",
  "ambient": "unknown",
  "fan": "unknown",
  "result": "passed",
  "end": "2026-12-19T11:10:09.187791+00:00"
}
```
