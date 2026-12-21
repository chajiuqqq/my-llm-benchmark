#!/usr/bin/env python3
import datetime as dt
import hashlib
import json
import pathlib
import re

run_dir = pathlib.Path(__file__).resolve().parent
evidence = run_dir / "evidence"
record = "gb10-qwen3.6-35b-a3b-nvfp4-vllm-tp2-pp1"
round_dir = run_dir.name
manifest = pathlib.Path("/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws-matrix-tp2-bt32768.yaml")
restore_manifest = pathlib.Path("/home/dev/my/my-llm-benchmark/deployment/spark-lws/vllm-lws.yaml")


def load(path):
    return json.loads(path.read_text())


def last(pattern, text, flags=re.I):
    found = re.findall(pattern, text, flags)
    return found[-1] if found else None


server_text = (run_dir / "server.log").read_text(errors="replace")
leader = load(evidence / "k8s-leader-pod.json")
worker = load(evidence / "k8s-worker-pod.json")
hardware = load(evidence / "hardware.json")
models = load(run_dir / "models.json")
benchmark = load(run_dir / "remote-run/results-baseline/baseline-32k.json")
result = benchmark["results"][0]
leader_container = leader["spec"]["containers"][0]
leader_status = leader["status"]["containerStatuses"][0]
worker_status = worker["status"]["containerStatuses"][0]
leader_env = {item["name"]: item.get("value") for item in leader_container.get("env", [])}


def ready_time(pod):
    return next(item["lastTransitionTime"] for item in pod["status"]["conditions"] if item["type"] == "Ready")


start = dt.datetime.fromisoformat(leader["status"]["startTime"].replace("Z", "+00:00"))
ready = dt.datetime.fromisoformat(ready_time(leader).replace("Z", "+00:00"))
maintenance = (run_dir / "maintenance.log").read_text()
script_start = last(r"^# (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d) 空载基线：", maintenance, re.M)
test_end = last(r"冷却观察结束：(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d)", maintenance)
formal_start = "2026-12-16T09:20:06-05:00"
formal_end = "2026-12-16T11:20:06-05:00"

startup = {
    "tensor_parallel_size": last(r"tensor_parallel_size[=':\s]+(\d+)", server_text),
    "pipeline_parallel_size": last(r"pipeline_parallel_size[=':\s]+(\d+)", server_text),
    "nnodes": last(r"nnodes[=':\s]+(\d+)", server_text),
    "distributed_executor_backend": last(r"'distributed_executor_backend':\s*'?([^,'}]+)", server_text),
    "max_model_len": last(r"'max_model_len':\s*(\d+)", server_text),
    "max_num_seqs": last(r"'max_num_seqs':\s*(\d+)", server_text),
    "max_num_batched_tokens": last(r"'max_num_batched_tokens':\s*(\d+)", server_text),
    "gpu_memory_utilization": last(r"'gpu_memory_utilization':\s*([0-9.]+)", server_text),
    "kv_cache_dtype": last(r"kv_cache_dtype[=':\s]+(\w+)", server_text),
    "enable_prefix_caching": last(r"'enable_prefix_caching':\s*(True|False)", server_text),
    "enforce_eager": last(r"enforce_eager[=':\s]+(True|False)", server_text),
    "enable_auto_tool_choice": last(r"'enable_auto_tool_choice':\s*(True|False)", server_text),
    "tool_call_parser": last(r"'tool_call_parser':\s*'([^']+)", server_text),
    "speculative_config": last(r"speculative_config=(\w+)", server_text),
    "engram": None,
    "parallel_mode_env": leader_env.get("PARALLEL_MODE"),
    "vllm_version": last(r"Initializing a V1 LLM engine \(v([0-9.]+)\)", server_text),
}

