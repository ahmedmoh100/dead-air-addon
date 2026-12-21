bl_info = {
    "name": "Dead Air — Pipeline Tools",
    "author": "Dead Air Pipeline",
    "version": (5, 7),
    "blender": (5, 2, 0),
    "category": "Material",
    "description": "Dead Air NPR pipeline — Ens\u014d, Painterly, and Aerthas Xrd-style shading.",
}

import bpy
import os
import math
from bpy.props import PointerProperty, EnumProperty, FloatVectorProperty, StringProperty, BoolProperty
from bpy.types import Panel, Operator, PropertyGroup


SHADOW_COLORS = {
    'skin':    (0.10, 0.07, 0.12),
    'cloth':   (0.05, 0.04, 0.10),
    'rock':    (0.08, 0.06, 0.12),
    'prop':    (0.08, 0.06, 0.12),
    'default': (0.08, 0.06, 0.12),
}

OUTLINE_MAT_NAMES = {'NPR_M_Outline', 'NPR_Outline_Black', 'NPR_InvertedHull'}
SKIP_MAT_NAMES = {'NPR_M_Outline', 'NPR_Outline_Black', 'NPR_InvertedHull', 'ST_Outline'}

ACCURIG_EXPORT_DIR = r'D:\BlenderBot\projects\dead-air\source\characters'

ACCURIG_EXCLUDE_KEYWORDS = [
    'cape', 'sword', 'dragon', 'weapon', 'prop', 'background',
    'floor', 'wall', 'room', 'environment', 'env', 'light',
    'original', 'rigged', 'backup', 'old', 'ref',
]

HEAD_BONE_CANDIDATES = [
    'J_Bip_C_Head', 'CC_Base_Head', 'head', 'Head', 'HEAD',
]

def find_character_armature(context):
    active = context.active_object
    if active and active.type == 'ARMATURE':
        return active
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if not arms:
        return None
    return max(arms, key=lambda a: len(a.data.bones))

def find_head_bone(armature_obj):
    bones = armature_obj.data.bones
    for name in HEAD_BONE_CANDIDATES:
        b = bones.get(name)
        if b:
            return name
    for b in bones:
        if 'head' in b.name.lower():
            return b.name
    return None

def is_excluded_from_accurig(obj_name):
    low = obj_name.lower()
    return any(kw in low for kw in ACCURIG_EXCLUDE_KEYWORDS)

def force_opaque(objects):
    fixed = 0
    for obj in objects:
        if not obj or obj.type != 'MESH':
            continue
        for slot in obj.material_slots:
            mat = slot.material
            if not mat or is_outline_mat(mat):
                continue
            try:
                if hasattr(mat, 'surface_render_method'):
                    valid = [i.identifier for i in bpy.types.Material.bl_rna.properties['surface_render_method'].enum_items]
                    target = 'OPAQUE' if 'OPAQUE' in valid else 'DITHERED'
                    if mat.surface_render_method != target:
                        mat.surface_render_method = target
                        fixed += 1
                elif getattr(mat, 'blend_method', 'OPAQUE') != 'OPAQUE':
                    mat.blend_method = 'OPAQUE'
                    fixed += 1
            except Exception:
                pass
    return fixed


