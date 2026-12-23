#!/usr/bin/env python3
"""Static checks for the VRToon preset operator and UI.

Run with the active source or an alternate path:
    python3 tools/verify_vrtoon_presets.py
    python3 tools/verify_vrtoon_presets.py /tmp/animation_apply_remote.py

Blender/Enso runtime testing is still required for the actual node sockets.
"""
import ast
import sys


path = sys.argv[1] if len(sys.argv) > 1 else "animation_apply.py"
with open(path, encoding="utf-8") as source_file:
    source = source_file.read()
tree = ast.parse(source, filename=path)
results = []


def check(label, condition):
    results.append((bool(condition), label))


def assignment(name):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == name
                for target in node.targets):
            return ast.literal_eval(node.value)
    return None


expected = {
    "VARIANT_A": {
        "Shading Sharpness": 1.0,
        "Shading Shift": 0.3,
        "Shadow Color": (0.05, 0.08, 0.2, 1.0),
        "Shadow Color Auto/Given": 1.0,
        "Shading Strength": 0.5,
    },
    "VARIANT_B": {
        "Shading Sharpness": 0.5,
        "Shading Shift": 0.1,
        "Shadow Color": (0.15, 0.08, 0.05, 1.0),
        "Shadow Color Auto/Given": 1.0,
        "Shading Strength": 0.8,
    },
    "VARIANT_C": {
        "Shading Sharpness": 1.0,
        "Shading Shift": 0.5,
        "Shadow Color": (0.03, 0.05, 0.15, 1.0),
        "Shadow Color Auto/Given": 1.0,
        "Shading Strength": 1.0,
    },
}

presets = assignment("VRTOON_PRESETS")
check("all three tested preset values match M112", presets == expected)
check("VRToon group name is exact",
      assignment("VRTOON_CEL_LOOK_GROUP_NAME") == "VRToon Cel Look")
labels = assignment("VRTOON_PRESET_LABELS")
check("all presets have readable labels", labels == {
    "VARIANT_A": "Variant A - Sharp Blue",
    "VARIANT_B": "Variant B - Soft Warm",
    "VARIANT_C": "Variant C - Strive Style",
})

classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
operator = classes.get("DA_OT_ApplyVRToonPreset")
panel = classes.get("DA_PT_NPRPanel")
check("preset operator exists", operator is not None)
check("preset panel exists", panel is not None)
if operator:
    operator_src = ast.unparse(operator)
    check("operator id is da.apply_vrtoon_preset",
          "da.apply_vrtoon_preset" in operator_src and "bl_idname" in operator_src)
    check("operator supports undo", "bl_options = {'REGISTER', 'UNDO'}" in operator_src)
    check("operator targets only selected mesh objects",
          "get_selected_meshes(context)" in operator_src)
    check("non-VRToon selections are a no-op",
          "if not found_nodes" in operator_src and "return {'FINISHED'}" in operator_src)
    check("shared matching materials are isolated from unselected objects",
          "shared_with_unselected" in operator_src and "candidate_materials" in operator_src)
    check("operator does not edit node links",
          not any(isinstance(node, ast.Attribute) and node.attr == "links"
                  for node in ast.walk(operator)))
if panel:
    panel_src = ast.unparse(panel)
    check("panel explains the manual pre-step and selection scope",
          "After manual VRToon conversion; before Dead Air steps." in panel_src
          and "Only selected meshes are targeted." in panel_src)
    check("panel exposes all three preset buttons",
          all(key in panel_src for key in expected)
          and "da.apply_vrtoon_preset" in panel_src)

classes_assign = next((node for node in tree.body
                       if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == "classes"
                               for target in node.targets)), None)
registered = {item.id for item in classes_assign.value.elts
              if isinstance(item, ast.Name)} if classes_assign else set()
check("operator is registered", "DA_OT_ApplyVRToonPreset" in registered)
check("panel remains registered", "DA_PT_NPRPanel" in registered)

width = max(len(label) for _, label in results)
failures = 0
for passed, label in results:
    print(("PASS  " if passed else "FAIL  ") + label.ljust(width))
    failures += not passed
print(f"\n{len(results) - failures}/{len(results)} PASS")
sys.exit(1 if failures else 0)
