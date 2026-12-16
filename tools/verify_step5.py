#!/usr/bin/env python3
"""Structural verification of Step 5 in animation_apply.py. No Blender required.

Run from the repo root:   python3 tools/verify_step5.py

This proves the STRUCTURE of DA_OT_Painterly.execute, not its runtime behaviour.
Things it can prove:  which paths are scope-gated, that the look write is not
gated, that Post FX is read back, that nothing writes p25d_obj in the main path.
Things it CANNOT prove: that the Blender API calls succeed on a given build.
Only a real run (F12 + status line) proves that.
"""
import ast
import re
import sys

SRC = "animation_apply.py"
src = open(SRC, encoding="utf-8").read()
tree = ast.parse(src)

results = []


def chk(name, cond):
    results.append((bool(cond), name))


cls = next((n for n in tree.body
            if isinstance(n, ast.ClassDef) and n.name == "DA_OT_Painterly"), None)
if cls is None:
    print("FAIL  DA_OT_Painterly not found")
    sys.exit(1)

fn = next((n for n in cls.body
           if isinstance(n, ast.FunctionDef) and n.name == "execute"), None)
if fn is None:
    print("FAIL  execute() not found")
    sys.exit(1)

code = ast.unparse(fn)

# --- Step 3/4 Ensō color must reach Painterly's material input ------------
wire_fn = next((n for n in tree.body
                if isinstance(n, ast.FunctionDef)
                and n.name == "_wire_enso_mix_to_painterly"), None)
chk("Ensō-to-Painterly wiring helper exists", wire_fn is not None)
if wire_fn is not None:
    wire_code = ast.unparse(wire_fn)
    chk("requires the complete ShadeInfo/CelBands/CelMix path",
        all(name in wire_code for name in ("DA_ShadeInfo", "DA_CelBands", "DA_CelMix")))
    chk("uses the RGBA Mix result socket [2]", "outputs[2]" in wire_code)
    chk("connects the mix to Painterly Base Color",
        "Base Color" in wire_code and "links.new" in wire_code)
chk("Step 5 repairs both existing and newly toonified materials",
    code.count("_wire_enso_mix_to_painterly(") == 2)
chk("Step 5 reports the Ensō-to-Painterly link count", "enso_linked" in code)

# --- scope acts in exactly one place -------------------------------------
chk("objects come from get_target_meshes(context, scope)",
    "get_target_meshes(context, self.selected_only)" in code)
n_scope = code.count("if not self.selected_only:")
chk(f"exactly one scope gate left (found {n_scope})", n_scope == 1)

# --- the look write must never be scope-gated ---------------------------
chk("look write has no scope term",
    "if p25d_medium_key or p25d_preset_key:" in code
    and "if not self.selected_only and (p25d_medium_key" not in code)
chk("no false 'Post FX will be SKIPPED' claim",
    "POST FX WILL BE SKIPPED" not in code.upper()
    and "SKIPPED OTHERWISE" not in code.upper())
chk("p25d.post requires requested post, toonified work, and an isolated compositor",
    "if self.apply_post and done > 0 and compositor_isolated:" in code)

# --- Post FX is verified, not assumed -----------------------------------
chk("post read back via compositing_node_group",
    "compositing_node_group" in code)
chk("post state reaches the report",
    "post_state" in code and "Post FX:" in code)
chk("report tells the user to use F12", "F12" in code)

# --- no pinning in the main path ----------------------------------------
chk("no use_override = True in the main path",
    "use_override = True" not in code)
chk("shadow gated on != 'NONE'", "if self.shadow_style != 'NONE':" in code)

# --- v5.0: Shadow Style must never pin an object ------------------------
chk("shadow applied scene-wide via apply_shadow_style_scene",
    "apply_shadow_style_scene" in code)
chk("dead/harmful apply_shadow_preset is gone",
    "apply_shadow_preset" not in src)
chk("pins are released (release_pins)", "release_pins(" in code)
chk("report names objects still pinned outside scope", "pinned_outside" in code)
chk("report states the stroke_strength actually in use",
    "stroke_strength" in code)

# The pin write itself must be absent as CODE, not just from execute().
_stripped = re.sub(r'("""|\'\'\')(?:.|\n)*?\1', '', src)
chk("no use_override = True anywhere outside a docstring",
    "use_override = True" not in _stripped)

# --- dead code stays dead ----------------------------------------------
chk("dead scene_objects gone", "scene_objects" not in code)
chk("dead live dict gone", "live = {}" not in code)

# --- the target list mirrors Painterly ---------------------------------
gtm = next((n for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "get_target_meshes"), None)
chk("get_target_meshes exists", gtm is not None)
if gtm is not None:
    g = ast.unparse(gtm)
    chk("get_target_meshes calls autosetup.targets", "autosetup" in g or "_p25d_auto" in g)
    chk("get_target_meshes maps scope to SELECTED/ALL",
        "'SELECTED' if selected_only else 'ALL'" in g
        or '"SELECTED" if selected_only else "ALL"' in g)
    chk("get_target_meshes respects hide_render in the fallback", "hide_render" in g)

# --- the UI must not lie about behaviour --------------------------------
# He reads the checkbox text, not the source. Every claim in a label or
# description has to match what execute() actually does.
ui = ast.unparse(cls)
chk("apply_post label no longer says 'whole scene only'",
    "whole scene only" not in ui.lower())
chk("apply_post no longer claims it is skipped under Selected Only",
    "skipped otherwise" not in ui.lower())
chk("apply_post explains scope-aware compositor output",
    "masks its output to the selected toonified pixels" in ui.lower())
scope_call = "apply_painterly_post_scope(context, objects, self.selected_only)"
chk("Step 5 scopes the post output to the same target list", scope_call in code)
chk("empty toonify runs still clean/mask before cancellation",
    scope_call in code and code.find(scope_call) < code.find("if done == 0:"))
post_scope_fn = next((n for n in tree.body
                      if isinstance(n, ast.FunctionDef)
                      and n.name == "apply_painterly_post_scope"), None)
chk("scope-mask helper exists", post_scope_fn is not None)
if post_scope_fn is not None:
    scope_code = ast.unparse(post_scope_fn)
    chk("scope-mask helper creates a per-material AOV", "ShaderNodeOutputAOV" in src)
    chk("scope-mask helper restores whole-scene output", "whole_scene" in scope_code)
    chk("mask failure disables compositor to protect others",
        "scene.render.use_compositing = False" in scope_code)
chk("dialog tells the user the viewport cannot show it",
    "viewport cannot show" in ui.lower() or "viewport can't show" in ui.lower())

# --- run toonify_material individually, never the crashing operator -----
chk("never calls bpy.ops.p25d.toonify (crashes Enso)",
    "bpy.ops.p25d.toonify" not in code)
chk("uses toonify_material directly", "toonify_material" in code)

# --- the scene look is never restored away (v4.1 regression) -----------
chk("does not restore scene medium after applying",
    "p25d_scene.medium = saved_medium" not in code.split("return {'CANCELLED'}")[-1])

w = max(len(n) for _, n in results)
bad = 0
for ok, name in results:
    print(("PASS  " if ok else "FAIL  ") + name.ljust(w))
    bad += 0 if ok else 1
print()
print(f"{len(results) - bad}/{len(results)} PASS")
sys.exit(1 if bad else 0)
