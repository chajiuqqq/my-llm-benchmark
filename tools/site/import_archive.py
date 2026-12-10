"""Stage only the evidence selected for publication."""
import re
from pathlib import Path

from catalog import DEPLOYMENTS, PRO6000, ORIGINAL, NVFP4, UNCENSORED, VISION1, VISION2, GB10

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
RECORDS = {
    'qwen4-gb10': 'gb10-qwen4-35b-a3b-vllm-tp1-pp1',
    'qwen4-pro6000': 'pro6000-qwen4-35b-a3b-vllm-tp1-pp1',
    'qwen36-pro6000': 'pro6000-qwen3.6-35b-a3b-nvfp4-vllm-tp1-pp1',
    PRO6000: 'pro6000-deepseek-v4-flash-vllm-tp2-pp1',
    ORIGINAL: 'pro5000-deepseek-v4.1-flash-vllm-tp8-pp1',
    NVFP4: 'pro5000-deepseek-v4.1-flash-nvfp4-vllm-tp8-pp1',
    UNCENSORED: 'pro5000-deepseek-v4.1-flash-uncensored-fp8-vllm-tp8-pp1',
    VISION1: 'pro6000-deepseek-v4-flash-vision-vllm-tp2-pp1-v1-gpu45',
    VISION2: 'pro6000-deepseek-v4-flash-vision-vllm-tp2-pp1',
    GB10: 'gb10-qwen3.6-35b-a3b-vllm-tp1-pp1',
}
IP = re.compile(r'(?<![\w.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})(?![\w.])')
CREDENTIAL = re.compile(r'(?im)(?:^\s*(?:[\w-]*[-_])?(?:password|api[-_]?key|auth[-_]?token|secret)\s*[:=]\s*["\']?[A-Za-z0-9_/-]{8,}|\b(?:(?:ghp_|glpat-|sk-)[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{24,})|\bBearer\s+[A-Za-z0-9_.-]{16,})')


def clean(value):
    for alias, original in DEPLOYMENTS.items():
        value = value.replace(original, alias)
    value = IP.sub('benchmark-host.invalid', value)
    value = re.sub(r'\b(?:pindev|devv)@', 'user@', value)
    value = re.sub(r'/home/(?:pindev|devv|dev)(?=/)', '/home/user', value)
    value = re.sub(r'\bGPU-[A-Fa-f0-9-]{36}\b', 'GPU-REDACTED', value)
    return re.sub(r'\b(?:aiserver03|aitopatom-ae7f)\b', 'benchmark-node', value)


def import_archive(archive):
    for name in (TOOLS / 'evidence-files.txt').read_text().splitlines():
        rel = Path(name)
        group = rel.parts[0]
        if group in RECORDS:
            source = ROOT / 'logging' / RECORDS[group] / Path(*rel.parts[1:])
        elif group in {'knowledge-benchmarks', 'test-archive'}:
            source = ROOT / 'reports' / rel
        elif group == 'benchmark':
            source = ROOT / rel
        else:
            source = ROOT / 'reports/model-weight-kv-size-comparison' / rel
        target = archive / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if rel.suffix == '.png':
            target.write_bytes(source.read_bytes())
        else:
            value = clean(source.read_text(encoding='utf-8', errors='replace'))
            if CREDENTIAL.search(value):
                raise ValueError(f'检查疑似凭据后再导入 {rel}')
            target.write_text(value, encoding='utf-8')
