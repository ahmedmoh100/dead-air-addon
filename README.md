# Dead Air — Pipeline Addon

Custom Blender addon for the Dead Air animation project.

**Engine:** Enso Engine 1.2.1 (Blender 5.3.0 fork)  
**File:** `animation_apply.py` (v3.5)  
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

Step 5 is fixed twice over.

**v3.4** removed the crashing `bpy.ops.p25d.toonify()` operator; materials are toonified
directly with `toon.toonify_material(mat)`, re-finding nodes after the tree rebuild.

**v3.5** fixed the styling itself. The previous versions wrote `P25D Fallback <prop>` nodes
inside copied node groups — those are baked fallbacks the shader ignores unless the add-on
is missing. Step 5 now writes per-character values into `obj.p25d_obj` and sets
`use_override`. `apply_shadow_preset()` was fixed the same way.

Note: compositor-side medium traits (paper texture, Kuwahara, dots) are scene-wide and
cannot differ per character.

See `AGENTS.md` for the editing rules and `CONTEXT.md` for the history.
