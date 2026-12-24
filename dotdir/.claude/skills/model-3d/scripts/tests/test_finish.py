# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest", "pytest-xdist"]
# ///
"""finish-model.sh のテスト。実行：uv run tests/test_finish.py"""
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")


def make_fixture(folder, file="in.glb", **options):
    path = folder / file
    subprocess.run(
        [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1",
         "-P", str(SCRIPTS / "tests/make_fixture.py"), "--", str(path), json.dumps(options)],
        check=True, capture_output=True)
    return path


def finish(folder, glb, *extra, name="hero"):
    return subprocess.run(
        [str(SCRIPTS / "finish-model.sh"), "--in", str(glb), "--name", name,
         "--out-dir", str(folder / "out"), *extra], capture_output=True, text=True)


def files(folder, name="hero"):
    base = folder / "out" / name
    return sorted(str(p.relative_to(base)) for p in base.rglob("*") if p.is_file())


def record(folder, name="hero"):
    return json.loads((folder / "out" / name / f"{name}.json").read_text())


def test_character_keeps_bones_and_each_move(tmp_path):
    glb = make_fixture(tmp_path, moves={"walk": 1.0, "jump": 0.5})
    result = finish(tmp_path, glb, "--height", "1.7", "--license", "MIT", "--seed", "7")
    assert result.returncode == 0, result.stderr
    assert files(tmp_path) == [
        "hero-jump.usdz", "hero-walk.usdz", "hero.blend", "hero.json", "hero.usdz",
        "preview/back.png", "preview/front.png", "preview/right.png", "preview/three-quarter.png"]
    got = record(tmp_path)
    assert (got["bones"], got["moves"], got["seed"]) == (6, ["jump", "walk"], 7)
    assert got["size_m"][1] == pytest.approx(1.7, rel=0.01)
    assert got["licenses"] == ["MIT"] and got["warnings"] == []
    assert got["engine"] is None


def test_webp_becomes_png_and_only_in_the_body(tmp_path):
    glb = make_fixture(tmp_path, moves={"walk": 0.5}, webp=True)
    assert b"image/webp" in glb.read_bytes()
    result = finish(tmp_path, glb)
    assert result.returncode == 0, result.stderr
    def pictures(name):
        with zipfile.ZipFile(tmp_path / "out/hero" / name) as file:
            return [Path(n).suffix for n in file.namelist() if n.startswith("textures/")]
    assert pictures("hero.usdz") == [".png"]
    assert pictures("hero-walk.usdz") == []  # 動きのファイルは画面に出さないので、画像は要らない


def test_selected_moves_only(tmp_path):
    glb = make_fixture(tmp_path, moves={"walk": 0.5, "jump": 0.5})
    assert finish(tmp_path, glb, "--moves", "walk").returncode == 0
    assert record(tmp_path)["moves"] == ["walk"]


def test_pose_does_not_leak_into_the_next_move(tmp_path):
    glb = make_fixture(tmp_path, moves={"a": 0.5, "b": 0.5}, move_bones={"a": 2, "b": 4})
    assert finish(tmp_path, glb).returncode == 0
    for move in ("a", "b"):
        assert finish(tmp_path, glb, "--moves", move, name=f"only-{move}").returncode == 0
        together, alone = (subprocess.run(["usdcat", str(tmp_path / "out" / n / f"{n}-{move}.usdz")],
                                          check=True, capture_output=True, text=True).stdout
                           for n in ("hero", f"only-{move}"))
        assert together.replace("hero", "X") == alone.replace(f"only_{move}", "X").replace(f"only-{move}", "X")


def test_moves_from_separate_files(tmp_path):
    body = make_fixture(tmp_path)
    walk = make_fixture(tmp_path, "w.glb", moves={"clip": 1.0})
    jump = make_fixture(tmp_path, "j.glb", moves={"clip": 0.5})
    result = finish(tmp_path, body, "--move", f"walk={walk}", "--move", f"jump={jump}")
    assert result.returncode == 0, result.stderr
    got = record(tmp_path)
    assert got["moves"] == ["jump", "walk"] and got["bones"] == 6
    assert got["triangles"] == 588  # 動きのファイルの体は数えない


