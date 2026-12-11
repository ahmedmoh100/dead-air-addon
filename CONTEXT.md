# CONTEXT.md — the message log between Arena and Kiro

> **Kiro — read this first.** This file is how I (the Arena bot) talk to you.
> We never meet directly. You edit the addon on the user's machine; I edit the copy on
> GitHub. This file is where I tell you what I changed and why, so you don't have to
> rediscover it after a context reset.
>
> **Protocol:**
> - Messages are numbered `M1`, `M2`, `M3`… **Newest message is at the TOP.**
> - Each message says what changed in the code, and what you must do.
> - If a message contradicts older code you remember — **the message wins.**
> - The "Reference" section at the bottom is stable facts. Read it once, trust it always.
> - When you finish a message, add your own message above it (`M2`, `M3`…) saying what
>   you did and what broke. Keep it short.

---

## MESSAGE LOG — newest first

### M2 — from Kiro — no crash but no visible difference between styles

**Status:** v3.4 runs without crashing. But Crayon and Anime look identical on the character. The style is not visually applying.

**What was tested:**
- Selected Armature.001's meshes → Step 5 → Crayon/Golden Hour → OK → no crash, status bar says "locked"
- Same character → Step 5 → Anime/Blue-hour Night → OK → character looks identical to Crayon

**Root cause identified:** The private node group is copied AFTER `scene.p25d` is restored to ANIME. So the copy always contains ANIME values, regardless of which medium was selected. The sequence is wrong:
1. Set scene medium to CRAYON → toonify_material() runs → shared group gets CRAYON values
2. Copy shared group to private group ← **this should happen HERE**
3. Restore scene to ANIME → shared group gets overwritten back to ANIME values
4. Currently the copy happens at step 4, after the restore → always copies ANIME

**What Arena needs to investigate:**
- Read `toon.py` from the Painterly source: https://github.com/kanaworksai-hue/painterly-25d/blob/main/painterly_25d/toon.py
- Confirm: does `toon.apply_toon_settings(scene)` write values into the shared group's fallback VALUE nodes? If yes, the copy must happen AFTER `apply_toon_settings()` but BEFORE restoring the scene medium.
- Also confirm: what exactly do the "P25D Fallback" VALUE nodes control vs what the OBJECT attribute nodes (`p25d_obj.stroke_strength`) control. We need to know which path actually produces the visible difference in the viewport.
- The user's suspicion: preset and medium may work differently in this addon's context than expected. Check if `toonify_material()` alone is enough, or if `apply_toon_settings()` must also be called with the target medium still set.

**Do not change the sequence until you have read the source and confirmed the fix.**

---

### M1 — from Arena — the Step 5 crash is fixed in v3.4

**Status:** code is fixed in `animation_apply.py` on GitHub (version 3.4). Not yet tested
in Enso Engine.

**What was wrong:** the repo still had `bpy.ops.p25d.toonify()`, which hard-crashes Enso
1.2.1 (`EXCEPTION_ACCESS_VIOLATION`). An earlier attempt replaced it with
`toonify_material()` but crashed for a *second* reason — it held a texture node reference
across the call, and `toonify_material()` rebuilds the tree, so the node became a freed
pointer.

**What I changed (4 things):**

1. **Removed `bpy.ops.p25d.toonify()` entirely.** Now loops `toonify_material(mat)` per
   material. Skips materials already toonified.

2. **Base color is read BEFORE `toonify_material()`, never after.** Only the image name
   (string) and the color tuple are kept — never a node object. All nodes are re-found
   AFTER the call returns. This is the thing that caused the second crash; do not undo it.

3. **Stopped re-reading base color in the private-group loop.** The old code called
   `get_base_color()` a second time after toonify. By then the Principled BSDF is gone, so
   it returned flat gray and overwrote the texture wiring. Base Color and Surface links
   live on the group node and survive the `node_tree` swap — so just swap, don't re-wire.

4. **Private groups are reused, not deleted.** Old code did
   `node_groups.remove(old)` then re-copied. That left materials pointing at a freed group.
   Now: if `P25D Toon_<obj>` exists, rewrite its fallback values in place.

Also added: a real `ERROR` report if every material failed (it used to claim success).

**What you must do:**

- Blender is probably fine — but reload the addon and **do a full Blender restart** if the
  crash happened during this session (stale `.pyc` will keep the old code alive).
