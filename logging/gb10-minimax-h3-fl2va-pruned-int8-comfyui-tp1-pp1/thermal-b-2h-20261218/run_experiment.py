"""Run H3 tier selection, one two-hour thermal experiment, and read-only cooldown."""
import copy
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import random
import signal
import statistics
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import uuid

import av
import requests
import websocket


BASE = "http://127.0.0.1:8188"
RUN = pathlib.Path(os.environ.get("H3_RUN_DIR", "/home/devv/h3-runs/thermal-b-2h-20261218"))
COMFY = pathlib.Path("/home/devv/apps/ComfyUI")
WORKFLOW = COMFY / "h3-validation/workflows/api_minimax_h3_t2v_final.json"
OUTPUT = COMFY / "output"
RUN.mkdir(parents=True, exist_ok=True)
START_WALL = dt.datetime.now(dt.timezone.utc)
START_MONO = time.monotonic()
ATTEMPT = os.environ.get("H3_ATTEMPT", START_WALL.strftime("attempt-%Y%m%dT%H%M%SZ"))
SEED_BASE = random.SystemRandom().randrange(100_000_000, 2_000_000_000)
STATUS = "initializing"
FAILURE = None
SELECTED = None
T0 = None
PHASES = []
TASKS = []
SNAPSHOTS = []


PROMPTS = [
    "Original scenic shot with no people and no animals: a calm alpine lake at sunrise, a sea of clouds drifting between distant mountain ridges, soft golden light, slow cinematic forward camera movement, realistic natural colors, clear detail.",
    "Original scenic shot with no people and no animals: a still mountain tarn before dawn, thin mist moving across dark pine slopes, cool blue light with a warm horizon, gentle cinematic push-in, realistic natural colors, crisp detail.",
    "Original scenic shot with no people and no animals: a broad highland valley at early morning, low fog flowing around rocky outcrops, sunbeams crossing distant ridges, slow forward camera glide, natural realistic colors, fine detail.",
    "Original scenic shot with no people and no animals: a quiet fjord at first light, smooth water reflecting steep cliffs, sparse clouds sliding over the peaks, slow steady camera movement, realistic natural colors, clear detail.",
    "Original scenic shot with no people and no animals: a glacial lake beneath snowy mountains, light wind rippling the water, soft amber sunrise on the ice, slow cinematic dolly forward, realistic natural colors, sharp detail.",
    "Original scenic shot with no people and no animals: a rolling tundra plain at sunrise, shallow streams reflecting a pale sky, distant hills wrapped in drifting cloud, slow forward camera motion, realistic natural colors, clear detail.",
    "Original scenic shot with no people and no animals: a secluded canyon river at dawn, cold mist rising between sandstone walls, warm light touching the rim, gentle cinematic push-in, realistic natural colors, fine detail.",
    "Original scenic shot with no people and no animals: a tranquil meadow below jagged peaks, dew shimmering in early sunlight, thin cloud shadows moving across the grass, slow steady camera glide, realistic natural colors, crisp detail.",
]


def iso(value=None):
    value = dt.datetime.now(dt.timezone.utc) if value is None else value
    return value.isoformat(timespec="milliseconds")


def append_jsonl(name, value):
    with (RUN / name).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")


def command(args, timeout=60, check=False):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f"command failed {args}: {result.stderr[-2000:]}")
    return result