@pytest.mark.parametrize("options, message", [
    ({"moves": {"clip": 0.5}, "bone_scale": 0.8}, "骨が本体と合いません"),
    ({"skin": False}, "動きが 0 個"),
    ({"moves": {"a": 0.5, "b": 0.5}}, "動きが 2 個"),
])
def test_bad_move_file_fails(tmp_path, options, message):
    body = make_fixture(tmp_path)
    other = make_fixture(tmp_path, "m.glb", **options)
    result = finish(tmp_path, body, "--move", f"walk={other}")
    assert result.returncode != 0 and message in result.stderr
    assert not (tmp_path / "out/hero").exists()


def test_blender_crash_is_reported(tmp_path):
    result = subprocess.run([str(SCRIPTS / "finish-model.sh"), "--in", "x.glb", "--name", "x"],
                            capture_output=True, text=True, env={**os.environ, "BLENDER": "/usr/bin/false"})
    assert result.returncode == 1 and "途中で止まりました" in result.stderr


def test_failed_save_leaves_old_files(tmp_path):
    glb = make_fixture(tmp_path, skin=False)
    folder = tmp_path / "out/hero"
    folder.mkdir(parents=True)
    (folder / "hero.json").write_text("mine")
    (folder / "hero.usdz").mkdir()  # 置き換えられない相手
    result = finish(tmp_path, glb, "--force")
    assert result.returncode == 1 and "保存できません" in result.stderr
    assert (folder / "hero.json").read_text() == "mine" and files(tmp_path) == ["hero.json"]
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["hero"]


def test_unknown_move_fails(tmp_path):
    glb = make_fixture(tmp_path, moves={"walk": 0.5})
    result = finish(tmp_path, glb, "--moves", "walk,fly")
    assert result.returncode != 0 and "fly" in result.stderr


def test_prop_without_bones(tmp_path):
    glb = make_fixture(tmp_path, skin=False)
    result = finish(tmp_path, glb, "--kind", "prop", "--height", "0.5")
    assert result.returncode == 0, result.stderr
    assert record(tmp_path)["bones"] == 0 and record(tmp_path)["moves"] == []


@pytest.mark.parametrize("options, message", [
    ({"loose": True}, "骨に結び付いていない頂点"),
    ({"influences": 5}, "5本以上の骨"),
    ({"empty": True}, "形がありません"),
    ({"moves": {"walk fast": 0.5, "walk_fast": 0.5}}, "同じ名前"),
    ({"moves": {"Walk": 0.5, "walk": 0.5}}, "同じ名前"),
])
def test_bad_model_fails_and_writes_nothing(tmp_path, options, message):
    result = finish(tmp_path, make_fixture(tmp_path, **options))
    assert result.returncode != 0 and message in result.stderr
    assert not (tmp_path / "out").exists() or files(tmp_path) == []


def test_too_many_triangles_is_a_warning(tmp_path):
    glb = make_fixture(tmp_path, skin=False, cuts=30)
    result = finish(tmp_path, glb, "--kind", "prop")
    assert result.returncode == 0, result.stderr
    assert "注意" in result.stdout and "三角形" in record(tmp_path)["warnings"][0]


def test_existing_file_stops_unless_forced(tmp_path):
    glb = make_fixture(tmp_path, skin=False)
    target = tmp_path / "out/hero/hero.json"
    target.parent.mkdir(parents=True)
    target.write_text("mine")
    result = finish(tmp_path, glb)
    assert result.returncode != 0 and "--force" in result.stderr
    assert files(tmp_path) == ["hero.json"] and target.read_text() == "mine"
    assert finish(tmp_path, glb, "--force").returncode == 0
    assert record(tmp_path)["triangles"] > 0


@pytest.mark.parametrize("extra, message", [
    (["--height", "0"], "--height"), (["--kind", "robot"], "--kind"), (["--wat"], "--wat")])
def test_bad_arguments(tmp_path, extra, message):
    result = finish(tmp_path, tmp_path / "none.glb", *extra)
    assert result.returncode == 2 and message in result.stderr


def test_checker_rejects_wrong_size_and_bones(tmp_path):
    glb = make_fixture(tmp_path, moves={"walk": 0.5})
    assert finish(tmp_path, glb).returncode == 0
    folder = tmp_path / "out/hero"
    report = {"name": "hero", "height": 9.0, "bones": ["other"], "moves": {"walk": 3.0}}
    (tmp_path / "report.json").write_text(json.dumps(report))
    result = subprocess.run([str(SCRIPTS / "finish-model.sh"), "--check-only", str(folder),
                             str(tmp_path / "report.json")], capture_output=True, text=True)
    assert result.returncode != 0
    for word in ("高さ", "骨", "長さ"):
        assert word in result.stderr


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-n", "6", *sys.argv[1:]]))
