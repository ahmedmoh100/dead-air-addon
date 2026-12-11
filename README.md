# Dead Air — Pipeline Addon

Custom Blender addon for the Dead Air animation project.

**Engine:** Enso Engine 1.2.1 (Blender 5.3.0 fork)  
**File:** `animation_apply.py` (v4.7)  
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

## Status — v4.7

**Step 5 scope is verified working** (M18, measured via Blender).

What the addon can and cannot do, plainly:

| | |
|---|---|
| One scene-wide look (Crayon / Oil / Anime / …) | ✅ works |
| Apply the look to **only the characters you select** | ✅ works — scope controls which materials are *toonified* |
| Objects never converted stay untouched | ✅ works |
| **Different look per character at the same time** | ❌ impossible — `p25d_obj` has 9 scalars, a medium is 12–18 settings |
| Objects already converted also follow the new look | ⚠️ inherent — they already have the shader |

The medium is always written to `scene.p25d`. Scope only decides which materials get
converted. This mirrors Painterly's own `P25D_OT_all` exactly — do not gate the look write on
the scope switch (v4.3 and v4.6 both did, both broke it).

See `AGENTS.md` for editing rules and `CONTEXT.md` for the full history (M1–M18).
