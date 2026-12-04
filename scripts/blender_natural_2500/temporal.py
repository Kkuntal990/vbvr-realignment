"""Replay measured per-frame colour states on source-bound identity surfaces."""

from __future__ import annotations

import engine_geometry as eg
import numpy as np


def set_opacity(material, alpha):
    """Apply a measured whole-object fade without eroding its geometry into fragments."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    mix = nodes.get("natural_measured_opacity")
    if mix is None:
        output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        surface = output.inputs["Surface"]
        if not surface.is_linked:
            raise ValueError(f"Opacity surface is unconnected: {material.name}")
        original = surface.links[0].from_socket
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.name = "natural_measured_opacity"
        links.new(transparent.outputs[0], mix.inputs[1])
        links.new(original, mix.inputs[2])
        links.new(mix.outputs[0], surface)
    mix.inputs[0].default_value = float(np.clip(alpha, 0, 1))


def set_identity_colour(material, rgb):
    """Change the identity tint, preserving construction textures and hardware slots."""
    colour = (*eg.srgb_to_linear(rgb), 1.0)
    if material is None or not material.use_nodes:
        raise ValueError("Animated identity has no editable material")
    nodes = material.node_tree.nodes
    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    changed = []
    if bsdf is not None:
        socket = bsdf.inputs["Base Color"]
        if socket.is_linked:
            tint = socket.links[0].from_node
            if tint.type == "HUE_SAT" and not tint.inputs["Color"].is_linked:
                # Upstream solid_material varies only value with noise; its colour
                # input is the identity tint, independently of the grain signal.
                tint.inputs["Color"].default_value = colour
                changed.append(tint.name + ".Color")
            elif tint.type == "MIX_RGB" and tint.blend_type == "MULTIPLY":
                if tint.inputs[1].is_linked:
                    raise ValueError(f"Identity colour is not a constant tint in {material.name}")
                tint.inputs[1].default_value = colour
                changed.append(tint.name + ".Color1")
            else:
                raise ValueError(f"No reviewed animated-tint path in {material.name}")
        else:
            socket.default_value = colour
            changed.append(bsdf.name + ".Base Color")
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = colour
    for node in nodes:
        if node.type == "EMISSION":
            if node.inputs["Color"].is_linked:
                raise ValueError(f"Animated light has an unreviewed colour link: {material.name}")
            node.inputs["Color"].default_value = colour
            changed.append(node.name + ".Color")
    if not changed:
        raise ValueError(f"No identity colour shader found: {material.name}")
    material.diffuse_color = colour
    return changed


def apply(builder, frame):
    """Source frame numbers remain authoritative; do not interpolate or invent transitions."""
    emissions = getattr(builder, "_natural_measured_emission", None)
    if emissions is None:
        emissions = builder._natural_measured_emission = []
        for runtime in builder.runtimes:
            timeline = {
                int(f): float(item["natural_emission"])
                for f, item in runtime.layer.frames.items()
                if "natural_emission" in item
            }
            if timeline:
                emissions.append((runtime, timeline))
        builder.record["temporal_measured_emission"] = [
            {"layer": runtime.layer.id, "strength_by_frame": timeline}
            for runtime, timeline in emissions
        ]
    for runtime, timeline in emissions:
        if frame not in timeline:
            continue
        material = runtime.obj.data.materials[0]
        bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        colour = runtime.layer.frames[frame]["rgb"]
        bsdf.inputs["Emission Color"].default_value = (*eg.srgb_to_linear(colour), 1.0)
        bsdf.inputs["Emission Strength"].default_value = timeline[frame]
    cache = getattr(builder, "_natural_temporal_colours", None)
    if cache is None:
        cache = builder._natural_temporal_colours = {}
        records = []
        for runtime in builder.runtimes:
            layer = runtime.layer
            if layer.kind != "track":
                continue
            timeline = {
                int(f): tuple(item.get("rgb", layer.rgb)) for f, item in layer.frames.items()
            }
            colors = np.asarray(list(timeline.values()), dtype=float)
            # Keep changes even when subtle: a dim/off transition can be task-bearing.
            if not len(colors) or np.max(np.ptp(colors, axis=0)) == 0:
                continue
            cache[layer.id] = {"runtime": runtime, "timeline": timeline, "last": None}
            records.append(
                {
                    "layer": layer.id,
                    "source_states": [
                        {"frame": f, "rgb": list(rgb)} for f, rgb in timeline.items()
                    ],
                    "method": "source frame colour on identity material; hardware unchanged",
                }
            )
        builder.record["temporal_identity_colours"] = records
    for entry in cache.values():
        rgb = entry["timeline"].get(frame)
        if rgb is None or rgb == entry["last"]:
            continue
        runtime = entry["runtime"]
        if not runtime.obj.data.materials:
            raise ValueError(f"Missing identity material for animated layer {runtime.layer.id}")
        set_identity_colour(runtime.obj.data.materials[0], rgb)
        entry["last"] = rgb
    opacity_cache = getattr(builder, "_natural_temporal_opacity", None)
    if opacity_cache is None:
        opacity_cache = builder._natural_temporal_opacity = []
        for runtime in builder.runtimes:
            timeline = {
                int(f): float(item["natural_opacity"])
                for f, item in runtime.layer.frames.items()
                if "natural_opacity" in item
            }
            if timeline:
                # A construction trim may share a material with an unrelated actor.
                # Fade only this object's surfaces, while preserving shared slots
                # among the parts of this one object.
                private = {}
                for obj in [runtime.obj] + [p.obj for p in runtime.parts]:
                    # The base renderer keyed hide_render from source presence.
                    # Blender re-evaluates that F-curve when rendering, undoing
                    # a later direct assignment. This measured fade timeline
                    # now owns visibility, so remove only that redundant curve.
                    animation = obj.animation_data
                    if animation and animation.action:
                        for curve in list(animation.action.fcurves):
                            if curve.data_path == "hide_render":
                                animation.action.fcurves.remove(curve)
                    if not hasattr(obj.data, "materials"):
                        continue
                    for index, material in enumerate(obj.data.materials):
                        key = material.as_pointer()
                        if key not in private:
                            private[key] = material.copy()
                            private[key].name = f"{runtime.layer.id}_fade_{material.name}"
                        obj.data.materials[index] = private[key]
                opacity_cache.append((runtime, timeline))
        builder.record["temporal_measured_opacity"] = [
            {"layer": r.layer.id, "frames": timeline, "geometry_constant_during_fade": True}
            for r, timeline in opacity_cache
        ]
    for runtime, timeline in opacity_cache:
        if frame in timeline:
            objects = [runtime.obj] + [p.obj for p in runtime.parts]
            # Fully transparent nested meshes can still hit Cycles' transparent
            # bounce limit, leaving dark stitching or rims. A source-absent body
            # must contribute neither visible surfaces nor shadows.
            absent = not runtime.layer.present(frame) or timeline[frame] <= 0.0
            for obj in objects:
                obj.hide_render = absent
                if hasattr(obj.data, "materials"):
                    for material in obj.data.materials:
                        set_opacity(material, timeline[frame])
