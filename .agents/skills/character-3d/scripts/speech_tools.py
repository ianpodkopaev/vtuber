"""Map timed facial poses to existing Blender controls. No audio service required."""
from array import array
from math import ceil, exp, isfinite, sqrt
from os import PathLike, fspath
import sys
import wave


def wav_opening(source, fps, *, floor=.012, loud=.18):
    """Draft only. Return (seconds, pose) samples from a mono PCM16 voice stem."""
    if not (isfinite(fps) and fps > 0 and 0 <= floor < loud <= 1):
        raise ValueError("检查帧率、静音门限和响度上限")
    if isinstance(source, PathLike):
        source = fspath(source)
    with wave.open(source, "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("试口型需要单声道 PCM16 WAV 干声")
        rate, size = wav.getframerate(), wav.getnframes()
        count = ceil(size * fps / rate)
        if count < 2 or fps > rate:
            raise ValueError("录音应至少覆盖两个画面采样点，帧率不能超过采样率")
        poses, level, offset = [], 0., 0
        for i in range(count):
            # Absolute boundaries avoid accumulating error at fractional frame rates.
            end = min(size, int((i + 1) * rate / fps))
            samples = array("h", wav.readframes(end - offset))
            if not samples or len(samples) != end - offset:
                raise ValueError("WAV 数据长度与文件头不一致")
            offset = end
            if sys.byteorder != "little":
                samples.byteswap()
            rms = sqrt(sum(x * x for x in samples) / len(samples)) / 32768
            target = min(1., max(0., (rms - floor) / (loud - floor)))
            tau = .025 if target > level else .040
            level = target + (level - target) * exp(-1 / (fps * tau))
            if level < .01:
                level = 0.
            poses.append((i / fps, {"open": level}))
        return poses


def face_track(owner, name, controls, poses, *, fps, start=1):
    """One separate NLA track per call. Each pose uses only the mapped controls."""
    from action_tools import clip

    if not controls or not isfinite(fps) or fps <= 0 or not isinstance(start, int):
        raise ValueError("请提供面部控制、有效帧率和整数起始帧")
    ad = owner.animation_data
    if ad and any(t.name == name for t in ad.nla_tracks):
        raise ValueError(f"已有同名轨道 {name}，请从未叠加该轨的版本制作")
    channels = {}
    for path, neutral, peak in controls.values():
        if not isinstance(owner.path_resolve(path), float):
            raise ValueError(f"{path} 需要浮点标量控制")
        if (path, -1) in channels or not all(map(isfinite, (neutral, peak))) or neutral == peak:
            raise ValueError(f"重复路径或无效范围 {path}")
        if ad and any(d.data_path == path for d in ad.drivers):
            raise ValueError(f"{path} 已有驱动，请映射到上游控制")
        channels[path, -1] = []
    previous = None
    for seconds, pose in poses:
        frame = seconds * fps
        if not isfinite(frame) or (previous is None and frame != 0) or (previous is not None and frame <= previous):
            raise ValueError("从 0 秒开始，按时间递增提供口型")
        if set(pose).difference(controls):
            raise ValueError(f"有未映射的控制 {set(pose).difference(controls)}")
        for key, (path, neutral, peak) in controls.items():
            strength = pose.get(key, 0.)
            if not 0 <= strength <= 1:
                raise ValueError(f"{key} 的强度应在 0 到 1 之间")
            channels[path, -1].append((frame, neutral + strength * (peak - neutral)))
        previous = frame
    if previous is None or previous < 1:
        raise ValueError("动作至少跨一帧")
    return clip(owner, name, channels, start=start, interpolation="LINEAR")
