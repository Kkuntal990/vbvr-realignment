"""Small extensions that keep the DAR reproduction on VideoX-Fun's public trainer."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import torch
from videox_fun.data import ImageVideoControlDataset, process_pose_file
from videox_fun.models.wan_camera_adapter import SimpleAdapter

DAR_GEOMETRY_CHANNELS = 9
DAR_CONTROL_CHANNELS = 33


class DarImageVideoControlDataset(ImageVideoControlDataset):
    """Camera-control dataset with an aligned raw nine-channel geometry tensor.

    Smoke inputs are normalized to exactly 81 frames before training.  Consequently the
    base dataset samples every frame and this attachment remains synchronized without
    reaching into VideoX-Fun's private random-index state.
    """

    def _resolve(self, value: str) -> Path:
        path = Path(value)
        if path.is_absolute() or self.data_root is None:
            return path
        return Path(self.data_root) / path

    def get_batch(self, index: int) -> tuple[Any, ...]:
        """Load RGB through upstream while bypassing its broken camera-TXT branch.

        At the pinned VideoX-Fun revision the non-bucket camera branch resizes the
        *spatial* Pluecker height to the number of video frames and accesses the video
        reader after deleting it.  DAR uses a separate ``camera_file_path`` and loads it
        below, so the ordinary control slot can safely contain the target video here.
        """
        camera_enabled = self.enable_camera_info
        self.enable_camera_info = False
        try:
            return super().get_batch(index)
        finally:
            self.enable_camera_info = camera_enabled

    def __getitem__(self, index: int) -> dict[str, Any]:
        sample = super().__getitem__(index)
        # Upstream always inserts ``subject_image=None`` when subject conditioning is
        # disabled.  Its trainer uses PyTorch's default collator, which cannot collate
        # None even at batch size one.  The training path never reads this field unless
        # subject conditioning is enabled, so omit the unused null value.
        if sample.get("subject_image") is None:
            sample.pop("subject_image", None)
        # The upstream non-bucket loader also omits the reference tensor required by
        # ``control_camera_ref``; its bucket collator normally derives this same value.
        # Our smoke fixes the reference policy to the first frame, so construct the
        # equivalent [1,C,H,W] tensor directly without another decode or transform.
        sample.setdefault("ref_pixel_values", sample["pixel_values"][:1].clone())
        sample.setdefault("clip_idx", 0)
        record = self.dataset[int(sample["idx"]) % len(self.dataset)]
        camera_path = self._resolve(record["camera_file_path"])
        camera = process_pose_file(
            str(camera_path),
            width=self.video_sample_size[1],
            height=self.video_sample_size[0],
        )
        if camera.shape[0] != sample["pixel_values"].shape[0]:
            raise ValueError(
                f"{camera_path}: {camera.shape[0]} camera frames != "
                f"{sample['pixel_values'].shape[0]} RGB frames"
            )
        camera_tensor = camera if torch.is_tensor(camera) else torch.from_numpy(camera)
        camera_tensor = camera_tensor.permute(0, 3, 1, 2).contiguous()
        sample["control_camera_values"] = self.video_transforms_camera(camera_tensor)

        geometry_path = self._resolve(record["dar_geometry_path"])
        with np.load(geometry_path) as archive:
            geometry = np.asarray(archive["geometry"], dtype=np.float32)
        if geometry.ndim != 4 or geometry.shape[-1] != DAR_GEOMETRY_CHANNELS:
            raise ValueError(f"{geometry_path}: expected [F,H,W,9], got {geometry.shape}")
        if geometry.shape[0] != sample["pixel_values"].shape[0]:
            raise ValueError(
                f"{geometry_path}: {geometry.shape[0]} geometry frames != "
                f"{sample['pixel_values'].shape[0]} RGB frames"
            )
        tensor = torch.from_numpy(geometry).permute(0, 3, 1, 2).contiguous()
        if self.enable_bucket:
            sample["dar_geometry_values"] = tensor.permute(0, 2, 3, 1).numpy()
        else:
            sample["dar_geometry_values"] = self.video_transforms_camera(tensor)
        return sample


def widen_camera_adapter(transformer: torch.nn.Module) -> None:
    """Replace Wan's 24-channel adapter with DAR's 33-channel adapter.

    The pretrained camera slice and residual blocks are copied exactly.  The nine new
    geometry-channel weights are zero initialized, so step zero is functionally identical
    to the published camera-control checkpoint.
    """
    old = transformer.control_adapter
    if old is None:
        raise ValueError("the base transformer has no camera control adapter")
    if int(transformer.config.in_dim_control_adapter) == DAR_CONTROL_CHANNELS:
        return
    if int(transformer.config.in_dim_control_adapter) != 24:
        raise ValueError(
            f"expected a 24-channel Wan camera adapter, got "
            f"{transformer.config.in_dim_control_adapter}"
        )
    downscale = int(transformer.config.downscale_factor_control_adapter)
    patch = tuple(int(value) for value in transformer.config.patch_size[1:])
    widened = SimpleAdapter(
        DAR_CONTROL_CHANNELS,
        int(transformer.config.dim),
        kernel_size=patch,
        stride=patch,
        downscale_factor=downscale,
    ).to(device=old.conv.weight.device, dtype=old.conv.weight.dtype)
    with torch.no_grad():
        widened.conv.weight.zero_()
        widened.conv.bias.copy_(old.conv.bias)
        widened.conv.weight[:, : old.conv.weight.shape[1]].copy_(old.conv.weight)
        widened.residual_blocks.load_state_dict(old.residual_blocks.state_dict())
    transformer.control_adapter = widened
    if hasattr(transformer, "register_to_config"):
        transformer.register_to_config(in_dim_control_adapter=DAR_CONTROL_CHANNELS)
    else:
        transformer.config.in_dim_control_adapter = DAR_CONTROL_CHANNELS


def geometry_on_latent_grid(values: torch.Tensor) -> torch.Tensor:
    """Convert ``[B,F,9,H,W]`` source geometry to ``[B,9,F_lat,H,W]``."""
    if values.ndim != 5 or values.shape[2] != DAR_GEOMETRY_CHANNELS:
        raise ValueError(f"expected [B,F,9,H,W], got {tuple(values.shape)}")
    if (values.shape[1] - 1) % 4:
        raise ValueError(f"DAR expects 4n+1 frames, got {values.shape[1]}")
    return values[:, ::4].transpose(1, 2).contiguous()


def save_dar_adapter(transformer: torch.nn.Module, path: str | os.PathLike[str]) -> None:
    """Save the fully trained widened adapter independently of the LoRA checkpoint."""
    from safetensors.torch import save_file

    state = {
        key: value.detach().cpu().contiguous()
        for key, value in transformer.control_adapter.state_dict().items()
    }
    save_file(state, str(path), metadata={"format": "pt", "in_dim": "33"})


def load_dar_adapter(transformer: torch.nn.Module, path: str | os.PathLike[str]) -> None:
    """Widen a base camera adapter and load a trained DAR adapter checkpoint."""
    from safetensors.torch import load_file

    widen_camera_adapter(transformer)
    transformer.control_adapter.load_state_dict(load_file(str(path)), strict=True)
