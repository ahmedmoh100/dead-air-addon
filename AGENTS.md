# AGENTS.md — Dead Air Pipeline Addon

## ⛔ STEP 0 — RUN THIS BEFORE YOU READ, THINK OR EDIT ANYTHING

```bash
git fetch origin && git reset --hard origin/master
python3 tools/check_sync.py
```

**You MUST see `IN SYNC`. If it says `STALE`, stop and fix that first.**

**Why this is rule zero:** on 2026-12-11 a session opened a stale clone, found the file at
v4.7, and reported to the user: *"the LM's handoff described v4.9 but those changes were never
committed — only described… the `tools/` folder doesn't exist."* **All three claims were
false.** `origin/master` was at `a858e9e`, version **(4, 9)**, with both tools present. The
clone was simply behind by two commits.

**Never conclude "X was never committed" from your working copy.** Check `origin/master`
first, always:

```bash
git ls-remote --heads origin                        # what the remote actually is
git show origin/master:animation_apply.py | grep '"version"'
git ls-tree -r --name-only origin/master            # what files truly exist
```

Trust the remote over your checkout. A stale clone inventing "missing work" has already
wasted the user's time once.

---

Read this entire file before touching any code.

**Then read `CONTEXT.md`.** It is the message log between the Arena bot and the editor bot
(Kiro) — newest message at the top. This file is the rules; `CONTEXT.md` is the conversation.
If they disagree, the newest `CONTEXT.md` message wins.

---

## What this repo is

This is the source for `animation_apply.py` — a custom Blender addon for the **Dead Air** animation project. It is a single-file addon that lives inside a custom Blender build called **Enso Engine**.

Your job: edit `animation_apply.py` to fix or improve Step 5 (Apply Painterly). You produce edited code. A human copies it into the engine manually.

---

## The engine: Enso Engine 1.2.1

This is **not standard Blender**. It is a custom fork called **Enso Engine 1.2.1**, built on Blender 5.3.0.

Key differences from standard Blender:
- Has custom shader nodes: `ShaderNodeEnsoShadeInfo`, `ShaderNodeEnsoCelBands`, `ShaderNodeEnsoScreenRim`, `ShaderNodeEnsoLightRim`, `ShaderNodeEnsoCurvature`, `ShaderNodeEnsoSmoothNormals`
- Has a custom toon shading system built in (the Enso cel shader)
- Extensions live under `bl_ext.user_default.*` — NOT `bl_ext.blender.*`
- Painterly 2.5D (see below) is installed as an extension, imported as `bl_ext.user_default.painterly_25d`
- `surface_render_method` on materials only has `DITHERED` and `BLENDED` — no `OPAQUE` enum value

---

## The addon: animation_apply.py

Single Python file. Registered as a standard Blender addon (not an extension).

**Panel location:** 3D Viewport → N panel → "Dead Air" tab

**Steps in order:**
- VRoid Prep: A (Link Head), B (Pack & Prep), C (Export for AccuRIG)
- 1 — Scan Object
- 2 — Strip Old Nodes
- 3 — Set Base Color
- 4 — Apply Ensō Cel
- **5 — Apply Painterly** ← this is what needs fixing
- 6 — Scene Settings

**What Step 5 is supposed to do:**
- User selects one character's mesh objects
- Clicks Step 5, picks a Preset + Medium (Anime, Crayon, Oil, etc.) + Shadow Style
- The selected character gets the Painterly 2.5D toon shader applied
- Other characters in the scene must NOT be affected
- After the operator runs, the scene-wide Painterly settings must be restored to what they were before
- Each character gets a **private copy** of the P25D Toon node group so their style is locked independently

---

## The Painterly 2.5D addon

**What it is:** A third-party NPR toon shader addon installed in the engine.

**Import path:** `bl_ext.user_default.painterly_25d`

**Key modules:**
- `bl_ext.user_default.painterly_25d.toon` — toon shader node group builder
- `bl_ext.user_default.painterly_25d.post` — compositor post FX
- `bl_ext.user_default.painterly_25d.autosetup` — scene auto-setup helpers

