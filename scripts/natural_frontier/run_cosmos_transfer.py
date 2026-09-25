#!/usr/bin/env python3
"""Native Cosmos inference with undefined FPS for photographic transfer anchors.

The upstream transfer loader treats a PNG's placeholder 1 fps as the output FPS,
overriding the explicit sample rate. Return 0 for image anchors only so its
existing fallback uses sample_args.fps. No frame pixels, control videos, model
weights, sampler, or output writer are changed.
"""

import os
import time
from functools import wraps
from pathlib import Path
from typing import Any, Callable


def allowed_cpu_affinity(preferred: list[int], allowed: set[int]) -> list[int]:
    """Constrain a GPU's NUMA hint to this container's actually allowed CPUs."""
    if not allowed:
        raise ValueError("No CPUs allowed by the container")
    return sorted(set(preferred) & allowed or allowed)


def install_container_affinity_fix() -> None:
    """Respect container cpusets instead of applying host-wide NVML affinity."""
    from cosmos_framework.utils.device import Device

    original = Device.get_cpu_affinity
    if getattr(original, "_vbvr_container_affinity", False):
        return

    @wraps(original)
    def get_affinity(device: Any) -> list[int]:
        return allowed_cpu_affinity(original(device), set(os.sched_getaffinity(0)))

    get_affinity._vbvr_container_affinity = True
    Device.get_cpu_affinity = get_affinity


def photo_timing_reader(reader: Callable[..., Any]) -> Callable[..., Any]:
    """Keep native media loading, but a still image has no video timebase."""

    @wraps(reader)
    def read(path: Path, *args: Any, **kwargs: Any) -> Any:
        frames, fps, aspect, dimensions = reader(path, *args, **kwargs)
        if Path(path).suffix.lower() in {".png", ".jpg", ".jpeg"}:
            fps = 0.0
        return frames, fps, aspect, dimensions

    return read


def install_photo_timing_fix() -> None:
    """Patch only the transfer module's media-reader binding, not global readers."""
    from cosmos_framework.inference import transfer

    if not getattr(transfer.read_and_resize_media, "_vbvr_photo_timing_fixed", False):
        transfer.read_and_resize_media = photo_timing_reader(transfer.read_and_resize_media)
        transfer.read_and_resize_media._vbvr_photo_timing_fixed = True


def contiguous_transfer_inputs(kwargs: dict[str, Any]) -> dict[str, Any]:
    """Canonicalize storage only; preserve the logical C,T,H,W tensor values."""
    result = dict(kwargs)
    result["control_videos"] = [tensor.contiguous() for tensor in kwargs["control_videos"]]
    result["target_video"] = kwargs["target_video"].contiguous()
    return result


def install_transfer_upload_diagnostics() -> None:
    """Locate asynchronous CUDA errors and use contiguous real-control uploads."""
    import torch
    from cosmos_framework.inference import transfer

    original = transfer.build_transfer_batch
    if getattr(original, "_vbvr_upload_diagnostics", False):
        return

    @wraps(original)
    def build(**kwargs: Any) -> Any:
        print("PRE_TRANSFER_CUDA_SYNC_BEGIN", os.environ.get("LOCAL_RANK", "0"), flush=True)
        torch.cuda.synchronize()
        probe = torch.ones(1).cuda()
        torch.cuda.synchronize()
        del probe
        print("PRE_TRANSFER_CUDA_SYNC_PASS", os.environ.get("LOCAL_RANK", "0"), flush=True)
        prepared = contiguous_transfer_inputs(kwargs)
        for before, after in zip(
            [*kwargs["control_videos"], kwargs["target_video"]],
            [*prepared["control_videos"], prepared["target_video"]],
            strict=True,
        ):
            assert torch.equal(before, after), "Storage normalization changed control values"
            print(
                "TRANSFER_STORAGE",
                tuple(before.shape),
                str(before.dtype),
                before.stride(),
                after.stride(),
                flush=True,
            )
        output = original(**prepared)
        torch.cuda.synchronize()
        print("REAL_TRANSFER_UPLOAD_PASS", os.environ.get("LOCAL_RANK", "0"), flush=True)
        return output

    build._vbvr_upload_diagnostics = True
    transfer.build_transfer_batch = build


def progress_callback(
    callback: Callable[..., Any] | None, report: Callable[..., Any]
) -> Callable[..., None]:
    """Add observable step starts while preserving the native callback."""

    def step(index: int, total: int) -> None:
        if callback is not None:
            callback(index, total)
        report(index, total)

    return step


def install_sampler_progress() -> None:
    """Log real step boundaries even when native timed sections hide tqdm."""
    from cosmos_framework.model.generator.diffusion.samplers.unipc import UniPCSampler

    original = UniPCSampler.forward
    if getattr(original, "_vbvr_step_progress", False):
        return

    @wraps(original)
    def forward(sampler: Any, *args: Any, **kwargs: Any) -> Any:
        started = time.monotonic()

        def report(index: int, total: int) -> None:
            if os.environ.get("RANK", "0") == "0":
                print(
                    "DENOISE_STEP_START",
                    index + 1,
                    "of",
                    total,
                    "elapsed_seconds",
                    round(time.monotonic() - started, 2),
                    flush=True,
                )

        kwargs["step_callback"] = progress_callback(kwargs.get("step_callback"), report)
        result = original(sampler, *args, **kwargs)
        if os.environ.get("RANK", "0") == "0":
            print("DENOISE_SAMPLER_COMPLETE", round(time.monotonic() - started, 2), flush=True)
        return result

    forward._vbvr_step_progress = True
    UniPCSampler.forward = forward


if __name__ == "__main__":
    install_container_affinity_fix()
    install_photo_timing_fix()
    install_transfer_upload_diagnostics()
    install_sampler_progress()
    from cosmos_framework.scripts.inference import main

    main()
