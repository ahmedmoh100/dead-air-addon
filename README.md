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

## Current task

Fix Step 5 so it applies different Painterly 2.5D styles to different characters without crashing and without affecting unselected characters.

See `AGENTS.md` for full technical context before editing.