**Key facts:**
- `scene.p25d` — scene-level property group. All medium/preset values live here. They are SCENE-WIDE.
- `obj.p25d_obj` — per-object override property group. Has: `use_override`, `stroke_strength`, `stroke_scale`, `shadow_value`, `threshold`, `albedo_flatten`, `rim_strength`, `light_influence`, `glow_strength`, `glow_color`, `outline_enable`, `outline_scale`
- The shared node group is called `P25D Toon` in `bpy.data.node_groups`
- Inside the group, fallback VALUE nodes are named `P25D Fallback <prop>` — writing to their `outputs[0].default_value` locks the value for that group copy
- Medium values (Anime, Crayon, etc.) write to `scene.p25d.*` — they are NOT per-object natively
- Per-character styles require: (1) copy the shared group per character, (2) write fallback values into the copy, (3) point each material's group node to the private copy, (4) restore `scene.p25d` after

**CRITICAL — `bpy.ops.p25d.toonify()` crashes Enso Engine 1.2.1:**
- Calling `bpy.ops.p25d.toonify()` with `scope='SELECTED'` causes EXCEPTION_ACCESS_VIOLATION (null pointer write in C code)
- Calling it without arguments ALSO crashes when multiple rigged meshes are present
- Do NOT use `bpy.ops.p25d.toonify()` in Step 5 at all
- Do NOT use `hide_viewport = True` on objects before calling any `p25d.*` operator — also crashes
- The safe alternative: import `toon.toonify_material(mat)` directly from `bl_ext.user_default.painterly_25d.toon` and call it per material in a loop

