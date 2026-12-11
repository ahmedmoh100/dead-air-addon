# CONTEXT.md — Dead Air Step 5: the full story

This file is the briefing. Read it before `AGENTS.md` if you want the *why*, not just the *what*.
It exists because the fix for Step 5 has failed several times, and every failure taught us
something. This document records what was tried, what crashed, what was confirmed, and what
the fix must do — so nobody repeats the same dead ends.

---

## 1. The goal

Dead Air is an NPR (non-photorealistic) animation project. Three characters share one scene.
Each character must get a **different Painterly 2.5D medium** (Anime, Oil, Crayon, …) so they
read as different art styles on screen.

Step 5 of the addon (`animation_apply.py`, operator `da.painterly`) is where this happens:
the user selects one character's meshes, picks a Preset + Medium + Shadow Style, and clicks.
The selected character gets the Painterly toon shader. The other two characters must be
**completely untouched**. When Step 5 finishes, the scene-wide Painterly settings must be
restored to what they were before, so the other characters keep their own styles.

## 2. Why this is hard (confirmed from the Painterly source)

- `scene.p25d` holds ALL medium/preset values. They are **scene-wide**. There is no native
  per-object medium.
- `obj.p25d_obj` is a per-object override group, but it only covers stroke/shadow/rim-type
  tweaks — not the medium itself.
- The shared node group `P25D Toon` is one asset for the whole scene.
- Inside that group, fallback VALUE nodes named `P25D Fallback <prop>` can be written to
  lock a value for that group copy.

**Therefore per-character styles require:** (1) copy the shared group per character,
(2) write the medium's fallback values into the copy, (3) point each material's group node
at the private copy, (4) restore `scene.p25d` afterwards. This is the design Step 5 implements.

## 3. What was tried — and what crashed

### Attempt 1: `bpy.ops.p25d.toonify()` (the code that was in the repo)
- Step 5 set `scene.p25d.medium/preset`, selected only the target meshes, and called
  `bpy.ops.p25d.toonify()`.
- **Result: Blender hard-crashed** — `EXCEPTION_ACCESS_VIOLATION (0xc0000005)`, null-pointer
  write in C code. The crash log confirmed the operator as the crash site.
- Also confirmed: calling it with `scope='SELECTED'`, or with no arguments when several
  rigged meshes are present, crashes the same way.
- Also confirmed: setting `hide_viewport = True` on objects before any `p25d.*` operator
  crashes too.
- **Conclusion: `bpy.ops.p25d.toonify()` must never be called in Enso Engine 1.2.1.**

### Attempt 2: direct `toon.toonify_material(mat)` + duplicate cleanup
- The operator was bypassed: `from bl_ext.user_default.painterly_25d import toon` and
  `toon.toonify_material(mat)` per material. The import was verified working
  (`toonify_material` exists).
- **Result: a different crash** — `EXCEPTION_ACCESS_VIOLATION` at
  `links.new(p25d_node.outputs[0], output.inputs['Surface'])`.
- **Root cause:** `toonify_material()` rebuilds the material's node tree. The workflow code
  then removed "duplicate" nodes (`nodes.remove(dup)`). One removed node was the TEX_IMAGE
  node that `get_base_color(mat)` had returned earlier. The code kept using that freed node
  reference → access violation.
- **Lesson: never hold a node reference across `toonify_material()`.** Read the base color
  *before* the call, store only the image name / color tuple, and re-find every node
  *after* the call returns. Never remove nodes after toonify and then touch them.

### The restore
- After Attempt 2 crashed, the addon was restored to the clean **v3.3** (the version before
  the workflow touched it). That is the code that was in this repo — which still contained
  the crashing `bpy.ops.p25d.toonify()` call from Attempt 1.

## 4. The confirmed safe path

1. Import: `from bl_ext.user_default.painterly_25d import toon as _p25d_toon` (verified).
2. Snapshot `scene.p25d`; set `medium`/`preset` for the run; restore everything after.
3. Make target materials single-user.
4. For each material:
   - Read base color **first**; store image name + color tuple only — never a node.
   - Call `_p25d_toon.toonify_material(mat)`.
   - Re-find the P25D Toon group node + Material Output in the rebuilt tree.
   - Re-wire Base Color (fresh TEX_IMAGE lookup by image name) and Surface.
5. Copy the shared `P25D Toon` group to a private `P25D Toon_<obj.name>` per mesh object;
   write the medium's fallback values into its `P25D Fallback <prop>` VALUE nodes;
   point each material's group node at the private copy.
6. Seed `obj.p25d_obj` overrides; restore `scene.p25d`.

## 5. What "done" looks like

- Step 5 runs with no crash, on any of the three characters.
- The selected character visibly changes to the chosen medium.
- The other two characters are pixel-identical before/after.
- `scene.p25d.medium` reads the same value after Step 5 as before it.
- Running Step 5 again on the same character with a different medium re-styles only that
  character.

## 6. The one open question

Does `toonify_material()` alone produce the visible medium difference, or does something
else need to happen after it (e.g. the fallback VALUE nodes inside the private group copy
are what actually carry the medium)? The fix writes the fallback values into the private
copy — if the style still doesn't change visibly, the fallback node names or the medium
values in `MEDIUM_FALLBACKS` are the next place to look.

## 7. Why this repo exists

The addon lives inside Enso Engine on a Windows machine, and the editing happens remotely.
This repo (`ahmedmoh100/dead-air-addon`) is the bridge: the bot reads `AGENTS.md` (the rules)
and this file (the story), produces a full corrected `animation_apply.py`, and a human copies
it into the engine. Raw URLs:

- `https://raw.githubusercontent.com/ahmedmoh100/dead-air-addon/main/AGENTS.md`
- `https://raw.githubusercontent.com/ahmedmoh100/dead-air-addon/main/CONTEXT.md`
- `https://raw.githubusercontent.com/ahmedmoh100/dead-air-addon/main/animation_apply.py`
