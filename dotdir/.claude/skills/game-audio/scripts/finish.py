# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "soundfile", "pyloudnorm"]
# ///
"""生成した WAV を点検し、iOS ゲーム用の CAF・編集用の WAV・記録の JSON にする。"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pyloudnorm
import soundfile as sf

SILENCE_DB = -50.0
CLIP_LEVEL = 0.999
CLIP_RATIO = 0.001  # この割合を超えて振り切れていたら音割れとみなす
MIN_LENGTH_RATIO = 0.8
PEAK_CEILING_DB = -1.0
QUIET_EDGE_DB = 6.0
TRIM_MARGIN_SECONDS = 0.01
AAC_BITRATE = "192000"
BEATS_PER_BAR = 4
PHRASE_BARS = 4        # 曲の区切りに合わせ、4小節の倍数でループさせる
TEMPO_TOLERANCE = 0.03  # 頼んだテンポから、この割合までのずれを探す
MIN_BEAT_CORRELATION = 0.3
MIN_ONSET_POWER = 10.0  # 一定の音は 0.4、実際の曲は 280 以上だった（2026-12-23 に4曲で実測）
FRAME = 1024
HOP = 128


class Loop(NamedTuple):
    period: int     # ループの長さ（サンプル数）
    bars: int
    bpm: float
    measured: bool  # 音から実測できたか。できなければ頼んだテンポのまま


def to_db(value):
    return 20 * np.log10(max(float(value), 1e-9))


def from_db(db):
    return 10 ** (db / 20)


def check(x, sr, expect_seconds):
    """失敗の理由を返す。空なら合格。"""
    if len(x) == 0 or to_db(np.abs(x).max()) < SILENCE_DB:
        return ["無音です"]
    problems = []
    if (np.abs(x) >= CLIP_LEVEL).mean() > CLIP_RATIO:
        problems.append("音割れしています")
    if expect_seconds and len(x) / sr < expect_seconds * MIN_LENGTH_RATIO:
        problems.append(f"長さが足りません（{len(x) / sr:.1f}秒／指定 {expect_seconds:g}秒）")
    return problems


def trim_silence(x, sr, threshold_db=SILENCE_DB):
    loud = np.flatnonzero(np.abs(x).max(axis=1) > from_db(threshold_db))
    margin = int(TRIM_MARGIN_SECONDS * sr)
    return x[max(loud[0] - margin, 0):loud[-1] + 1 + margin]


def onset_envelope(x):
    """音の鳴り始めの強さを、短い区間ごとに並べたもの。"""
    mono = x.mean(axis=1)
    frames = np.lib.stride_tricks.sliding_window_view(mono, FRAME)[::HOP]
    spectrum = np.log1p(100 * np.abs(np.fft.rfft(frames * np.hanning(FRAME), axis=1)))
    flux = np.maximum(np.diff(spectrum, axis=0), 0).sum(axis=1)
    return flux - flux.mean()


def measure_bar(x, sr, bpm):
    """小節の長さ（秒）を音から測る。拍がはっきりしなければ None。

    1小節のずれから始め、2倍ずつ離れた位置で測り直して精度を上げる。
    """
    env = onset_envelope(x)
    power = float((env ** 2).mean())
    if power < MIN_ONSET_POWER:
        return None
    bar = 60 / bpm * BEATS_PER_BAR * sr / HOP
    slack = bar * TEMPO_TOLERANCE
    bars = 1
    while bar * bars + slack < len(env) / 2:
        lags = np.arange(int(bar * bars - slack), int(bar * bars + slack) + 2)
        scores = [float((env[:-lag] * env[lag:]).mean()) / power for lag in lags]
        best = int(np.argmax(scores))
        if scores[best] < MIN_BEAT_CORRELATION:
            return None if bars == 1 else bar * HOP / sr
        bar = lags[best] / bars
        slack = 4.0  # 前の段の誤差（1区間）が2倍になっても収まる幅
        bars *= 2
    return bar * HOP / sr if bars > 1 else None


def find_loop(x, sr, bpm, crossfade):
    bar = measure_bar(x, sr, bpm)
    measured = bar is not None
    bar = bar if measured else 60 / bpm * BEATS_PER_BAR
    usable = len(x) / sr - crossfade
    bars = int(usable / bar / PHRASE_BARS) * PHRASE_BARS
    if bars == 0:
        raise ValueError(f"曲が短すぎてループにできません（{len(x) / sr:.1f}秒。{PHRASE_BARS}小節と重ねる{crossfade:g}秒が必要）")
    return Loop(round(bars * bar * sr), bars, 60 * BEATS_PER_BAR / bar, measured)


def make_loop(x, sr, crossfade, period):
    """period の先に続く音を先頭に重ねる。書き出しの最後の次に、元の曲で続いていた音が来る。"""
    n = int(crossfade * sr)
    angle = np.linspace(0, np.pi / 2, n, endpoint=False)[:, None]
    head = x[:n] * np.sin(angle) + x[period:period + n] * np.cos(angle)
    return np.vstack([head, x[n:period]])


def quiet_edges(x, sr, seconds):
    """全体より目立って静かな端を返す。"""
    n = int(seconds * sr)
    level = lambda part: to_db(np.sqrt((part ** 2).mean()))  # noqa: E731
    edges = {"始まり": x[:n], "終わり": x[-n:]}
    return [name for name, part in edges.items() if level(x) - level(part) > QUIET_EDGE_DB]


def loudness(x, sr):
    """短い音は測れないため None を返す。"""
    meter = pyloudnorm.Meter(sr)
    if len(x) <= meter.block_size * sr:
        return None
    value = meter.integrated_loudness(x)
    return float(value) if np.isfinite(value) else None


def normalize_sfx(x, peak_db):
    return x * (from_db(peak_db) / np.abs(x).max())


def normalize_bgm(x, sr, lufs):
    """目標の音量に合わせる。音割れする場合は、ピークが上限に収まる音量で止める。"""
    current = loudness(x, sr)
    if current is None:
        return normalize_sfx(x, PEAK_CEILING_DB)
    y = x * from_db(lufs - current)
    return y if to_db(np.abs(y).max()) <= PEAK_CEILING_DB else normalize_sfx(y, PEAK_CEILING_DB)


def export(x, sr, meta, targets):
    """途中で失敗しても半端なファイルを残さないよう、作り終えてから移す。"""
    out_dir = targets["wav"].parent
    out_dir.mkdir(parents=True, exist_ok=True)
    codec = ["-d", "aac", "-b", AAC_BITRATE] if meta["kind"] == "bgm" else ["-d", "LEI16"]
    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".game-audio-") as tmp:
        made = {ext: Path(tmp) / path.name for ext, path in targets.items()}
        sf.write(made["wav"], x, sr, subtype="PCM_16")
        # モノラルの AAC は 192kbps を受け付けないため、ビットレートを変換器に任せる。
        if meta["kind"] == "bgm" and x.shape[1] == 1:
            codec = ["-d", "aac"]
        subprocess.run(["afconvert", "-f", "caff", *codec, made["wav"], made["caf"]],
                       check=True, capture_output=True, text=True)
        made["json"].write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for ext, path in targets.items():
            made[ext].replace(path)


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kind", choices=["bgm", "sfx"], required=True)
    p.add_argument("--in", dest="source", type=Path, required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--bpm", type=float, default=0.0, help="BGM のテンポ。ループに必要")
    p.add_argument("--no-loop", action="store_true", help="BGM をループ用に加工しない（勝利の曲など）")
    p.add_argument("--crossfade", type=float, default=2.0, help="ループで重ねる秒数")
    p.add_argument("--lufs", type=float, default=-16.0, help="BGM の音量")
    p.add_argument("--peak", type=float, default=-1.0, help="効果音のピーク（dB）")
    p.add_argument("--expect-seconds", type=float, default=0.0)
    p.add_argument("--force", action="store_true", help="同じ名前のファイルを置き換える")
    return p.parse_args(argv)


def finish(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        raise ValueError(f"名前に使えるのは英数字と - _ だけです：{args.name}")
    targets = {ext: args.out_dir / f"{args.name}.{ext}" for ext in ("wav", "caf", "json")}
    existing = [str(p) for p in targets.values() if p.exists()]
    if existing and not args.force:
        raise ValueError(f"同じ名前のファイルがあります：{', '.join(existing)}")

    x, sr = sf.read(args.source, always_2d=True)
    problems = check(x, sr, args.expect_seconds)
    if problems:
        raise ValueError("、".join(problems))

    warnings = []
    x = trim_silence(x, sr)
    loop = args.kind == "bgm" and not args.no_loop
    found = None
    if loop:
        if args.bpm <= 0:
            raise ValueError("ループにするには --bpm が必要です")
        found = find_loop(x, sr, args.bpm, args.crossfade)
        if not found.measured:
            warnings.append("拍を測れなかったため、頼んだテンポのままループにしました。つなぎ目の拍を聴いて確かめてください")
        x = x[:found.period + int(args.crossfade * sr)]
        for edge in quiet_edges(x, sr, args.crossfade):
            warnings.append(f"{edge}が静かな曲です。ループのつなぎ目で音量が変わって聞こえるかもしれません")
        x = make_loop(x, sr, args.crossfade, found.period)
    x = normalize_bgm(x, sr, args.lufs) if args.kind == "bgm" else normalize_sfx(x, args.peak)

    lufs = loudness(x, sr)
    meta = {
        "kind": args.kind, "prompt": args.prompt, "seed": args.seed, "model": args.model,
        "seconds": round(len(x) / sr, 3), "loop": loop,
        "bars": found.bars if found else None, "bpm": round(found.bpm, 2) if found else (args.bpm or None),
        "lufs": None if lufs is None else round(lufs, 1),
        "peak_db": round(to_db(np.abs(x).max()), 1),
        "warnings": warnings, "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    export(x, sr, meta, targets)
    return targets["caf"], meta


def main(argv=None):
    args = parse_args(argv)
    try:
        path, meta = finish(args)
    except (ValueError, OSError, sf.SoundFileError) as error:
        print(f"失敗（{args.name}）：{error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"失敗（{args.name}）：CAF に変換できません：{error.stderr}", file=sys.stderr)
        return 1
    for warning in meta["warnings"]:
        print(f"注意（{args.name}）：{warning}", file=sys.stderr)
    print(f"{path}  {meta['seconds']}秒  ピーク {meta['peak_db']}dB  音量 {meta['lufs']} LUFS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
