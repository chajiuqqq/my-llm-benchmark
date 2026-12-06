import importlib.metadata as m
import json, pathlib
for package in ['vllm','torch','transformers','b12x']:
    try: print(package, m.version(package))
    except m.PackageNotFoundError: pass
import torch
print('cuda',torch.version.cuda,'gpu',torch.cuda.get_device_name(0),'capability',torch.cuda.get_device_capability(0))
a=torch.ones(16,device='cuda'); print('cuda smoke sum',a.sum().item())
import vllm
root=pathlib.Path(vllm.__file__).parent
for relative in ['model_executor/models/registry.py','engine/arg_utils.py']:
    p=root/relative
    print(relative)
    for i,line in enumerate(p.read_text().splitlines(),1):
        if any(s in line.lower() for s in ['deepseekv41','deepseek_v41','engram']): print(i,line)