# ---------------------------------------------------------------------------
# VROID PREP — A
# ---------------------------------------------------------------------------
class DA_OT_LinkHead(Operator):
    bl_idname  = "da.link_head"
    bl_label   = "A — Link Head to Body"
    bl_description = (
        "Scans the scene. If a character armature exists, parents any unparented "
        "selected meshes to its head bone. If no armature yet, reports what is "
        "unparented so you know what goes to AccuRIG."
    )

    def execute(self, context):
        arm_obj = find_character_armature(context)
        if not arm_obj:
            unparented = [
                o for o in bpy.data.objects
                if o.type == 'MESH' and o.parent is None
                and o.name in context.view_layer.objects
                and not is_excluded_from_accurig(o.name)
            ]
            if unparented:
                self.report({'INFO'}, f"No armature found. Unparented meshes ready for AccuRIG: {[o.name for o in unparented]}")
            else:
                self.report({'INFO'}, "No armature found and no unparented meshes — scene looks ready.")
            return {'FINISHED'}

        head_bone_name = find_head_bone(arm_obj)
        if not head_bone_name:
            self.report({'WARNING'}, f"Armature '{arm_obj.name}' has no recognisable head bone.")
            return {'CANCELLED'}

        selected = [o for o in context.selected_objects if o.type == 'MESH' and o.parent != arm_obj]
        if not selected:
            selected = [
                o for o in bpy.data.objects
                if o.type == 'MESH' and o.parent != arm_obj
                and o.name in context.view_layer.objects
                and not is_excluded_from_accurig(o.name)
            ]

        if not selected:
            self.report({'WARNING'}, "All meshes already parented to armature — nothing to link.")
            return {'FINISHED'}

        done = []
        for obj in selected:
            world_mat = obj.matrix_world.copy()
            obj.parent = arm_obj
            obj.parent_type = 'BONE'
            obj.parent_bone = head_bone_name
            bpy.context.view_layer.update()
            obj.matrix_world = world_mat
            done.append(obj.name)

        self.report({'INFO'}, f"Linked to '{head_bone_name}' on '{arm_obj.name}': {', '.join(done)}.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# VROID PREP — B
# ---------------------------------------------------------------------------
class DA_OT_PackPrep(Operator):
    bl_idname  = "da.pack_prep"
    bl_label   = "B — Pack & Prep"
    bl_description = "Pack all textures into the .blend. Apply scale. Report issues."

    def execute(self, context):
        issues, done = [], []
        packed = 0
        for img in bpy.data.images:
            if img.packed_file:
                continue
            if img.filepath:
                try:
                    img.pack()
                    packed += 1
                except Exception as e:
                    issues.append(f"Could not pack image '{img.name}': {e}")
        done.append(f"Packed {packed} image(s) into .blend")

        needs_scale = []
        for obj in bpy.data.objects:
            if obj.type not in {'MESH', 'ARMATURE'}:
                continue
            if is_excluded_from_accurig(obj.name):
                continue
            if any(abs(s - 1.0) > 0.001 for s in obj.scale):
                needs_scale.append(obj.name)

        if needs_scale:
            bpy.ops.object.select_all(action='DESELECT')
            for name in needs_scale:
                obj = bpy.data.objects.get(name)
                if obj and obj.name in context.view_layer.objects:
                    obj.select_set(True)
                    context.view_layer.objects.active = obj
            bpy.ops.object.transform_apply(scale=True)
            done.append(f"Applied scale on: {', '.join(needs_scale)}")
        else:
            done.append("All scales already 1.0")

        for obj in bpy.data.objects:
            if obj.type == 'MESH' and len(obj.material_slots) == 0:
                issues.append(f"'{obj.name}' has no materials")

        if not bpy.data.filepath:
            issues.append("File is unsaved")

        for d in done:
            self.report({'INFO'}, f"✓ {d}")
        for i in issues:
            self.report({'WARNING'}, f"⚠ {i}")
        self.report({'INFO'}, "Pack & Prep done.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# VROID PREP — C
# ---------------------------------------------------------------------------
class DA_OT_ExportAccuRIG(Operator):
    bl_idname  = "da.export_accurig"
    bl_label   = "C — Export for AccuRIG"
    bl_description = "Export mesh objects as FBX to the Dead Air characters folder."

    def execute(self, context):
        user_selected = [o for o in context.selected_objects
                         if o.type == 'MESH' and not is_excluded_from_accurig(o.name)]
        bpy.ops.object.select_all(action='DESELECT')

        def uses_armature(obj, arm):
            if obj.parent == arm:
                return True
            for mod in obj.modifiers:
                if mod.type == 'ARMATURE' and mod.object == arm:
                    return True
            return False

        all_meshes = [
            o for o in bpy.data.objects
            if o.type == 'MESH' and o.name in context.view_layer.objects
            and not is_excluded_from_accurig(o.name)
        ]

        if user_selected:
            meshes = user_selected
        else:
            arm_obj = find_character_armature(context)
            if arm_obj:
                meshes = [o for o in all_meshes if uses_armature(o, arm_obj)]
                if not meshes:
                    meshes = [o for o in all_meshes if o.parent is None]
            else:
                meshes = all_meshes

        meshes = [o for o in meshes if o.type == 'MESH']
        if not meshes:
            self.report({'ERROR'}, "Nothing to export.")
            return {'CANCELLED'}

        for obj in meshes:
            obj.select_set(True)

        blend_name = os.path.splitext(os.path.basename(bpy.data.filepath))[0] if bpy.data.filepath else "character_export"
        export_path = os.path.join(ACCURIG_EXPORT_DIR, f"{blend_name}_for_accurig.fbx")
        tex_dir = os.path.join(ACCURIG_EXPORT_DIR, f"{blend_name}_for_accurig.fbm")
        os.makedirs(ACCURIG_EXPORT_DIR, exist_ok=True)
        os.makedirs(tex_dir, exist_ok=True)

        saved_slots = []
        for obj in meshes:
            for i, slot in enumerate(obj.material_slots):
                mat = slot.material
                if not mat or not mat.node_tree or '(Instance)' not in mat.name:
                    continue
                nodes = mat.node_tree.nodes
                tex_node = next((n for n in nodes if n.type == 'TEX_IMAGE' and n.image and n.image.has_data), None)
                if not tex_node:
                    continue
                export_mat = bpy.data.materials.new(name=f"_EXP_{mat.name}")
                export_mat.use_nodes = True
                en, el = export_mat.node_tree.nodes, export_mat.node_tree.links
                en.clear()
                out = en.new('ShaderNodeOutputMaterial')
                bsdf = en.new('ShaderNodeBsdfPrincipled')
                tex = en.new('ShaderNodeTexImage')
                tex.image = tex_node.image
                el.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
                el.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
                obj.material_slots[i].material = export_mat
                saved_slots.append((obj, i, mat, export_mat.name))

        unpacked = 0
        for img in bpy.data.images:
            if img.name in ('Render Result', 'Viewer Node') or not img.packed_file:
                continue
            img_name = bpy.path.clean_name(img.name)
            if not img_name.lower().endswith(('.png', '.jpg', '.jpeg')):
                img_name += '.png'
            try:
                img.filepath_raw = os.path.join(tex_dir, img_name)
                img.file_format = 'PNG'
                img.save()
                unpacked += 1
            except Exception:
                pass

        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)
            context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(scale=True)
        bpy.ops.object.select_all(action='DESELECT')
        for obj in meshes:
            obj.select_set(True)

        try:
            bpy.ops.export_scene.fbx(
                filepath=export_path, use_selection=True, object_types={'MESH'},
                use_mesh_modifiers=True, add_leaf_bones=False,
                path_mode='COPY', embed_textures=True,
                axis_forward='-Z', axis_up='Y', global_scale=1.0,
            )
            self.report({'INFO'}, f"Exported to: {export_path}")
        except Exception as e:
            self.report({'ERROR'}, f"Export failed: {e}")
            return {'CANCELLED'}

        for obj, slot_index, orig_mat, exp_name in saved_slots:
            obj.material_slots[slot_index].material = orig_mat
            exp = bpy.data.materials.get(exp_name)
            if exp:
                bpy.data.materials.remove(exp)

        self.report({'INFO'}, "Original materials restored.")
        return {'FINISHED'}


def is_outline_mat(mat):
    if not mat:
        return False
    return (mat.name in SKIP_MAT_NAMES
            or mat.name.startswith('NPR_')
            or mat.name.startswith('ST_'))

def guess_shadow_color(mat_name, has_texture, base_color):
    name = mat_name.lower()
    if any(k in name for k in ['skin', 'body', 'face', 'head']):
        return SHADOW_COLORS['skin']
    if any(k in name for k in ['cloth', 'shirt', 'pants', 'jacket', 'fabric']):
        return SHADOW_COLORS['cloth']
    if any(k in name for k in ['metal', 'chrome', 'armor', 'rock', 'stone']):
        return SHADOW_COLORS['rock']
    return SHADOW_COLORS['default']

def get_selected_meshes(context):
    return [obj for obj in context.selected_objects if obj.type == 'MESH']


def get_target_meshes(context, selected_only=True):
    """The objects Step 5 will toonify — EXACTLY the list Painterly itself would pick.

    WHY THIS CALLS autosetup.targets() INSTEAD OF HAND-ROLLING IT (v4.9):
    the old hand-rolled version differed from Painterly in three ways
    (autosetup.targets, scope="ALL"):
      * it only ever returned MESH; Painterly shades MESH/CURVE/FONT/SURFACE
      * it ignored collection instances; Painterly's _expand() walks into them
      * it ignored visibility; Painterly skips objects hidden from the RENDER,
        which is why our scope and its scope could disagree on the same scene

    Mirroring it means "Selected Only" in this addon means literally the same
    thing as "Selected Objects Only" in Painterly.
    """
    scope = "SELECTED" if selected_only else "ALL"
    try:
        from bl_ext.user_default.painterly_25d import autosetup as _p25d_auto
        found = list(_p25d_auto.targets(context, scope))
    except Exception:
        # Painterly missing or its API moved: fall back, but keep the visibility
        # rule so we never toonify something that is hidden from the render.
        pool = context.selected_objects if selected_only else context.scene.objects
        found = [o for o in pool
                 if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE'}
                 and not o.hide_render]

    # Steps 2-4 below only handle meshes (material slots, single-user copies,
    # base-colour rewrite). Keep the operator on meshes, but take the SET from
    # Painterly so the scope decision is identical.
    return [o for o in found if o.type == 'MESH']


def make_materials_single_user(objects):
    """Give every mesh its OWN copy of every shared material.

    WHY THIS EXISTS — this was the cause of "Painterly repaints every character".

    Imported VRoid/FBX characters share material datablocks. If character B is a
    duplicate of character A, they literally point at the same `M_Shirt`, so
    `users == 2`. Any node edit made through one object's slot changes BOTH —
    because there is only one node tree.

    Steps 2, 3 and 4 used to edit `slot.material` directly with no copy. So:
      * Stripping / DA_CelMix / ShadeInfo+EnsoCelBands landed on the SHARED mat
      * both characters got an identical shader
      * Painterly had nothing per-object left to differentiate
      * and selecting one character could never isolate the other

    Only Step 5 ever called mat.copy(), which is why the damage was already done
    by the time it ran. Every step now calls this FIRST.

    Returns (converted, skipped_outline).
    """
    converted = 0
    skipped = 0
    for obj in objects:
        if not obj or obj.type != 'MESH':
            continue
        for i, slot in enumerate(obj.material_slots):
            mat = slot.material
            if not mat:
                continue
            if is_outline_mat(mat):
                skipped += 1
                continue
            # Already ours? users can still be >1 if we copied for THIS object
            # previously, so guard on a per-object marker instead of users alone.
            key = f"da_su_{i}"
            if obj.get(key) == mat.name:
                continue
            try:
                if mat.users > 1:
                    new_mat = mat.copy()
                    new_mat.name = f"{mat.name}_{obj.name}"
                    slot.material = new_mat
                    converted += 1
                    mat = new_mat
                obj[key] = mat.name
            except Exception:
                pass
    return converted, skipped

def guess_surface_type(nodes):
    for n in nodes:
        if n.type == 'TEX_IMAGE' and n.image and n.image.has_data:
            return 'PBR'
    return 'FLAT'

def get_base_color(mat):
    if not mat.node_tree:
        return ('FLAT', (0.8, 0.8, 0.8))
    nodes = mat.node_tree.nodes
    principled = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if principled:
        base = principled.inputs['Base Color']
        if base.links:
            src = base.links[0].from_node
            if src.type == 'TEX_IMAGE':
                return ('TEXTURE', src)
        return ('FLAT', tuple(base.default_value[:3]))
    return ('FLAT', (0.8, 0.8, 0.8))


class DA_MaterialData(PropertyGroup):
    mat_name:     StringProperty()
    surface_type: StringProperty()
    shadow_r:     bpy.props.FloatProperty(default=0.08)
    shadow_g:     bpy.props.FloatProperty(default=0.06)
    shadow_b:     bpy.props.FloatProperty(default=0.12)
    scanned:      bpy.props.BoolProperty(default=False)

class DA_Properties(PropertyGroup):
    current_mat_index: bpy.props.IntProperty(default=0)


# ---------------------------------------------------------------------------
# BUTTON 1 — SCAN
# ---------------------------------------------------------------------------
class DA_OT_Scan(Operator):
    bl_idname = "da.scan"
    bl_label = "1 — Scan Object"
    bl_description = "Read every material on the selected object. No changes made."

    def execute(self, context):
        objects = get_selected_meshes(context)
        if not objects:
            self.report({'ERROR'}, "Select at least one mesh object first.")
            return {'CANCELLED'}

        for obj in objects:
            lines = [f"Object: {obj.name}  |  Scale: {[round(s,3) for s in obj.scale]}"]
            if any(abs(s - 1.0) > 0.001 for s in obj.scale):
                lines.append("  WARNING: Scale not 1.0 — apply first (Ctrl+A > Scale)")
            for i, slot in enumerate(obj.material_slots):
                mat = slot.material
                if not mat:
                    lines.append(f"  Slot {i}: empty")
                    continue
                nodes = mat.node_tree.nodes if mat.node_tree else []
                surface = guess_surface_type(nodes)
                color_type, color_val = get_base_color(mat)
                shadow = guess_shadow_color(mat.name, surface == 'PBR', color_val)
                has_p25d  = any(n.type == 'GROUP' and n.node_tree and 'P25D' in n.node_tree.name for n in nodes)
                has_shade = any(n.type == 'ShaderNodeEnsoShadeInfo' for n in nodes)
                has_cel   = any(n.type == 'ShaderNodeEnsoCelBands' for n in nodes)
                mat["da_surface_type"] = surface
                mat["da_shadow_color"] = list(shadow)
                mat["da_scanned"] = True
                col_desc = (f"PBR texture: {color_val.image.name if color_val.image else 'no image'}"
                            if color_type == 'TEXTURE'
                            else f"Flat color: ({round(color_val[0],2)}, {round(color_val[1],2)}, {round(color_val[2],2)})")
                status = []
                if has_p25d:  status.append("P25D present")
                if has_shade: status.append("Ens\u014d ShadeInfo present")
                if has_cel:   status.append("Ens\u014d CelBands present")
                lines.append(f"  Mat {i}: {mat.name}")
                lines.append(f"    Surface: {surface}  |  {col_desc}")
                lines.append(f"    Shadow: ({round(shadow[0],2)}, {round(shadow[1],2)}, {round(shadow[2],2)})")
                lines.append(f"    Existing: {', '.join(status) if status else 'clean'}")
                if mat.users > 1:
                    others = [o.name for o in bpy.data.objects
                              if o.type == 'MESH' and o is not obj
                              and any(s.material is mat for s in o.material_slots)]
                    lines.append(
                        f"    SHARED by {mat.users} user(s)"
                        + (f" — also on: {', '.join(others[:3])}" if others else ""))
                    lines.append("    >>> Step 2/3/4 will unshare this automatically.")
            for l in lines:
                self.report({'INFO'}, l)
        shared_total = sum(1 for obj in objects for s in obj.material_slots
                           if s.material and s.material.users > 1 and not is_outline_mat(s.material))
        if shared_total:
            self.report({'WARNING'},
                f"{shared_total} shared material slot(s) found. Steps 2-4 will copy them "
                f"per object so each character can be styled separately.")
        self.report({'INFO'}, f"Scan complete — {len(objects)} object(s) ready.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# BUTTON 2 — STRIP
# ---------------------------------------------------------------------------
class DA_OT_Strip(Operator):
    bl_idname = "da.strip"
    bl_label = "2 — Strip Old Nodes"
    bl_description = "Remove P25D and Ens\u014d nodes. Set EEVEE + Standard."

    def execute(self, context):
        objects = get_selected_meshes(context)
        if not objects:
            self.report({'ERROR'}, "No mesh objects selected.")
            return {'CANCELLED'}

        # CRITICAL: unshare materials BEFORE editing any node tree, or the edit
        # propagates to every character using the same material.
        su_made, su_skip = make_materials_single_user(objects)

        enso_types = {
            'ShaderNodeEnsoShadeInfo', 'ShaderNodeEnsoCelBands',
            'ShaderNodeEnsoScreenRim', 'ShaderNodeEnsoLightRim',
            'ShaderNodeEnsoCurvature', 'ShaderNodeEnsoSmoothNormals',
        }
        total_removed = 0
        for obj in objects:
            for mod_name in ('NPR_Outline', 'NPR_InvertedHull'):
                mod = obj.modifiers.get(mod_name)
                if mod:
                    obj.modifiers.remove(mod)
            for mat_name in ('NPR_M_Outline', 'NPR_Outline_Black', 'NPR_InvertedHull'):
                for i, slot in enumerate(obj.material_slots):
                    if slot.material and slot.material.name == mat_name:
                        context.view_layer.objects.active = obj
                        obj.active_material_index = i
                        bpy.ops.object.material_slot_remove()
                        break
            for slot in obj.material_slots:
                mat = slot.material
                if not mat or not mat.node_tree:
                    continue
                nodes = mat.node_tree.nodes
                to_remove = [
                    n for n in nodes
                    if n.type in enso_types
                    or (n.type == 'GROUP' and n.node_tree and 'P25D' in n.node_tree.name)
                    or n.name.startswith("DA_")
                ]
                for n in to_remove:
                    nodes.remove(n)
                    total_removed += 1
        context.scene.render.engine = 'BLENDER_EEVEE'
        context.scene.view_settings.view_transform = 'Standard'
        n_op = force_opaque(objects)
        self.report({'INFO'}, f"Stripped {total_removed} nodes. Unshared {su_made} material(s). {n_op} material(s) forced OPAQUE.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# BUTTON 3 — BASE COLOR
# ---------------------------------------------------------------------------
class DA_OT_BaseColor(Operator):
    bl_idname = "da.base_color"
    bl_label = "3 — Set Base Color"
    bl_description = "Keeps PBR texture or flat color. Adds DA_CelMix per material."

    def execute(self, context):
        objects = get_selected_meshes(context)
        if not objects:
            self.report({'ERROR'}, "No mesh objects selected.")
            return {'CANCELLED'}

        su_made, _ = make_materials_single_user(objects)

        done = 0
        for obj in objects:
            for slot in obj.material_slots:
                mat = slot.material
                if not mat or not mat.node_tree or is_outline_mat(mat):
                    continue
                if not mat.get("da_scanned"):
                    self.report({'WARNING'}, f"{mat.name}: not scanned — run Step 1 first.")
                    continue
                nodes, links = mat.node_tree.nodes, mat.node_tree.links
                shadow = mat.get("da_shadow_color", [0.08, 0.06, 0.12])
                old = nodes.get("DA_CelMix")
                if old:
                    nodes.remove(old)
                mix = nodes.new(type='ShaderNodeMix')
                mix.name = "DA_CelMix"
                mix.data_type = 'RGBA'
                mix.location = (-200, 0)
                mix.inputs[6].default_value = (*shadow, 1.0)
                color_type, color_val = get_base_color(mat)
                if color_type == 'TEXTURE':
                    links.new(color_val.outputs['Color'], mix.inputs[7])
                else:
                    mix.inputs[7].default_value = (*color_val, 1.0)
                done += 1
        self.report({'INFO'}, f"Base color set on {done} material(s). Unshared {su_made}.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# BUTTON 4 — ENSŌ CEL
# ---------------------------------------------------------------------------
class DA_OT_EnsoCel(Operator):
    bl_idname = "da.enso_cel"
    bl_label = "4 — Apply Ens\u014d Cel"
    bl_description = "Add ShadeInfo + CelBands. Wire into DA_CelMix."

    def execute(self, context):
        objects = get_selected_meshes(context)
        if not objects:
            self.report({'ERROR'}, "No mesh objects selected.")
            return {'CANCELLED'}

        su_made, _ = make_materials_single_user(objects)

        done = 0
        for obj in objects:
            for slot in obj.material_slots:
                mat = slot.material
                if not mat or not mat.node_tree or is_outline_mat(mat):
                    continue
                nodes, links = mat.node_tree.nodes, mat.node_tree.links
                mix = nodes.get("DA_CelMix")
                if not mix:
                    self.report({'WARNING'}, f"{mat.name}: DA_CelMix missing — run Step 3 first.")
                    continue
                for n in [n for n in nodes if n.type in {'ShaderNodeEnsoShadeInfo', 'ShaderNodeEnsoCelBands'}]:
                    nodes.remove(n)
                shade = nodes.new(type='ShaderNodeEnsoShadeInfo')
                shade.name = "DA_ShadeInfo"
                shade.location = (-600, 0)
                cel = nodes.new(type='ShaderNodeEnsoCelBands')
                cel.name = "DA_CelBands"
                cel.location = (-400, 0)
                cel.inputs['Bands'].default_value = 2.0
                cel.inputs['Threshold'].default_value = 0.5
                links.new(shade.outputs['Shade'], cel.inputs['Value'])
                links.new(cel.outputs['Shade'], mix.inputs['Factor'])
                done += 1
        self.report({'INFO'}, f"Ens\u014d CelBands wired on {done} material(s). Unshared {su_made}. {force_opaque(objects)} OPAQUE.")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# BUTTON 5 — PAINTERLY
# ---------------------------------------------------------------------------

SHADOW_PRESETS = {
    'GG_HARD': {
        'threshold': 0.50, 'softness': 0.02, 'shadow_hue_shift': 0.72,
        'shadow_saturation': 1.40, 'shadow_value': 0.35, 'shadow_tint_amount': 0.45,
        'shadow_tint': (0.08, 0.05, 0.18, 1.0), 'lit_value': 1.10,
        'rim_strength': 0.60, 'rim_color': (0.4, 0.6, 1.0, 1.0),
    },
    'SOFT_ANIME': {
        'threshold': 0.45, 'softness': 0.20, 'shadow_hue_shift': 0.05,
        'shadow_saturation': 1.10, 'shadow_value': 0.55, 'shadow_tint_amount': 0.30,
        'shadow_tint': (0.18, 0.08, 0.05, 1.0), 'lit_value': 1.00,
        'rim_strength': 0.05, 'rim_color': (1.0, 0.95, 0.85, 1.0),
    },
    'SKIN': {
        'threshold': 0.40, 'softness': 0.35, 'shadow_hue_shift': 0.03,
        'shadow_saturation': 1.20, 'shadow_value': 0.60, 'shadow_tint_amount': 0.50,
        'shadow_tint': (0.25, 0.08, 0.04, 1.0), 'lit_value': 1.05,
        'rim_strength': 0.15, 'rim_color': (1.0, 0.85, 0.70, 1.0),
    },
    'METAL': {
        'threshold': 0.52, 'softness': 0.01, 'shadow_hue_shift': 0.60,
        'shadow_saturation': 0.80, 'shadow_value': 0.25, 'shadow_tint_amount': 0.35,
        'shadow_tint': (0.05, 0.08, 0.20, 1.0), 'lit_value': 1.20,
        'rim_strength': 0.80, 'rim_color': (0.7, 0.85, 1.0, 1.0),
    },
    'FABRIC': {
        'threshold': 0.48, 'softness': 0.15, 'shadow_hue_shift': 0.04,
        'shadow_saturation': 0.90, 'shadow_value': 0.50, 'shadow_tint_amount': 0.25,
        'shadow_tint': (0.15, 0.10, 0.06, 1.0), 'lit_value': 1.00,
        'rim_strength': 0.00, 'rim_color': (1.0, 1.0, 1.0, 1.0),
    },
    'FLAT': {
        'threshold': 1.00, 'softness': 0.00, 'shadow_hue_shift': 0.00,
        'shadow_saturation': 1.00, 'shadow_value': 1.00, 'shadow_tint_amount': 0.00,
        'shadow_tint': (0.0, 0.0, 0.0, 1.0), 'lit_value': 1.00,
        'rim_strength': 0.00, 'rim_color': (1.0, 1.0, 1.0, 1.0),
    },
}
# Painterly's own shadow contribution is neutral for this profile; the Aerthas
# node group supplies the surface shadow bands.
SHADOW_PRESETS['AERTHAS_XRD'] = dict(SHADOW_PRESETS['FLAT'])

# The nine settings that have a per-OBJECT counterpart, from painterly_25d's
# toon.py SETTINGS table (the ones with a non-None second element). These are
# the ONLY values that can differ between characters. Everything else in a
# "medium" is either scene-wide or compositor-side.
MEDIUM_OBJECT_KEYS = (
    'threshold', 'albedo_flatten', 'shadow_value', 'stroke_strength',
    'stroke_scale', 'light_influence', 'rim_strength', 'glow_strength',
    'glow_color',
)


def apply_shadow_style_scene(style_key):
    """Apply a Shadow Style to the SCENE. Returns (applied, missing).

    WHY THIS REPLACED THE PER-OBJECT PIN PATH (v5.0):

    Shadow Style used to be written into `obj.p25d_obj` and pinned with
    `use_override = True`. That was actively harmful, for two reasons:

    1. `use_override = True` fires `_upd_use_override`, which RESEEDS eight
       scalars from the scene while `_seeded` is unset:

           for k in ("threshold", "shadow_value", "stroke_strength", ...):
               setattr(self, k, getattr(s, k))

       So merely picking a Shadow Style stamped the CURRENT scene values onto
       the object -- including `stroke_strength`. If the scene was still on the
       old medium at that moment, the object froze with the old medium's stroke
       strength (Crayon wants 0.9; it kept OIL's 0.7). That is the exact bug
       reported from the field: "stroke_strength=0.699... not Crayon's 0.9".

       Note `stroke_strength` is not even a key of GG_HARD/SOFT_ANIME/etc, so it
       was never intentionally written -- it arrived via the reseed.

    2. The pin then LOCKS that object: it stops following `scene.p25d.medium`
       forever, which is why characters "refused to change" in earlier rounds.

    Separately, 7 of GG_HARD's 10 keys are scene-only, so the per-object version
    was never a real per-character style anyway -- it silently dropped most of
    the preset while the report claimed success.

    Consequence, stated plainly: Shadow Style is SCENE-WIDE, exactly like the
    medium. That is the honest model. Nothing gets pinned, so nothing goes stale.
    """
    if style_key == 'NONE' or style_key not in SHADOW_PRESETS:
        return 0, []
    s25d = getattr(bpy.context.scene, 'p25d', None)
    if not s25d:
        return 0, []
    applied, missing = 0, []
    for key, val in SHADOW_PRESETS[style_key].items():
        if not hasattr(s25d, key):
            missing.append(key)
            continue
        try:
            setattr(s25d, key,
                    tuple(val)[:3] if hasattr(val, '__len__') else float(val))
            applied += 1
        except Exception:
            missing.append(key)
    return applied, missing


def release_pins(objects):
    """Clear p25d_obj.use_override so the object follows the scene again.

    A pinned object ignores `scene.p25d.medium` and is frozen to whatever scalars
    the reseed copied into it -- usually a previous medium's stroke_strength.
    Returns the names released.
    """
    freed = []
    for obj in objects:
        if not obj or obj.type != 'MESH':
            continue
        ov = getattr(obj, 'p25d_obj', None)
        if ov is None or not getattr(ov, 'use_override', False):
            continue
        try:
            ov.use_override = False
            freed.append(obj.name)
        except Exception:
            pass
    return freed


# The AOV is a per-visible-pixel mask: white means the current Step 5 target,
# black means use the unprocessed render. It scopes the FINAL COMPOSITOR OUTPUT;
# it does not make Painterly's scene-wide medium per-object.
DA_TOONMASK_AOV = "da_toonmask"
DA_TOONMASK_OUTPUT_NAME = "DA_ToonMask_Output"
DA_TOONMASK_OUTPUT_LABEL = "Dead Air Toon Mask Output"
DA_TOONMASK_COLOR_NAME = "DA_ToonMask_White"
DA_TOONMASK_COLOR_LABEL = "Dead Air Toon Mask White"
DA_TOONMASK_BW_NAME = "DA_ToonMaskToBW"
DA_TOONMASK_BW_LABEL = "Dead Air Toon Mask To BW"
DA_TOONMASK_MIX_NAME = "DA_ToonMaskMix"
DA_TOONMASK_MIX_LABEL = "Dead Air Toon Mask Mix"


def _da_node_socket(sockets, names, indices=()):
    """Find a socket by name, with indices for Blender's typed Mix node sockets."""
    for name in names:
        try:
            socket = sockets.get(name)
            if socket is not None:
                return socket
        except Exception:
            pass
    for index in indices:
        try:
            return sockets[index]
        except Exception:
            pass
    return None


def _is_da_toonmask_output(node):
    return (getattr(node, 'type', '') == 'OUTPUT_AOV'
            and (getattr(node, 'name', '').startswith(DA_TOONMASK_OUTPUT_NAME)
                 or getattr(node, 'label', '') == DA_TOONMASK_OUTPUT_LABEL))


def _has_da_toonmask_output(mat):
    try:
        return bool(mat and mat.node_tree and any(
            _is_da_toonmask_output(node) for node in mat.node_tree.nodes))
    except Exception:
        return False


def _is_da_toonmask_color(node):
    return (getattr(node, 'bl_idname', '') == 'ShaderNodeRGB'
            and (getattr(node, 'name', '') == DA_TOONMASK_COLOR_NAME
                 or getattr(node, 'label', '') == DA_TOONMASK_COLOR_LABEL))


def _has_da_toonmask_helpers(mat):
    try:
        return bool(mat and mat.node_tree and any(
            _is_da_toonmask_output(node) or _is_da_toonmask_color(node)
            for node in mat.node_tree.nodes))
    except Exception:
        return False


def _da_toonmask_writer_is_valid(mat):
    """Check the material AOV name and explicit white RGB -> AOV Color link."""
    try:
        if not mat or not mat.node_tree:
            return False
        output = next((node for node in mat.node_tree.nodes
                       if _is_da_toonmask_output(node)), None)
        if output is None or getattr(output, 'aov_name', '') != DA_TOONMASK_AOV:
            return False
        color_input = output.inputs.get('Color')
        links = list(getattr(color_input, 'links', ())) if color_input else []
        if len(links) != 1:
            return False
        source = links[0].from_node
        if not _is_da_toonmask_color(source):
            return False
        color_output = links[0].from_socket
        value = tuple(float(component) for component in color_output.default_value)
        return len(value) >= 3 and all(abs(component - 1.0) <= 1e-6
                                       for component in value[:3])
    except Exception:
        return False


def _da_material_key(mat):
    try:
        return mat.as_pointer()
    except Exception:
        return id(mat)


def _remove_da_toonmask_outputs(scene):
    """Remove helper AOV nodes, isolating scene users from other scenes if needed."""
    slots_by_material = {}
    for obj in getattr(scene, 'objects', ()):
        for slot in getattr(obj, 'material_slots', ()):
            mat = getattr(slot, 'material', None)
            if _has_da_toonmask_helpers(mat):
                slots_by_material.setdefault(_da_material_key(mat), (mat, []))[1].append(slot)

    removed = 0
    failures = []
    for mat, slots in slots_by_material.values():
        try:
            users = int(getattr(mat, 'users', len(slots)))
        except Exception:
            users = len(slots) + 1
        if users > len(slots):
            try:
                private_mat = mat.copy()
                private_mat.name = f"{mat.name}_DA_Scope"
                for slot in slots:
                    slot.material = private_mat
                mat = private_mat
            except Exception as e:
                failures.append(f"{getattr(mat, 'name', '?')}: {e}")
                continue
        tree = getattr(mat, 'node_tree', None)
        if not tree:
            continue
        for node in list(tree.nodes):
            if not (_is_da_toonmask_output(node) or _is_da_toonmask_color(node)):
                continue
            try:
                tree.nodes.remove(node)
                removed += 1
            except Exception as e:
                failures.append(f"{mat.name}: {e}")
    return removed, failures


def _da_group_output(tree):
    outputs = [node for node in getattr(tree, 'nodes', ())
               if (getattr(node, 'type', '') == 'GROUP_OUTPUT'
                   or getattr(node, 'bl_idname', '') == 'NodeGroupOutput')]
    return next((node for node in outputs
                 if getattr(node, 'is_active_output', True)),
                outputs[0] if outputs else None)


def _da_toonmask_node(tree, name, label):
    return next((node for node in getattr(tree, 'nodes', ())
                 if getattr(node, 'name', '') == name
                 or getattr(node, 'label', '') == label), None)


def _clear_da_toonmask_compositor(tree):
    """Undo our final mix, restoring Painterly's original output connection."""
    if tree is None:
        return True
    mix = _da_toonmask_node(tree, DA_TOONMASK_MIX_NAME,
                            DA_TOONMASK_MIX_LABEL)
    output = _da_group_output(tree)
    restored = True
    if mix is not None and output is not None:
        image_input = _da_node_socket(output.inputs, ('Image',), (0,))
        if getattr(mix, 'bl_idname', '') == 'ShaderNodeMix':
            mix_b = _da_node_socket(mix.inputs, (), (7,))
        else:
            mix_b = _da_node_socket(mix.inputs, ('B', 'Image_001'), (7, 2))
        if image_input is not None:
            for link in list(getattr(image_input, 'links', ())):
                if getattr(link, 'from_node', None) != mix:
                    continue
                b_links = list(getattr(mix_b, 'links', ())) if mix_b else []
                processed = b_links[0].from_socket if b_links else None
                if processed is None:
                    restored = False
                    continue
                try:
                    tree.links.remove(link)
                    tree.links.new(processed, image_input)
                except Exception:
                    restored = False
    if not restored:
        return False
    for node in list(getattr(tree, 'nodes', ())):
        if (node == mix
                or getattr(node, 'name', '') == DA_TOONMASK_BW_NAME
                or getattr(node, 'label', '') == DA_TOONMASK_BW_LABEL):
            try:
                tree.nodes.remove(node)
            except Exception:
                pass
    return True


def _da_toonmask_is_active(tree):
    mix = _da_toonmask_node(tree, DA_TOONMASK_MIX_NAME,
                            DA_TOONMASK_MIX_LABEL)
    output = _da_group_output(tree) if tree else None
    if mix is None or output is None:
        return False
    image_input = _da_node_socket(output.inputs, ('Image',), (0,))
    return bool(image_input and any(
        getattr(link, 'from_node', None) == mix
        for link in getattr(image_input, 'links', ())))


def _ensure_da_toonmask_aov(view_layer):
    """Register and explicitly refresh the color AOV used by the scope mask."""
    try:
        aovs = view_layer.aovs
        aov = next((item for item in aovs if item.name == DA_TOONMASK_AOV), None)
        if aov is None:
            aov = aovs.add()
            aov.name = DA_TOONMASK_AOV
        if aov.type != 'COLOR':
            aov.type = 'COLOR'

        # Enso is based on a custom Blender build. Explicitly ask its render
        # engine to rebuild the View Layer pass list after registering the AOV
        # instead of assuming a property-update callback refreshed it.
        refresh_passes = getattr(view_layer, 'update_render_passes', None)
        if not callable(refresh_passes):
            raise RuntimeError("View Layer has no update_render_passes() API")
        refresh_passes()
        if getattr(aov, 'is_valid', True) is False:
            raise RuntimeError(f"{DA_TOONMASK_AOV} is invalid or conflicts with another pass")
        return True, ""
    except Exception as e:
        return False, str(e)


def _add_da_toonmask_material_outputs(objects):
    """Write white to scoped toon materials, copying shared mats before editing."""
    scoped = {}
    object_materials = {}
    for obj in objects:
        for slot in getattr(obj, 'material_slots', ()):
            mat = getattr(slot, 'material', None)
            if not mat or not getattr(mat, 'node_tree', None) or not _has_toon_group(mat):
                continue
            key = _da_material_key(mat)
            scoped.setdefault(key, (mat, []))[1].append(slot)
            object_materials.setdefault(getattr(obj, 'name', str(id(obj))), set()).add(key)

    material_count = 0
    object_names = []
    failures = []
    for key, (original_mat, slots) in scoped.items():
        mat = original_mat
        try:
            users = int(getattr(mat, 'users', len(slots)))
        except Exception:
            users = len(slots) + 1
        if users > len(slots):
            try:
                mat = mat.copy()
                mat.name = f"{original_mat.name}_DA_Scope"
                for slot in slots:
                    slot.material = mat
            except Exception as e:
                failures.append(f"{getattr(original_mat, 'name', '?')}: could not isolate shared material: {e}")
                continue

        created = []
        try:
            # Do not rely on an unlinked Output AOV socket's default value.
            # An explicit RGB source makes the intended white mask visible in
            # the material graph and gives diagnostics a verifiable writer link.
            white = mat.node_tree.nodes.new('ShaderNodeRGB')
            created.append(white)
            white.name = DA_TOONMASK_COLOR_NAME
            white.label = DA_TOONMASK_COLOR_LABEL
            color_output = white.outputs.get('Color')
            if color_output is None:
                raise RuntimeError("RGB mask source has no Color output")
            color_output.default_value = (1.0, 1.0, 1.0, 1.0)

            node = mat.node_tree.nodes.new('ShaderNodeOutputAOV')
            created.append(node)
            node.name = DA_TOONMASK_OUTPUT_NAME
            node.label = DA_TOONMASK_OUTPUT_LABEL
            node.aov_name = DA_TOONMASK_AOV
            color_input = node.inputs.get('Color')
            if color_input is None:
                raise RuntimeError("Output AOV has no Color input")
            mat.node_tree.links.new(color_output, color_input)
            if not _da_toonmask_writer_is_valid(mat):
                raise RuntimeError("scope AOV writer did not validate as linked white")

            material_count += 1
            for obj_name, material_keys in object_materials.items():
                if key in material_keys and obj_name not in object_names:
                    object_names.append(obj_name)
        except Exception as e:
            failures.append(f"{mat.name}: {e}")
            for helper in reversed(created):
                try:
                    mat.node_tree.nodes.remove(helper)
                except Exception:
                    pass
    return material_count, object_names, failures


def _install_da_toonmask_compositor(scene, view_layer, tree):
    """Mix the raw render back over all pixels outside the Step 5 AOV mask."""
    output = _da_group_output(tree)
    if output is None:
        return False, "compositor has no Group Output"
    image_input = _da_node_socket(output.inputs, ('Image',), (0,))
    if image_input is None or not getattr(image_input, 'links', None):
        return False, "compositor Image output is not connected"
    processed_links = list(image_input.links)
    if not processed_links:
        return False, "compositor Image output is not connected"
    processed_image = processed_links[0].from_socket

    render_layers = []
    for node in getattr(tree, 'nodes', ()):
        if not (getattr(node, 'type', '') == 'R_LAYERS'
                or getattr(node, 'bl_idname', '') == 'CompositorNodeRLayers'):
            continue
        node_scene = getattr(node, 'scene', None)
        node_layer = getattr(node, 'layer', '')
        if node_scene not in (None, scene):
            continue
        if node_layer and node_layer != view_layer.name:
            continue
        render_layers.append(node)
    render_node = next((node for node in render_layers
                        if node.outputs.get(DA_TOONMASK_AOV)), None)
    if render_node is None:
        return False, f"Render Layers has no {DA_TOONMASK_AOV} output"
    raw_image = render_node.outputs.get('Image')
    mask_color = render_node.outputs.get(DA_TOONMASK_AOV)
    if raw_image is None or mask_color is None:
        return False, "Render Layers is missing Image or toon-mask output"

    nodes = tree.nodes
    created = []
    try:
        to_bw = nodes.new('CompositorNodeRGBToBW')
        created.append(to_bw)
        to_bw.name = DA_TOONMASK_BW_NAME
        to_bw.label = DA_TOONMASK_BW_LABEL
        mix = None
        mix_type = None
        # Painterly's own compositor and the M30 proof use ShaderNodeMix inside
        # a CompositorNodeTree; try that proven API first.
        for node_type in ('ShaderNodeMix', 'CompositorNodeMix', 'CompositorNodeMixRGB'):
            try:
                mix = nodes.new(node_type)
                mix_type = node_type
                break
            except Exception:
                pass
        if mix is None:
            raise RuntimeError("Blender has no compositor Mix node")
        created.append(mix)
        mix.name = DA_TOONMASK_MIX_NAME
        mix.label = DA_TOONMASK_MIX_LABEL
        if hasattr(mix, 'data_type'):
            mix.data_type = 'RGBA'
        if hasattr(mix, 'blend_type'):
            mix.blend_type = 'MIX'

        gray_input = _da_node_socket(to_bw.inputs, ('Image', 'Color'), (0,))
        gray_output = _da_node_socket(to_bw.outputs, ('Val', 'Value'), (0,))
        factor = _da_node_socket(mix.inputs, ('Factor', 'Fac'), (0,))
        if mix_type == 'ShaderNodeMix':
            # These are the RGBA sockets used by the verified M30 prototype.
            input_a = _da_node_socket(mix.inputs, (), (6,))
            input_b = _da_node_socket(mix.inputs, (), (7,))
            mix_output = _da_node_socket(mix.outputs, (), (2,))
        else:
            input_a = _da_node_socket(mix.inputs, ('A', 'Image'), (6, 1))
            input_b = _da_node_socket(mix.inputs, ('B', 'Image_001'), (7, 2))
            mix_output = _da_node_socket(mix.outputs, ('Result', 'Image'), (2, 0))
        if any(socket is None for socket in
               (gray_input, gray_output, factor, input_a, input_b, mix_output)):
            raise RuntimeError("Compositor Mix sockets do not match Blender 5 API")

        tree.links.new(mask_color, gray_input)
        tree.links.new(gray_output, factor)
        tree.links.new(raw_image, input_a)
        tree.links.new(processed_image, input_b)
        for link in list(image_input.links):
            tree.links.remove(link)
        tree.links.new(mix_output, image_input)
    except Exception as e:
        for link in list(image_input.links):
            if getattr(link, 'from_node', None) in created:
                try:
                    tree.links.remove(link)
                except Exception:
                    pass
        for node in reversed(created):
            try:
                nodes.remove(node)
            except Exception:
                pass
        try:
            if not image_input.links:
                tree.links.new(processed_image, image_input)
        except Exception:
            pass
        return False, str(e)
    return True, ""


def _single_user_compositing_tree(scene):
    """Copy a shared compositor group before changing this scene's wiring."""
    tree = getattr(scene, 'compositing_node_group', None)
    if tree is None:
        return None, True, ""
    try:
        users = int(getattr(tree, 'users', 1))
    except Exception:
        users = 1
    if users <= 1:
        return tree, True, ""
    try:
        private_tree = tree.copy()
        scene.compositing_node_group = private_tree
        return private_tree, True, ""
    except Exception as e:
        return tree, False, str(e)


def apply_painterly_post_scope(context, target_objects, selected_only):
    """Make the existing Painterly post chain respect Step 5's conversion scope.

    Selected-only mode preserves the raw render outside pixels shaded by the
    currently targeted toonified materials. Whole-scene mode removes our mask,
    restoring the original full-frame Painterly output. If masking fails, turn
    compositing off rather than silently applying a global filter to bystanders.
    """
    scene = context.scene
    tree, private_ok, private_error = _single_user_compositing_tree(scene)
    if not private_ok:
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': f"could not isolate the scene compositor: {private_error}"}
    restored = _clear_da_toonmask_compositor(tree)
    _, cleanup_failures = _remove_da_toonmask_outputs(scene)
    if cleanup_failures:
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': "could not clear old mask materials: "
                + "; ".join(cleanup_failures[:2])}

    if not selected_only:
        if not restored:
            try:
                scene.render.use_compositing = False
            except Exception:
                pass
            return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                    'error': "could not remove previous scope mask"}
        return {'ok': True, 'mode': 'whole_scene', 'objects': 0, 'materials': 0,
                'error': ""}

    if tree is None or not getattr(tree, 'nodes', None):
        return {'ok': True, 'mode': 'not_built', 'objects': 0, 'materials': 0,
                'error': ""}
    if not restored:
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': "could not reset previous scope mask"}

    aov_ok, aov_error = _ensure_da_toonmask_aov(context.view_layer)
    if not aov_ok:
        error = f"could not register {DA_TOONMASK_AOV}: {aov_error}"
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': error}

    material_count, object_names, failures = _add_da_toonmask_material_outputs(
        target_objects)
    if material_count == 0 or failures:
        error = "could not add the scope AOV to every target material"
        if material_count == 0 and not failures:
            error = "no toonified target materials could write the scope AOV"
        if failures:
            error += ": " + "; ".join(failures[:2])
        _remove_da_toonmask_outputs(scene)
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': error}

    installed, install_error = _install_da_toonmask_compositor(
        scene, context.view_layer, tree)
    if not installed:
        _remove_da_toonmask_outputs(scene)
        try:
            scene.render.use_compositing = False
        except Exception:
            pass
        return {'ok': False, 'mode': 'disabled', 'objects': 0, 'materials': 0,
                'error': install_error}

    return {'ok': True, 'mode': 'selected', 'objects': len(object_names),
            'materials': material_count, 'error': ""}


def _wire_enso_mix_to_painterly(nodes, links, p25d_node):
    """Feed the complete Steps 3–4 Ensō color mix into Painterly's Base Color.

    Step 3 creates an RGBA DA_CelMix and Step 4 wires ShadeInfo → CelBands →
    the mix factor. Only use that result when the whole path exists; otherwise
    leave Painterly's own base-color wiring alone.
    """
    if p25d_node is None:
        return False

    cel_mix = nodes.get("DA_CelMix")
    shade_info = nodes.get("DA_ShadeInfo")
    cel_bands = nodes.get("DA_CelBands")
    if cel_mix is None or shade_info is None or cel_bands is None:
        return False
    if getattr(cel_mix, "data_type", None) != 'RGBA':
        return False

    shade_value = cel_bands.inputs.get('Value')
    mix_factor = cel_mix.inputs.get('Factor')
    base_input = p25d_node.inputs.get('Base Color')
    if shade_value is None or mix_factor is None or base_input is None:
        return False
    if not any(link.from_node.name == shade_info.name for link in shade_value.links):
        return False
    if not any(link.from_node.name == cel_bands.name for link in mix_factor.links):
        return False
    if len(cel_mix.outputs) <= 2:
        return False

    # ShaderNodeMix's RGBA Result is output [2] when data_type == 'RGBA'.
    color_output = cel_mix.outputs[2]
    try:
        for link in list(base_input.links):
            links.remove(link)
        links.new(color_output, base_input)
    except Exception:
        return False
    return True


AERTHAS_XRD_GROUP_NAME = "Arc System Works - Xrd"
AERTHAS_XRD_NODE_NAME = "DA_Aerthas_Xrd"
AERTHAS_XRD_VERTEX_LAYER = "Col"
AERTHAS_XRD_LIBRARY_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "assets", "aerthas", "Arc System Works Blender Shader.blend",
)


def _load_aerthas_xrd_group():
    """Append Aerthas' Xrd material node group and its group dependencies."""
    group = bpy.data.node_groups.get(AERTHAS_XRD_GROUP_NAME)
    if group is None:
        if not os.path.isfile(AERTHAS_XRD_LIBRARY_PATH):
            raise FileNotFoundError(
                "Aerthas shader data is missing: " + AERTHAS_XRD_LIBRARY_PATH)
        with bpy.data.libraries.load(AERTHAS_XRD_LIBRARY_PATH, link=False) as (src, dst):
            if AERTHAS_XRD_GROUP_NAME not in src.node_groups:
                raise RuntimeError(
                    f"{AERTHAS_XRD_GROUP_NAME!r} was not found in the bundled shader data")
            dst.node_groups = [AERTHAS_XRD_GROUP_NAME]
        group = bpy.data.node_groups.get(AERTHAS_XRD_GROUP_NAME)
        if group is None:
            raise RuntimeError("Blender did not append the Aerthas Xrd node group")

    # Always re-apply the Col layer name — the group may have been in memory
    # from a previous session with an empty layer_name, skipping the fix.
    for node in getattr(group, "nodes", ()):
        try:
            if node.bl_idname == "ShaderNodeVertexColor":
                node.layer_name = AERTHAS_XRD_VERTEX_LAYER
            elif node.bl_idname == "ShaderNodeAttribute":
                node.attribute_name = AERTHAS_XRD_VERTEX_LAYER
        except Exception:
            pass
    return group


def _ensure_aerthas_vertex_layer(obj):
    """Keep existing Col art data; create an all-white, no-paint fallback if absent."""
    mesh = getattr(obj, "data", None)
    if mesh is None:
        return False, "mesh data is unavailable"

    color_attributes = getattr(mesh, "color_attributes", None)
    if color_attributes is not None:
        try:
            if color_attributes.get(AERTHAS_XRD_VERTEX_LAYER) is not None:
                return False, ""
            # Avoid adding an attribute to an unselected linked duplicate that
            # shares this mesh. Existing Col data needs no edit and stays shared.
            if getattr(mesh, "users", 1) > 1:
                mesh = mesh.copy()
                obj.data = mesh
                color_attributes = mesh.color_attributes
            layer = color_attributes.new(
                name=AERTHAS_XRD_VERTEX_LAYER,
                type="FLOAT_COLOR",
                domain="POINT",
            )
            values = [1.0, 1.0, 1.0, 1.0] * len(layer.data)
            try:
                layer.data.foreach_set("color", values)
            except Exception:
                for item in layer.data:
                    item.color = (1.0, 1.0, 1.0, 1.0)
            return True, ""
        except Exception as e:
            return False, str(e)

    # Compatibility fallback for older Blender builds.
    vertex_colors = getattr(mesh, "vertex_colors", None)
    if vertex_colors is not None:
        try:
            if vertex_colors.get(AERTHAS_XRD_VERTEX_LAYER) is not None:
                return False, ""
            if getattr(mesh, "users", 1) > 1:
                mesh = mesh.copy()
                obj.data = mesh
                vertex_colors = mesh.vertex_colors
            layer = vertex_colors.new(name=AERTHAS_XRD_VERTEX_LAYER)
            for item in layer.data:
                item.color = (1.0, 1.0, 1.0, 1.0)
            return True, ""
        except Exception as e:
            return False, str(e)
    return False, "this Blender build has no color-attribute API"


def _aerthas_texture_node(nodes, tokens, excluded_image=None):
    """Find an optional SSS/ILM map only when its image/node name is explicit."""
    for node in nodes:
        if getattr(node, "type", "") != 'TEX_IMAGE' or not getattr(node, "image", None):
            continue
        if getattr(node.image, "name", "") == excluded_image:
            continue
        text = " ".join((getattr(node, "name", ""),
                         getattr(node, "label", ""),
                         getattr(node.image, "name", ""))).lower()
        if any(token in text for token in tokens):
            return node
    return None


def _aerthas_base_sources(nodes, p25d_node, base_image_name=None, base_color=None):
    """Resolve the original albedo source, not the previous toon/shadow result."""
    if base_image_name:
        texture = next((node for node in nodes
                        if getattr(node, "type", "") == 'TEX_IMAGE'
                        and getattr(node, "image", None)
                        and node.image.name == base_image_name), None)
        if texture is not None:
            return (texture.outputs.get('Color'), texture.outputs.get('Alpha'),
                    base_color)

    base_input = p25d_node.inputs.get('Base Color') if p25d_node else None
    if base_input is not None:
        current_links = list(getattr(base_input, "links", ()))
        if current_links:
            source_node = current_links[0].from_node
            source_socket = current_links[0].from_socket
            if getattr(source_node, "name", "") == AERTHAS_XRD_NODE_NAME:
                old_base = source_node.inputs.get('Base')
                old_links = list(getattr(old_base, "links", ())) if old_base else []
                if old_links:
                    source_node = old_links[0].from_node
                    source_socket = old_links[0].from_socket
                elif old_base is not None:
                    base_color = tuple(old_base.default_value[:3])
                    source_node = None
            elif getattr(source_node, "name", "") == "DA_CelMix":
                # Step 3's B input is the unshaded original albedo. Do not feed
                # the old Ensō band result back into the Aerthas shader.
                original = source_node.inputs[7] if len(source_node.inputs) > 7 else None
                original_links = list(getattr(original, "links", ())) if original else []
                if original_links:
                    source_node = original_links[0].from_node
                    source_socket = original_links[0].from_socket
                elif original is not None:
                    base_color = tuple(original.default_value[:3])
                    source_node = None

            if source_node is not None:
                alpha = (source_node.outputs.get('Alpha')
                         if getattr(source_node, "type", "") == 'TEX_IMAGE'
                         else None)
                return source_socket, alpha, base_color

        try:
            if base_color is None:
                base_color = tuple(base_input.default_value[:3])
        except Exception:
            pass
    return None, None, base_color


def _wire_aerthas_xrd_to_painterly(nodes, links, p25d_node, group,
                                  base_image_name=None, base_color=None):
    """Use Aerthas' Xrd surface group as Painterly's texture-preserving Base Color."""
    if p25d_node is None or group is None:
        return False, "Painterly or Aerthas node group is missing"

    painterly_base = p25d_node.inputs.get('Base Color')
    # group is a ShaderNodeTree; we just need to confirm it has an output socket.
    # The actual link is made later via aerthas_node.outputs once the node exists.
    _has_output = False
    try:
        for item in group.interface.items_tree:
            if getattr(item, 'in_out', None) == 'OUTPUT':
                _has_output = True
                break
    except Exception:
        _has_output = True  # assume OK if interface not readable
    if painterly_base is None or not _has_output:
        return False, "required Base Color/Color sockets are missing"

    color_source, alpha_source, fallback_color = _aerthas_base_sources(
        nodes, p25d_node, base_image_name, base_color)
    excluded_albedo = base_image_name
    if not excluded_albedo:
        source_node = getattr(color_source, "node", None)
        source_image = getattr(source_node, "image", None)
        excluded_albedo = getattr(source_image, "name", None)
    aerthas_node = nodes.get(AERTHAS_XRD_NODE_NAME)
    if aerthas_node is None or getattr(aerthas_node, "node_tree", None) != group:
        if aerthas_node is not None:
            try:
                nodes.remove(aerthas_node)
            except Exception as e:
                return False, f"could not replace the previous Aerthas node: {e}"
        aerthas_node = nodes.new('ShaderNodeGroup')
        aerthas_node.name = AERTHAS_XRD_NODE_NAME
        aerthas_node.label = "Aerthas Xrd Surface Shader"
        aerthas_node.node_tree = group

    aerthas_node.location = (p25d_node.location.x - 360,
                              p25d_node.location.y)
    # Global Light Push default is 1.0 which forces the light vector and kills diffuse.
    # Set it to 0.0 so the shader uses the scene light direction automatically.
    glp = aerthas_node.inputs.get('Global Light Push')
    if glp is not None:
        glp.default_value = 0.0
    # Light Direction: 1.0 = Automatic (uses scene light), 0.0 = Manual.
    # Mix.006 factor: 0=Manual(A), 1=Automatic(B) — set to Automatic.
    ld = aerthas_node.inputs.get('Light Direction [[Manual // Automatic]]')
    if ld is not None:
        ld.default_value = 1.0
    # Same for Rimlight and Specular directions
    rd = aerthas_node.inputs.get('Rimlight Direction [[Manual // Automatic]]')
    if rd is not None:
        rd.default_value = 1.0
    sd = aerthas_node.inputs.get('Specular Direction [[Manual // Automatic]]')
    if sd is not None:
        sd.default_value = 1.0
    aerthas_base = aerthas_node.inputs.get('Base')
    if aerthas_base is None:
        return False, "Aerthas Xrd group has no Base input"
    for old_link in list(getattr(aerthas_base, "links", ())):
        links.remove(old_link)
    if color_source is not None:
        links.new(color_source, aerthas_base)
    else:
        try:
            rgba = tuple(fallback_color[:3]) if fallback_color is not None else (0.8, 0.8, 0.8)
            aerthas_base.default_value = (*rgba, 1.0)
        except Exception:
            aerthas_base.default_value = (0.8, 0.8, 0.8, 1.0)

    base_alpha = aerthas_node.inputs.get('Base Alpha')
    if base_alpha is not None:
        for old_link in list(getattr(base_alpha, "links", ())):
            links.remove(old_link)
        if alpha_source is not None:
            links.new(alpha_source, base_alpha)
        else:
            try:
                base_alpha.default_value = 1.0
            except Exception:
                pass

    # Reuse explicitly named auxiliary maps if the character already has them.
    # Otherwise leave Aerthas' neutral source defaults; no hand-painted maps are
    # required and no original image/color-space setting is modified.
    for socket_name, alpha_name, tokens in (
        ('SSS', 'SSS Alpha', ('sss', 'subsurface')),
        ('ILM Linear', 'ILM Alpha', ('ilm',)),
    ):
        image_node = _aerthas_texture_node(
            nodes, tokens, excluded_image=excluded_albedo)
        image_color = image_node.outputs.get('Color') if image_node else None
        image_alpha = image_node.outputs.get('Alpha') if image_node else None
        input_socket = aerthas_node.inputs.get(socket_name)
        if input_socket is not None and image_color is not None:
            for old_link in list(getattr(input_socket, "links", ())):
                links.remove(old_link)
            links.new(image_color, input_socket)
        alpha_socket = aerthas_node.inputs.get(alpha_name)
        if alpha_socket is not None and image_alpha is not None:
            for old_link in list(getattr(alpha_socket, "links", ())):
                links.remove(old_link)
            links.new(image_alpha, alpha_socket)

    for old_link in list(getattr(painterly_base, "links", ())):
        links.remove(old_link)
    # Use the node instance's output socket, not the ShaderNodeTree interface
    aerthas_color_out = aerthas_node.outputs.get('Color')
    if aerthas_color_out is None and len(aerthas_node.outputs) > 0:
        aerthas_color_out = aerthas_node.outputs[0]
    if aerthas_color_out is not None:
        links.new(aerthas_color_out, painterly_base)
    return True, ""


def _restore_aerthas_base_color(nodes, links, p25d_node):
    """Remove our Xrd wrapper and restore its original albedo into Painterly."""
    aerthas_node = nodes.get(AERTHAS_XRD_NODE_NAME)
    painterly_base = p25d_node.inputs.get('Base Color') if p25d_node else None
    if aerthas_node is None or painterly_base is None:
        return False

    aerthas_base = aerthas_node.inputs.get('Base')
    source_links = list(getattr(aerthas_base, "links", ())) if aerthas_base else []
    source = source_links[0].from_socket if source_links else None
    fallback = None
    if aerthas_base is not None and source is None:
        try:
            fallback = tuple(aerthas_base.default_value)
        except Exception:
            pass

    for old_link in list(getattr(painterly_base, "links", ())):
        links.remove(old_link)
    if source is not None:
        links.new(source, painterly_base)
    elif fallback is not None:
        try:
            painterly_base.default_value = fallback
        except Exception:
            pass
    try:
        nodes.remove(aerthas_node)
    except Exception:
        pass
    return True


class DA_OT_Painterly(Operator):
    bl_idname  = "da.painterly"
    bl_label   = "5 — Apply Painterly"
    bl_description = ("Apply the Painterly look. Selected Only scopes toonification and "
                      "the visible post effect to the selected objects; the medium remains "
                      "scene-wide.")

    selected_only: BoolProperty(
        name="Selected Only",
        description=("Only toonify selected objects and mask the post effect to their "
                     "visible pixels. OFF = toonify the whole scene and apply post to the "
                     "full render. The Painterly medium values remain scene-wide."),
        default=True,
    )

    preset: EnumProperty(
        name="Preset",
        items=[
            ('DEFAULT',         "Don't touch (keep scene)", ""),
            ('BLUE_HOUR_NIGHT', "Blue-hour Night", ""),
            ('GOLDEN_HOUR',     "Golden Hour",     ""),
            ('PASTEL_SWEETS',   "Pastel Sweets",   ""),
            ('STORYBOOK_DAY',   "Storybook Day",   ""),
            ('CLEAN_PRODUCT',   "Clean / Product", ""),
        ],
        default='DEFAULT',
    )

    medium: EnumProperty(
        name="Medium",
        items=[
            ('ANIME',    "Anime Cel",       ""),
            ('OIL',      "Oil Paint",       ""),
            ('GOUACHE',  "Gouache",         ""),
            ('WATER',    "Watercolour",     ""),
            ('CRAYON',   "Crayon",          ""),
            ('PENCIL',   "Coloured Pencil", ""),
        ],
        default='OIL',
    )

    apply_post: BoolProperty(
        name="Post FX",
        description=("Build/rebuild Painterly paper, Kuwahara, dots and grain. Any existing "
                     "graph remains active. Selected Only masks its output to the selected "
                     "toonified pixels; otherwise it covers the full render. Judge with F12."),
        default=True,
    )

    shadow_style: EnumProperty(
        name="Shadow Style",
        description=("Choose the shadow treatment. Aerthas Xrd adds its surface shader "
                     "without changing the independently selected Painterly medium or preset."),
        items=[
            ('NONE',        "None — keep as-is",                 ""),
            ('AERTHAS_XRD', "GG-style — Aerthas Xrd shader",      "Apply the Xrd node group to selected materials"),
            ('GG_HARD',     "GG Hard",                            ""),
            ('SOFT_ANIME',  "Soft Anime",                         ""),
            ('SKIN',        "Subsurface Skin",                    ""),
            ('METAL',       "Metal",                              ""),
            ('FABRIC',      "Fabric",                             ""),
            ('FLAT',        "Flat",                               ""),
        ],
        default='NONE',
    )

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=380)

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "shadow_style")
        if self.shadow_style == 'AERTHAS_XRD':
            box = layout.box()
            box.label(text="Aerthas Xrd surface shader + flat Painterly shadows.", icon='SHADING_RENDERED')
            box.label(text="Aerthas is applied only to the target materials.")
            box.label(text="Medium and Preset are chosen separately.")
            box.label(text="Painterly shadow values remain scene-wide.")
        layout.prop(self, "preset")
        layout.prop(self, "medium")
        layout.separator()
        layout.prop(self, "selected_only")
        layout.separator()
        layout.prop(self, "apply_post")
        if self.apply_post:
            box = layout.box()
            box.label(text="Painterly paper, Kuwahara, dots and grain.", icon='INFO')
            if self.selected_only:
                box.label(text="Selected Only: masked to the targets' visible pixels.")
            else:
                box.label(text="Whole Scene: applied across the full render.")
            box.label(text="The medium values themselves remain scene-wide.")
            box.label(text="Judge it with F12 — the viewport can't show it.")

    def execute(self, context):
        scene   = context.scene
        objects = get_target_meshes(context, self.selected_only)

        if not objects:
            self.report({'ERROR'},
                "No mesh objects selected." if self.selected_only
                else "No mesh objects in the scene.")
            return {'CANCELLED'}

        use_aerthas_xrd = self.shadow_style == 'AERTHAS_XRD'
        aerthas_group = None
        if use_aerthas_xrd:
            try:
                aerthas_group = _load_aerthas_xrd_group()
            except Exception as e:
                self.report({'ERROR'}, f"Aerthas Xrd shader could not be loaded: {e}")
                return {'CANCELLED'}

        # Per-character medium, expressed ONLY as object-override properties.
        #
        # Values are copied from painterly_25d's own MEDIA dict (__init__.py)
        # and reduced to the keys that SETTINGS in toon.py maps to an
        # obj_prop — those are the only ones the shader will honour per object.
        #
        # Keys with no object counterpart (kuwahara_*, paper_tooth,
        # dots_strength, granulation, paint_wobble, edge_darken,
        # outline_jitter, paper_strength, shadow_pattern) are COMPOSITOR-side
        # in post.py — they are scene-wide and physically cannot differ per
        # character without per-object compositor passes. Do not put them here.
        # HARD LIMIT, measured against painterly_25d's own MEDIA diff:
        #   ANIME differs from OIL in 14 settings -> only 1 is object-capable
        #   CRAYON differs in 15                       -> only 1
        #   WATERCOLOR differs in 17                   -> only 1
        #   PENCIL differs in 18                       -> only 1
        #   GOUACHE differs in 12                      -> only 1
        # That one is stroke_strength. Everything that actually makes Crayon look
        # like crayon (paper_tooth, dots_strength/dots_size, granulation,
        # paint_wobble, edge_darken, kuwahara_*, shadow_pattern) is compositor-side
        # and SCENE-WIDE. It physically cannot differ per character.
        #
        # So do not expect Crayon and Watercolour to be dramatically different
        # characters. They differ by brush strength, albedo flatten and scale.
        # For a genuinely different look per character, vary the SCENE medium
        # and accept that it is shared, or animate it per shot.
        MEDIUM_OVERRIDES = {
            'ANIME':     {'stroke_strength': 0.0,  'albedo_flatten': 0.15, 'stroke_scale': 12.0},
            'OIL':       {'stroke_strength': 0.7,  'albedo_flatten': 0.15, 'stroke_scale': 12.0},
            'GOUACHE':   {'stroke_strength': 0.45, 'albedo_flatten': 0.15, 'stroke_scale': 12.0},
            'WATERCOLOR': {'stroke_strength': 0.3, 'albedo_flatten': 0.1,  'stroke_scale': 12.0},
            'CRAYON':    {'stroke_strength': 0.9,  'albedo_flatten': 0.2,  'stroke_scale': 12.0},
            'PENCIL':    {'stroke_strength': 0.12, 'albedo_flatten': 0.12, 'stroke_scale': 12.0},
        }

        preset_map = {
            'DEFAULT': None,
            'BLUE_HOUR_NIGHT': 'NIGHT', 'GOLDEN_HOUR': 'GOLDEN',
            'PASTEL_SWEETS': 'PASTEL', 'STORYBOOK_DAY': 'DAY', 'CLEAN_PRODUCT': 'CLEAN',
        }
        medium_map = {
            'ANIME': 'ANIME', 'OIL': 'OIL', 'GOUACHE': 'GOUACHE',
            'WATER': 'WATERCOLOR', 'CRAYON': 'CRAYON', 'PENCIL': 'PENCIL',
        }

        p25d_scene = scene.p25d
        # None means "leave the scene value alone". Using a hard default here is
        # what made Step 5 apply something the user never picked.
        p25d_medium_key = medium_map.get(self.medium)
        p25d_preset_key = preset_map.get(self.preset)
        # Aerthas is an independent Shadow Style choice. The selected Painterly
        # Medium and Preset are deliberately left as the user chose them.

        # ── Step 1: Snapshot ALL scene.p25d values ───────────────────────────
        _SKIP = {'rna_type', 'key_light', 'light_scale', 'stroke_phase',
                 'ambient_level', 'alive', 'preset', 'medium',
                 'only_selected', 'outline_enable'}
        snap = {}
        for prop_name in p25d_scene.bl_rna.properties.keys():
            if prop_name in _SKIP:
                continue
            if p25d_scene.bl_rna.properties[prop_name].is_readonly:
                continue
            try:
                v = getattr(p25d_scene, prop_name)
                snap[prop_name] = tuple(v) if hasattr(v, '__len__') else v
            except Exception:
                pass
        saved_medium        = p25d_scene.medium
        saved_preset        = p25d_scene.preset
        saved_only_selected = p25d_scene.only_selected
        saved_outline_enable = getattr(p25d_scene, 'outline_enable', None)

        # ── Step 2: Select only target meshes ────────────────────────────────
        for o in bpy.context.scene.objects:
            o.select_set(False)
        for obj in objects:
            obj.select_set(True)
        if objects:
            bpy.context.view_layer.objects.active = objects[0]

        # ── Step 3: Make materials single-user ───────────────────────────────
        make_materials_single_user(objects)

        # ── Step 4: Scene setup for toonify ──────────────────────────────────
        # NOTE: medium/preset are NOT written here any more. They are applied
        # in Step 5 in a specific order (preset DEFAULT, then medium) because
        # apply_preset() deletes the _var_base that apply_medium() builds. See
        # the long comment in Step 5.
        p25d_scene.only_selected = True
        try:
            p25d_scene.outline_enable = False
        except Exception:
            pass

        # ── Step 4b: Toonify each material DIRECTLY ───────────────────────────
        # bpy.ops.p25d.toonify() hard-crashes Enso Engine 1.2.1 (access violation).
        # toonify_material() is the safe path — but it REBUILDS the node tree, so:
        #   * read the base color BEFORE the call, keep only image name + color tuple
        #   * never hold a node reference across the call
        #   * re-find every node AFTER the call returns
        #   * never remove nodes after toonify and then touch them
        try:
            from bl_ext.user_default.painterly_25d import toon as _p25d_toon
        except Exception as e:
            self.report({'ERROR'}, f"Painterly 2.5D not found: {e}")
            p25d_scene.medium        = saved_medium
            p25d_scene.preset        = saved_preset
            p25d_scene.only_selected = saved_only_selected
            return {'CANCELLED'}

        done = 0
        enso_linked = 0
        aerthas_linked = 0
        aerthas_layers_created = 0
        aerthas_errors = []
        aerthas_vertex_failures = set()
        if use_aerthas_xrd:
            for obj in objects:
                layer_created, layer_error = _ensure_aerthas_vertex_layer(obj)
                if layer_error:
                    aerthas_vertex_failures.add(obj.name)
                    aerthas_errors.append(f"{obj.name}: Col layer: {layer_error}")
                elif layer_created:
                    aerthas_layers_created += 1

        failed = []
        for obj in objects:
            for slot in obj.material_slots:
                mat = slot.material
                if not mat or not mat.node_tree or is_outline_mat(mat):
                    continue

                # Already toonified? Skip — Step 5 below re-locks the medium
                # into a fresh private copy, so re-runs still update the style.
                existing = next(
                    (n for n in mat.node_tree.nodes if n.type == 'GROUP'
                     and n.node_tree and 'P25D Toon' in n.node_tree.name), None)
                if existing:
                    # Re-use the existing material tree. The Aerthas profile
                    # replaces only Painterly's Base Color source; it does not
                    # touch outline materials or the compositor.
                    if use_aerthas_xrd:
                        if aerthas_group is None:
                            pass  # error already recorded; retain current color path
                        elif obj.name in aerthas_vertex_failures:
                            pass  # don't feed an empty/missing Col layer to Xrd
                        else:
                            ok, error = _wire_aerthas_xrd_to_painterly(
                                mat.node_tree.nodes, mat.node_tree.links, existing,
                                aerthas_group)
                            if ok:
                                aerthas_linked += 1
                            else:
                                aerthas_errors.append(f"{mat.name}: {error}")
                    else:
                        _restore_aerthas_base_color(
                            mat.node_tree.nodes, mat.node_tree.links, existing)
                        if _wire_enso_mix_to_painterly(
                                mat.node_tree.nodes, mat.node_tree.links, existing):
                            enso_linked += 1
                    done += 1
                    continue

                # Read base color BEFORE toonify_material rebuilds the tree.
                color_type, color_val = get_base_color(mat)
                base_image_name = None
                base_color = (0.8, 0.8, 0.8)
                if color_type == 'TEXTURE':
                    try:
                        if color_val and color_val.image:
                            base_image_name = color_val.image.name
                    except Exception:
                        pass
                else:
                    try:
                        base_color = tuple(color_val[:3])
                    except Exception:
                        pass

                try:
                    _p25d_toon.toonify_material(mat)
                except Exception as e:
                    failed.append(f"{mat.name}: {e}")
                    continue

                # Re-find nodes in the REBUILT tree — no pre-toonify references.
                nodes = mat.node_tree.nodes
                links = mat.node_tree.links
                p25d_node = next(
                    (n for n in nodes if n.type == 'GROUP'
                     and n.node_tree and 'P25D Toon' in n.node_tree.name), None)
                output = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None)
                if not p25d_node or not output:
                    failed.append(f"{mat.name}: P25D Toon node missing after toonify")
                    continue

                # Re-wire base color from stored data (fresh lookup by image name).
                base_input = p25d_node.inputs.get('Base Color')
                if base_input is not None:
                    if base_image_name:
                        tex_node = next(
                            (n for n in nodes if n.type == 'TEX_IMAGE'
                             and n.image and n.image.name == base_image_name), None)
                        if tex_node:
                            links.new(tex_node.outputs['Color'], base_input)
                        # else: leave toonify_material's own wiring untouched
                    else:
                        for lnk in list(base_input.links):
                            links.remove(lnk)
                        base_input.default_value = (*base_color, 1.0)

                if use_aerthas_xrd:
                    if aerthas_group is None:
                        pass  # source path failed; keep the recovered base texture
                    elif obj.name in aerthas_vertex_failures:
                        pass  # preserve the current shader rather than use an empty Col
                    else:
                        ok, error = _wire_aerthas_xrd_to_painterly(
                            nodes, links, p25d_node, aerthas_group,
                            base_image_name=base_image_name,
                            base_color=base_color)
                        if ok:
                            aerthas_linked += 1
                        else:
                            aerthas_errors.append(f"{mat.name}: {error}")
                elif _wire_enso_mix_to_painterly(nodes, links, p25d_node):
                    # Step 3/4's Ensō-lit color must reach Painterly's Base
                    # Color; connected nodes alone have no visible effect.
                    enso_linked += 1

                links.new(p25d_node.outputs[0], output.inputs['Surface'])
                done += 1

        if failed:
            self.report({'WARNING'}, "Painterly skipped: " + "; ".join(failed[:3]))
        if aerthas_errors:
            self.report({'WARNING'},
                        "Aerthas Xrd shader was not applied everywhere: "
                        + "; ".join(aerthas_errors[:3]))

        # Clean up v3.4 residue: that version pointed materials at per-object
        # copies called "P25D Toon_<object>". The copies are harmless (their
        # fallback nodes are ignored) but they are dead weight and they make
        # the node tree confusing. Point everything back at the shared group.
        shared_group = bpy.data.node_groups.get('P25D Toon')
        if shared_group:
            for obj in objects:
                for slot in obj.material_slots:
                    mat = slot.material
                    if not mat or not mat.node_tree or is_outline_mat(mat):
                        continue
                    for n in mat.node_tree.nodes:
                        if (n.type == 'GROUP' and n.node_tree
                                and n.node_tree.name.startswith('P25D Toon_')
                                and 'P25D Toon' in n.node_tree.name):
                            try:
                                n.node_tree = shared_group
                            except Exception:
                                pass

        # ── Step 5: Lock the medium per character ─────────────────────────────
        # READ THIS BEFORE CHANGING ANYTHING HERE.
        #
        # The "P25D Fallback <prop>" VALUE nodes are NOT the live values.
        # From painterly_25d/toon.py:
        #     def _fallback(self, scene_prop, dtype):
        #         """Baked copy of the scene value, used when the add-on is not
        #            loaded (render farm / collaborator)..."""
        #     apply_toon_settings(): "Settings are read inside the shader. Only
        #         the baked fallbacks ... are refreshed here."
        #
        # The shader reads the LIVE value from a VIEW_LAYER attribute
        # "p25d.<prop>", and drops to the baked node only when
        # scene.p25d.alive == 0. The add-on never clears that flag, so the
        # fallback nodes are DEAD WEIGHT. Writing them does nothing.
        #
        # That is the real reason every medium looked identical.
        #
        # The only per-character lever is the OBJECT attribute
        # "p25d_obj.<prop>", gated by "p25d_obj.use_override".
        #
        # ORDER TRAP — this cost us a version. From painterly_25d/__init__.py:
        #
        #     def _upd_use_override(self, context):
        #         if self.use_override and not self.get("_seeded"):
        #             s = context.scene.p25d
        #             for k in ("threshold", "shadow_value", "stroke_strength", ...):
        #                 setattr(self, k, getattr(s, k))   # <-- CLOBBERS us
        #             self["_seeded"] = True
        #
        # So flipping use_override on first seeds the object FROM THE SCENE and
        # overwrites every value we just wrote. Turning it on therefore makes the
        # character look MORE like the scene, not less. That is exactly the
        # "Crayon does nothing" symptom.
        #
        # The other half of the trap:
        #     def _restore_base(s):  # in apply_medium()
        #         del s["_var_base"]
        # and the MEDIA dict sets shadow_tint/shadow_tint_amount/shadow_hue_shift,
        # which _vary() has ALREADY snapshotted into _var_base. So
        # scene.p25d.medium = "CRAYON" then apply_preset() DELETES _var_base and
        # the preset's shadows come back — the two clobber each other permanently.
        #
        # Correct order when the look is applied at all:
        #   1. preset = DEFAULT, then the picked preset (stops apply_preset
        #      deleting the _var_base that apply_medium just built)
        #   2. medium = KEY
        #
        # We deliberately do NOT write p25d_obj here any more. Pinning a
        # character's 9 scalars is what made a look "stick" and refuse to change.
        # Only Shadow Style writes p25d_obj, and only when one is picked.

        # ── Scope: mirror Painterly exactly ──────────────────────────────────
        # From painterly_25d/autosetup.py:
        #
        #   def targets(context, scope="AUTO"):
        #       if scope != "ALL":
        #           sel = _expand(context.selected_objects)
        #           if sel or scope == "SELECTED":
        #               return sel
        #       return _expand([o for o in context.scene.objects if ...])
        #
        # and P25D_OT_toonify = toonify_material(m) for m in materials_of(targets(scope)).
        #
        # KEY INSIGHT, and it took the whole session to see it:
        #   SCOPE THE TOONIFY, NOT THE MEDIUM.
        #
        # An object outside the scope is never toonified, so it keeps its ordinary
        # Principled material and cannot be affected by the look. That is the only
        # way "only this character" can mean anything, and it is exactly what
        # Painterly does. So:
        #
        #   selected_only=True  -> toonify only the selection; DO NOT touch
        #                          p25d_obj (pinning a character made looks stick).
        #                          The final compositor output is separately masked
        #                          to these targets by apply_painterly_post_scope().
        #   selected_only=False -> full-scene apply: mirror Painterly's targets(),
        #                          set the look, release stale overrides, and remove
        #                          any previous selected-only compositor mask.
        # NOTE: this used to build a `scene_objects` list via
        # autosetup.targets(context, "ALL") ... and never use it. Removed in v4.8.
        # Conversion scope is decided once: the `for obj in objects` loop in Step 4b,
        # where `objects` comes from get_target_meshes(context, scope). The final
        # image's post-processing is then masked to that same object list; the medium
        # write below remains scene-wide by design.
        #
        # ALWAYS write the look, scoped or not — exactly like Painterly's
        # P25D_OT_all, which has no special case:
        #
        #     scope = "SELECTED" if sc.p25d.only_selected else "ALL"
        #     bpy.ops.p25d.toonify(scope=scope)   # only this is scoped
        #     ... _apply_all(sc)                  # scene values, always
        #
        # v4.6 wrongly skipped this when selected_only was on, so Step 5
        # toonified the object but applied no look at all: "toonified 13
        # material(s) ... Objects outside the scope keep their original
        # materials" with nothing crayon. The look must always be set; scope only
        # decides which materials get converted.
        if p25d_medium_key or p25d_preset_key:
            # preset before medium: apply_preset() deletes _var_base, which
            # apply_medium() populated.
            if p25d_preset_key is not None:
                try:
                    if p25d_scene.preset != 'DEFAULT':
                        p25d_scene.preset = 'DEFAULT'
                    p25d_scene.preset = p25d_preset_key
                except Exception:
                    pass
            if p25d_medium_key is not None:
                try:
                    p25d_scene.medium = p25d_medium_key
                except Exception:
                    pass

        # Release stale per-object pins on a full-scene apply: a pinned character
        # ignores the scene medium, which reads as "it refused to change".
        released = []
        if not self.selected_only:
            for o in context.scene.objects:
                if o.type != 'MESH':
                    continue
                ov_ = getattr(o, 'p25d_obj', None)
                if ov_ is None or not getattr(ov_, 'use_override', False):
                    continue
                try:
                    ov_.use_override = False
                    released.append(o.name)
                except Exception:
                    pass

        # A SCOPED apply pins nothing — no p25d_obj writes here, by design.

        # Tag what each in-scope object was painted with. No p25d_obj writes:
        # pinning a character is what made looks "stick" and resist later changes.
        for obj in objects:
            obj['da_medium'] = p25d_medium_key or 'DEFAULT'
            obj['da_preset'] = p25d_preset_key or 'DEFAULT'

        # ── Step 5b: Where the medium actually lives ─────────────────────────
        # The ORIGINAL restore of scene.p25d is GONE. Do not put it back.
        #
        # Reason, from the user's own status bar:
        #   "Painterly wired on 13 material(s) ... CRAYON/GOLDEN ... Scene
        #    medium now OIL"
        # ...and the viewport showed Anime Cel, not Crayon.
        #
        # That is exactly right, and it was our bug. The medium is NOT stored on
        # the object. `p25d_obj` only carries 9 scalars. The look itself is read
        # live from the scene:
        #
        #     live = Attribute(VIEW_LAYER, "p25d.<prop>")       # scene-wide
        #     g = mix(factor=p25d_obj.use_override, A=live, B=obj_value)
        #
        # So restoring scene.p25d.medium to OIL at the end threw away the Crayon
        # and left every character reading OIL. The per-object override only
        # survived as stroke_strength/albedo_flatten on top of OIL.
        #
        # We now LEAVE the scene on the medium we just applied. That means the
        # scene look follows the LAST character painted — which is the honest
        # behaviour of a scene-wide medium, and it is why "per-character medium"
        # cannot be real. Say so rather than faking it.
        p25d_scene.only_selected = saved_only_selected
        if saved_outline_enable is not None:
            try:
                p25d_scene.outline_enable = saved_outline_enable
            except Exception:
                pass

        # Only re-apply the preset if the user actually picked one. We do NOT
        # restore it, for the same reason as the medium.
        if p25d_preset_key is None:
            pass  # left untouched, as chosen

        # ── Shadow Style: SCENE-WIDE, and it must not pin anything ───────────
        # See apply_shadow_style_scene() for the full post-mortem. Short version:
        # pinning via use_override=True reseeds 8 scalars from the scene,
        # including stroke_strength, so choosing a shadow style overwrote the
        # medium's stroke strength and then froze the object.
        shadow_applied, shadow_missing = (0, [])
        if self.shadow_style != 'NONE':
            shadow_applied, shadow_missing = apply_shadow_style_scene(
                self.shadow_style)

        # Nothing may stay pinned: a pinned object ignores the medium we just set.
        # In-scope objects are always released. When the user asked for a
        # whole-scene apply, release everywhere.
        freed = release_pins(
            get_target_meshes(context, False) if not self.selected_only else objects)

        # Objects OUTSIDE scope that are still pinned will look stuck. Say so
        # rather than letting it read as "the addon ignored me".
        pinned_outside = [o.name for o in get_target_meshes(context, False)
                          if o not in objects
                          and getattr(getattr(o, 'p25d_obj', None),
                                      'use_override', False)]

        # ── Post FX: build if requested, then scope the final image ───────────
        # Painterly's post graph processes the full render. The AOV mask below
        # restores raw pixels outside this run's target materials when Selected
        # Only is on. Isolate an existing shared compositor before Painterly can
        # rebuild it, so another scene (for example Scene_MaskTest) is untouched.
        _, compositor_isolated, compositor_isolation_error = (
            _single_user_compositing_tree(scene))
        if not compositor_isolated:
            self.report({'WARNING'},
                "Could not isolate the scene compositor: " + compositor_isolation_error)
        if self.apply_post and done > 0 and compositor_isolated:
            try:
                bpy.ops.p25d.post()
            except Exception as e:
                self.report({'WARNING'}, f"p25d.post warning: {e}")

        # Even a failed/empty toonify run must clean an old mask and must not
        # leave a pre-existing global post graph leaking onto out-of-scope pixels.
        scope_result = apply_painterly_post_scope(
            context, objects, self.selected_only)
        ng = getattr(context.scene, 'compositing_node_group', None)
        post_nodes = len(ng.nodes) if ng else 0
        use_compositing = bool(getattr(context.scene.render,
                                       'use_compositing', False))
        scope_mode = scope_result.get('mode')
        if scope_mode == 'disabled':
            post_state = "OFF (scope mask failed; disabled to protect unselected objects)"
            self.report({'WARNING'},
                "Post FX was disabled because its selected-object mask could not be built: "
                + scope_result.get('error', 'unknown error'))
        elif scope_mode == 'selected':
            state = "ON" if use_compositing else "built but use_compositing is OFF"
            post_state = (f"{state} ({post_nodes} nodes; scoped to "
                          f"{scope_result.get('objects', 0)} target object(s))")
            if not self.apply_post:
                post_state += " (existing graph; not rebuilt)"
        elif scope_mode == 'whole_scene':
            if ng and post_nodes and use_compositing:
                post_state = f"ON ({post_nodes} nodes; whole scene)"
            elif ng and post_nodes:
                post_state = f"built ({post_nodes} nodes) but use_compositing is OFF"
            else:
                post_state = "NOT BUILT"
            if not self.apply_post:
                post_state += " (existing graph; not rebuilt)"
        else:
            post_state = "NOT BUILT (Post FX unticked)" if not self.apply_post else "NOT BUILT"

        if done == 0:
            self.report({'ERROR'},
                "Painterly toonify failed on all target materials — no new materials were converted.")
            return {'CANCELLED'}

        scope_names = ", ".join(o.name for o in objects[:6]) + (
            " ..." if len(objects) > 6 else "")
        already = [o.name for o in context.scene.objects
                   if o.type == 'MESH' and o not in objects
                   and any(n.type == 'GROUP' and n.node_tree
                           and 'P25D Toon' in n.node_tree.name
                           for s_ in o.material_slots if s_.material
                           and s_.material.node_tree
                           for n in s_.material.node_tree.nodes)]
        # ── The report has to answer his questions, not congratulate itself ───
        parts = [
            f"Toonified {done} material(s) on {len(objects)} object(s): {scope_names}.",
            f"Look = scene.p25d.{p25d_scene.medium}/{p25d_scene.preset} "
            f"(stroke_strength {getattr(p25d_scene, 'stroke_strength', '?')}).",
        ]
        if use_aerthas_xrd:
            parts.append(
                f"Aerthas Xrd shader wired into Painterly Base Color on "
                f"{aerthas_linked} material(s).")
            parts.append(
                f"Added a neutral white Col layer on {aerthas_layers_created} mesh(es) "
                "that had no Col data; existing Col data was preserved.")
            if shadow_applied:
                parts.append(
                    f"Painterly's own shadow/rim contribution was neutralized on "
                    f"{shadow_applied} scene setting(s); Aerthas supplies the surface bands.")
        else:
            parts.append(
                f"Ensō color wired into Painterly Base Color on {enso_linked} material(s).")
        if self.shadow_style != 'NONE' and not use_aerthas_xrd:
            parts.append(
                f"Shadow {self.shadow_style}: {shadow_applied} scene setting(s) set"
                + (f", {len(shadow_missing)} not on this build" if shadow_missing else "")
                + " (scene-wide, nothing pinned).")
        if freed:
            parts.append(f"Released {len(freed)} stale pin(s).")
        if pinned_outside:
            parts.append(
                f"STILL PINNED and will ignore this look: "
                f"{', '.join(pinned_outside[:4])}.")
        if already:
            parts.append(
                f"Already painterly, so they follow the new look too: "
                f"{', '.join(already[:4])}.")
        parts.append(f"Post FX: {post_state}.")
        parts.append("Judge it with F12 — the viewport does not show the compositor.")
        self.report({'INFO'}, " ".join(parts))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# BUTTON 6 — SCENE SETTINGS
