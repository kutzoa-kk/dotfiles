"""試験用の小さな GLB を Blender で作る。

実行：Blender -b --factory-startup -P make_fixture.py -- 出力.glb '{"moves": {"walk": 1.0}}'
"""
import json
import struct
import sys

import bpy

FPS = 24
DEFAULTS = {
    "skin": True,         # 骨を入れるか
    "moves": {},          # 動きの名前と秒数
    "move_bones": {},     # 動きの名前と、動かす骨の番号（既定はいちばん上）
    "bone_scale": 1.0,    # 骨の長さ。体つきの違うキャラを作る
    "webp": False,        # WebP の画像を貼る
    "loose": False,       # 骨に結び付かない頂点を混ぜる
    "influences": 1,      # 全部の頂点に結び付ける骨の数
    "cuts": 6,            # 面の細かさ
    "empty": False,       # 形の無いファイルにする
    "offset": [3, 2, 1],  # 原点からずらす量
}
BONES = 6


def add_picture(material):
    image = bpy.data.images.new("skin", 64, 64)
    image.generated_type = "COLOR_GRID"
    nodes = material.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    material.node_tree.links.new(texture.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])


def add_body(cuts, webp):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    body = bpy.context.object
    body.scale = (0.4, 0.4, 2)
    bpy.ops.object.transform_apply(location=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=cuts)
    bpy.ops.object.mode_set(mode="OBJECT")
    material = bpy.data.materials.new("body")
    material.use_nodes = True
    if webp:
        add_picture(material)
    body.data.materials.append(material)
    return body


def add_bones(length):
    bpy.ops.object.armature_add(location=(0, 0, 0))
    rig = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    parent = bones[0]
    parent.name = "bone0"
    parent.tail = (0, 0, 2 * length / BONES)
    for i in range(1, BONES):
        bone = bones.new(f"bone{i}")
        bone.head, bone.tail = (0, 0, 2 * length * i / BONES), (0, 0, 2 * length * (i + 1) / BONES)
        bone.parent = parent
        parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bind(body, rig, influences, loose):
    everything = [v.index for v in body.data.vertices]
    bound = everything[:-3] if loose else everything
    # 上のほうの骨に結び付け、骨が回れば形が変わるようにする
    for i in range(influences):
        group = body.vertex_groups.new(name=f"bone{BONES - 1 - i}")
        group.add(bound, 1 / influences, "REPLACE")
    body.parent = rig
    body.modifiers.new("rig", "ARMATURE").object = rig


def add_move(rig, name, seconds, index):
    rig.animation_data_create()
    action = bpy.data.actions.new(name)
    rig.animation_data.action = action
    bone = rig.pose.bones[f"bone{index}"]
    bone.rotation_mode = "XYZ"
    end = round(seconds * FPS)
    for frame, angle in ((0, 0.3), (end / 2, 0.8), (end, 0.3)):
        bone.rotation_euler = (angle, 0, 0)
        bone.keyframe_insert("rotation_euler", frame=frame)
    rig.animation_data.action = None
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, action)


def keep_only_moving_bones(path, move_bones):
    """Blender は動かない骨にもキーを付けて書き出すので、動かす骨の回転だけを残す。"""
    with open(path, "rb") as file:
        data = file.read()
    size = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20:20 + size])
    for animation in gltf["animations"]:
        bone = f"bone{move_bones[animation['name']]}"
        animation["channels"] = [
            c for c in animation["channels"]
            if c["target"]["path"] == "rotation" and gltf["nodes"][c["target"]["node"]]["name"] == bone]
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + data[20 + size:]
    with open(path, "wb") as file:
        file.write(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def main():
    path, options = sys.argv[-2], {**DEFAULTS, **json.loads(sys.argv[-1])}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    if options["empty"]:
        bpy.ops.object.empty_add()
    else:
        root = body = add_body(options["cuts"], options["webp"])
        if options["skin"]:
            root = add_bones(options["bone_scale"])
            bind(body, root, options["influences"], options["loose"])
            for name, seconds in options["moves"].items():
                add_move(root, name, seconds, options["move_bones"].get(name, BONES - 1))
        root.location = options["offset"]
    bpy.ops.export_scene.gltf(
        filepath=path, export_animation_mode="NLA_TRACKS", export_all_influences=True,
        export_image_format="WEBP" if options["webp"] else "AUTO")
    if options["move_bones"]:
        keep_only_moving_bones(path, options["move_bones"])


main()
