#!/usr/bin/env python3
"""Static checks for the in-Blender diagnostic JSON report.

Run against the active source or a specific file:
    python3 tools/verify_diagnostic.py
    python3 tools/verify_diagnostic.py /tmp/animation_apply_remote.py

Blender runtime testing is still needed to verify values from a real scene.
"""
import ast
import sys


path = sys.argv[1] if len(sys.argv) > 1 else "animation_apply.py"
with open(path, encoding="utf-8") as source_file:
    src = source_file.read()
tree = ast.parse(src, filename=path)
results = []


def chk(name, cond):
    results.append((bool(cond), name))


classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
cls = classes.get("DA_OT_Diagnostic")
chk("DA_OT_Diagnostic exists", cls is not None)
if cls:
    code = ast.unparse(cls)
    chk("bl_idname is da.diagnostic", "da.diagnostic" in code and "bl_idname" in code)
    chk("prints the full report to the console", "print(text)" in code)
    chk("writes a unique JSON file for each run", "tempfile.gettempdir()" in code
        and "dead_air_diagnostic_" in code and "time.time()" in code)
    chk("stores its own output path in the JSON", "diagnostic_output" in code)
    chk("reports a useful summary", "base_color_inputs" in code and "image_nodes" in code)

functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
for name in ("_collect_diagnostic", "_diagnostic_material", "_diagnostic_base_color",
             "_diagnostic_image", "_diagnostic_node", "_diagnostic_scene",
             "_diagnostic_mesh_layers", "_diagnostic_rna_settings",
             "_diagnostic_addons"):
    chk(f"{name} exists", name in functions)

chk("diagnostic operator is registered", "DA_OT_Diagnostic" in src.split("classes = [")[1])
chk("diagnostic button is in the panel", 'layout.operator("da.diagnostic"' in src)

# The report must include the material, graph, texture, and render facts needed
# to compare color handling without assigning meanings to auxiliary maps.
for field in (
    "diagnostic_schema_version", "captured_at", "scene", "scene_p25d",
    "all_settings", "image_settings", "view_settings", "data_settings",
    "object_settings", "color_management", "lights", "resolution_x",
    "objects", "materials", "slot_index", "uv_layers", "color_attributes",
    "base_color", "rgb_defaults", "direct_image_sources",
    "upstream_image_nodes", "image_textures", "filepath_abs", "color_space",
    "node_details", "node_tree_type", "links", "vrtoonified",
    "addons", "enabled_addons", "material_group_present", "version",
    "scope_mask_enabled", "scope_mask_wired", "scope_mask_aov_registered",
    "toonmask_aov_writer_valid", "use_override", "p25d_skip",
):
    chk(f"report includes '{field}'", f"'{field}'" in src)

chk("report records VRToon Cel Look without guessing group semantics",
    "VRTOON_CEL_LOOK_GROUP_NAME" in src and "_has_vrtoon_group" in src)
base_color_src = ast.unparse(functions.get("_diagnostic_base_color")) if functions.get("_diagnostic_base_color") else ""
chk("report lists connected image nodes without guessing map roles",
    "direct_image_sources" in base_color_src
    and "upstream_image_nodes" in base_color_src
    and not any(role in base_color_src.lower()
                for role in ("diffuse_map", "normal_map", "shadow_map")))

version_node = next((node for node in tree.body
                     if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "bl_info"
                             for target in node.targets)), None)
chk("addon version remains present in report", "bl_info" in src and version_node is not None)

width = max(len(name) for _, name in results)
failures = 0
for passed, name in results:
    print(("PASS  " if passed else "FAIL  ") + name.ljust(width))
    failures += not passed
print(f"\n{len(results) - failures}/{len(results)} PASS")
sys.exit(1 if failures else 0)
