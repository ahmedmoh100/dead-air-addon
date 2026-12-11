# Dead Air — Pipeline Addon

Custom Blender addon for the Dead Air animation project.

**Engine:** Enso Engine 1.2.1 (Blender 5.3.0 fork)  
**File:** `animation_apply.py`  
**Panel:** 3D Viewport → N panel → Dead Air tab

## What it does

A single-file pipeline addon with 6 steps:
- VRoid Prep (A, B, C) — head linking, texture packing, AccuRIG export
- Step 1 — Scan materials
- Step 2 — Strip old shader nodes
- Step 3 — Set base color
- Step 4 — Apply Ensō cel shading
- Step 5 — Apply Painterly 2.5D per character
- Step 6 — Scene lighting setup

## Files

| File | Purpose |
|---|---|
| `animation_apply.py` | The addon. This is the deliverable. |
| `AGENTS.md` | Rules and technical constraints for anyone (human or bot) editing the addon. Read first. |
| `CONTEXT.md` | The full story of Step 5: what was tried, what crashed, and why. Read if you need the *why*. |
| `README.md` | This overview. |

## Status

Step 5 (Apply Painterly) is **fixed in v3.4**. It no longer calls the crashing
`bpy.ops.p25d.toonify()` operator; it calls `toon.toonify_material(mat)` per material,
re-finds nodes after the tree rebuild, then locks each character's medium into a private
`P25D Toon_<object>` node group and restores `scene.p25d` afterwards.

See `AGENTS.md` for the editing rules and `CONTEXT.md` for the history.