# ---------------------------------------------------------------------------
class DA_OT_SceneSettings(Operator):
    bl_idname = "da.scene_settings"
    bl_label = "6 — Scene Settings"
    bl_description = "Key_Light (Sun, energy 5.0, shadow on)."

    def execute(self, context):
        key = bpy.data.objects.get('Key_Light')
        if not key:
            bpy.ops.object.light_add(type='SUN', location=(0, 0, 0))
            key = context.active_object
            key.name = 'Key_Light'
        key.data.energy     = 5.0
        key.data.use_shadow = True
        key.rotation_euler  = (math.radians(45), 0, math.radians(-30))
        self.report({'INFO'}, "Key_Light: Sun energy=5.0, shadow=True, X=45 Z=-30")
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# DIAGNOSTIC REPORT — written from INSIDE Blender
# ---------------------------------------------------------------------------
# Why this exists: Arena cannot run Blender and has no MCP access. Every past
# diagnosis was made from the user's screenshots, which produced several wrong
# answers (viewport != render, stale build, stroke_strength from a pin reseed).
# This operator writes a complete JSON snapshot of the scene so the user can
# paste it back. No interpretation is needed on the user's side.

def _node_tree_kind(ng):
    try:
        return getattr(ng, 'bl_idname', '')
    except Exception:
        return ''


