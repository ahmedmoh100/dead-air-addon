#!/usr/bin/env python3
"""Exercise the compositor-scope helpers with a small Blender-like node mock.

This validates the wiring and cleanup paths without Blender. It is not a substitute
for Enso F12 testing; Kiro must still run the real scene after installing the addon.
"""
import ast

SOURCE = "animation_apply.py"
source = open(SOURCE, encoding="utf-8").read()
module = ast.parse(source)

CONSTANTS = {
    "DA_TOONMASK_AOV", "DA_TOONMASK_OUTPUT_NAME", "DA_TOONMASK_OUTPUT_LABEL",
    "DA_TOONMASK_COLOR_NAME", "DA_TOONMASK_COLOR_LABEL",
    "DA_TOONMASK_BW_NAME", "DA_TOONMASK_BW_LABEL",
    "DA_TOONMASK_MIX_NAME", "DA_TOONMASK_MIX_LABEL",
}
FUNCTIONS = {
    "_da_node_socket", "_is_da_toonmask_output", "_is_da_toonmask_color",
    "_has_da_toonmask_output", "_has_da_toonmask_helpers",
    "_da_toonmask_writer_is_valid", "_da_material_key",
    "_remove_da_toonmask_outputs", "_da_group_output",
    "_da_toonmask_node", "_clear_da_toonmask_compositor", "_da_toonmask_is_active",
    "_ensure_da_toonmask_aov", "_add_da_toonmask_material_outputs",
    "_install_da_toonmask_compositor", "_single_user_compositing_tree",
    "apply_painterly_post_scope",
}


def has_toon_group(mat):
    return any(getattr(node, "type", "") == "GROUP"
               and getattr(getattr(node, "node_tree", None), "name", "").startswith("P25D Toon")
               for node in mat.node_tree.nodes)


class Socket:
    def __init__(self, name, node):
        self.name = name
        self.node = node
        self.links = []
        self.default_value = None


class SocketCollection:
    def __init__(self, node, names):
        self.sockets = [Socket(name, node) for name in names]

    def get(self, name):
        return next((socket for socket in self.sockets if socket.name == name), None)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self.sockets[key]
        socket = self.get(key)
        if socket is None:
            raise KeyError(key)
        return socket

    def __iter__(self):
        return iter(self.sockets)

    def __len__(self):
        return len(self.sockets)


class Link:
    def __init__(self, source, target):
        self.from_socket = source
        self.to_socket = target
        self.from_node = source.node
        self.to_node = target.node


class LinkCollection:
    def __init__(self):
        self.links = []

    def new(self, source, target):
        for old in list(target.links):
            self.remove(old)
        link = Link(source, target)
        self.links.append(link)
        source.links.append(link)
        target.links.append(link)
        return link

    def remove(self, link):
        if link in self.links:
            self.links.remove(link)
        if link in link.from_socket.links:
            link.from_socket.links.remove(link)
        if link in link.to_socket.links:
            link.to_socket.links.remove(link)


class Node:
    def __init__(self, kind, inputs=(), outputs=()):
        self.bl_idname = kind
        self.name = kind
        self.label = ""
        self.type = {
            "NodeGroupOutput": "GROUP_OUTPUT",
            "CompositorNodeRLayers": "R_LAYERS",
            "ShaderNodeOutputAOV": "OUTPUT_AOV",
            "ShaderNodeRGB": "RGB",
        }.get(kind, kind)
        self.inputs = SocketCollection(self, inputs)
        self.outputs = SocketCollection(self, outputs)
        self.is_active_output = True
        self.data_type = "RGBA"
        self.blend_type = "MIX"
        self.aov_name = ""
        self.scene = None
        self.layer = ""
        self.node_tree = None


class NodeCollection:
    def __init__(self, links):
        self.nodes = []
        self.links = links

    def __iter__(self):
        return iter(self.nodes)

    def __len__(self):
        return len(self.nodes)

    def get(self, name):
        return next((node for node in self.nodes if node.name == name), None)

    def new(self, kind):
        if kind == "CompositorNodeRGBToBW":
            node = Node(kind, inputs=("Image",), outputs=("Val",))
        elif kind == "ShaderNodeMix":
            # Blender's typed Mix node repeats A/B and Result names by type.
            # The RGBA sockets are at [6]/[7], with RGBA Result at [2].
            node = Node(kind, inputs=("Factor", "A", "B", "A", "B", "A", "A", "B"),
                        outputs=("Result", "Result", "Result"))
        elif kind == "CompositorNodeMix":
            node = Node(kind, inputs=("Factor", "A", "B"), outputs=("Result",))
        elif kind == "CompositorNodeMixRGB":
            node = Node(kind, inputs=("Fac", "Image", "Image_001"), outputs=("Image",))
        elif kind == "ShaderNodeOutputAOV":
            node = Node(kind, inputs=("Color",))
        elif kind == "ShaderNodeRGB":
            node = Node(kind, outputs=("Color",))
        else:
            raise ValueError(kind)
        self.nodes.append(node)
        return node

    def remove(self, node):
        for socket in list(node.inputs) + list(node.outputs):
            for link in list(socket.links):
                self.links.remove(link)
        if node in self.nodes:
            self.nodes.remove(node)


