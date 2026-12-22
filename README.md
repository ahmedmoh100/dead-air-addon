# Dead Air — Pipeline Addon

Custom Blender addon for the Dead Air animation project.

**Engine:** Enso Engine 1.2.1 (Blender 5.3.0 fork)
**Addon:** `animation_apply.py` (v5.5)
**Panel:** 3D Viewport → N panel → Dead Air tab

## What it does

- VRoid Prep (A, B, C) — head linking, texture packing, AccuRIG export
- Step 1 — Scan materials
- Step 2 — Strip old shader nodes
- Step 3 — Set base color
- Step 4 — Apply Ensō cel shading
- Step 5 — Apply Painterly 2.5D
- Step 6 — Scene lighting setup

## Step 5 scope

| Mode | Toon shader | Painterly post effect |
|---|---|---|
| **Selected Only** on | Selected targets only | Masked to those targets' visible pixels; other pixels use the raw render |
| **Selected Only** off | Whole scene | Full rendered image |

The Painterly medium and preset are still scene-wide. Already-toonified materials outside the current selection continue to read those scene values; this does not create separate per-character mediums. The compositor still computes its full post image, then the mask chooses which pixels show it.

The mask is a render AOV (`da_toonmask`). If the mask cannot be built, the addon turns off the scene's compositor rather than silently applying the global filter to unselected pixels; re-enable it only after fixing the mask. Judge the result with **F12**.

## Ensō color handoff

When the full Step 3–4 chain exists, Step 5 connects the RGBA result of `DA_CelMix` to the Painterly Toon group's **Base Color** input. The connection is re-applied to already-toonified materials as well as newly converted ones. If the Ensō chain is absent or incomplete, Step 5 leaves Painterly's original base-color path alone. The Step 5 status report shows how many materials received the Ensō color link. Static and mocked checks pass; a v5.5 F12 render in Enso is still needed to confirm the color result visually.

## Verification status

The scope-mask code explicitly refreshes the View Layer's render-pass list after registering `da_toonmask`, validates the AOV name, and links a white RGB source to target materials. In Enso, the `da_toonmask` pass rendered as a white silhouette on the target character. A matched F12 comparison with `scene.render.use_compositing` off versus on changed 13.7% of all pixels: 26.6% of the right half (target region) and 0.7% of the left half. This confirms that compositing changes the final image, with most of the effect localized to the target; the Post FX can be subtle at the tested settings.

## Files

| File | Purpose |
|---|---|
| `animation_apply.py` | The single-file addon |
| `CONTEXT.md` | Arena/Kiro message log and handoff |
| `AGENTS.md` | Editing rules and technical constraints |
| `tools/` | Static and mock verification scripts |