def _has_toon_group(mat):
    try:
        return any(n.type == 'GROUP' and n.node_tree
                   and 'P25D Toon' in n.node_tree.name
                   for n in mat.node_tree.nodes)
    except Exception:
        return False


def _collect_diagnostic(context):
    """Return a plain dict; json.dumps() of this is the whole report."""
    sc = context.scene
    p = getattr(sc, 'p25d', None)

    def _p(name):
        if p is None:
            return None
        try:
            v = getattr(p, name)
            return list(v) if hasattr(v, '__len__') and not isinstance(v, str) else v
        except Exception:
            return None

    scene_p25d = {
        'medium': _p('medium'), 'preset': _p('preset'),
        'stroke_strength': _p('stroke_strength'),
        'only_selected': _p('only_selected'),
        'outline_enable': _p('outline_enable'),
        'shadow_value': _p('shadow_value'),
        'threshold': _p('threshold'),
        'rim_strength': _p('rim_strength'),
        'users_collection': None,
    }

    ng = getattr(sc, 'compositing_node_group', None)
    view_layer = getattr(context, 'view_layer', None)
    scope_aov = next((item for item in getattr(view_layer, 'aovs', ())
                      if getattr(item, 'name', '') == DA_TOONMASK_AOV), None)
    scope_aov_registered = scope_aov is not None
    scope_aov_name_valid = (bool(getattr(scope_aov, 'is_valid', False))
                            if scope_aov is not None else False)
    scope_mask_objects = [
        obj.name for obj in sc.objects
        if obj.type == 'MESH' and any(
            _has_da_toonmask_output(slot.material)
            for slot in obj.material_slots if slot.material)
    ]

    mask_wired = _da_toonmask_is_active(ng)
    use_compositing = bool(getattr(sc.render, 'use_compositing', None))
    post = {
        'group_name': getattr(ng, 'name', None),
        'group_type': _node_tree_kind(ng) if ng else None,
        'nodes': len(ng.nodes) if ng else 0,
        'use_compositing': use_compositing,
        'scope_mask_wired': mask_wired,
        'scope_mask_enabled': mask_wired and use_compositing,
        'scope_mask_aov': DA_TOONMASK_AOV if scope_mask_objects else None,
        'scope_mask_aov_registered': scope_aov_registered,
        'scope_mask_aov_name_valid': scope_aov_name_valid,
        'scope_mask_objects': scope_mask_objects,
        'engine': getattr(sc.render, 'engine', None),
        'render_percent': getattr(sc.render, 'resolution_percentage', None),
    }

    objs = []
    for o in sc.objects:
        if o.type != 'MESH':
            continue
        ov = getattr(o, 'p25d_obj', None)
        mats = []
        for slot in o.material_slots:
            m = slot.material
            if not m:
                continue
            mats.append({
                'name': m.name,
                'users': m.users,
                'toonified': _has_toon_group(m),
                'toonmask_aov': _has_da_toonmask_output(m),
                'toonmask_aov_writer_valid': _da_toonmask_writer_is_valid(m),
                'nodes': len(m.node_tree.nodes) if m.node_tree else 0,
            })
        objs.append({
            'name': o.name,
            'selected': bool(o.select_get()) if hasattr(o, 'select_get') else None,
            'visible': bool(o.visible_get()) if hasattr(o, 'visible_get') else None,
            'hide_render': bool(o.hide_render),
            'p25d_skip': bool(o.get('p25d_skip')) if hasattr(o, 'get') else None,
            'da_medium': o.get('da_medium') if hasattr(o, 'get') else None,
            'da_preset': o.get('da_preset') if hasattr(o, 'get') else None,
            'use_override': bool(getattr(ov, 'use_override', False)) if ov else None,
            'seeded': bool(ov.get('_seeded')) if ov and hasattr(ov, 'get') else None,
            'ov_stroke_strength': getattr(ov, 'stroke_strength', None) if ov else None,
            'ov_shadow_value': getattr(ov, 'shadow_value', None) if ov else None,
            'materials': mats,
        })

    try:
        import bl_ext.user_default.painterly_25d as _p25d_mod
        pv = getattr(_p25d_mod, '__version__', None) or 'installed'
    except Exception as e:
        pv = f'NOT FOUND: {e}'

    return {
        'addon_version': tuple(bl_info.get('version', ())),
        'blender_version': tuple(bpy.app.version),
        'scene_p25d': scene_p25d,
        'post': post,
        'objects': objs,
        'painterly': pv,
    }