class NodeTree:
    def __init__(self):
        self.users = 1
        self.links = LinkCollection()
        self.nodes = NodeCollection(self.links)
        self.name = "Painterly Compositor"
        self.bl_idname = "CompositorNodeTree"


class Material:
    def __init__(self, name, toonified):
        self.name = name
        self.users = 0
        self.node_tree = NodeTree()
        self.node_tree.bl_idname = "ShaderNodeTree"
        if toonified:
            group = Node("ShaderNodeGroup")
            group.type = "GROUP"
            group.node_tree = type("Group", (), {"name": "P25D Toon"})()
            self.node_tree.nodes.nodes.append(group)

    def as_pointer(self):
        return id(self)

    def copy(self):
        copied = Material(self.name + "_copy", has_toon_group(self))
        for node in self.node_tree.nodes:
            if getattr(node, "type", "") == "OUTPUT_AOV":
                new_node = copied.node_tree.nodes.new("ShaderNodeOutputAOV")
                new_node.name = node.name
                new_node.label = node.label
                new_node.aov_name = node.aov_name
                new_node.inputs.get("Color").default_value = (
                    node.inputs.get("Color").default_value)
        return copied


class Slot:
    def __init__(self, material):
        self._material = None
        self.material = material

    @property
    def material(self):
        return self._material

    @material.setter
    def material(self, material):
        if self._material is not None:
            self._material.users -= 1
        self._material = material
        if material is not None:
            material.users += 1


class Object:
    def __init__(self, name, material):
        self.name = name
        self.type = "MESH"
        self.material_slots = [Slot(material)]


class AOV:
    def __init__(self):
        self.name = ""
        self.type = "VALUE"
        self.is_valid = True


class AOVCollection:
    def __init__(self):
        self.items = []

    def __iter__(self):
        return iter(self.items)

    def add(self):
        item = AOV()
        self.items.append(item)
        return item


class ViewLayer:
    def __init__(self):
        self.name = "ViewLayer"
        self.aovs = AOVCollection()
        self.render_pass_update_count = 0

    def update_render_passes(self):
        self.render_pass_update_count += 1


class Scene:
    def __init__(self, tree, objects):
        self.compositing_node_group = tree
        self.objects = objects
        self.render = type("Render", (), {"use_compositing": True})()


class Context:
    def __init__(self, scene):
        self.scene = scene
        self.view_layer = ViewLayer()


def make_context(include_mask_socket=True, share_material=False):
    raw_mat = Material("target_mat", True)
    other_mat = raw_mat if share_material else Material("other_mat", True)
    target = Object("Target", raw_mat)
    other = Object("Other", other_mat)
    tree = NodeTree()
    render = Node("CompositorNodeRLayers", outputs=("Image",))
    if include_mask_socket:
        render.outputs.sockets.append(Socket("da_toonmask", render))
    processed = Node("CompositorNodeComposite", outputs=("Image",))
    output = Node("NodeGroupOutput", inputs=("Image",))
    tree.nodes.nodes.extend((render, processed, output))
    tree.links.new(processed.outputs.get("Image"), output.inputs.get("Image"))
    scene = Scene(tree, [target, other])
    render.scene = scene
    render.layer = "ViewLayer"
    return Context(scene), target, other, raw_mat, other_mat, render, processed, output


selected = [node for node in module.body
            if ((isinstance(node, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id in CONSTANTS
                         for t in node.targets))
                or (isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS))]
env = {"_has_toon_group": has_toon_group}
exec(compile(ast.Module(body=selected, type_ignores=[]), SOURCE, "exec"), env)

checks = []


def check(label, condition):
    checks.append((bool(condition), label))


class SharedTree:
    users = 2

    def copy(self):
        copy = SharedTree()
        copy.users = 1
        return copy


shared_scene = type("SceneHolder", (), {"compositing_node_group": SharedTree()})()
private_tree, isolated, _ = env["_single_user_compositing_tree"](shared_scene)
check("shared compositor is copied for one-scene edits",
      isolated and private_tree is shared_scene.compositing_node_group
      and private_tree.users == 1)

# A target and bystander may still reference one toonified material. The mask
# writer must split that material before adding the AOV output.
(ctx_shared, shared_target, shared_other, shared_mat, _, shared_render,
 shared_processed, shared_output) = make_context(share_material=True)
shared_result = env["apply_painterly_post_scope"](
    ctx_shared, [shared_target], True)
scoped_mat = shared_target.material_slots[0].material
check("shared material is copied only for the selected object",
      shared_result["ok"] and scoped_mat is not shared_mat
      and shared_other.material_slots[0].material is shared_mat
      and env["_has_da_toonmask_output"](scoped_mat)
      and env["_da_toonmask_writer_is_valid"](scoped_mat)
      and not env["_has_da_toonmask_output"](shared_mat))
shared_result = env["apply_painterly_post_scope"](
    ctx_shared, [shared_other], True)