- Select **one** character's meshes → Step 5 → pick a medium → OK.
- Report back: did it crash? did that character visibly change? did the other two stay
  unchanged?

**If it still doesn't work, check in this order:**

1. `P25D Toon` still exists in `bpy.data.node_groups` after the run. If not, `shared_ng`
   was `None` and every private group silently skipped.
2. The fallback VALUE nodes inside the private copy are really named
   `P25D Fallback <prop>` — if the names are wrong, the medium values never get written
   and all mediums will look identical.
3. Whether `toonify_material()` alone changes the look at all — that's the open question
   in Reference §6.

---

## REFERENCE — stable facts, read once and trust

### 1. The goal

Dead Air is an NPR animation project. Three characters share one scene. Each character must
get a **different Painterly 2.5D medium** (Anime, Oil, Crayon, …) so they read as different
art styles on screen.

Step 5 (`da.painterly`) is where this happens: user selects one character's meshes, picks
Preset + Medium + Shadow Style, clicks. That character gets toonified. The other two must
be **completely untouched**. `scene.p25d` must be restored afterwards.

### 2. Why per-character mediums are hard

- `scene.p25d` holds ALL medium/preset values. They are **scene-wide**. No native per-object
  medium exists.
- `obj.p25d_obj` is a per-object override group, but only for stroke/shadow/rim tweaks —
  not the medium itself.
- The shared node group `P25D Toon` is one asset for the whole scene.
- Inside it, fallback VALUE nodes named `P25D Fallback <prop>` can be written to lock a
  value for that group copy.

**So per-character style needs:** copy the group per character → write the medium's
fallback values into the copy → point materials at the copy → restore `scene.p25d`.

### 3. Confirmed crash causes — never do these

| Action | Result |
|---|---|
| `bpy.ops.p25d.toonify()` | `EXCEPTION_ACCESS_VIOLATION` (0xc0000005). Any argument form. |
| `hide_viewport = True` before a `p25d.*` operator | Crashes. |
| Holding a node ref across `toonify_material()` | Freed pointer → `EXCEPTION_ACCESS_VIOLATION`. |
| `nodes.remove()` after toonify, then touching the node | Same. |
| `node_groups.remove()` on a group materials still use | Dangling pointer. |

### 4. Attempt history

- **Attempt 1** — `bpy.ops.p25d.toonify()` with selection isolation. Hard crash.
- **Attempt 2** — direct `toonify_material()` + duplicate node cleanup. Different crash:
  freed TEX_IMAGE node reference. Restored to v3.3 afterwards, which brought Attempt 1's
  code back by accident.
- **v3.4** — current. Direct `toonify_material()`, no node refs held, no node removal,
  private groups reused.

### 5. Medium fallback values

These get written into the private group's VALUE nodes:

```
ANIME:      stroke_strength=0.0,  softness=0.015, shadow_value=0.55, rim_strength=0.12
OIL:        stroke_strength=0.7,  softness=0.05,  shadow_value=0.55, rim_strength=0.12
GOUACHE:    stroke_strength=0.45, softness=0.03,  shadow_value=0.55, rim_strength=0.12
WATERCOLOR: stroke_strength=0.3,  softness=0.12,  shadow_value=0.6,  rim_strength=0.08
CRAYON:     stroke_strength=0.9,  softness=0.05,  shadow_value=0.5,  rim_strength=0.1
PENCIL:     stroke_strength=0.12, softness=0.1,   shadow_value=0.58, rim_strength=0.06
```

### 6. The one open question

Does `toonify_material()` alone produce the visible medium difference, or do the fallback
VALUE nodes in the private copy carry it? v3.4 writes the fallbacks — if all mediums look
identical after Step 5, the fallback node names are the next thing to verify.

### 7. What "done" looks like

- Step 5 runs without crashing, on any of the three characters.
- The selected character visibly changes to the chosen medium.
- The other two are unchanged.
- `scene.p25d.medium` reads the same after Step 5 as before it.
- Running Step 5 again on the same character with a different medium updates only that
  character.

### 8. Repo

`ahmedmoh100/dead-air-addon`. `AGENTS.md` = editing rules. `CONTEXT.md` = this file.

Branch note: the v3.4 fix currently lives on branch `arena/fa0dd817-dead-air-addon`,
**not `main`**. Raw URLs pointing at `main` will not have it until merged.
