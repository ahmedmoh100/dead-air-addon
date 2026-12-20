#!/usr/bin/env python3
"""Static checks for Step 5's Aerthas Xrd profile; no Blender required.

This validates the adapter's structure and bundled source files only. It does
not prove Blender can append the library or that the rendered result matches
the Aerthas reference images; that needs a real Enso F12 render.

Run from the repository root: python3 tools/verify_aerthas_style.py
"""
import ast
import os
import sys

SRC_PATH = "animation_apply.py"
ASSET_PATH = os.path.join(
    "assets", "aerthas", "Arc System Works Blender Shader.blend")
NOTICE_PATH = os.path.join("assets", "aerthas", "NOTICE.md")
LICENSE_PATH = os.path.join("assets", "aerthas", "LICENSE.txt")

with open(SRC_PATH, encoding="utf-8") as f:
    source = f.read()
tree = ast.parse(source)
results = []


def chk(name, condition):
    results.append((bool(condition), name))


def function_source(name):
    node = next((n for n in tree.body
                 if isinstance(n, ast.FunctionDef) and n.name == name), None)
    return ast.unparse(node) if node is not None else ""


cls = next((n for n in tree.body
            if isinstance(n, ast.ClassDef) and n.name == "DA_OT_Painterly"), None)
cls_code = ast.unparse(cls) if cls else ""
execute = next((n for n in cls.body
                if isinstance(n, ast.FunctionDef) and n.name == "execute"), None) if cls else None
execute_code = ast.unparse(execute) if execute else ""

chk("Aerthas source .blend is bundled", os.path.isfile(ASSET_PATH)
    and os.path.getsize(ASSET_PATH) > 100_000)
chk("source license is bundled", os.path.isfile(LICENSE_PATH)
    and "GNU GENERAL PUBLIC LICENSE" in open(LICENSE_PATH, encoding="utf-8").read())
chk("source notice identifies the upstream project and license",
    os.path.isfile(NOTICE_PATH)
    and "Aerthas/BLENDER-Arc-System-Works-Shader" in open(NOTICE_PATH, encoding="utf-8").read()
    and "GPL-3.0" in open(NOTICE_PATH, encoding="utf-8").read())
chk("Step 5 exposes the Aerthas Xrd profile",
    "AERTHAS_XRD" in cls_code and "GG-style — Aerthas Xrd shader" in cls_code)
chk("Aerthas leaves the user's Medium and Preset selections independent",
    "p25d_medium_key = medium_map.get(self.medium)" in execute_code
    and "p25d_preset_key = preset_map.get(self.preset)" in execute_code
    and "p25d_medium_key = 'ANIME'" not in execute_code
    and "p25d_preset_key = 'CLEAN'" not in execute_code)
chk("Medium and Preset controls stay visible with Aerthas selected",
    "layout.prop(self, 'preset')" in cls_code
    and "layout.prop(self, 'medium')" in cls_code)
chk("UI explains Aerthas and scene-wide shadow behavior",
    "Aerthas Xrd surface shader + flat Painterly shadows." in cls_code
    and "Painterly shadow values remain scene-wide." in cls_code)
chk("bl_info version is 5.7", '"version": (5, 7)' in source)
chk("profile appends the bundled node group",
    "bpy.data.libraries.load" in function_source("_load_aerthas_xrd_group")
    and "AERTHAS_XRD_LIBRARY_PATH" in function_source("_load_aerthas_xrd_group"))
chk("base albedo feeds Aerthas, then its Color feeds Painterly Base Color",
    "_aerthas_base_sources" in function_source("_wire_aerthas_xrd_to_painterly")
    and "inputs.get('Base')" in function_source("_wire_aerthas_xrd_to_painterly")
    and "links.new(group_output, painterly_base)" in function_source("_wire_aerthas_xrd_to_painterly"))
chk("clearly named SSS/ILM color and alpha channels are optional inputs",
    "('SSS', 'SSS Alpha', ('sss', 'subsurface'))" in function_source("_wire_aerthas_xrd_to_painterly")
    and "('ILM Linear', 'ILM Alpha', ('ilm',))" in function_source("_wire_aerthas_xrd_to_painterly"))
chk("existing Col is preserved; white fallback is isolated from shared meshes",
    "color_attributes.get(AERTHAS_XRD_VERTEX_LAYER)" in function_source("_ensure_aerthas_vertex_layer")
    and "mesh = mesh.copy()" in function_source("_ensure_aerthas_vertex_layer")
    and "item.color = (1.0, 1.0, 1.0, 1.0)" in function_source("_ensure_aerthas_vertex_layer"))
chk("switching away restores original albedo and removes our wrapper",
    "_restore_aerthas_base_color" in execute_code
    and "nodes.remove(aerthas_node)" in function_source("_restore_aerthas_base_color"))
chk("original Painterly outline toggle is restored, not forced on",
    "saved_outline_enable = getattr(p25d_scene, 'outline_enable', None)" in execute_code
    and "p25d_scene.outline_enable = saved_outline_enable" in execute_code
    and "p25d_scene.outline_enable = True" not in execute_code)
chk("the profile does not load Aerthas outline groups",
    "Arc System Works - Xrd" in source and "NTASW Outline" not in source)

width = max(len(name) for _, name in results)
failures = 0
for ok, name in results:
    print(("PASS  " if ok else "FAIL  ") + name.ljust(width))
    failures += not ok
print(f"\n{len(results) - failures}/{len(results)} PASS")
if failures:
    sys.exit(1)