**Medium fallback values** (what to write into private group's VALUE nodes):
```
ANIME:      stroke_strength=0.0,  softness=0.015, shadow_value=0.55, rim_strength=0.12
OIL:        stroke_strength=0.7,  softness=0.05,  shadow_value=0.55, rim_strength=0.12
GOUACHE:    stroke_strength=0.45, softness=0.03,  shadow_value=0.55, rim_strength=0.12
WATERCOLOR: stroke_strength=0.3,  softness=0.12,  shadow_value=0.6,  rim_strength=0.08
CRAYON:     stroke_strength=0.9,  softness=0.05,  shadow_value=0.5,  rim_strength=0.1
PENCIL:     stroke_strength=0.12, softness=0.1,   shadow_value=0.58, rim_strength=0.06
```

---

## GG-style / Aerthas Xrd Shadow Style (v5.7)

- The Step 5 `AERTHAS_XRD` option appends `assets/aerthas/Arc System Works Blender Shader.blend`, using only `Arc System Works - Xrd` and its node-group dependencies.
- Keep the bundled `assets/aerthas/LICENSE.txt` and `NOTICE.md` with the data asset. Do not copy the separate Aerthas outline groups into this profile.
- The adapter feeds the existing base-color texture to the Xrd group, then its `Color` output to Painterly's `Base Color`. It reuses only clearly named SSS/ILM images; otherwise source defaults stay in place.
- Existing `Col` vertex colors are preserved. If the mesh has no `Col` attribute, the operator makes a neutral white fallback so the shader needs no character-specific paint. If that mesh is shared with unselected objects, copy mesh data first so the fallback remains scoped.
- Aerthas is an independent Shadow Style choice: do not force or overwrite the selected Painterly Medium or Preset. It still neutralizes Painterly's own surface shadow/rim values; those Painterly settings are scene-wide, while the Aerthas material group is applied only to Step 5 targets.
- Preserve the user's outline toggle and existing outline material/geometry-node systems. Do not change the post-effects graph for this profile. A real Enso F12 render and the user's visual comparison are required before claiming a style match.

---

## The scene

Three characters are present:
- `Armature` (right) — armored character, 4 mesh children
- `Armature.001` (left) — hoodie character with TV head, 2 mesh children
- `Armature.002` (center) — body suit character with TV head, 2 mesh children

Materials use Enso cel shader nodes (`ShaderNodeEnsoShadeInfo`, `ShaderNodeEnsoCelBands`) already applied from Steps 1–4. Step 5 adds Painterly on top.

---

## Rules for editing

1. **Keep Python logic in one file.** The add-on logic stays in `animation_apply.py`; licensed data-only assets may live in `assets/` alongside their required license and notice.
2. **Do not use `bpy.ops.p25d.toonify()`** — it crashes. Use `toon.toonify_material(mat)` directly.
3. **Do not use `hide_viewport`** before any `p25d.*` operator — crashes.
4. **Operator properties use annotation syntax without spaces before the colon.** `medium: EnumProperty(...)` NOT `medium : EnumProperty(...)` — the space causes the property to not register in Enso Engine.
5. **Import Painterly as:** `from bl_ext.user_default.painterly_25d import toon as _p25d_toon`
6. **`surface_render_method`** on materials: check valid values before setting — `OPAQUE` does not exist in this engine, use `DITHERED` as the fallback.
7. **Restore `scene.p25d`** after Step 5 runs. The medium and preset are scene-wide. Other characters must keep reading the scene values they had before.
8. **Per-character styling goes in `obj.p25d_obj`, never in node groups.** The private
   "one copied node group per character" idea is **dead** — see CONTEXT.md M3. The
   `P25D Fallback <prop>` nodes inside the group are baked fallbacks that the shader only
   reads when `scene.p25d.alive == 0`, which never happens. Writing them changes nothing.
   Set the `p25d_obj.<prop>` values **first**, then `use_override = True`. Only nine keys
   are object-capable: `threshold`, `albedo_flatten`, `shadow_value`, `stroke_strength`,
   `stroke_scale`, `light_influence`, `rim_strength`, `glow_strength`, `glow_color`.
   Do not create, copy, or remove node groups for per-character styling.
9. Do not add new steps, new buttons, or new panels unless asked.
10. Output the full `animation_apply.py` file, not a diff or partial snippet.

---

## Known issues — both FIXED (crash in v3.4, inert styling in v3.5)

**Step 5 used to crash Blender** when `bpy.ops.p25d.toonify()` was called. The fix (now in the code) bypasses the operator entirely and calls `toon.toonify_material(mat)` per material directly. After that call returns, the shared P25D Toon node group is copied to a private copy per object, the medium's fallback values are written into the private copy's VALUE nodes, and each material's group node is pointed at the private copy.

The crash was confirmed in the crash log:
```
bpy.ops.p25d.toonify()  # Operator
ExceptionCode: EXCEPTION_ACCESS_VIOLATION (0xc0000005)
```

**Second crash lesson (do not repeat):** `toonify_material()` REBUILDS the material's node tree. A previous attempt crashed at `links.new(p25d_node.outputs[0], output.inputs['Surface'])` because it held a TEX_IMAGE node reference from `get_base_color()` across the call, then removed "duplicate" nodes — the freed node reference caused the access violation. Rules:
- Read the base color BEFORE calling `toonify_material()`. Store only the image name (string) and/or color tuple — never a node.
- Re-find every node AFTER the call returns, from the rebuilt tree.
- Never remove nodes after toonify and then touch them.
- Do NOT re-read the base color after toonify (the Principled may be gone; `get_base_color()` would return flat gray and wipe the texture wiring). Base Color + Surface links live on the group node and survive the `node_tree` swap to the private copy.

The fix must not use `bpy.ops.p25d.toonify()` at all.

---

## The inert-styling bug — FIXED in v3.5 (read before touching look settings)

Three versions of this addon wrote `P25D Fallback <prop>` VALUE nodes inside the toon node
group and then swapped the material's group node to a per-object copy. **None of that had
any visible effect**, and this is why:

```python
# toon.py — _Settings.__call__
live     = Attribute(VIEW_LAYER, "p25d.<prop>")   # the value you actually see
fallback = "P25D Fallback <prop>" node            # baked copy, used only if add-on missing
mix(factor = Attribute(VIEW_LAYER, "p25d.alive"), A=fallback, B=live)
```

`p25d.alive` is `True` by default and nothing in the add-on ever sets it to `False`, so the
mix always resolves to `live`. The fallback nodes are dead weight. `apply_toon_settings()`
says so in its own docstring: *"Settings are read inside the shader. Only the baked
fallbacks are refreshed here."*

**Rules that follow from this:**

- To change the look **scene-wide**: write `scene.p25d.<prop>`.
- To change the look **per character**: write `obj.p25d_obj.<prop>` and set
  `use_override = True`. Values first, gate last.
- Never write `P25D Fallback *` nodes. Never build per-object node-group copies.
- Compositor look (`post.py`: `kuwahara_*`, `paper_tooth`, `dots_strength`, `granulation`,
  `paint_wobble`, `edge_darken`, `paper_strength`, `shadow_pattern`) is **scene-wide**.
  It cannot be per-character. Do not try.

---

## The two order traps — v3.6 (get these wrong and styling silently does nothing)

Both live in `painterly_25d/__init__.py`. Neither raises an error. Both produce the
"Crayon looks identical to Anime" symptom.

**1. `_seeded` must be set before `use_override`.**

```python
def _upd_use_override(self, context):
    if self.use_override and not self.get("_seeded"):
        for k in ("threshold", "shadow_value", "stroke_strength", "stroke_scale",
                  "albedo_flatten", "rim_strength", "light_influence", "glow_strength"):
            setattr(self, k, getattr(context.scene.p25d, k))   # overwrites your writes
        self["_seeded"] = True
```

Correct: write values → `ov['_seeded'] = True` → `ov.use_override = True`.

**2. Never set `preset` after `medium`.**

`_restore_base()` is the first statement of `apply_medium()` and does `del s["_var_base"]`.
`MEDIA[...]` writes `shadow_tint` / `shadow_tint_amount` / `shadow_hue_shift`, which `_vary()`
has already snapshotted into `_var_base`. `apply_preset()` deletes that snapshot, so the
preset's shadows come back and the medium's shadow tweaks are lost for good.

Correct: `preset = 'DEFAULT'` first (once), then `medium = KEY`, then read the values.

**3. Order of everything that writes `p25d_obj`:** medium → shadow style → re-assert
`_seeded` + `use_override` last.

**4. Post FX is not optional if you want the medium to read.** `kuwahara_*`, `paper_tooth`,
`dots_*`, `granulation`, `paint_wobble` are the crayon/watercolour texture. They are
compositor-scene-wide, and `_apply_all()` never writes post settings, so enabling Post FX
does not reset user tweaks. `Apply Post FX` defaults to `True` for that reason.

---

## Shared materials — v3.7 (this was the real per-character bug)

Imported VRoid/FBX characters **share material datablocks**. A duplicated character points
at the *same* `M_Shirt` — `mat.users == 2`, one node tree. Any node edit through one
object's slot changes both characters.

Old code copied materials only in Step 5. Steps 2, 3 and 4 edited `slot.material` directly,
so `DA_CelMix`, `DA_ShadeInfo` and `DA_CelBands` landed on the shared tree and both
characters ended up identical. Painterly then had nothing left to differentiate.

**Rule: call `make_materials_single_user(objects)` at the TOP of any operator that writes to
a material's node tree.** Steps 2, 3, 4 and 5 all do. It copies every slot with
`mat.users > 1`, renames to `f"{mat.name}_{obj.name}"`, and stamps
`obj["da_su_<slot>"] = mat.name` so it will not copy twice.

Do not "optimise" this away to save memory — sharing is exactly what breaks per-character
styling. If you need to prove sharing, Step 1 (Scan) reports it as
`SHARED by N user(s) — also on: <objects>`.

---

## Never hard-default a Medium/Preset picker — v3.8

`medium_map.get(self.medium, 'ANIME')` and `preset_map.get(self.preset, 'NIGHT')` could
never return `None`, so Step 5 always forced a medium and preset onto the scene. Then the
restore block reassigned `scene.p25d.medium` / `.preset`, which re-fires Painterly's
`update=` callbacks with the OLD values — silently rewriting the scene-wide look.

Rules:

1. `Medium` and `Preset` pickers must offer an explicit **"Don't touch (keep scene)"**
   entry, and it must be the default.
2. Resolve with `map.get(value)` — **no fallback argument**. `None` must mean "leave alone".
3. Guard every use of the key with `if key is not None`.
4. Only restore a scene property **if you actually changed it**. Reassigning an unchanged
   property still fires its `update` callback.

`Medium` defaults to `'OIL'` to match Painterly's own `default="OIL"`, not `'ANIME'`.

---

## Shadow Style only has 3 usable settings — v3.9

A `SHADOW_PRESETS` entry contains two kinds of key. Of GG_HARD's 10 keys, only 3 are
object-capable:

```
per-object  : threshold, shadow_value, rim_strength
scene-only  : softness, shadow_hue_shift, shadow_saturation, shadow_tint_amount,
              shadow_tint, lit_value, rim_color
```

The old `apply_shadow_preset` did `if not hasattr(ov, key): continue`, silently dropped 7 of
10, and still reported the preset name as if it had applied. If you ever see a preset
"doing nothing", count the keys that survive `MEDIUM_OBJECT_KEYS`.

Scene-only keys are applied **only** when `allow_scene_wide=True` (wired to `apply_post`),
because they are global and would leak onto every other character.

**Also — `get_selected_meshes()` takes everything selected.** If the user has two objects
selected that belong to different characters, Step 5 paints both. Do not assume a selection
is one character.

**Report honestly:** `apply_shadow_preset` returns
`(n_objects_changed, applied_keys, skipped_scene_keys)`. Use all three. Never print a preset
name as a success when most of it was skipped.

---

## The hard limit — per-character medium is ~1 setting (measured, v4.0)

Do not overclaim this. Measured against Painterly's own `MEDIA` dict, every medium differs
from `_OIL` in 12–18 settings, but only **one** of those has an object counterpart:

```
ANIME / CRAYON / WATERCOLOR / PENCIL / GOUACHE  ->  stroke_strength  (only)
```

`paper_tooth`, `dots_strength`, `dots_size`, `granulation`, `paint_wobble`, `edge_darken`,
`kuwahara_mix`, `kuwahara_size`, `kuwahara_clean`, `shadow_pattern`, `paper_strength`,
`color_jitter`, `color_drift`, `ink_from_object`, `outline_jitter`, `softness`,
`base_stroke`, `dab_variation`, `paint_grain`, `stroke_stretch` — **all scene-wide or
compositor-only.**

Consequences:

- Crayon vs Anime per character = a brush-strength difference, not two mediums. Say that
  plainly; do not call it "full per-character styles".
- Putting a non-object key in `MEDIUM_OVERRIDES` or `SHADOW_PRESETS` is worse than useless:
  it makes the code look like it does more than it does. Only `MEDIUM_OBJECT_KEYS` belong
  there. `MEDIUM_OVERRIDES` was cleaned of `base_stroke`, `softness`, `stroke_stretch`
  in v4.0 for exactly this reason.
- To genuinely differentiate characters, the scene medium has to change per shot/render.
  That is a scheduling problem, not something the addon can fix.

---

## The medium is scene-wide. Do not "restore" it. v4.1

`p25d_obj` holds **9 scalars**. The medium itself is read live from the scene:

```python
live = Attribute(VIEW_LAYER, "p25d.<prop>")          # SCENE-WIDE
g    = mix(factor=p25d_obj.use_override, A=live, B=obj_value)
```

There is **no per-object medium** in Painterly 2.5D. A medium is 12–18 settings
(`kuwahara_*`, `paper_tooth`, `dots_*`, `granulation`, `paint_wobble`, `edge_darken`,
`shadow_pattern`, `softness`, `stroke_stretch`, …) and 11–17 of those have no object
counterpart. Only `stroke_strength`, `stroke_scale`, `albedo_flatten`, `threshold`,
`shadow_value`, `rim_strength`, `light_influence`, `glow_strength`, `glow_color` are per
object.

**Old bug, do not reintroduce:** Step 5 set `scene.p25d.medium`, wrote the 9 scalars, then
*restored* `scene.p25d.medium` to its previous value. That deleted the medium immediately.
The status bar said `CRAYON/GOLDEN` while the viewport showed Anime. If you ever see the
report disagreeing with the viewport, look for a restore.

**Current behaviour (v4.1):** Step 5 leaves the scene on the chosen medium. The scene look
therefore follows the last character painted. That is correct and honest. Per-character
styling is limited to the 9 scalars on top of the shared scene medium.

Do not promise per-character *mediums*. It cannot be done from Python in this addon.

---

## Scope vs style — v4.2 (do not conflate these)

Step 5 has two independent switches. They control different things and must not be merged:

| Switch | Controls | Cannot control |
|---|---|---|
| `selected_only` | which objects get **toonified** | the medium (still `scene.p25d`) |
| `apply_post` | whether the **compositor** is built | per-object anything |

`apply_post` is gated on `not selected_only`: the compositor is scene-wide and running it
with a partial selection would silently repaint everything. With `selected_only` on, Post FX
is skipped and the user is told via `report({'INFO'})`.

`get_target_meshes(context, selected_only)` is the single place that decides scope. Use it,
don't re-implement `selected_only` logic inline.

**Never describe `selected_only` as per-character styling.** It is a scope switch, exactly
like Painterly's own "Selected Objects Only". The medium remains scene-wide (see M11/M10).

---

## `selected_only` must gate the scene write too — v4.3

Adding the checkbox (v4.2) was not enough. Step 5 still wrote `scene.p25d.medium`
unconditionally, and because the medium lives on the **scene**, that repaints every
character no matter what is selected.

```python
apply_medium_to_scene = (p25d_medium_key is not None) and not self.selected_only
```

- `selected_only=True`  -> **never** touch `scene.p25d.medium`; write only `p25d_obj` scalars
- `selected_only=False` -> set the scene medium (this is the only path that changes the look)

Two more things that make a character appear to "resist" a style change:

1. `toonify_material()` returns early on any material that already contains a `P25D Toon`
   group node. Already-painted characters are counted in `done` but not re-processed.
2. `p25d_obj.use_override` left `True` from a previous run pins that character's 9 scalars.
   Step 5 warns and names those objects. The fix is user-side: untick
   **Painterly 2.5D Override** in Object Properties.

Never let `selected_only` silently change the scene medium. That is the exact bug that made
the checkbox look broken.

---

## `selected_only` gates CONVERSION, never the medium — v4.4

v4.3 got this backwards and made the Medium picker inert whenever the box was ticked (its
default). Do not repeat it.

```
selected_only = which objects get TOONIFIED                     (conversion)
medium/preset = scene-wide look, applied whenever one is picked  (NOT gated)
p25d_obj      = <=9 scalars, written ONLY on a scoped apply      (gated)
```

On a **scene-wide** apply (`selected_only=False`) Step 5 must actively release stale
overrides:

```python
for o in scene.objects:
    if getattr(o.p25d_obj, 'use_override', False):
        o.p25d_obj.use_override = False
```

A character with `use_override` on pins its 9 scalars and **ignores a new scene medium** —
that is the real reason one character "refuses" to change style.

**And the trap that bit twice:** the re-assert loop
(`_seeded = True; use_override = True`) at the end of the operator must **also** be gated on
`selected_only`. Ungated, it re-pins every character immediately after the release and
silently undoes the whole scene apply.

---

## Never gate `bpy.ops.p25d.post()` on a scope switch — v4.5

`post.build_post()` creates the **compositor**: paper grain, Kuwahara, dots, wobble. Without
it the toon shader is flat and every medium looks broadly alike — "picked Crayon, nothing
happened".

v4.2 gated it on `not selected_only`. Since `selected_only` defaults to `True`, the
painterly pass was **skipped by default**. That was wrong on the reasoning too: a compositor
pass does not repaint objects, it recolours the final image, so conversion scope is
irrelevant to it.

Correct:

```python
if self.apply_post:
    bpy.ops.p25d.post()
```

No scope coupling. If the user does not want it, they untick Post FX.

**Debug ladder when the look does not change:** (1) confirm `version`, (2) change Medium in
the Painterly panel by hand — if that does not react either, `apply_medium`'s callback is not
firing in Enso and addon code cannot fix it, (3) check the Compositing tab for an empty
`compositor_node_group`, meaning `post()` silently no-opped.

---

## The real model: scope the TOONIFY, not the medium (v4.6)

Read `autosetup.targets()` — it is the whole scope mechanism:

```python
def targets(context, scope="AUTO"):
    if scope != "ALL":
        sel = _expand(context.selected_objects)
        if sel or scope == "SELECTED":
            return sel
    return _expand([o for o in context.scene.objects if o.visible_get() or _renders(o, vl)])
```

`P25D_OT_toonify` = `toonify_material(m) for m in materials_of(targets(scope))`.

**An object outside the scope is never toonified, so it keeps its ordinary Principled
material and cannot be affected by the look.** That is the only way "only this character"
can ever mean anything.

So the two levels are:

1. **Material level — is it toonified at all?** Binary, per material. ← this is what scope controls
2. **Numeric level — what values?** Scene-wide, except 9 keys pinnable via `p25d_obj`.

Rules:

- `selected_only=True`  → toonify the selection only. **Do not write `scene.p25d` look
  values** (they leak to every already-toonified character) and **do not write `p25d_obj`**
  (pinning a character is what made looks stick and resist later changes).
- `selected_only=False` → mirror `autosetup.targets(context, "ALL")`, set preset→medium, and
  release stale `use_override` on every mesh.
- Only **Shadow Style writes `p25d_obj`**, and only when a style is actually picked. `NONE`
  must write nothing.

**You cannot have two different toonified mediums side by side.** That is genuinely
impossible. But "apply this look to this character, leave the others alone" is exactly what
Painterly's scope does, and it is achievable by not toonifying the others.

---

## The look is ALWAYS written. Only the toonify is scoped. v4.7

Verbatim from Painterly's `P25D_OT_all` — there is **no special case**:

```python
scope = "SELECTED" if sc.p25d.only_selected else "ALL"
bpy.ops.p25d.toonify(scope=scope)   # ONLY this is scoped
bpy.ops.p25d.outline(scope=scope)   # scoped
bpy.ops.p25d.post()                 # NOT scoped
_apply_all(sc)                      # NOT scoped — scene values, always
```

So:

```python
if p25d_medium_key or p25d_preset_key:   # NO scope term
    ...
```

**Two versions gated this and both were wrong:**
- v4.3 gated it on `not selected_only` → Medium picker inert.
- v4.6 gated it on `not selected_only` again while "fixing scope" → toonified 13 materials
  and applied no look.

Never condition the look write on the conversion scope.

**What isolation actually means:** an object **never toonified** keeps its Principled
material and is unaffected. An object **already toonified** reads the scene medium and
follows it — that is inherent to a scene-wide medium, not a bug. If a character must keep a
different look, it needs its own `p25d_obj` pin, and only the 9 scalar keys can be pinned.

---

## VERIFIED WORKING — v4.7 (M18). Stop changing scope.

Measured in Blender via MCP:

```
scene.p25d.medium = CRAYON, preset = GOLDEN, stroke_strength = 0.9
compositor: 112 nodes, active
selected character  -> toonified = True
right character     -> toonified = False on all 4 meshes  (genuinely untouched)
centre character    -> toonified = True from an EARLIER run (follows the scene)
```

Scope works. The look is scene-wide. Both statements are simultaneously true and correct.

**Do not open another version for "per-character style".** It has been gated four ways
already and each one broke something:
- v4.3 gated the medium on scope → Medium picker inert
- v4.4 removed the gate
- v4.6 re-gated it while fixing scope → toonified with no look
- v4.7 removed it again → verified working

If per-character mediums are ever genuinely required, that is a Painterly feature request,
not something this addon can do from Python.

---

## The viewport is NOT the final image (M19) — read before debugging "it didn't apply"

The crayon/painterly texture is produced by the **compositor** (`post.py`): two-pass
Kuwahara, halftone dots in shadow, paper, paper tooth, film grain. `build_post()` sets
`scene.render.use_compositing = True`.

**Compositing applies to renders.** A normal solid/material viewport preview does not show it.
So the viewport can look flat while the render is fully painterly.

Judge the look in:
- **F12 → Render Image**, or
- the viewport with shading set to **Rendered**.

`post.py`'s docstring even says the graph rescales from resolution *"so viewport, any render %
and any aspect ratio match the final render"* — it is designed to agree with the render, but
the viewport preview is still not the render.

**Do not change code because the viewport looks flat.** Several v4.x "fixes" were chasing
this misunderstanding. If a genuine problem is suspected, check in this order:
1. `scene.render.use_compositing` is True
2. the Compositing workspace shows the built graph wired to the Composite node
3. the character's materials actually contain a `P25D Toon` group (i.e. were toonified)

---

## SCOPE AUDIT (M20, v4.8) — scope is broken in ONE place. Do not "fix" it in others.

Audited every mention of scope in `DA_OT_Painterly.execute`:

| What | Scoped? | Correct? |
|---|---|---|
| `objects = get_target_meshes(context, self.selected_only)` | **YES** | ✅ **the only real place** |
| Step 4b `for obj in objects: toonify_material()` | via `objects` | ✅ |
| look write `if p25d_medium_key or p25d_preset_key:` | no | ✅ must stay unscoped |
| stale-pin release `if not self.selected_only:` | yes | ✅ by design |
| `apply_shadow_preset` on `shadow_style != 'NONE'` | no | ✅ |
| `bpy.ops.p25d.post()` on `apply_post` | no | ✅ |

**Exactly one `if not self.selected_only:` may exist in `execute`** — the release loop. If you
add another, you are re-introducing v4.3 or v4.6.

**Deleted dead code in v4.8 that made this LOOK like two places:**
- `scene_objects = autosetup.targets(context, "ALL")` — built, never used
- `live = {}` — assigned, never read (v4.4 leftover)

## Post FX must be VERIFIED, never assumed (v4.8)

A bare `try/except` around `bpy.ops.p25d.post()` reported success even when nothing was built,
leaving a render with no paper/grain/dots and no way for the user to know. Always read back:

```python
ng = context.scene.compositing_node_group
post_nodes = len(ng.nodes) if ng else 0
# ON (N nodes)  /  built but use_compositing OFF  /  NOT BUILT
```

The status line prints this. **`F12` is the only way to judge the look** — the viewport does not
run the compositor.

---

## HOW TO VERIFY — and what verification can and can't prove (M21, v4.9)

**Run this before and after touching Step 5:**
```bash
python3 tools/verify_step5.py        # must print 23/23 PASS
python3 tools/audit_scope_vs_painterly.py   # must print ALL PASS
```

**These are STATIC checks.** They parse `animation_apply.py` and assert on the syntax tree, and
they run Painterly's real `targets()` against fake objects. They prove **what the code says and
which paths are gated.** They do **not** prove the operator runs in Blender, that
`p25d.post()` builds the compositor on Enso 1.2.1, or that the render looks right.

**Never claim Step 5 "is fixed and verified" on static checks alone.** State exactly which of
these is proven and which is awaiting the user's F12.

## The UI text must match behaviour (v4.9)

The Post FX checkbox said *"It only runs when 'Selected Only' is unticked. Skipped otherwise."*
— false since v4.5, and the user ticks that box. He reads labels, not source.

**Any time you change behaviour, grep the `name=` / `description=` / `box.label` strings of the
same operator and fix the lies too.** `tools/verify_step5.py` asserts this.

## Scope must delegate to Painterly, not be re-implemented (v4.9)

`get_target_meshes` now calls `autosetup.targets(context, scope)`. The hand-rolled version
differed from Painterly in four ways, measured by `tools/audit_scope_vs_painterly.py`:

- only MESH, while Painterly shades MESH/CURVE/FONT/SURFACE
- ignored collection instances (`_expand`)
- ignored `hide_render`
- **ignored the `p25d_skip` tag** ← the measured divergence

Never re-implement scope. Delegate.

---

## Check the version in the status line before diagnosing (M23)

The report string is version-stamped by its wording. The user reported two rounds of bugs that
were actually produced by an **older build than the code in this repo**:

| Report text ends with | That is |
|---|---|
| `...Objects never toonified stay untouched.` | **v4.7 and earlier** |
| `...Post FX: ON (N nodes). Check the look with F12...` | v4.8+ |

**Read the status line first.** If it does not match the version you think is installed,
nothing else in the screenshot can be trusted — reinstall, then ask again.

## Shadow Style must NEVER write p25d_obj (v5.0)

This was the cause of `stroke_strength` being OIL's 0.7 while the medium was Crayon 0.9.

`stroke_strength` is **not a key of GG_HARD** (nine keys: threshold, softness,
shadow_hue_shift, shadow_saturation, shadow_value, shadow_tint_amount, shadow_tint,
lit_value, rim_strength, rim_color), so it was never written on purpose. It arrived via the
reseeding callback:

```python
def _upd_use_override(self, context):
    if self.use_override and not self.get("_seeded"):
        for k in (... "stroke_strength" ...):
            setattr(self, k, getattr(context.scene.p25d, k))   # stamps the scene
```

Picking **any** Shadow Style therefore stamped the scene's scalars onto the object and then
pinned it, so the object ignored the medium from then on.

**Rule:** `use_override = True` must appear nowhere in this addon outside a docstring.
Shadow Style is **scene-wide** via `apply_shadow_style_scene()`. `release_pins()` clears any
pin that exists. `verify_step5.py` enforces all of this — 29 assertions.
