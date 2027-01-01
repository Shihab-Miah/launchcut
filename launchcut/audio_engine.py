"""Procedural 48 kHz stereo launch score & standalone WAV SFX engine (NumPy + SciPy + FFmpeg).

Zero copyrighted samples. Zero paid Audio AI APIs. Broadcast loudness mastered (-16 LUFS, -1.5 dBTP).
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
SFX_KINDS = ("sub-drop", "tick", "thud", "riser", "chime", "switch", "whoosh")


def _lp(sig: np.ndarray, hz: float, order: int = 3) -> np.ndarray:
    nyq = 0.5 * SR
    sos = butter(order, min(max(hz / nyq, 0.0005), 0.99), btype="low", output="sos")
    return sosfilt(sos, sig, axis=0)


def _hp(sig: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    nyq = 0.5 * SR
    sos = butter(order, min(max(hz / nyq, 0.0005), 0.99), btype="high", output="sos")
    return sosfilt(sos, sig, axis=0)


def _bp(sig: np.ndarray, lo: float, hi: float, order: int = 2) -> np.ndarray:
    nyq = 0.5 * SR
    lo_n = min(max(lo / nyq, 0.0005), 0.95)
    hi_n = min(max(hi / nyq, lo_n + 0.001), 0.99)
    sos = butter(order, [lo_n, hi_n], btype="band", output="sos")
    return sosfilt(sos, sig, axis=0)


def _place(buf: np.ndarray, clip: np.ndarray, t_s: float, gain: float = 1.0, pan: float = 0.0) -> None:
    i0 = int(round(t_s * SR))
    if i0 >= buf.shape[0] or i0 + clip.shape[0] <= 0:
        return
    if clip.ndim == 1:
        ang = (pan + 1.0) * (np.pi / 4.0)
        st = np.column_stack([clip * np.cos(ang) * gain, clip * np.sin(ang) * gain])
    else:
        st = clip * gain
    s0 = max(0, -i0)
    d0 = max(0, i0)
    n = min(buf.shape[0] - d0, st.shape[0] - s0)
    if n > 0:
        buf[d0 : d0 + n] += st[s0 : s0 + n]


def make_sub_drop(dur: float = 1.35, f0: float = 114.0, f1: float = 35.0) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    phase = 2 * np.pi * (f1 * t + (f0 - f1) * (1.0 - np.exp(-t * 5.2)) / 5.2)
    env = np.minimum(1.0, t / 0.008) * np.exp(-t * 2.5)
    return np.sin(phase) * env + 0.14 * np.sin(2 * phase) * np.exp(-t * 6.0)


def make_tick(freq: float = 1620.0, dur: float = 0.045, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    snap = _bp(rng.standard_normal(t.size), freq * 0.65, freq * 2.1) * np.exp(-t * 190.0) * 0.85
    body = np.sin(2 * np.pi * freq * t) * np.exp(-t * 140.0) * 0.45
    return (body + snap) * np.minimum(1.0, t / 0.0012)


def make_thud(dur: float = 0.24, freq: float = 96.0) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = freq * (0.48 + 0.52 * np.exp(-t * 16.0))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1.0, t / 0.003) * np.exp(-t * 14.0)


def make_switch(pitch: float = 1.0, seed: int = 19) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.09
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    click = _bp(rng.standard_normal(t.size), 900 * pitch, 4200 * pitch) * np.exp(-t * 120.0)
    thump = np.sin(2 * np.pi * (165 * pitch) * t * np.exp(-t * 18.0)) * np.exp(-t * 55.0)
    return (click * 0.65 + thump * 0.8) * np.minimum(1.0, t / 0.001)


def make_riser(dur: float = 1.15, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    p = t / dur
    noise = rng.standard_normal(n)
    sw = (
        _bp(noise, 260, 1100) * (1.0 - p) ** 1.4
        + _bp(noise, 900, 3200) * np.sin(np.pi * p)
        + _bp(noise, 2200, 7400) * (p ** 1.9)
    )
    return sw * (p ** 2.1) * np.minimum(1.0, (dur - t) / 0.025) * 1.45


def make_whoosh(dur: float = 0.42, seed: int = 33) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    p = t / dur
    noise = rng.standard_normal(n)
    env = np.sin(np.pi * p) ** 1.8
    sw = _bp(noise, 240, 2600) * (1.0 - p * 0.5) + _bp(noise, 1400, 5600) * (p * 0.7)
    return sw * env * 1.1


def make_chime(f1: float = 587.33, f2: float = 880.0, dur: float = 0.72) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    out = np.zeros_like(t)
    for off, f in [(0.0, f1), (0.095, f2)]:
        dt = np.maximum(0.0, t - off)
        note = np.sin(2 * np.pi * f * dt) + 0.18 * np.sin(2 * np.pi * f * 2 * dt) * np.exp(-dt * 12)
        out += note * np.minimum(1.0, dt / 0.004) * np.exp(-dt * 6.5) * (t >= off) * 0.48
    return out


def _pad_chord(freqs: list[float], dur: float, amp: float = 0.16) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    l_ch = np.zeros(n)
    r_ch = np.zeros(n)
    for i, f in enumerate(freqs):
        det = 0.0026 * (1 if i % 2 == 0 else -1)
        for h, w in ((1.0, 1.0), (2.0, 0.25), (3.0, 0.08)):
            l_ch += w * np.sin(2 * np.pi * f * (1.0 - det) * h * t + 0.4 * i)
            r_ch += w * np.sin(2 * np.pi * f * (1.0 + det) * h * t + 0.4 * i + 0.14)
    env = (np.minimum(1.0, t / 0.42) ** 1.3) * (np.minimum(1.0, (dur - t) / 0.65) ** 1.2)
    st = _lp(np.column_stack([l_ch, r_ch]) * env[:, None], 1450.0, order=2)
    return (st / (np.max(np.abs(st)) + 1e-9)) * amp


def _write_wav(sig: np.ndarray, path: Path) -> None:
    if sig.ndim == 1:
        sig = np.column_stack([sig, sig])
    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def generate_sfx_wav(kind: str, out_path: Path, dur: float | None = None) -> Path:
    k = kind.strip().lower()
    if k == "sub-drop":
        sig = make_sub_drop(dur or 1.35)
    elif k == "tick":
        sig = make_tick(dur=dur or 0.045)
    elif k == "thud":
        sig = make_thud(dur=dur or 0.24)
    elif k == "riser":
        sig = make_riser(dur=dur or 1.15)
    elif k == "chime":
        sig = make_chime(dur=dur or 0.72)
    elif k == "switch":
        sig = make_switch()
    elif k == "whoosh":
        sig = make_whoosh(dur=dur or 0.42)
    else:
        raise ValueError(f"Unknown SFX kind '{kind}'. Choices: {', '.join(SFX_KINDS)}")
    peak = np.max(np.abs(sig)) + 1e-9
    _write_wav((sig / peak) * 0.85, out_path)
    return out_path


def render_launch_soundtrack(
    duration_s: float,
    act_starts: list[float],
    chip_count: int,
    term_lines: int,
    out_wav: Path,
    *,
    mood: str = "pulse",
) -> Path:
    """Synthesize frame-locked score + SFX bed matching exact act timestamps."""
    rng = np.random.default_rng(20270101)
    n = int(round(SR * duration_s))
    music = np.zeros((n, 2), dtype=np.float64)
    sfx = np.zeros((n, 2), dtype=np.float64)

    bpm = 110.0 if mood == "pulse" else (118.0 if mood == "crisp" else 96.0)
    beat = 60.0 / bpm

    # Chord palettes by mood
    if mood == "crisp":
        pal = [
            [174.61, 220.00, 261.63, 329.63],  # Fmaj7
            [146.83, 220.00, 261.63, 349.23],  # Dm7
            [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
            [130.81, 196.00, 246.94, 329.63],  # Cmaj7
            [174.61, 220.00, 261.63, 329.63],
        ]
        chime_pair = (659.25, 987.77)
    else:
        pal = [
            [146.83, 220.00, 261.63, 329.63, 349.23],  # Dm9
            [116.54, 174.61, 220.00, 293.66],          # Bbmaj7
            [98.00, 146.83, 196.00, 233.08, 293.66],   # Gm9
            [110.00, 164.81, 220.00, 261.63, 329.63],  # Am7
            [73.42, 146.83, 220.00, 261.63, 329.63],   # Dm9 resolve
        ]
        chime_pair = (587.33, 880.00)

    bounds = act_starts + [duration_s]
    for i in range(min(len(pal), len(bounds) - 1)):
        _place(music, _pad_chord(pal[i], bounds[i + 1] - bounds[i], amp=0.18 if mood != "minimal" else 0.13), bounds[i])

    # Pulse bassline + soft kick + subtle arp
    if mood != "minimal":
        sub_notes = [73.42, 58.27, 49.00, 55.00, 73.42] if mood == "pulse" else [87.31, 73.42, 58.27, 65.41, 87.31]
        bt = beat
        idx = 0
        while bt < duration_s - 1.2:
            seg_i = min(len(sub_notes) - 1, int((bt / duration_s) * len(sub_notes)))
            kt = np.linspace(0, 0.34, int(SR * 0.34), endpoint=False)
            bass = (np.sin(2 * np.pi * sub_notes[seg_i] * kt) + 0.16 * np.sin(4 * np.pi * sub_notes[seg_i] * kt))
            bass *= np.minimum(1.0, kt / 0.008) * np.exp(-kt * 7.2)
            _place(music, _lp(bass, 320.0), bt, gain=0.14)
            if idx % 2 == 0:
                _place(music, make_thud(0.18, 96.0), bt, gain=0.15)
            if bounds[1] <= bt <= bounds[3] and idx % 1 == 0:
                ht = np.linspace(0, 0.028, int(SR * 0.028), endpoint=False)
                hat = _hp(rng.standard_normal(ht.size), 6800.0) * np.exp(-ht * 160.0)
                _place(music, hat, bt + beat * 0.5, gain=0.026, pan=0.25 if idx % 2 else -0.25)
            bt += beat
            idx += 1

    # Music stop-downs before Act III (terminal) and Act V (lockup)
    for target_s in (act_starts[2], act_starts[4]):
        i0, i1 = max(0, int((target_s - 0.30) * SR)), min(n, int(target_s * SR))
        if i1 - i0 > 2400:
            env_d = np.ones(i1 - i0) * 0.15
            ramp = 900
            env_d[:ramp] = np.linspace(1.0, 0.15, ramp)
            env_d[-ramp:] = np.linspace(0.15, 1.0, ramp)
            music[i0:i1] *= env_d[:, None]

    fade_n = min(n, int(1.3 * SR))
    music[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)[:, None] ** 1.4

    # Frame-locked SFX
    _place(sfx, make_sub_drop(1.35, 118.0, 35.0), 0.04, gain=0.45)
    _place(sfx, make_tick(1550.0, seed=11), 0.28, gain=0.14, pan=-0.12)
    _place(sfx, make_tick(1820.0, seed=12), 0.42, gain=0.14, pan=0.12)

    # Act II chips
    _place(sfx, make_thud(0.22, 98.0), act_starts[1], gain=0.26)
    for i in range(max(1, chip_count)):
        _place(sfx, make_tick(1280.0 + i * 75.0, seed=20 + i), act_starts[1] + 0.20 + i * 0.11, gain=0.12, pan=-0.4 + (i / max(1, chip_count)) * 0.8)
    _place(sfx, make_riser(0.95), max(act_starts[1], act_starts[2] - 0.95), gain=0.24)

    # Act III terminal typing + verify chime
    _place(sfx, make_sub_drop(1.05, 104.0, 38.0), act_starts[2], gain=0.38)
    for i in range(max(1, term_lines)):
        _place(sfx, make_tick(1720.0 + (i % 3) * 150.0, 0.034, seed=40 + i), act_starts[2] + 0.30 + i * 0.34, gain=0.10, pan=-0.1)
    _place(sfx, make_chime(*chime_pair), act_starts[2] + 0.45 + term_lines * 0.34, gain=0.28, pan=0.1)

    # Act IV proof bars
    _place(sfx, make_whoosh(0.40), act_starts[3] - 0.12, gain=0.22)
    for i in range(4):
        _place(sfx, make_switch(0.95 + i * 0.08, seed=60 + i), act_starts[3] + 0.22 + i * 0.14, gain=0.16, pan=-0.3 + i * 0.2)

    # Act V bento lockup
    _place(sfx, make_sub_drop(1.5, 102.0, 34.0), act_starts[4], gain=0.42)
    for i in range(4):
        _place(sfx, make_thud(0.14, 128.0 + i * 12.0), act_starts[4] + 0.18 + i * 0.09, gain=0.15, pan=-0.35 + i * 0.23)

    mix = np.tanh((music + sfx) * 1.12) * 0.88
    raw_wav = out_wav.with_suffix(".raw.wav")
    _write_wav(mix, raw_wav)

    res = subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_wav), "-af", "loudnorm=I=-16:TP=-1.5:LRA=9", "-ar", str(SR), "-ac", "2", str(out_wav)],
        capture_output=True,
        text=True,
    )
    raw_wav.unlink(missing_ok=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg loudnorm failed: {res.stderr[-400:]}")
    return out_wav
