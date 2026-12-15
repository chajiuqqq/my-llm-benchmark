import re

IP = re.compile(r'(?<![\w.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2})(?![\w.])')
CREDENTIAL = re.compile(r'(?im)(?:^\s*(?:[\w-]*[-_])?(?:password|api[-_]?key|auth[-_]?token|secret)\s*[:=]\s*["\']?[A-Za-z0-9_/-]{8,}|\b(?:(?:ghp_|glpat-|sk-)[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{24,})|\bBearer\s+[A-Za-z0-9_.-]{16,})')


def clean(value, deployments):
    value = value.replace('172.200.9.163', 'benchmark-host.invalid').replace('gb3admin', 'benchmark-node')
    for alias, original in deployments.items():
        value = value.replace(original, alias)
    value = IP.sub('benchmark-host.invalid', value)
    value = re.sub(r'\b(?:pindev|devv)@', 'user@', value)
    value = re.sub(r'/home/(?:pindev|devv|dev)(?=/)', '/home/user', value)
    value = re.sub(r'\bGPU-[A-Fa-f0-9-]{36}\b', 'GPU-REDACTED', value)
    return re.sub(r'\b(?:aiserver03|aitopatom-ae7f)\b', 'benchmark-node', value)
