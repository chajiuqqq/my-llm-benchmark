# GPU Burn · GB10

见 gpu-memory.log、events.log 及 maintenance.log。原生单卡测试，无服务切换。

```json
{
  "start": "2026-12-19T07:43:52.289378+00:00",
  "source": "wilicc/gpu-burn 0d19c94dcb2e9b6858b7586a4c327674cd67113b",
  "deployment": "native CUDA 13.0 make COMPUTE=121; no container, port, weights, model, TP/PP, KV or inference server parameters",
  "maintenance": "No changes to ComfyUI, LWS, clocks or fan settings. No restore required.",
  "runs": [
    {
      "stage": "idle",
      "start": "2026-12-19T07:43:52.593287+00:00",
      "cmd": null,
      "end": "2026-12-19T07:44:02.593715+00:00",
      "watts": 10.456
    },
    {
      "stage": "default",
      "start": "2026-12-19T07:44:02.595435+00:00",
      "cmd": [
        "../gpu_burn",
        "-m",
        "4096",
        "-i",
        "0",
        "-stts",
        "3",
        "45"
      ],
      "rc": 0,
      "end": "2026-12-19T07:44:53.595980+00:00",
      "watts": 98.20975
    },
    {
      "stage": "tensor",
      "start": "2026-12-19T07:44:53.597271+00:00",
      "cmd": [
        "../gpu_burn",
        "-m",
        "4096",
        "-i",
        "0",
        "-stts",
        "3",
        "-tc",
        "45"
      ],
      "rc": 0,
      "end": "2026-12-19T07:45:44.597695+00:00",
      "watts": 77.98025
    },
    {
      "stage": "sustained",
      "start": "2026-12-19T07:45:44.598756+00:00",
      "cmd": [
        "../gpu_burn",
        "-m",
        "4096",
        "-i",
        "0",
        "-stts",
        "3",
        "600"
      ],
      "rc": 0,
      "end": "2026-12-19T07:55:50.600351+00:00",
      "watts": 94.46211764705882
    },
    {
      "stage": "cooldown",
      "start": "2026-12-19T07:55:50.602128+00:00",
      "cmd": null,
      "end": "2026-12-19T07:57:50.602927+00:00",
      "watts": 10.990347826086957
    }
  ],
  "status": "done",
  "host": "spark-b4fd",
  "ip": "10.100.32.1 10.100.33.1 10.10.20.56 172.17.0.1 10.42.0.0 10.42.0.1",
  "gpu": "name, driver_version\nNVIDIA GB10, 580.178.04",
  "nvlink": "single GPU, no peer",
  "ready": "ID 0: NVIDIA GB10, 130661MB",
  "binary": "131b5aefb67bf309cb71d5bdb168334bea114d28ecdd39a8d74672228bb0d55a  ../gpu_burn\ne00e73dd8dcfb2cc1971dff107239f37e6d1746d21a1139dcfd7b412c1719371  compare.fatbin",
  "end": "2026-12-19T07:57:50.659256+00:00"
}
```