def api(path, method="get", payload=None, timeout=30):
    response = requests.request(method, BASE + path, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def gpu_sample():
    result = command([
        "nvidia-smi",
        "--query-gpu=index,name,temperature.gpu,utilization.gpu,power.draw,clocks.sm,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_power_cap,clocks_event_reasons.hw_power_brake_slowdown",
        "--format=csv,noheader,nounits",
    ], timeout=30)
    if result.returncode:
        return {"time": iso(), "error": result.stderr.strip()}
    fields = ["index", "name", "temperature", "utilization", "power", "sm_clock", "sw_thermal", "hw_thermal", "sw_power_cap", "hw_power_brake"]
    values = [item.strip() for item in result.stdout.strip().split(",")]
    sample = dict(zip(fields, values))
    for key in fields[2:]:
        try:
            sample[key] = float(sample[key])
        except (TypeError, ValueError):
            sample[key] = None
    try:
        data = requests.get(
            "http://127.0.0.1:19999/host/spark-b4fd/api/v1/data?chart=gpu_clock_events.gpu0_temperature_limit&after=-10&before=0&format=json",
            timeout=10,
        ).json()
        values = [row[1] for row in data.get("data", []) if row[1] is not None]
        sample["tlimit"] = values[0] if values else None
    except Exception as exc:
        sample["tlimit"] = None
        sample["tlimit_error"] = str(exc)
    sample["time"] = iso()
    return sample


def snapshot(phase):
    stamp = iso()
    sections = [
        ("nvidia-smi full", ["nvidia-smi"]),
        ("nvidia-smi query", ["nvidia-smi", "--query-gpu=index,name,uuid,driver_version,memory.total,memory.used,utilization.gpu,temperature.gpu,power.draw,clocks.sm,clocks.max.sm,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_power_cap,clocks_event_reasons.hw_power_brake_slowdown", "--format=csv"]),
        ("free", ["free", "-b"]),
        ("swap", ["swapon", "--show"]),
        ("disk", ["df", "-h", str(COMFY), str(RUN)]),
        ("service", ["systemctl", "--user", "status", "comfyui", "--no-pager", "-l"]),
        ("queue", ["curl", "-fsS", BASE + "/queue"]),
        ("system stats", ["curl", "-fsS", BASE + "/system_stats"]),
        ("processes", ["pgrep", "-af", "ComfyUI|python.*main.py|ffmpeg"]),
    ]
    with (RUN / "gpu-memory.log").open("a", encoding="utf-8") as handle:
        handle.write(f"### {stamp} {phase}\n")
        for title, args in sections:
            result = command(args, timeout=60)
            handle.write(f"## {title}\n$ {' '.join(args)}\nexit={result.returncode}\n{result.stdout}{result.stderr}\n")
    SNAPSHOTS.append({"phase": phase, "time": stamp})
    append_jsonl("snapshots.jsonl", {"phase": phase, "time": stamp})


def queue_state():
    state = api("/queue")
    return state.get("queue_running", []), state.get("queue_pending", [])


def external_queue_present():
    running, pending = queue_state()
    return bool(running or pending)


def disk_available_gib():
    usage = os.statvfs(OUTPUT)
    return usage.f_bavail * usage.f_frsize / 1024 ** 3


def protection_sample():
    sample = gpu_sample()
    append_jsonl("gpu-samples.jsonl", sample)
    if sample.get("error"):
        raise RuntimeError("nvidia-smi sampling failed")
    if sample.get("hw_power_brake") not in (None, 0, 0.0, "Not Active"):
        raise RuntimeError("hardware power brake active")
    if sample.get("sw_thermal") not in (None, 0, 0.0, "Not Active"):
        raise RuntimeError("software thermal limit active")
    if sample.get("hw_thermal") not in (None, 0, 0.0, "Not Active"):
        raise RuntimeError("hardware thermal limit active")
    sample["thermal_margin"] = None
    sample["thermal_margin_note"] = "not calculated: GB10 T.Limit is not a stable fixed threshold and fell below current temperature without any active thermal event"
    if disk_available_gib() < 20:
        raise RuntimeError("less than 20 GiB disk remains")
    return sample


def validate_video(path):
    result = {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "decode_ok": False,
        "video_frames": 0,
        "video_duration": None,
        "width": None,
        "height": None,
        "fps": None,
        "audio_frames": 0,
        "audio_duration": None,
        "decode_errors": [],
    }
    try:
        with av.open(str(path)) as container:
            video = next((stream for stream in container.streams if stream.type == "video"), None)
            audio = next((stream for stream in container.streams if stream.type == "audio"), None)
            if video is None:
                raise RuntimeError("no video stream")
            result["width"] = video.codec_context.width
            result["height"] = video.codec_context.height
            result["fps"] = float(video.average_rate) if video.average_rate else None
            for frame in container.decode(video):
                result["video_frames"] += 1
            result["video_duration"] = result["video_frames"] / 24.0
        if audio is not None:
            with av.open(str(path)) as container:
                audio = next(stream for stream in container.streams if stream.type == "audio")
                for frame in container.decode(audio):
                    result["audio_frames"] += 1
                result["audio_duration"] = float(audio.duration * audio.time_base) if audio.duration else None
        result["decode_ok"] = result["video_frames"] > 0 and result["audio_frames"] > 0
    except Exception as exc:
        result["decode_errors"].append(repr(exc))
    return result


def output_path(history, prompt_id):
    prompt_history = history.get(prompt_id, {})
    outputs = prompt_history.get("outputs", {})
    for node in outputs.values():
        for key in ("videos", "gifs", "images", "audio"):
            for item in node.get(key, []):
                filename = item.get("filename")
                if not filename:
                    continue
                subfolder = item.get("subfolder", "")
                path = OUTPUT / subfolder / filename
                if path.exists():
                    return path
    return None


def power_sampler(stop, samples):
    while not stop.wait(2):
        sample = gpu_sample()
        samples.append(sample)
        append_jsonl("gpu-samples.jsonl", sample)


def run_task(kind, tier, index, seed, prompt, phase):
    workflow = copy.deepcopy(json.loads(WORKFLOW.read_text(encoding="utf-8")))
    workflow["5"]["inputs"].update({"prompt": prompt, "width": tier["width"], "height": tier["height"], "length": tier["length"]})
    workflow["6"]["inputs"]["noise_seed"] = seed
    workflow["9"]["inputs"]["steps"] = tier["steps"]
    prefix = f"h3-thermal-b-20261218/{ATTEMPT}/{kind}/{tier['name']}/{kind}_{index:05d}_seed{seed}"
    workflow["14"]["inputs"]["filename_prefix"] = prefix
    client_id = str(uuid.uuid4())
    record = {
        "kind": kind,
        "tier": tier,
        "index": index,
        "seed": seed,
        "prompt": prompt,
        "phase": phase,
        "client_id": client_id,
        "submit_time": None,
        "execution_start": None,
        "execution_end": None,
        "file_readable_time": None,
        "prompt_id": None,
        "node_events": [],
        "executed_nodes": [],
        "cached_nodes": [],
        "status": "started",
    }
    power_samples = []
    stop = threading.Event()
    sampler = threading.Thread(target=power_sampler, args=(stop, power_samples), daemon=True)
    sampler.start()
    socket = None
    try:
        if external_queue_present():
            raise RuntimeError("external ComfyUI queue activity detected; submission paused")
        protection_sample()
        socket = websocket.create_connection(f"ws://127.0.0.1:8188/ws?client_id={client_id}", timeout=30)
        record["submit_time"] = iso()
        response = api("/prompt", "post", {"prompt": workflow, "client_id": client_id})
        prompt_id = response["prompt_id"]
        record["prompt_id"] = prompt_id
        deadline = time.monotonic() + 3600
        terminal = False
        socket.settimeout(1)
        next_history_poll = 0
        while time.monotonic() < deadline and not terminal:
            try:
                event = json.loads(socket.recv())
            except websocket.WebSocketTimeoutException:
                event = None
            if event is not None:
                event_type = event.get("type")
                data = event.get("data", {})
                if data.get("prompt_id") not in (None, prompt_id):
                    continue
                event_time = iso()
                if event_type == "execution_start":
                    record["execution_start"] = event_time
                elif event_type == "executing":
                    node = data.get("node")
                    record["node_events"].append({"time": event_time, "type": event_type, "node": node})
                    if node is not None and node not in record["executed_nodes"]:
                        record["executed_nodes"].append(node)
                elif event_type == "execution_cached":
                    record["cached_nodes"].extend(data.get("nodes", []))
                    record["node_events"].append({"time": event_time, "type": event_type, "nodes": data.get("nodes", [])})
                elif event_type in ("execution_success", "execution_error"):
                    record["execution_end"] = event_time
                    record["terminal_event"] = event_type
                    terminal = True
                elif event_type == "progress":
                    record["node_events"].append({"time": event_time, "type": event_type, "node": data.get("node"), "value": data.get("value"), "max": data.get("max")})
            if terminal or time.monotonic() < next_history_poll:
                continue
            next_history_poll = time.monotonic() + 1
            history = api("/history/" + prompt_id)
            prompt_history = history.get(prompt_id)
            if not prompt_history:
                continue
            status = prompt_history.get("status", {})
            for event_name, data in status.get("messages", []):
                timestamp = data.get("timestamp")
                event_time = iso(dt.datetime.fromtimestamp(timestamp / 1000, dt.timezone.utc)) if timestamp else iso()
                record["node_events"].append({"time": event_time, "type": event_name, "data": data})
                if event_name == "execution_start":
                    record["execution_start"] = event_time
                elif event_name == "execution_cached":
                    for node in data.get("nodes", []):
                        if node not in record["cached_nodes"]:
                            record["cached_nodes"].append(node)
                elif event_name in ("execution_success", "execution_error"):
                    record["execution_end"] = event_time
                    record["terminal_event"] = event_name
                    terminal = True
            if status.get("completed"):
                record["terminal_event"] = record.get("terminal_event") or status.get("status_str")
                terminal = True
        if not terminal:
            raise RuntimeError("task timed out")
        history = api("/history/" + prompt_id)
        path = output_path(history, prompt_id)
        if path is None:
            raise RuntimeError("history has no readable output file")
        record["file_readable_time"] = iso()
        record["output"] = validate_video(path)
        required = {"10", "11", "12", "13", "14"}
        record["inferred_executed_nodes"] = [node for node in workflow if node not in record["cached_nodes"]]
        record["nodes_complete"] = required.isdisjoint(record["cached_nodes"]) and record["terminal_event"] == "execution_success"
        record["sampler_ran"] = "10" not in record["cached_nodes"] and record["nodes_complete"]
        record["node_timing"] = "unavailable: this ComfyUI instance retained only execution start/cache/success timestamps, not per-node switches"
        record["status"] = "success" if record["output"]["decode_ok"] and record["nodes_complete"] else "rejected"
        record["history_status"] = history.get(prompt_id, {}).get("status", {})
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = repr(exc)
        record["traceback"] = traceback.format_exc()
    finally:
        stop.set()
        sampler.join(timeout=10)
        if socket is not None:
            socket.close()
        record["end_time"] = iso()
        parse = lambda value: dt.datetime.fromisoformat(value).timestamp() if value else None
        submit = parse(record["submit_time"])
        start = parse(record["execution_start"])
        end = parse(record["execution_end"])
        readable = parse(record["file_readable_time"])
        record["queue_seconds"] = start - submit if submit and start else None
        record["execution_seconds"] = end - start if start and end else None
        record["submit_to_readable_seconds"] = readable - submit if submit and readable else None
        powers = [item["power"] for item in power_samples if item.get("power") is not None]
        record["avg_power"] = statistics.fmean(powers) if powers else None
        record["peak_power"] = max(powers) if powers else None
        record["power_samples"] = len(powers)
        append_jsonl("tasks.jsonl", record)
        TASKS.append(record)
    return record


def set_phase(name, detail=None):
    value = {"name": name, "time": iso(), "elapsed_seconds": time.monotonic() - START_MONO, "detail": detail}
    PHASES.append(value)
    append_jsonl("phases.jsonl", value)


def check_failures(records):
    failures = 0
    for record in reversed(records):
        if record["status"] == "success":
            break
        failures += 1
    if failures >= 3:
        raise RuntimeError("three consecutive task failures")


def candidate_tier(name, width, height, length, steps, seed_base):
    tier = {"name": name, "width": width, "height": height, "length": length, "steps": steps}
    set_phase("selection", tier)
    warm = run_task("selection-warm", tier, 0, seed_base, PROMPTS[0], "selection-warm")
    if warm["status"] != "success":
        return {"tier": tier, "valid": False, "reason": "warm task failed or was rejected", "records": [warm]}
    started = time.monotonic()
    records = [warm]
    index = 1
    while index < 3 or time.monotonic() - started < 300:
        record = run_task("selection", tier, index, seed_base + index, PROMPTS[index % len(PROMPTS)], "selection")
        records.append(record)
        check_failures(records)
        index += 1
        if time.monotonic() - started > 1800:
            break
    good = [record for record in records[1:] if record["status"] == "success"]
    if len(good) < 3:
        return {"tier": tier, "valid": False, "reason": "fewer than three valid warmed tasks", "records": records}
    durations = [record["execution_seconds"] for record in good]
    powers = [record["avg_power"] for record in good if record["avg_power"] is not None]
    median = statistics.median(durations)
    return {
        "tier": tier,
        "valid": True,
        "records": records,
        "samples": len(good),
        "median_execution_seconds": median,
        "average_power": statistics.fmean(powers) if powers else None,
        "videos_per_30_minutes": 1800 / median,
        "observed_seconds": time.monotonic() - started,
    }


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(8 * 1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def capture_evidence():
    evidence = {
        "captured_at": iso(),
        "hostname": command(["hostname"], check=True).stdout.strip(),
        "addresses": command(["hostname", "-I"], check=True).stdout.strip(),
        "service_unit": command(["systemctl", "--user", "cat", "comfyui"], check=True).stdout,
        "service_show": command(["systemctl", "--user", "show", "comfyui", "-p", "ExecStart", "-p", "Environment", "-p", "FragmentPath", "-p", "DropInPaths", "--no-pager"], check=True).stdout,
        "system_stats": api("/system_stats"),
        "queue": api("/queue"),
        "object_info": api("/object_info/MiniMaxH3ImageToVideo"),
        "nvidia_smi": command(["nvidia-smi"], check=True).stdout,
        "free": command(["free", "-b"], check=True).stdout,
        "disk": command(["df", "-h", str(COMFY), str(RUN)], check=True).stdout,
        "workflow_sha256": sha256(WORKFLOW),
        "workflow": json.loads(WORKFLOW.read_text(encoding="utf-8")),
    }
    (RUN / "config.json").write_text(json.dumps(evidence, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    models = [
        COMFY / "models/diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",
        COMFY / "models/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
        COMFY / "models/vae/minimax_h3_video_vae_int8_convrot.safetensors",
        COMFY / "models/vae/minimax_h3_audio_vae_fp32.safetensors",
    ]
    hashes = []
    for path in models:
        hashes.append({"path": str(path), "size_bytes": path.stat().st_size, "sha256": sha256(path)})
    (RUN / "model-hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True), encoding="utf-8")
    return hashes


def write_deployment(hashes):
    end_wall = dt.datetime.now(dt.timezone.utc)
    service_show = command(["systemctl", "--user", "show", "comfyui", "-p", "ExecStart", "-p", "Environment", "--no-pager"]).stdout
    gpu = gpu_sample()
    deployment = {
        "record": "gb10-minimax-h3-fl2va-pruned-int8-comfyui-tp1-pp1/thermal-b-2h-20261218",
        "attempt": ATTEMPT,
        "seed_base": SEED_BASE,
        "test_start_time": iso(START_WALL),
        "test_end_time": iso(end_wall),
        "status": STATUS,
        "failure": FAILURE,
        "deployment_method": "existing user systemd service; not containerized",
        "container": "not applicable",
        "container_cleanup": "not applicable; existing service retained and not modified",
        "host": command(["hostname"]).stdout.strip(),
        "host_ip": "10.10.20.56",
        "hardware": {
            "gpu": "NVIDIA GB10",
            "gpu_count": 1,
            "driver": command(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"]).stdout.strip(),
            "nvlink": "not applicable; single GPU",
            "distributed": "not applicable; single-host single-GPU ComfyUI",
        },
        "service": {
            "unit": "comfyui.service",
            "endpoint": BASE,
            "startup_to_ready_seconds": "not available; service was already running before this experiment",
            "models_endpoint": "not applicable; ComfyUI does not expose /v1/models",
            "readiness_check": "/system_stats, /queue, /object_info/MiniMaxH3ImageToVideo, WebSocket, first decoded video",
            "exec_start_and_environment": service_show,
        },
        "weights": hashes,
        "offline": "not changed; inherited from existing service and not independently set",
        "startup_parameters": {
            "tensor_parallel_size": "not applicable",
            "pipeline_parallel_size": "not applicable",
            "context_limit": "not applicable",
            "slots": "ComfyUI default; not changed",
            "batched_tokens": "not applicable",
            "vram_utilization": "ComfyUI NORMAL_VRAM and DynamicVRAM; not changed",
            "kv_dtype": "not applicable",
            "speculative_decoding": "not applicable",
            "engram": "not applicable",
            "turbo_lora": "disabled; workflow does not reference the available Turbo LoRA",
        },
        "selected_tier": SELECTED,
        "baseline_T0_seconds": T0,
        "phases": PHASES,
        "gpu_snapshots": SNAPSHOTS,
        "final_gpu_sample": gpu,
        "environment_unknowns": {
            "inlet_room_temperature": "unknown; no trusted sensor was available",
            "external_fan": "unknown; not confirmed or changed",
            "room_temperature": "unknown",
        },
        "maintenance": {
            "deployments_stopped_or_scaled": "none",
            "other_tasks_cleared": "none; script refuses submission if the queue is non-empty",
            "service_changes": "none",
            "recovery_exit_code": 0 if FAILURE is None else 1,
        },
        "task_count": len(TASKS),
        "successful_task_count": sum(record["status"] == "success" for record in TASKS),
    }
    (RUN / "deployment.json").write_text(json.dumps(deployment, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    lines = [
        "# H3 视频热稳定性实验部署记录",
        "",
        f"- 测试开始：`{deployment['test_start_time']}`",
        f"- 测试结束：`{deployment['test_end_time']}`",
        f"- 状态：`{STATUS}`",
        f"- 失败：`{FAILURE}`",
        "- 部署方式：沿用现有用户级 `comfyui.service`；本机单卡、非容器、非分布式。",
        "- 服务变更：未修改模型、服务、驱动、启动参数或他人任务；未执行腾退。",
        "- 容器、NVLink、TP/PP、KV dtype、推测解码、Engram：均不适用。",
        "- 服务就绪耗时：服务在实验前已运行，无法取得本轮启动到就绪耗时。",
        "- `/v1/models`：ComfyUI 不提供；使用 `/system_stats`、`/queue`、节点信息、WebSocket 和首条解码视频校验。",
        "- 进风室温、室温和外置风扇状态：现场未确认，均标为未知；未臆测、未改动。",
        "- 离线环境变量：未更改，继承现有服务，未独立确认。",
        "- Turbo LoRA：工作流未引用，关闭。",
        f"- 选档：`{json.dumps(SELECTED, ensure_ascii=False)}`",
        f"- 热身后执行时间中位数 T0：`{T0}` 秒",
        f"- 任务数：`{len(TASKS)}`；成功：`{deployment['successful_task_count']}`",
        "",
        "## 四阶段快照",
        "",
    ]
    for item in SNAPSHOTS:
        lines.append(f"- `{item['time']}` {item['phase']}")
    lines += [
        "",
        "## 证据",
        "",
        "- `gpu-memory.log`：四阶段完整 `nvidia-smi`、统一内存、swap、磁盘、服务、队列和进程快照。",
        "- `server.log`：本轮 ComfyUI journal。",
        "- `maintenance.log`：队列与保护检查。",
        "- `config.json`：服务、工作流、节点和系统配置。",
        "- `model-hashes.json`：四个实际权重文件的大小和 SHA-256。",
        "- `tasks.jsonl`：逐任务提交、节点事件、完成、文件与解码结果。",
        "- `phases.jsonl`：阶段切换。",
        "- `gpu-samples.jsonl`：约 2 秒间隔 GPU 样本。",
        "",
        "原始视频保留在远端 ComfyUI output 目录，未全部复制到本地。",
        "",
    ]
    (RUN / "deployment.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    global STATUS, FAILURE, SELECTED, T0
    signal.signal(signal.SIGTERM, lambda signum, frame: (_ for _ in ()).throw(KeyboardInterrupt("SIGTERM")))
    hashes = []
    try:
        if external_queue_present():
            raise RuntimeError("ComfyUI queue is not empty at experiment start")
        with (RUN / "maintenance.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{iso()} start; queue empty; no service or model changes\n")
        snapshot("测试前：现有服务空闲，实验脚本启动后")
        hashes = capture_evidence()
        set_phase("api-validation", {"width": 640, "height": 352, "length": 39, "steps": 4})
        validation = []
        for index in range(3):
            record = run_task("validation-4step", {"name": "validated-640x352-39f-4step", "width": 640, "height": 352, "length": 39, "steps": 4}, index, SEED_BASE + index, PROMPTS[index], "api-validation")
            validation.append(record)
            check_failures(validation)
        if any(record["status"] != "success" for record in validation):
            raise RuntimeError("validated 4-step workflow did not pass")
        snapshot("服务就绪：API、节点事件和视频解码复核后")
        results = []
        results.append(candidate_tier("640x352-39f-8step", 640, 352, 39, 8, SEED_BASE + 1000))
        results.append(candidate_tier("960x544-39f-8step", 960, 544, 39, 8, SEED_BASE + 2000))
        available = command(["free", "-b"], check=True).stdout
        if disk_available_gib() > 20:
            results.append(candidate_tier("960x544-124f-8step", 960, 544, 124, 8, SEED_BASE + 3000))
        (RUN / "selection.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        valid = [result for result in results if result["valid"]]
        if not valid:
            fallback = {"name": "validated-640x352-39f-4step", "width": 640, "height": 352, "length": 39, "steps": 4}
            durations = [record["execution_seconds"] for record in validation if record["status"] == "success"]
            SELECTED = {"tier": fallback, "reason": "all candidates failed; validated tier fallback", "median_execution_seconds": statistics.median(durations)}
            T0 = SELECTED["median_execution_seconds"]
        else:
            chosen = sorted(valid, key=lambda result: (-(result["average_power"] or 0), result["median_execution_seconds"]))[0]
            SELECTED = {"tier": chosen["tier"], "reason": "highest continuous average GPU power among valid tiers; ties use shorter median", "average_power": chosen["average_power"], "median_execution_seconds": chosen["median_execution_seconds"], "videos_per_30_minutes": chosen["videos_per_30_minutes"]}
            T0 = chosen["median_execution_seconds"]
        (RUN / "selected.json").write_text(json.dumps(SELECTED, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        set_phase("idle-baseline", {"seconds": 900, "model_residency": "requested by leaving queue empty; no explicit pin API available"})
        baseline = []
        baseline_start = time.monotonic()
        while time.monotonic() - baseline_start < 900:
            sample = protection_sample()
            baseline.append(sample)
            time.sleep(60)
        (RUN / "idle-baseline.json").write_text(json.dumps(baseline, indent=2, sort_keys=True), encoding="utf-8")
        tier = SELECTED["tier"]
        formal_start = time.monotonic()
        set_phase("formal-start", {"T0": T0, "tier": tier})
        snapshot("负载中：正式测试首个任务提交前")
        stage_defs = [
            ("ramp-25", 0, 600, 3 * T0),
            ("ramp-50", 600, 1200, T0),
            ("ramp-75", 1200, 1800, T0 / 3),
            ("full", 1800, 7200, 0),
        ]
        formal = []
        index = 0
        while True:
            elapsed = time.monotonic() - formal_start
            if elapsed >= 7200:
                break
            stage = next(item for item in stage_defs if item[1] <= elapsed < item[2])
            record = run_task("formal", tier, index, SEED_BASE + 10_000 + index, PROMPTS[index % len(PROMPTS)], stage[0])
            formal.append(record)
            check_failures(formal)
            completed = time.monotonic() - formal_start
            if completed >= 7200:
                record["crossed_120_minute_boundary"] = True
                break
            next_stage = next(item for item in stage_defs if item[1] <= completed < item[2])
            record["stage_at_completion"] = next_stage[0]
            record["crossed_stage_boundary"] = stage[0] != next_stage[0]
            if next_stage[3] > 0:
                set_phase(next_stage[0], {"elapsed_seconds": completed, "wait_after_next": next_stage[3]})
                wait_until = min(completed + next_stage[3], 7200)
                while time.monotonic() - formal_start < wait_until:
                    time.sleep(min(5, max(0, wait_until - (time.monotonic() - formal_start))))
            index += 1
        set_phase("release", {"formal_submit_seconds": time.monotonic() - formal_start})
        snapshot("测试进行中：正式提交窗口结束且队列释放后")
        cooldown_start = time.monotonic()
        set_phase("cooldown", {"seconds": 1800})
        cooldown = []
        marks = {1, 5, 10, 20, 30}
        next_sample = 0
        while time.monotonic() - cooldown_start < 1800:
            minute = int((time.monotonic() - cooldown_start) // 60)
            if minute >= next_sample:
                sample = protection_sample()
                sample["cooldown_minute"] = minute
                cooldown.append(sample)
                next_sample = minute + 1
            time.sleep(5)
        (RUN / "cooldown.json").write_text(json.dumps(cooldown, indent=2, sort_keys=True), encoding="utf-8")
        snapshot("测试结束：队列为空；未执行容器清理，现有服务保持运行")
        STATUS = "completed"
    except BaseException as exc:
        FAILURE = repr(exc)
        STATUS = "failed"
        (RUN / "failure.txt").write_text(traceback.format_exc(), encoding="utf-8")
        try:
            snapshot("异常退出：当前现场状态")
        except Exception:
            pass
        raise
    finally:
        try:
            journal = command(["journalctl", "--user", "-u", "comfyui", "--since", iso(START_WALL), "--no-pager"], timeout=120)
            (RUN / "server.log").write_text(journal.stdout + journal.stderr, encoding="utf-8")
            with (RUN / "maintenance.log").open("a", encoding="utf-8") as handle:
                handle.write(f"{iso()} end; status={STATUS}; failure={FAILURE}; queue={json.dumps(queue_state())}\n")
            write_deployment(hashes)
            (RUN / "finished").write_text(iso(), encoding="utf-8")
        except Exception as exc:
            (RUN / "finalization-error.txt").write_text(traceback.format_exc() + "\n" + repr(exc), encoding="utf-8")


if __name__ == "__main__":
    main()
