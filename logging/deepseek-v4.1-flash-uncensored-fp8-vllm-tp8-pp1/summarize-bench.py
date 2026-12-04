#!/usr/bin/env python3
import json, pathlib, argparse
p=argparse.ArgumentParser(); p.add_argument('directory'); a=p.parse_args()
keys=['completed','failed','duration','total_input_tokens','total_output_tokens','request_throughput','output_throughput','total_token_throughput','mean_ttft_ms','median_ttft_ms','p99_ttft_ms','mean_tpot_ms','median_tpot_ms','p99_tpot_ms','mean_itl_ms','median_itl_ms','p99_itl_ms']
for f in sorted(pathlib.Path(a.directory).glob('*.json')):
    x=json.loads(f.read_text()); print(json.dumps({'file':f.name,**{k:x.get(k) for k in keys if k in x}},ensure_ascii=False))
