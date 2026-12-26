# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "soundfile", "pyloudnorm", "pytest"]
# ///
"""finish.py のテスト。実行：uv run tests/test_finish.py"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pyloudnorm
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finish  # noqa: E402

SR = 44100


def tone(seconds, amp=0.3, freq=220.0, channels=2):
    t = np.arange(int(seconds * SR)) / SR
    return np.repeat((amp * np.sin(2 * np.pi * freq * t))[:, None], channels, axis=1)


def clicks(seconds, bpm, lead=0.0):
    """拍ごとに打つ音。小節の頭だけ強い。"""
    x = tone(seconds, amp=0.05)
    rng = np.random.default_rng(0)
    hit = rng.standard_normal(2000) * np.exp(-np.arange(2000) / 300)
    for i in range(int(seconds * bpm / 60) + 1):
        at = int((lead + i * 60 / bpm) * SR)
        if at + len(hit) < len(x):
            x[at:at + len(hit)] += (hit * (0.25 if i % 4 == 0 else 0.1))[:, None]
    return x


def run_cli(tmp_path, audio, *extra, kind="bgm", name="cave"):
    src = tmp_path / "in.wav"
    sf.write(src, audio, SR)
    argv = ["--kind", kind, "--in", str(src), "--name", name, "--out-dir", str(tmp_path / "out"),
            "--prompt", "p", "--seed", "1", "--model", "m", "--bpm", "120", *extra]
    return finish.main(argv)


def test_check_accepts_normal_audio():
    assert finish.check(tone(3), SR, 3) == []


@pytest.mark.parametrize("audio,word", [
    (np.zeros((SR, 2)), "無音"),
    (np.clip(tone(2, amp=5.0), -1, 1), "音割れ"),
    (tone(1), "長さ"),
])
def test_check_reports_problem(audio, word):
    assert any(word in p for p in finish.check(audio, SR, 2))


def test_loop_has_no_jump_at_seam():
    x = tone(6, freq=217.3)
    period = 4 * SR + 123
    y = finish.make_loop(x, SR, 1.0, period)
    assert len(y) == period
    assert np.abs(y[0] - y[-1]).max() <= np.abs(np.diff(x, axis=0)).max() * 1.01


def test_loop_follows_real_tempo_not_requested_tempo():
    # 90 BPM と頼んでも、実際の音が 90.7 BPM のことがある。
    loop = finish.find_loop(clicks(40, 90.7), SR, 90, 2.0)
    assert loop.bars == 12
    assert loop.measured
    assert loop.period / SR == pytest.approx(12 * 240 / 90.7, abs=0.015)


def test_loop_uses_requested_tempo_when_beat_is_unclear():
    loop = finish.find_loop(tone(30), SR, 120, 2.0)
    assert not loop.measured
    assert loop.period / SR == pytest.approx(loop.bars * 2.0, abs=0.001)


def test_loop_rejects_too_short_audio():
    with pytest.raises(ValueError):
        finish.find_loop(tone(9), SR, 120, 2.0)


def test_trim_removes_outer_silence():
    pad = np.zeros((SR, 2))
    y = finish.trim_silence(np.vstack([pad, tone(1), pad]), SR)
    assert 1.0 <= len(y) / SR <= 1.1


def test_normalize_levels():
    y = finish.normalize_bgm(tone(5, amp=0.05), SR, -16)
    assert pyloudnorm.Meter(SR).integrated_loudness(y) == pytest.approx(-16, abs=0.2)
    assert 20 * np.log10(np.abs(finish.normalize_sfx(tone(1), -1)).max()) == pytest.approx(-1, abs=0.01)


def test_quiet_start_and_end_are_detected():
    x = tone(20)
    ramp = np.minimum(np.linspace(0, 5, len(x)), 1)[:, None]
    assert finish.quiet_edges(x, SR, 2) == []
    assert finish.quiet_edges(x * ramp, SR, 2) == ["始まり"]
    assert finish.quiet_edges(x * ramp[::-1], SR, 2) == ["終わり"]


@pytest.mark.parametrize("kind,channels", [("bgm", 2), ("sfx", 2), ("bgm", 1), ("sfx", 1)])
def test_caf_round_trip_keeps_length(tmp_path, kind, channels):
    assert run_cli(tmp_path, clicks(12, 120)[:, :channels], kind=kind) == 0
    out = tmp_path / "out"
    back = tmp_path / "back.wav"
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16", out / "cave.caf", back], check=True)
    assert sf.info(back).frames == sf.info(out / "cave.wav").frames
    decoded, _ = sf.read(back, always_2d=True)
    if kind == "bgm":  # アプリに入る CAF でも、継ぎ目で波形が飛ばない
        assert np.abs(decoded[0] - decoded[-1]).max() <= np.abs(np.diff(decoded, axis=0)).max()
    meta = json.loads((out / "cave.json").read_text())
    assert set(meta) >= {"kind", "prompt", "seed", "model", "seconds", "loop", "lufs", "peak_db", "created_at"}
    assert meta["loop"] is (kind == "bgm")


def test_existing_file_is_not_overwritten(tmp_path):
    assert run_cli(tmp_path, tone(12)) == 0
    before = (tmp_path / "out/cave.wav").read_bytes()
    assert run_cli(tmp_path, tone(14)) == 1
    assert (tmp_path / "out/cave.wav").read_bytes() == before
    assert run_cli(tmp_path, tone(14), "--force") == 0


def test_failed_check_writes_nothing(tmp_path):
    assert run_cli(tmp_path, np.zeros((SR * 6, 2))) == 1
    assert not list((tmp_path / "out").glob("*")) if (tmp_path / "out").exists() else True


def test_looped_bgm_needs_bpm(tmp_path):
    assert run_cli(tmp_path, tone(12), "--bpm", "0") == 1
    assert run_cli(tmp_path, tone(12), "--bpm", "0", "--no-loop") == 0


def test_name_cannot_escape_out_dir(tmp_path):
    assert run_cli(tmp_path, tone(12), name="../evil") == 1


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
