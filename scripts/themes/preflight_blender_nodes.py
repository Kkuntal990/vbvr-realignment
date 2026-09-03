#!/usr/bin/env python3
"""Assert every Blender node type the renderer needs exists in this build. Exit 1 if not.

Run as ``blender --background --python-exit-code 1 --python preflight_blender_nodes.py``
before a render batch.

This exists because ``CompositorNodeTexNoise`` does not exist in Blender 4.3 -- the
compositor has no procedural noise node, only the shader side does -- and discovering that
cost a container image pull, an apt install, a Blender download and a full scene build
before the traceback appeared. The same check takes about ten seconds.

Node type names drift between Blender releases, and this renderer is pinned to a version it
downloads at job start rather than one it is built against, so the drift is a live risk on
every version bump rather than a one-off.
"""

import sys

import bpy

# Compositor nodes used by build_camera_response and setup_aov_compositor.
COMPOSITOR_NODES = (
    "CompositorNodeRLayers",
    "CompositorNodeComposite",
    "CompositorNodeLensdist",
    "CompositorNodeGlare",
    "CompositorNodeEllipseMask",
    "CompositorNodeBlur",
    "CompositorNodeMixRGB",
    "CompositorNodeTexture",
    "CompositorNodeMapRange",
    "CompositorNodeOutputFile",
)

# Shader nodes used by the material passes: wear, translucency, micro-bevel, light table.
SHADER_NODES = (
    "ShaderNodeBevel",
    "ShaderNodeEmission",
    "ShaderNodeNewGeometry",
    "ShaderNodeValToRGB",
    "ShaderNodeTexNoise",
    "ShaderNodeMixRGB",
    "ShaderNodeBsdfTranslucent",
    "ShaderNodeMixShader",
)

# Legacy texture datablock types. The compositor's only route to a procedural pattern.
TEXTURE_TYPES = ("NOISE",)


def main() -> int:
    """Instantiate every required node type and report what is missing.

    Returns:
        0 if everything resolved, 1 otherwise.
    """
    results: list[tuple[str, str]] = []

    scene = bpy.context.scene
    scene.use_nodes = True
    for node_type in COMPOSITOR_NODES:
        try:
            scene.node_tree.nodes.new(node_type)
            results.append((node_type, "ok"))
        except (RuntimeError, TypeError) as exc:
            results.append((node_type, f"MISSING ({exc})"))

    material = bpy.data.materials.new("preflight")
    material.use_nodes = True
    for node_type in SHADER_NODES:
        try:
            material.node_tree.nodes.new(node_type)
            results.append((node_type, "ok"))
        except (RuntimeError, TypeError) as exc:
            results.append((node_type, f"MISSING ({exc})"))

    for texture_type in TEXTURE_TYPES:
        try:
            bpy.data.textures.new(f"preflight_{texture_type}", type=texture_type)
            results.append((f"texture:{texture_type}", "ok"))
        except (RuntimeError, TypeError) as exc:
            results.append((f"texture:{texture_type}", f"MISSING ({exc})"))

    missing = [name for name, status in results if status != "ok"]
    print(f"Preflight on Blender {bpy.app.version_string}: {len(results)} checks", flush=True)
    for name, status in results:
        if status != "ok":
            print(f"  {name:34s} {status}", flush=True)
    if missing:
        print(f"PREFLIGHT FAILED: {len(missing)} missing -> {missing}", flush=True)
        return 1
    print("PREFLIGHT PASSED", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