class DA_OT_Diagnostic(Operator):
    bl_idname  = "da.diagnostic"
    bl_label   = "Dump Diagnostic Report"
    bl_description = ("Write a plain-text snapshot of the scene to the console and to a file. "
                      "Paste it back so the fix does not have to be guessed from a screenshot.")

    def execute(self, context):
        import json
        import tempfile
        data = _collect_diagnostic(context)
        text = json.dumps(data, indent=2, default=str)

        # 1. print it — visible in Window > Toggle System Console
        print("\n===== DEAD AIR DIAGNOSTIC =====")
        print(text)
        print("===== END DEAD AIR DIAGNOSTIC =====\n")

        # 2. also save a file so it can be opened / attached
        path = None
        try:
            path = os.path.join(tempfile.gettempdir(), 'dead_air_diagnostic.json')
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        except Exception as e:
            self.report({'WARNING'}, f"Could not write the file: {e}")

        lines = sum(1 for o in data['objects'] if any(m['toonified'] for m in o['materials']))
        mask_objects = len(data['post']['scope_mask_objects'])
        if data['post']['scope_mask_enabled']:
            mask_state = "ON"
        elif data['post']['scope_mask_wired']:
            mask_state = "WIRED, compositor OFF"
        else:
            mask_state = "OFF"
        self.report({'INFO'},
            f"Diagnostic written: addon {data['addon_version']} / Blender "
            f"{data['blender_version']} / medium={data['scene_p25d']['medium']} / "
            f"stroke={data['scene_p25d']['stroke_strength']} / "
            f"post={data['post']['nodes']} nodes, "
            f"use_compositing={data['post']['use_compositing']}, "
            f"scope_mask={mask_state} ({mask_objects} object(s)) / "
            f"{lines} toonified object(s)."
            + (f" File: {path}" if path else ""))
        return {'FINISHED'}



