#!/usr/bin/env python3
"""Structural checks for the in-Blender diagnostic report (DA_OT_Diagnostic).

Run: python3 tools/verify_diagnostic.py   -> must print N/N PASS
"""
import ast
import sys

src = open("animation_apply.py", encoding="utf-8").read()
tree = ast.parse(src)
res = []


def chk(name, cond):
    res.append((bool(cond), name))


cls = next((n for n in tree.body
            if isinstance(n, ast.ClassDef) and n.name == "DA_OT_Diagnostic"), None)
chk("DA_OT_Diagnostic exists", cls is not None)
if cls:
    code = ast.unparse(cls)
    chk("bl_idname is da.diagnostic", "bl_idname = 'da.diagnostic'" in code)
    chk("prints the report to the console", "print(" in code)
    chk("writes a file for the user", "tempfile" in code and "open(" in code)
    chk("reports a one-line summary", "self.report(" in code)

chk("_collect_diagnostic exists",
    any(isinstance(n, ast.FunctionDef) and n.name == "_collect_diagnostic" for n in tree.body))
chk("registered in classes", "DA_OT_Diagnostic" in src.split("classes = [")[1])
chk("button in the panel", 'layout.operator("da.diagnostic"' in src)

# the report must actually contain the fields that have been the source of bugs
for field in ("addon_version", "blender_version", "scene_p25d",
              "stroke_strength", "use_compositing", "scope_mask_enabled",
              "scope_mask_wired", "scope_mask_aov_registered",
              "scope_mask_aov_name_valid", "toonmask_aov",
              "toonmask_aov_writer_valid",
              "toonified", "use_override", "p25d_skip",
              "only_selected"):
    chk(f"report includes '{field}'", f"'{field}'" in src)

# version stamp so we can tell builds apart
m = ast.literal_eval(ast.unparse(tree.body[0].value)) if False else None
chk("bl_info version bumped to 5.7", '"version": (5, 7)' in src)

w = max(len(n) for _, n in res)
bad = 0
for ok, name in res:
    print(("PASS  " if ok else "FAIL  ") + name.ljust(w))
    bad += 0 if ok else 1
print(f"\n{len(res) - bad}/{len(res)} PASS")
sys.exit(1 if bad else 0)
