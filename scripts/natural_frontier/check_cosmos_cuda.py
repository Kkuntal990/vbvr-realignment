#!/usr/bin/env python3
"""Test actual-size GPU control uploads after NCCL setup, before model loading."""

import json
import os
from pathlib import Path

import torch
import torch.distributed as dist


def main() -> None:
    """Exercise allocation/upload under weight-like pressure, without a model."""
    rank = int(os.environ.get("LOCAL_RANK", "0"))
    torch.cuda.set_device(rank)
    distributed = int(os.environ.get("WORLD_SIZE", "1")) > 1
    if distributed:
        from cosmos_framework.utils import distributed as native_distributed
        from run_cosmos_transfer import install_container_affinity_fix

        install_container_affinity_fix()
        os.environ.setdefault("TORCH_NCCL_HEARTBEAT_TIMEOUT_SEC", "120")
        native_distributed.init()
        token = torch.ones(1, device="cuda")
        dist.all_reduce(token)
        torch.cuda.synchronize()
    # Approximate the observed 17.8 GiB/card residency before transfer upload.
    resident = torch.zeros(17 * 1024**3, dtype=torch.uint8, device="cuda")
    cpu_control = torch.zeros((1, 3, 145, 640, 640), dtype=torch.float32)
    controls = [cpu_control.cuda().to(dtype=torch.bfloat16) for _ in range(3)]
    torch.cuda.synchronize()
    del controls, cpu_control
    from cosmos_framework.inference.vision import read_and_resize_media, uint8_to_normalized_float

    for stream in ("edge", "appearance"):
        frames, *_ = read_and_resize_media(
            Path(f"/outputs/natural-v2v-codex/input/G-12/{stream}.mp4"),
            resolution="480",
            aspect_ratio="1,1",
            max_frames=145,
        )
        normalized = uint8_to_normalized_float(frames)
        canonical = normalized.contiguous()
        assert torch.equal(normalized, canonical)
        uploaded = canonical.unsqueeze(0).cuda()
        torch.cuda.synchronize()
        assert torch.equal(uploaded.cpu().squeeze(0), normalized)
        print(
            "REAL_CONTROL_UPLOAD_PREFLIGHT_PASS", rank, stream, tuple(normalized.shape), flush=True
        )
        del uploaded, canonical, normalized, frames
    print(
        "CUDA_UPLOAD_PREFLIGHT_PASS",
        rank,
        torch.cuda.get_device_name(),
        "peak_GiB",
        torch.cuda.max_memory_allocated() / 1024**3,
        flush=True,
    )
    report = {
        "status": "PASS",
        "rank": rank,
        "gpu": torch.cuda.get_device_name(),
        "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
        "allowed_cpus": sorted(os.sched_getaffinity(0)),
        "allocator": os.environ.get("PYTORCH_CUDA_ALLOC_CONF"),
        "torch": torch.__version__,
    }
    report_path = (
        Path("/outputs/natural-v2v-codex/logs")
        / f"cuda-preflight-{os.environ['HOSTNAME']}-rank{rank}.json"
    )
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    del resident
    torch.cuda.empty_cache()
    if distributed:
        dist.destroy_process_group()


if __name__ == "__main__":
    main()
