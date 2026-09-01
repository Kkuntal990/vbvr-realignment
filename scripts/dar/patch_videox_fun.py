#!/usr/bin/env python3
"""Patch a pinned VideoX-Fun checkout with the minimal DAR training hooks.

The upstream trainer remains authoritative.  This script makes auditable changes:
load the aligned geometry dataset, widen the adapter, unfreeze it alongside PEFT LoRA,
concatenate geometry after camera temporal packing, and save the adapter with each LoRA.
It also guards imports for unrelated self-forcing models that require newer PyTorch APIs;
the pinned Wan control model does not use those classes.
Every replacement is count-checked so an upstream drift fails before consuming GPUs.
"""

# The count-checked patches intentionally contain exact long upstream source lines.
# ruff: noqa: E501

from __future__ import annotations

import argparse
from pathlib import Path

PINNED_VIDEOX_FUN_SHA = "6f3fb60dad9b6a60ff6f962e62cffa11cafb084b"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    """Replace exactly one source fragment or fail with a useful label."""
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one anchor, found {count}")
    return text.replace(old, new, 1)


def patch_trainer(root: Path) -> Path:
    """Create ``train_dar_lora.py`` beside the upstream control-LoRA trainer."""
    source = root / "scripts/wan2.2_fun/train_control_lora.py"
    destination = source.with_name("train_dar_lora.py")
    text = source.read_text()

    text = replace_once(
        text,
        "from videox_fun.utils.utils import (calculate_dimensions, get_image_latent,\n",
        "from scripts.dar.videox_fun_bridge import (\n"
        "    DarImageVideoControlDataset, geometry_on_latent_grid,\n"
        "    save_dar_adapter, widen_camera_adapter,\n"
        ")\n"
        "from videox_fun.utils.utils import (calculate_dimensions, get_image_latent,\n",
        "bridge import",
    )
    text = replace_once(
        text,
        "    ).to(weight_dtype)\n\n    # Freeze vae and text_encoder",
        "    ).to(weight_dtype)\n"
        "    widen_camera_adapter(transformer3d)\n\n"
        "    # Freeze vae and text_encoder",
        "adapter widening",
    )
    text = replace_once(
        text,
        "        transformer3d = inject_adapter_in_model(lora_config, transformer3d)\n\n"
        "        network = None",
        "        transformer3d = inject_adapter_in_model(lora_config, transformer3d)\n"
        "        transformer3d.control_adapter.requires_grad_(True)\n\n"
        "        network = None",
        "adapter unfreeze",
    )
    text = replace_once(
        text,
        "    train_dataset = ImageVideoControlDataset(\n",
        "    train_dataset = DarImageVideoControlDataset(\n",
        "DAR dataset",
    )
    text = replace_once(
        text,
        '        enable_camera_info=args.train_mode == "control_camera_ref"\n'
        "    )",
        '        enable_camera_info=args.train_mode == "control_camera_ref",\n'
        "        enable_inpaint=args.add_inpaint_info,\n"
        "    )",
        "inpaint dataset passthrough",
    )
    text = replace_once(
        text,
        '                if args.train_mode == "control_camera_ref":\n'
        '                    control_camera_values = batch["control_camera_values"].to(weight_dtype)\n',
        '                if args.train_mode == "control_camera_ref":\n'
        '                    control_camera_values = batch["control_camera_values"].to(weight_dtype)\n'
        '                    dar_geometry_values = batch["dar_geometry_values"].to(weight_dtype)\n',
        "geometry batch",
    )
    text = replace_once(
        text,
        "                        control_camera_latents = control_camera_latents.transpose(1, 2)\n"
        '                            \n                    if args.train_mode != "control":',
        "                        control_camera_latents = control_camera_latents.transpose(1, 2)\n"
        "                        dar_geometry_latents = geometry_on_latent_grid(dar_geometry_values)\n"
        "                        if dar_geometry_latents.shape[2:] != control_camera_latents.shape[2:]:\n"
        "                            dar_geometry_latents = F.interpolate(\n"
        "                                dar_geometry_latents, size=control_camera_latents.shape[2:],\n"
        '                                mode="trilinear", align_corners=False,\n'
        "                            )\n"
        "                        control_camera_latents = torch.cat(\n"
        "                            [control_camera_latents, dar_geometry_latents], dim=1\n"
        "                        )\n"
        '                            \n                    if args.train_mode != "control":',
        "geometry concatenation",
    )

    checkpoint_save = (
        "                                save_model(safetensor_save_path, network_state_dict)\n\n"
        "                                safetensor_kohya_format_save_path"
    )
    checkpoint_save_dar = (
        "                                save_model(safetensor_save_path, network_state_dict)\n"
        "                                save_dar_adapter(\n"
        "                                    accelerator.unwrap_model(transformer3d),\n"
        '                                    os.path.join(args.output_dir, f"dar-adapter-{global_step}.safetensors"),\n'
        "                                )\n\n"
        "                                safetensor_kohya_format_save_path"
    )
    text = replace_once(text, checkpoint_save, checkpoint_save_dar, "step adapter save")

    final_save = (
        "                save_model(safetensor_save_path, network_state_dict)\n\n"
        "                safetensor_kohya_format_save_path"
    )
    final_save_dar = (
        "                save_model(safetensor_save_path, network_state_dict)\n"
        "                save_dar_adapter(\n"
        "                    accelerator.unwrap_model(transformer3d),\n"
        '                    os.path.join(args.output_dir, f"dar-adapter-{global_step}.safetensors"),\n'
        "                )\n\n"
        "                safetensor_kohya_format_save_path"
    )
    text = replace_once(text, final_save, final_save_dar, "final adapter save")
    destination.write_text(text)
    return destination


