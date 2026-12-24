#!/usr/bin/env python3
"""Exercise Base Color extraction with small fake Blender node objects.

This does not replace running DA_OT_Diagnostic in Blender, but it checks that
both a flat RGB value and a directly connected image filename survive JSON
conversion without assigning semantic roles to other image nodes.
"""
import ast
import os
import sys
from types import SimpleNamespace


path = sys.argv[1] if len(sys.argv) > 1 else "animation_apply.py"
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()
module = ast.parse(source, filename=path)
required = {
    "_diagnostic_key", "_diagnostic_value", "_diagnostic_link",
    "_diagnostic_image", "_diagnostic_upstream_images", "_diagnostic_base_color",
}
functions = [node for node in module.body
             if isinstance(node, ast.FunctionDef) and node.name in required]
found = {node.name for node in functions}
if found != required:
    missing = sorted(required - found)
    raise SystemExit(f"Missing diagnostic helpers: {missing}")
namespace = {
    "os": os,
    "bpy": SimpleNamespace(path=SimpleNamespace(abspath=lambda value: value)),
    "VRTOON_CEL_LOOK_GROUP_NAME": "VRToon Cel Look",
}
exec(compile(ast.Module(body=functions, type_ignores=[]), path, "exec"), namespace)


class FakeSocket:
    def __init__(self, name, default_value=None):
        self.name = name
        self.identifier = name.replace(" ", "_")
        self.type = "RGBA"
        self.default_value = default_value
        self.links = []
        self.is_linked = False


class FakeNode:
    def __init__(self, name, node_type, bl_idname, inputs=(), outputs=(), image=None):
        self.name = name
        self.label = ""
        self.type = node_type
        self.bl_idname = bl_idname
        self.inputs = list(inputs)
        self.outputs = list(outputs)
        self.image = image
        self.node_tree = None


checks = []

# Flat material RGB is present even when no image is linked.
flat_color = FakeSocket("Base Color", (0.2, 0.4, 0.6, 1.0))
flat_shader = FakeNode("Principled BSDF", "BSDF_PRINCIPLED",
                       "ShaderNodeBsdfPrincipled", inputs=[flat_color])
flat = namespace["_diagnostic_base_color"](
    SimpleNamespace(nodes=[flat_shader]))
checks.append((flat["rgb_defaults"] == [[0.2, 0.4, 0.6]], "flat Base Color RGB is recorded"))
checks.append((not flat["inputs"][0]["is_linked"], "flat Base Color is marked unlinked"))

# A direct Base Color image retains its exact filename, path, size, and color space.
image = SimpleNamespace(
    name="SOL_baseX.png", filepath="//textures/SOL_baseX.png", size=(2048, 2048),
    colorspace_settings=SimpleNamespace(name="sRGB"), packed_file=None, packed_files=(),
)
image_output = SimpleNamespace(name="Color")
texture = FakeNode("SOL_baseX Image", "TEX_IMAGE", "ShaderNodeTexImage",
                   outputs=[image_output], image=image)
base_input = FakeSocket("Base Color", (1.0, 1.0, 1.0, 1.0))
shader = FakeNode("Principled BSDF", "BSDF_PRINCIPLED",
                  "ShaderNodeBsdfPrincipled", inputs=[base_input])
link = SimpleNamespace(from_node=texture, from_socket=image_output,
                       to_node=shader, to_socket=base_input)
base_input.links = [link]
base_input.is_linked = True
texture_tree = SimpleNamespace(nodes=[texture, shader])
textured = namespace["_diagnostic_base_color"](texture_tree)
checks.append((textured["inputs"][0]["is_linked"], "texture Base Color is marked linked"))
checks.append((textured["direct_image_sources"][0]["filename"] == "SOL_baseX.png",
               "direct image filename is recorded"))
checks.append((textured["direct_image_sources"][0]["color_space"] == "sRGB",
               "image color space is recorded"))
checks.append((textured["direct_image_sources"][0]["size"] == [2048, 2048],
               "image dimensions are recorded"))

width = max(len(label) for _, label in checks)
failures = 0
for passed, label in checks:
    print(("PASS  " if passed else "FAIL  ") + label.ljust(width))
    failures += not passed
print(f"\n{len(checks) - failures}/{len(checks)} PASS")
sys.exit(1 if failures else 0)