class DA_PT_NPRPanel(Panel):
    bl_label       = "Dead Air — Pipeline"
    bl_idname      = "DA_PT_npr_panel"
    bl_space_type  = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category    = "Dead Air"

    def draw(self, context):
        layout = self.layout

        box = layout.box()
        box.label(text="VRoid Prep", icon='OUTLINER_OB_ARMATURE')
        col = box.column(align=True)
        col.scale_y = 1.2
        col.label(text="A: Links unparented mesh to head bone", icon='INFO')
        col.operator("da.link_head",      icon='BONE_DATA')
        col.separator()
        col.operator("da.pack_prep",      icon='PACKAGE')
        col.separator()
        col.operator("da.export_accurig", icon='EXPORT')
        box2 = box.box()
        box2.scale_y = 0.7
        box2.label(text="After AccuRIG: reimport FBX via CC/iC tab")
        box2.label(text="Textures packed — nothing lost on export")

        layout.separator()

        col = layout.column(align=True)
        col.scale_y = 1.3
        col.operator("da.scan",           icon='VIEWZOOM')
        col.separator()
        col.operator("da.strip",          icon='X')
        col.separator()
        col.operator("da.base_color",     icon='COLOR')
        col.operator("da.enso_cel",       icon='SHADING_RENDERED')
        col.operator("da.painterly",      icon='BRUSHES_ALL')
        col.separator()
        col.operator("da.scene_settings", icon='WORLD')

        layout.separator()
        layout.label(text="Run steps 1 \u2192 7 in order.", icon='INFO')

        layout.separator()
        layout.operator("da.diagnostic", icon='TEXT')
        layout.label(text="Writes a report file — paste it back.", icon='INFO')


# ---------------------------------------------------------------------------
# REGISTER
# ---------------------------------------------------------------------------
classes = [
    DA_OT_LinkHead,
    DA_OT_PackPrep,
    DA_OT_ExportAccuRIG,
    DA_OT_Scan,
    DA_OT_Strip,
    DA_OT_BaseColor,
    DA_OT_EnsoCel,
    DA_OT_Painterly,
    DA_OT_SceneSettings,
    DA_OT_Diagnostic,
    DA_PT_NPRPanel,
]

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()