check("changing scope clears the prior shared-material AOV helpers",
      shared_result["ok"]
      and not env["_has_da_toonmask_helpers"](scoped_mat)
      and shared_other.material_slots[0].material is shared_mat
      and env["_has_da_toonmask_output"](shared_mat))

ctx, target, other, target_mat, other_mat, render, processed, output = make_context()
result = env["apply_painterly_post_scope"](ctx, [target], True)
mix = env["_da_toonmask_node"](ctx.scene.compositing_node_group,
                               env["DA_TOONMASK_MIX_NAME"],
                               env["DA_TOONMASK_MIX_LABEL"])
check("selected-only mask installs", result["ok"] and result["mode"] == "selected")
check("AOV registration refreshes the View Layer render-pass list",
      ctx.view_layer.render_pass_update_count == 1)
check("mask uses M30's proven ShaderNodeMix type",
      bool(mix and mix.bl_idname == "ShaderNodeMix"))
check("only the target material writes the AOV",
      env["_has_da_toonmask_output"](target_mat)
      and not env["_has_da_toonmask_output"](other_mat))
check("target AOV writer explicitly links white RGB to da_toonmask",
      env["_da_toonmask_writer_is_valid"](target_mat)
      and not env["_da_toonmask_writer_is_valid"](other_mat))
aov_node = next(node for node in target_mat.node_tree.nodes
                if env["_is_da_toonmask_output"](node))
color_link = aov_node.inputs.get("Color").links[0]
color_socket = color_link.from_socket
original_aov_name = aov_node.aov_name
original_color = color_socket.default_value
aov_node.aov_name = "wrong_aov"
wrong_name_invalid = not env["_da_toonmask_writer_is_valid"](target_mat)
aov_node.aov_name = original_aov_name
target_mat.node_tree.links.remove(color_link)
unlinked_invalid = not env["_da_toonmask_writer_is_valid"](target_mat)
target_mat.node_tree.links.new(color_socket, aov_node.inputs.get("Color"))
color_socket.default_value = (0.0, 0.0, 0.0, 1.0)
black_invalid = not env["_da_toonmask_writer_is_valid"](target_mat)
color_socket.default_value = original_color
check("writer validation rejects wrong AOV name, missing link, and black source",
      wrong_name_invalid and unlinked_invalid and black_invalid
      and env["_da_toonmask_writer_is_valid"](target_mat))
check("the final output is connected through the mask",
      env["_da_toonmask_is_active"](ctx.scene.compositing_node_group))
check("mask A uses the raw render",
      bool(mix and mix.inputs[6].links
           and mix.inputs[6].links[0].from_node == render))
check("mask B uses Painterly's processed render",
      bool(mix and mix.inputs[7].links
           and mix.inputs[7].links[0].from_node == processed))

# Re-running on a different selection must remove the previous white mask.
result = env["apply_painterly_post_scope"](ctx, [other], True)
check("re-run moves a valid mask to the new target only",
      result["ok"] and not env["_has_da_toonmask_helpers"](target_mat)
      and env["_da_toonmask_writer_is_valid"](other_mat))
check("re-run does not duplicate compositor mask nodes",
      sum(node.name == env["DA_TOONMASK_MIX_NAME"]
          for node in ctx.scene.compositing_node_group.nodes) == 1)

# Whole-scene mode must restore the original Painterly output and clear helpers.
result = env["apply_painterly_post_scope"](ctx, [target, other], False)
check("whole-scene mode removes the scope mix",
      result["ok"] and result["mode"] == "whole_scene"
      and not env["_da_toonmask_is_active"](ctx.scene.compositing_node_group))
check("whole-scene mode restores Painterly's original output",
      bool(output.inputs.get("Image").links
           and output.inputs.get("Image").links[0].from_node == processed))
check("whole-scene mode removes helper AOV nodes",
      not env["_has_da_toonmask_helpers"](target_mat)
      and not env["_has_da_toonmask_helpers"](other_mat))

# Missing or invalid AOV setup must fail closed instead of leaving global post on.
ctx2, target2, other2, mat2, _, _, _, _ = make_context(include_mask_socket=False)
result = env["apply_painterly_post_scope"](ctx2, [target2], True)
check("missing AOV socket fails closed", not result["ok"]
      and result["mode"] == "disabled"
      and ctx2.scene.render.use_compositing is False)

ctx3, target3, _, _, _, _, _, _ = make_context()
bad_aov = ctx3.view_layer.aovs.add()
bad_aov.name = env["DA_TOONMASK_AOV"]
bad_aov.is_valid = False
result = env["apply_painterly_post_scope"](ctx3, [target3], True)
check("invalid AOV name fails closed", not result["ok"]
      and result["mode"] == "disabled"
      and ctx3.scene.render.use_compositing is False
      and ctx3.view_layer.render_pass_update_count == 1)

bad = [label for ok, label in checks if not ok]
for ok, label in checks:
    print(("PASS  " if ok else "FAIL  ") + label)
print(f"\n{len(checks) - len(bad)}/{len(checks)} PASS")
raise SystemExit(bool(bad))
