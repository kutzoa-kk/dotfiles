"""GLB を仕上げて点検し、iOS 用の USDZ・編集用の .blend・画像・記録を書く。

finish-model.sh が Blender の中で動かす。単独では動かさない。
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import bpy
from mathutils import Matrix, Vector

FPS = 30
MAX_INFLUENCES = 4
MIN_WEIGHT = 1e-4
FAILED = 10           # 理由を伝えて止めたときの終了コード（Blender 自身の異常終了と分ける）
REST_TOLERANCE = 1e-3  # 動きのファイルと本体で、骨の位置のずれを許す割合（骨組みの大きさに対して）
MIN_ROTATION = 1e-3   # 骨の向きがこれより変わらなければ、動いていないとみなす
NEUTRAL_BONE = "neutral_bone"  # Blender の GLB 書き出しが、結び付きの無い頂点のために足す骨
PREVIEW_PX = 768
DEFAULT_HEIGHT = 1.7  # キャラの高さ（m）。素材は元の大きさのまま
LIMITS = {"character": (20000, 2048), "prop": (5000, 1024)}  # 三角形の数、テクスチャの一辺
# カメラを置く向き。正面は -Y、キャラの右手は -X にある
VIEWS = {"front": (0, -1, 0), "right": (-1, 0, 0), "back": (0, 1, 0), "three-quarter": (-1, -1, 0.5)}
USD_OPTIONS = {
    "export_armatures": True, "convert_orientation": True,
    "export_global_forward_selection": "NEGATIVE_Z", "export_global_up_selection": "Y",
}

USDZ_PICTURES = ("PNG", "JPEG")


class Failure(Exception):
    """人に理由を伝えて止める失敗。"""


class Move(NamedTuple):
    action: bpy.types.Action
    start: int
    end: int


def say(text, error=False):
    os.write(4 if error else 3, f"{text}\n".encode())


class Parser(argparse.ArgumentParser):
    def error(self, message):
        say(f"失敗：{message}（--help で使い方を見られます）", error=True)
        sys.exit(2)

    def print_help(self, file=None):
        say(self.format_help())


def positive(text):
    value = float(text)
    if not (math.isfinite(value) and value > 0):
        raise ValueError(text)
    return value


def model_name(text):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ValueError(text)
    return text


def move_file(text):
    name, separator, path = text.partition("=")
    if not (separator and path):
        raise ValueError(text)
    return model_name(name), Path(path)


def parse_args():
    p = Parser(prog="finish-model.sh", allow_abbrev=False)
    p.add_argument("--in", dest="glb", required=True, type=Path, help="元の GLB")
    p.add_argument("--name", required=True, type=model_name, help="名前（英数字と - _）")
    p.add_argument("--kind", choices=sorted(LIMITS), default="character", help="キャラか素材か")
    p.add_argument("--height", type=positive, help="高さ（m）。既定はキャラ 1.7、素材は元のまま")
    p.add_argument("--move", action="append", default=[], type=move_file, metavar="名前=GLB",
                   help="別の GLB に入っている動きを足す（何度でも書ける）")
    p.add_argument("--moves", help="使う動きの名前をカンマで区切る。既定は全部")
    p.add_argument("--out-dir", type=Path, default=Path("GameModels"), help="保存先。この中に名前のフォルダを作る")
    p.add_argument("--image", help="元の絵（記録に残す）")
    p.add_argument("--engine", help="3D化に使った AI（記録に残す）")
    p.add_argument("--seed", type=int, help="乱数の種（記録に残す）")
    p.add_argument("--license", action="append", default=[], help="利用条件（記録に残す。何度でも書ける）")
    p.add_argument("--force", action="store_true", help="同じ名前のファイルを置き換える")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


def import_glb(path):
    """GLB を読み込み、増えたものだけを返す。"""
    if not path.is_file():
        raise Failure(f"ファイルがありません：{path}")
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True)
    except RuntimeError as error:
        raise Failure(f"GLB を読み込めません：{error}") from error
    return [o for o in bpy.data.objects if o not in before]


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    objects = import_glb(path)
    meshes = [o for o in objects if o.type == "MESH" and o.data.polygons]
    rigs = [o for o in objects if o.type == "ARMATURE"]
    if not meshes:
        raise Failure("形がありません（面を持つものが入っていない GLB です）")
    if len(rigs) > 1:
        raise Failure(f"骨の組が {len(rigs)} つあります。1つの GLB にキャラは1体だけにしてください")
    return meshes, rigs[0] if rigs else None


def pictures_to_png():
    """USDZ に入れられない形式（WebP など）の画像を PNG に替える。"""
    for old in [i for i in bpy.data.images if i.type == "IMAGE" and i.file_format not in USDZ_PICTURES]:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{Path(old.name).stem}.png"
            old.file_format = "PNG"
            old.save(filepath=str(path))
            new = bpy.data.images.load(str(path))
            new.pack()
        new.colorspace_settings.name = old.colorspace_settings.name
        new.alpha_mode = old.alpha_mode
        old.user_remap(new)
        bpy.data.images.remove(old)


def take_moves(rig):
    """骨組みから動きを外し、(名前, Move) の並びで返す。"""
    if not (rig and rig.animation_data):
        return []
    found = []
    for track in rig.animation_data.nla_tracks:
        action = track.strips[0].action
        action.use_fake_user = True  # 骨組みから外しても消えないようにする
        start, end = action.frame_range
        found.append((track.name, Move(action, math.floor(start), math.ceil(end))))
    rig.animation_data_clear()
    return found


def reset_pose(rig):
    """静止姿勢に戻す。USD の書き出しは1コマ目の姿勢を骨に残すので、毎回要る。"""
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix()


def same_skeleton(rig, other):
    if {b.name for b in rig.data.bones} != {b.name for b in other.data.bones}:
        return False
    size = max(rig.matrix_world.to_scale()) * max(
        (b.matrix_local.translation.length for b in rig.data.bones), default=0)
    for bone in rig.data.bones:
        twin = other.data.bones[bone.name]
        if (bone.parent and bone.parent.name) != (twin.parent and twin.parent.name):
            return False
        ours, theirs = rig.matrix_world @ bone.matrix_local, other.matrix_world @ twin.matrix_local
        turned = ours.to_quaternion().rotation_difference(theirs.to_quaternion()).angle
        moved = (ours.translation - theirs.translation).length
        if moved > size * REST_TOLERANCE or min(turned, 2 * math.pi - turned) > 0.01:
            return False
    return True


def load_move(rig, name, path):
    """別の GLB から動きだけを取り出し、残りは消す。"""
    objects = import_glb(path)
    rigs = [o for o in objects if o.type == "ARMATURE"]
    found = take_moves(rigs[0]) if len(rigs) == 1 else []
    if len(found) != 1:
        raise Failure(f"動きが {len(found)} 個入っています（1つのファイルに1個だけにしてください）：{path}")
    if not (rig and same_skeleton(rig, rigs[0])):
        raise Failure(f"骨が本体と合いません：{path}")
    bpy.data.batch_remove(objects)
    bpy.data.orphans_purge(do_recursive=True)
    return name, found[0][1]


def collect_moves(rig, files, wanted):
    """動きを名前ごとにまとめ、骨を静止姿勢に戻す。"""
    moves = {}
    for raw, move in take_moves(rig) + [load_move(rig, *f) for f in files]:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_") or "move"
        # Mac の標準のディスクは、ファイル名の大文字と小文字を区別しない
        if name.casefold() in {n.casefold() for n in moves}:
            raise Failure(f"動きが同じ名前になります：{name}")
        moves[name] = move
    if rig:
        reset_pose(rig)
    if wanted is None:
        return moves
    names = [n.strip() for n in wanted.split(",") if n.strip()]
    missing = [n for n in names if n not in moves]
    if missing:
        raise Failure(f"動きがありません：{'、'.join(missing)}（あるもの：{'、'.join(moves) or 'なし'}）")
    return {n: moves[n] for n in names}


def bounds(meshes):
    graph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in meshes:
        shape = obj.evaluated_get(graph)
        points += [shape.matrix_world @ v.co for v in shape.data.vertices]
    return tuple(Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))


def normalize(meshes, name, height):
    """高さをそろえ、足元の中心を原点に置く。骨と動きには触れず、親を1つ足して合わせる。"""
    low, high = bounds(meshes)
    size = high - low
    if size.z <= 0:
        raise Failure("高さがありません（平らな形です）")
    scale = height / size.z if height else 1.0
    foot = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    tops = [o for o in bpy.data.objects if o.parent is None]
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for obj in tops:
        obj.parent = root
    root.matrix_world = Matrix.Scale(scale, 4) @ Matrix.Translation(-foot)
    bpy.context.view_layer.update()
    return size * scale


def bone_problems(meshes, rig):
    names = {b.name for b in rig.data.bones} - {NEUTRAL_BONE}
    loose = crowded = 0
    for obj in meshes:
        bound = any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers)
        groups = {g.index for g in obj.vertex_groups if g.name in names} if bound else set()
        for vertex in obj.data.vertices:
            count = sum(g.group in groups and g.weight > MIN_WEIGHT for g in vertex.groups)
            loose += count == 0
            crowded += count > MAX_INFLUENCES
    problems = []
    if loose:
        problems.append(f"骨に結び付いていない頂点が {loose} 個あります")
    if crowded:
        problems.append(f"5本以上の骨に結び付いた頂点が {crowded} 個あります（{MAX_INFLUENCES}本まで）")
    return problems


def count_triangles(meshes):
    return sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)


def texture_size():
    return max((max(i.size) for i in bpy.data.images if i.type == "IMAGE"), default=None)


def over_limits(kind, triangles, texture):
    max_triangles, max_texture = LIMITS[kind]
    warnings = []
    if triangles > max_triangles:
        warnings.append(f"三角形が多めです：{triangles:,} 個（目安 {max_triangles:,} 個）")
    if texture and texture > max_texture:
        warnings.append(f"テクスチャが大きめです：{texture}px（目安 {max_texture}px）")
    return warnings


def render_views(folder, size):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE" if texture_size() else "MATERIAL"
    scene.render.resolution_x = scene.render.resolution_y = PREVIEW_PX
    camera = bpy.data.objects.new("preview-camera", bpy.data.cameras.new("preview-camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = size.length * 1.05
    camera.data.clip_end = size.length * 10
    middle = Vector((0, 0, size.z / 2))
    folder.mkdir()
    for name, view in VIEWS.items():
        toward = Vector(view).normalized()
        camera.location = middle + toward * size.length * 3
        camera.rotation_euler = (-toward).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(camera)


def export_usdz(path, animated):
    bpy.ops.wm.usd_export(filepath=str(path), export_animation=animated,
                          export_materials=not animated, **USD_OPTIONS)  # 動きのファイルは画面に出さない
    if not path.is_file():
        raise Failure(f"USDZ を書き出せませんでした：{path.name}")


def bones_rotate(path):
    """書き出した USDZ の中で、骨の向きが時間とともに変わるか。"""
    from pxr import Usd, UsdSkel
    stage = Usd.Stage.Open(str(path))
    for prim in stage.Traverse():
        if not prim.IsA(UsdSkel.Animation):
            continue
        rotations = UsdSkel.Animation(prim).GetRotationsAttr()
        poses = [rotations.Get(t) for t in rotations.GetTimeSamples()]
        for pose in poses[1:]:
            for a, b in zip(poses[0], pose):
                dot = a.GetReal() * b.GetReal() + sum(x * y for x, y in zip(a.GetImaginary(), b.GetImaginary()))
                if 2 * math.acos(min(1.0, abs(dot))) > MIN_ROTATION:
                    return True
    return False


def export_all(work, name, rig, moves):
    export_usdz(work / f"{name}.usdz", animated=False)
    scene = bpy.context.scene
    still = []
    for move_name, move in moves.items():
        reset_pose(rig)
        rig.animation_data_create().action = move.action
        scene.frame_start, scene.frame_end = move.start, move.end
        path = work / f"{name}-{move_name}.usdz"
        export_usdz(path, animated=True)
        if not bones_rotate(path):
            still.append(f"動きのファイルで骨が動いていません：{path.name}")
    return still


def check_exports(work, report):
    problems = []
    for path in sorted(work.glob("*.usdz")):
        result = subprocess.run(["/usr/bin/usdchecker", "--arkit", str(path)], capture_output=True, text=True)
        if result.returncode:
            detail = (result.stdout + result.stderr).strip()
            problems.append(f"Apple の形式の点検に落ちました：{path.name}\n{detail}")
    path = work / "report.json"
    path.write_text(json.dumps(report))
    result = subprocess.run([os.environ["MODEL_3D_CHECKER"], str(work), str(path)], capture_output=True, text=True)
    path.unlink()
    if result.returncode:
        problems += result.stderr.strip().splitlines() or ["RealityKit での点検が途中で止まりました"]
    return problems


def save_blend(path, rig, moves):
    """編集用。動きは NLA に戻し、画像を中に入れて1つのファイルにする。"""
    if rig and moves:
        rig.animation_data.action = None
        reset_pose(rig)
        for name, move in moves.items():
            track = rig.animation_data.nla_tracks.new()
            track.name, track.mute = name, True
            track.strips.new(name, move.start, move.action)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)


def publish(work, target):
    """保存先の隣に全部を写してから、1つずつ置き換える。写す途中で失敗しても、元のファイルは変わらない。"""
    files = [p.relative_to(work) for p in work.rglob("*") if p.is_file()]
    blocked = [str(f) for f in files if (target / f).is_dir()]
    if blocked:
        raise Failure(f"保存できません。同じ名前のフォルダがあります：{'、'.join(blocked)}（{target}）")
    staging = None
    try:
        target.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=target.parent))
        shutil.copytree(work, staging, dirs_exist_ok=True)
        for file in files:
            (target / file).parent.mkdir(exist_ok=True)
            os.replace(staging / file, target / file)
    except OSError as error:
        raise Failure(f"保存できません：{error}") from error
    finally:
        if staging:
            shutil.rmtree(staging, ignore_errors=True)


def refuse_overwrite(target, names, force):
    found = [n for n in names if (target / n).exists()]
    if found and not force:
        raise Failure(f"同じ名前のファイルがあります：{'、'.join(found)}（{target}）。置き換えるなら --force を付けてください")


def run(args, work):
    target = args.out_dir / args.name
    refuse_overwrite(target, [f"{args.name}{s}" for s in (".usdz", ".blend", ".json")] + ["preview"], args.force)
    meshes, rig = load(args.glb)
    pictures_to_png()
    moves = collect_moves(rig, args.move, args.moves)
    refuse_overwrite(target, [f"{args.name}-{m}.usdz" for m in moves], args.force)
    size = normalize(meshes, args.name, args.height or (DEFAULT_HEIGHT if args.kind == "character" else None))
    problems = bone_problems(meshes, rig) if rig else []
    triangles, texture = count_triangles(meshes), texture_size()
    warnings = over_limits(args.kind, triangles, texture)
    bones = [b.name for b in rig.data.bones] if rig else []
    if not problems:
        render_views(work / "preview", size)
        problems += export_all(work, args.name, rig, moves)
        problems += check_exports(work, {
            "name": args.name, "height": size.z, "bones": bones,
            "moves": {n: (m.end - m.start) / FPS for n, m in moves.items()}})
    if problems:
        raise Failure("\n失敗：".join(problems))
    save_blend(work / f"{args.name}.blend", rig, moves)
    old = [p.name for p in target.glob(f"{args.name}-*.usdz") if not (work / p.name).exists()]
    if old:
        warnings.append(f"前に作った動きが残っています。骨が合わないことがあります：{'、'.join(sorted(old))}")
    (work / f"{args.name}.json").write_text(json.dumps({
        "source": {"image": args.image, "glb": str(args.glb), "moves": {n: str(f) for n, f in args.move if n in moves}}, "engine": args.engine, "seed": args.seed,
        "triangles": triangles, "texture_px": texture, "bones": len(bones), "moves": sorted(moves),
        "size_m": [round(v, 4) for v in (size.x, size.z, size.y)],  # iOS と同じ、幅・高さ・奥行き
        "licenses": args.license, "warnings": warnings,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=2) + "\n")
    publish(work, target)
    say(f"合格：{target}（三角形 {triangles:,}、骨 {len(bones)}、動き {'・'.join(sorted(moves)) or 'なし'}、高さ {size.z:.2f}m）")
    for warning in warnings:
        say(f"注意：{warning}")


def main():
    args = parse_args()
    try:
        run(args, Path(os.environ["MODEL_3D_WORK"]))
    except Failure as error:
        say(f"失敗：{error}", error=True)
        sys.exit(FAILED)


main()
