#!/usr/bin/env python3
"""GPU smoke test: verify CUDA torch works and measure VRAM + a tiny workload.
Run with the ComfyUI venv python: tools/comfyui/venv/Scripts/python.exe tests/smoke_gpu.py
"""
import json
import time

import torch


def main():
    r = {"cuda_available": torch.cuda.is_available()}
    if not r["cuda_available"]:
        print(json.dumps(r))
        raise SystemExit(1)
    dev = torch.cuda.get_device_properties(0)
    r["device"] = dev.name
    r["total_vram_mb"] = round(dev.total_memory / 2**20)
    r["driver_cuda"] = torch.version.cuda
    torch.cuda.init()
    r["free_vram_mb_before"] = round(torch.cuda.mem_get_info()[0] / 2**20)
    # tiny workload: 2048x2048 matmul a few times
    a = torch.randn(2048, 2048, device="cuda")
    b = torch.randn(2048, 2048, device="cuda")
    t0 = time.time()
    for _ in range(20):
        c = a @ b
    torch.cuda.synchronize()
    r["matmul_20x_seconds"] = round(time.time() - t0, 3)
    r["peak_vram_mb"] = round(torch.cuda.max_memory_allocated() / 2**20)
    r["free_vram_mb_after"] = round(torch.cuda.mem_get_info()[0] / 2**20)
    del a, b, c
    torch.cuda.empty_cache()
    r["ok"] = True
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
