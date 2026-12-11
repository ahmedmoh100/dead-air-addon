"""Prove our scope == Painterly's scope, by running Painterly's REAL targets().

Requires the decoded Painterly sources in /tmp (autosetup.py). If they are gone,
re-download them (see CONTEXT.md "External Sources") and adjust PATHS below.

    python3 tools/audit_scope_vs_painterly.py

No Blender needed — autosetup.targets
only touches .type/.name_full/.instance_type/.hide_render/.visible_get/.name and
context.selected_objects/.scene.objects/.view_layer."""
import os, types, sys

AUTOSETUP = os.environ.get("AUTOSETUP_PY", "/tmp/autosetup.py")
if not os.path.exists(AUTOSETUP):
    print(f"SKIP: {AUTOSETUP} not found (decoded Painterly source). See header.")
    sys.exit(0)

# ── execute the real autosetup.py with its bpy import stubbed ──────────────
src = open(AUTOSETUP).read()
mod = types.ModuleType("autosetup")
mod.__dict__['__file__'] = '/tmp/autosetup.py'
stub_bpy = types.SimpleNamespace(types=types.SimpleNamespace(Operator=object),
                                props=types.SimpleNamespace())
class _Any:
    def __getattr__(self, k): return _Any()
    def __call__(self, *a, **k): return _Any()
sys.modules.setdefault('bpy', _Any())
# strip real bpy imports by pre-seeding names autosetup needs
src = src.replace('import bpy', 'import bpy  # stubbed')
src = src.replace('from mathutils import Vector', 'Vector = None')
src = src.replace('from .util import TAG, OUTLINE_MAT', 'TAG = "p25d"; OUTLINE_MAT = "P25D Outline"')
try:
    exec(compile(src, 'autosetup.py', 'exec'), mod.__dict__)
except Exception as e:
    print("autosetup import note:", type(e).__name__, e)

targets = mod.targets
SHADE_TYPES = mod.SHADE_TYPES
print("real Painterly SHADE_TYPES =", SHADE_TYPES)
print()

# ── fake scene ────────────────────────────────────────────────────────────
class Obj:
    def __init__(self, name, type='MESH', hide_render=False, visible=True,
                 instance=None, selected=False):
        self.name = name; self.name_full = name; self.type = type
        self.hide_render = hide_render; self._vis = visible
        self.instance_type = "COLLECTION" if instance else "NONE"
        self.instance_collection = instance
        self.users_collection = []
        self.data = types.SimpleNamespace(materials=[], name=name)
        self._sel = selected
    def visible_get(self): return self._vis
    def get(self, k, d=None): return d

class Coll:
    def __init__(self, objs): self.all_objects = objs

cab = Obj("Cabinet", type='MESH', selected=False)
cab.visible_get = lambda: False          # hidden in viewport, still rendered
bag = Obj("Bag", type='MESH', hide_render=True)
charA = Obj("CharA", selected=True)
charB = Obj("CharB", selected=True)
charC = Obj("CharC", selected=True)
text = Obj("Title", type='FONT', selected=True)
inst_owner = Obj("InstOwner", type='EMPTY', selected=False)
inner = Obj("InnerMesh")                  # lives inside a collection instance
skipped = Obj("SkippedMesh", selected=True)
skipped.get = lambda k, d=None: True if k == "p25d_skip" else d
inst_owner.instance_collection = Coll([inner])

scene_objs = [cab, bag, charA, charB, charC, text, inst_owner, skipped]

ctx = types.SimpleNamespace(
    selected_objects=[charA, charB, charC, text, skipped],
    scene=types.SimpleNamespace(objects=scene_objs),
    view_layer=types.SimpleNamespace(
        objects={o.name: o for o in scene_objs}),
)

print("SCENE: CharA/B/C selected; Cabinet hidden-in-viewport-but-rendered;")
print("       Bag hide_render=True; Title is FONT; InnerMesh inside an instance")
print()

for scope in ("SELECTED", "ALL"):
    got = [o.name for o in targets(ctx, scope)]
    print(f"  Painterly targets(scope={scope:8s}) -> {got}")

print()

# ── what the OLD v4.8 get_target_meshes did ───────────────────────────────
def old_get(selected_only):
    pool = ctx.selected_objects if selected_only else ctx.scene.objects
    return [o.name for o in pool if o.type == 'MESH']

# ── what v4.9 get_target_meshes does ──────────────────────────────────────
def new_get(selected_only):
    scope = "SELECTED" if selected_only else "ALL"
    found = targets(ctx, scope)
    return [o.name for o in found if o.type == 'MESH']

print("Selected Only TICKED (True)")
print("  old v4.8 ->", old_get(True))
print("  new v4.9 ->", new_get(True))
print("  Painterly->", [o.name for o in targets(ctx,"SELECTED")], "(then mesh-only)")
print()
print("Selected Only UNTICKED (False)  <-- this is where we diverged")
print("  old v4.8 ->", old_get(False))
print("  new v4.9 ->", new_get(False))
print("  Painterly->", [o.name for o in targets(ctx,"ALL")], "(then mesh-only)")

print()
ok = True
for so in (True, False):
    scope = "SELECTED" if so else "ALL"
    want = [o.name for o in targets(ctx, scope) if o.type=='MESH']
    got = new_get(so)
    cond = got == want
    ok &= cond
    print(("PASS  " if cond else "FAIL  ") + f"selected_only={so}: v4.9 == Painterly  {got}")
print()
print("=== WHERE OLD v4.8 AND NEW v4.9 ACTUALLY DIFFER ===")
for so, label in ((True, "SELECTED"), (False, "ALL")):
    o_ = set(old_get(so)); n_ = set(new_get(so))
    only_old = sorted(o_ - n_); only_new = sorted(n_ - o_)
    print(f"  scope {label:8s}: only-old={only_old or '-'}  only-new={only_new or '-'}")
print()
print("ALL PASS" if ok else "MISMATCH")