def patch_pipeline(root: Path) -> Path:
    """Teach the public pipeline to accept an already packed 33-channel DAR tensor."""
    path = root / "videox_fun/pipeline/pipeline_wan2_2_fun_control.py"
    text = path.read_text()
    text = replace_once(
        text,
        "        control_camera_video: Union[torch.FloatTensor] = None,\n"
        "        start_image: Union[torch.FloatTensor] = None,",
        "        control_camera_video: Union[torch.FloatTensor] = None,\n"
        "        packed_camera_geometry_control: Union[torch.FloatTensor] = None,\n"
        "        start_image: Union[torch.FloatTensor] = None,",
        "pipeline argument",
    )
    text = replace_once(
        text,
        "        # Prepare mask latent variables\n"
        "        if control_camera_video is not None:\n"
        "            control_latents = None",
        "        # Prepare camera/DAR control.  A packed DAR tensor is already on the\n"
        "        # temporal latent grid and must not be folded into channels a second time.\n"
        "        if packed_camera_geometry_control is not None:\n"
        "            control_latents = None\n"
        "            control_camera_latents = packed_camera_geometry_control\n"
        "            if control_camera_latents.shape[1] != 33:\n"
        "                raise ValueError(\n"
        '                    f"packed DAR control needs 33 channels, got {control_camera_latents.shape}"\n'
        "                )\n"
        "        elif control_camera_video is not None:\n"
        "            control_latents = None",
        "packed pipeline control",
    )
    text = text.replace(
        "                if control_camera_video is not None:\n"
        "                    control_latents_input = None",
        "                if packed_camera_geometry_control is not None or control_camera_video is not None:\n"
        "                    control_latents_input = None",
        1,
    )
    if "packed_camera_geometry_control is not None or control_camera_video is not None" not in text:
        raise RuntimeError("denoising condition anchor was not patched")
    path.write_text(text)
    return path


def patch_model_imports(root: Path) -> Path:
    """Make optional, unused self-forcing models genuinely optional on PyTorch 2.4."""
    path = root / "videox_fun/models/__init__.py"
    text = path.read_text()
    text = replace_once(
        text,
        "from .wan_transformer3d_lingbot_world_fast import \\\n"
        "    WanTransformer3DModel_LingbotWorldFast",
        "try:\n"
        "    from .wan_transformer3d_lingbot_world_fast import \\\n"
        "        WanTransformer3DModel_LingbotWorldFast\n"
        "except ModuleNotFoundError:\n"
        "    WanTransformer3DModel_LingbotWorldFast = None",
        "optional LingBot fast import",
    )
    text = replace_once(
        text,
        "from .wan_transformer3d_self_forcing import WanTransformer3DModel_SelfForcing",
        "try:\n"
        "    from .wan_transformer3d_self_forcing import WanTransformer3DModel_SelfForcing\n"
        "except ModuleNotFoundError:\n"
        "    WanTransformer3DModel_SelfForcing = None",
        "optional self-forcing import",
    )
    path.write_text(text)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    print(patch_model_imports(args.checkout))
    print(patch_trainer(args.checkout))
    print(patch_pipeline(args.checkout))


if __name__ == "__main__":
    main()