payload = {
    "record": record,
    "round_dir": round_dir,
    "status": "incomplete",
    "generation": {
        "method": "rebuilt from field evidence after trap writer failure",
        "reason": "write_deployment.py unpacked 42 values but received 41",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "original_materials_preserved": True,
    },
    "test_window": {
        "script_start": script_start,
        "test_end": test_end,
        "formal_start": formal_start,
        "formal_end": formal_end,
        "work_exit": 1,
    },
    "deployment": {
        "runtime": f"k3s + LeaderWorkerSet + vLLM {startup['vllm_version']}",
        "launch_method": "k8s (kubectl apply of the in-repo LWS matrix manifest, size 2)",
        "namespace": "spark-inference",
        "lws": "spark-vllm",
        "leader_pod": leader["metadata"]["name"],
        "worker_pod": worker["metadata"]["name"],
        "image": leader_container["image"],
        "image_id_leader": leader_status["imageID"],
        "image_id_worker": worker_status["imageID"],
        "api_endpoint": "http://127.0.0.1:18000 (leader loopback only; hostNetwork)",
        "manifest": str(manifest),
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "restore_manifest": str(restore_manifest),
        "client_container_image": "vllm/vllm-openai:latest",
        "client_container": "spark-vllm-bench-client",
    },
    "hosts": {
        "leader": hardware["leader"],
        "worker": hardware["worker"],
        "inter_node_link": "2 × RoCE v2 (rdma/roce_gdr + rdma/roce_rail1), no NVLink",
    },
    "weights": {
        "checkpoint": "nv-community/Qwen3.6-35B-A3B-NVFP4 (ModelScope)",
        "leader_host_path": "/opt/models/Qwen3.6-35B-A3B-NVFP4",
        "worker_host_path": "/home/devv/models/Qwen3.6-35B-A3B-NVFP4",
        "mount": "hostPath read-only at /model on both pods",
        "hf_hub_offline": leader_env.get("HF_HUB_OFFLINE") == "1",
    },
    "startup_args": startup,
    "nccl_env": {key: value for key, value in leader_env.items() if key.startswith(("NCCL_", "GLOO_"))},
    "readiness": {
        "pod_start_time": leader["status"]["startTime"],
        "leader_ready_time": ready_time(leader),
        "worker_ready_time": ready_time(worker),
        "startup_to_ready_seconds": int((ready - start).total_seconds()),
        "models_check": True,
        "max_model_len_reported": models["data"][0]["max_model_len"],
        "smoke_check": True,
        "kv_cache_tokens": int(last(r"GPU KV cache size:\s*([\d,]+)\s*tokens", server_text).replace(",", "")),
    },
    "gpu_memory": {
        "four_phase_snapshots": "gpu-memory.log",
        "phases": ["before_test", "after_ready", "during_test", "after_cleanup"],
        "nodes_sampled": ["spark-b4fd", "spark-189a"],
        "note": "GB10 reports N/A for nvidia-smi memory.total/used; free -g is recorded with every sample.",
    },
    "benchmark": {
        "modes": ["smoke", "baseline"],
        "client_host": "spark-b4fd",
        "client_path": f"/home/devv/spark-bench/{record}/{round_dir}",
        "rounds": 1,
        "max_tokens": 128,
        "smoke_max_tokens": 256,
        "duration_seconds": 7200,
        "concurrency": [32],
        "contexts": ["32k"],
        "kv_budget": 4929408,
        "model_context_limit": 135168,
        "cell_warmup_timeout_seconds": 1800,
        "request_timeout_seconds": 800,
        "mode_exit_codes": {"smoke": 1, "baseline": 1},
        "formal_window": {"start": formal_start, "end": formal_end},
        "validity": {
            "status": "INVALID",
            "capacity_limited": result["capacity_limited"],
            "underfilled": result["underfilled"],
            "effective_concurrency": result["effective_concurrency"],
            "target_concurrency": result["concurrency"],
            "avg_queue_reqs": result["avg_queue_reqs"],
            "warmup_timed_out": result["warmup_timed_out"],
            "request_errors": result["num_errors"],
        },
        "results": ["remote-run/results-smoke/", "remote-run/results-baseline/"],
    },
    "teardown_restore": {
        "workloads_disabled_or_scaled": ["LeaderWorkerSet spark-inference/spark-vllm (deleted, then re-applied)"],
        "teardown_exit": 1,
        "restore_exit": 0,
        "teardown_note": "Startup delete raced with the residual old orchestrator and returned NotFound. The final delete succeeded, but teardown_exit remained 1 because the variable was not reset.",
        "restore_note": "The 8192-context, 2-slot service was restored; both pods Ready and /health returned 200. The benchmark client container was removed.",
    },
    "sources": [
        "server.log", "server-worker.log", "gpu-memory.log", "models.json", "maintenance.log",
        "k8s-apply.log", "manifest.sha256", "evidence/k8s-leader-pod.json",
        "evidence/k8s-worker-pod.json", "evidence/hardware.json",
        "remote-run/results-smoke/smoke.json", "remote-run/results-baseline/baseline-32k.json",
        "remote-run/results-baseline/summary.md", "attempt-1-idle-complete-teardown-killed/",
    ],
}
(run_dir / "deployment.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

lines = [
    f"# Qwen3.6-35B-A3B-NVFP4 · 双机 Spark GB10 · TP2/PP1 · {round_dir}",
    "",
    "> 本文件在 trap 原始写入失败后，依据现场采集日志独立重建；原始材料未覆盖。",
    "",
    "## 测试时间",
    "",
    f"- 脚本起跑：`{script_start}`",
    f"- 正式测量：`{formal_start}` 至 `{formal_end}`",
    f"- 冷却结束：`{test_end}`",
    "- 工作退出码：`1`（smoke `1`，baseline `1`）",
    "",
    "## 部署方式",
    "",
    f"- k3s + LWS `spark-inference/spark-vllm`，Pod `{leader['metadata']['name']}` 与 `{worker['metadata']['name']}`",
    f"- 镜像：`{leader_container['image']}`",
    f"- Leader digest：`{leader_status['imageID']}`",
    f"- Worker digest：`{worker_status['imageID']}`",
    "- API：`http://127.0.0.1:18000`，仅 Leader 回环",
    f"- 清单：`{manifest}`（SHA-256 `{payload['deployment']['manifest_sha256']}`）",
    f"- 恢复清单：`{restore_manifest}`",
    "",
    "## 主机与硬件",
    "",
]
for role in ("leader", "worker"):
    info = hardware[role]
    lines.append(f"- {role}：`{info['hostname']}`（`{info['ip']}`），`{info['gpu_name']}` × {info['gpu_count']}，驱动 `{info['driver']}`，内存 `{info['mem_total']}`")
lines += [
    "- 互联：2 × RoCE v2，无 NVLink；两端驱动版本不同。",
    "",
    "## 权重与离线",
    "",
    "- Leader：`/opt/models/Qwen3.6-35B-A3B-NVFP4`",
    "- Worker：`/home/devv/models/Qwen3.6-35B-A3B-NVFP4`",
    f"- 两端只读挂载 `/model`；`HF_HUB_OFFLINE={leader_env.get('HF_HUB_OFFLINE')}`",
    "",
    "## 关键启动参数",
    "",
    "| 参数 | 实际值 |",
    "|---|---|",
]
for key, value in startup.items():
    lines.append(f"| `{key}` | `{value}` |")
lines += [
    "",
    "## 服务就绪",
    "",
    f"- Leader Ready：`{ready_time(leader)}`；启动到就绪 `{payload['readiness']['startup_to_ready_seconds']}` 秒",
    f"- `/v1/models`：通过，`max_model_len={models['data'][0]['max_model_len']}`",
    "- smoke：text / arithmetic / tool 三项通过，`max_tokens=256`",
    f"- KV cache：`{payload['readiness']['kv_cache_tokens']}` tokens",
    "",
    "## 基准与有效性",
    "",
    "- 正式参数：32K、C32、1 轮、7200 秒、max_tokens 128、warmup timeout 1800 秒、request timeout 800 秒。",
    f"- 正式窗口：`{formal_start}` 至 `{formal_end}`，来源为客户端 `ready C=32` 事件。",
    f"- 实际测量 `{result['measurement_seconds']:.2f}` 秒；平均有效并发 `{result['effective_concurrency']:.1f}/32`，平均排队 `{result['avg_queue_reqs']:.1f}`，请求错误 `{result['num_errors']}`。",
    "- benchmark 状态 INVALID：`capacity_limited=true`、`underfilled=true`，有效并发低于目标 95%。",
    "",
    "## 显存占用",
    "",
    "四时点双节点完整采样见 `gpu-memory.log`：before_test、after_ready、during_test、after_cleanup。GB10 为统一内存，每份采样附带 `free -g`。",
    "",
    "## 腾退与恢复",
    "",
    "- `teardown_exit=1`：启动删除与残留旧编排器竞态，新进程收到 `NotFound`；最终删除成功，但变量未重置。",
    "- `restore_exit=0`：原 8192 上下文、2 槽位服务恢复；两个 Pod Ready，`/health` 通过，测试客户端容器已清理。",
    "- 首次完整 15 分钟空载基线保留在 `attempt-1-idle-complete-teardown-killed/`。",
    "",
    "## 原始记录完整性",
    "",
    "- trap 的 `write_deployment` 因 Python 参数解包错误（期望 42、实际 41）未生成文件；本文件由 `rebuild_deployment.py` 从现场证据重建。",
    "- 重建未修改 `server.log`、`gpu-memory.log`、`maintenance.log`、Netdata 原始响应或 benchmark JSON。",
]
(run_dir / "deployment.md").write_text("\n".join(lines) + "\n")
print("rebuilt deployment.json and deployment.md")
