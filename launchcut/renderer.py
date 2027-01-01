"""Multi-aspect (4:5, 9:16, 16:9) kinetic launch film renderer using Pillow + NumPy + SciPy + FFmpeg."""

from __future__ import annotations

import math
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

from launchcut.audio_engine import render_launch_soundtrack
from launchcut.physics import ArcLengthSpline, analytical_spring, clamp, get_easing, lerp
from launchcut.themes import RGB, Theme, load_theme

EASE_ARR = get_easing("arrival")
EASE_DEP = get_easing("departure")
EASE_GLIDE = get_easing("glide")

ASPECT_DIMS: dict[str, tuple[int, int]] = {
    "4:5": (1080, 1350),
    "9:16": (1080, 1920),
    "16:9": (1280, 720),
}

_FONT_CANDIDATES_DISPLAY = [
    Path(__file__).resolve().parent.parent / "fonts" / "Inter-Black.otf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/data/user/0/ai.antigem/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
]
_FONT_CANDIDATES_UI = [
    Path(__file__).resolve().parent.parent / "fonts" / "Inter-ExtraBold.otf",
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    Path("/data/user/0/ai.antigem/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
]
_FONT_CANDIDATES_MONO = [
    Path("/data/user/0/ai.antigem/files/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
]


def _pick_font(candidates: list[Path], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in candidates:
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def _rgba(rgb: RGB, a: float) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], int(clamp(a) * 255))


def _blend(a: RGB, b: RGB, f: float) -> RGB:
    f = clamp(f)
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f))


def _win_alpha(t: float, t0: float, t1: float, fin: float = 0.36, fout: float = 0.28) -> float:
    if t < t0 or t > t1:
        return 0.0
    a_in = EASE_ARR(clamp((t - t0) / fin)) if fin > 0 else 1.0
    a_out = 1.0 - EASE_DEP(clamp((t - (t1 - fout)) / fout)) if fout > 0 else 1.0
    return clamp(a_in * a_out)


def _proj3d(x: float, y: float, z: float, cx: float, cy: float, pitch: float, yaw: float, fov: float = 950.0) -> tuple[float, float, float]:
    ry, rx = math.radians(yaw), math.radians(pitch)
    x1 = x * math.cos(ry) + z * math.sin(ry)
    z1 = -x * math.sin(ry) + z * math.cos(ry)
    y2 = y * math.cos(rx) - z1 * math.sin(rx)
    z2 = y * math.sin(rx) + z1 * math.cos(rx)
    sc = fov / max(120.0, fov + z2)
    return (cx + x1 * sc, cy + y2 * sc, sc)


def _build_backdrop(w: int, h: int, th: Theme) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx, ny = xx / w, yy / h
    img = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        img[:, :, c] = th.bg[c]

    # Upper-left 225-deg volumetric key light + subtle lower-right rim separation
    g_key = np.exp(-(((nx - 0.16) * 1.05) ** 2 + ((ny - 0.15) * 1.15) ** 2) / 0.28)
    g_rim = np.exp(-(((nx - 0.88) * 1.0) ** 2 + ((ny - 0.84) * 1.1) ** 2) / 0.24)
    sign = 1.0 if th.is_dark else -0.55
    for c in range(3):
        img[:, :, c] += g_key * th.key_glow[c] * sign + g_rim * th.rim_glow[c] * sign

    # Architectural dot-matrix grid
    step = max(36, int(min(w, h) / 20))
    grid = ((xx % step == 0) & (yy % step == 0)).astype(np.float32)
    fade = np.exp(-(((nx - 0.5) * 1.6) ** 2 + ((ny - 0.52) * 1.5) ** 2) / 0.55)
    gcol = (118, 148, 170) if th.is_dark else (140, 134, 122)
    for c in range(3):
        img[:, :, c] += grid * fade * (0.28 if th.is_dark else 0.16) * (gcol[c] - th.bg[c])

    # Subtle vignette
    rv = np.sqrt(((nx - 0.5) * 1.6) ** 2 + ((ny - 0.5) * 1.5) ** 2)
    vig = 1.0 - np.clip((rv - 0.48) * (0.42 if th.is_dark else 0.14), 0.0, 0.30)
    img *= vig[:, :, None]
    return np.clip(img, 0, 255).astype(np.float32)


def _draw_card(du: ImageDraw.ImageDraw, ds: ImageDraw.ImageDraw, box: tuple[float, float, float, float], th: Theme, *, r: int = 22, a: float = 1.0, accent: RGB | None = None, alt: bool = False, elev: float = 1.0) -> None:
    x0, y0, x1, y1 = box
    dx, dy = 8.0 * elev, 12.0 * elev
    sh_op = 0.46 if th.is_dark else 0.24
    ds.rounded_rectangle((x0 + dx, y0 + dy, x1 + dx, y1 + dy), radius=r + 3, fill=_rgba(th.shadow_tint, sh_op * a))
    ds.rounded_rectangle((x0 + 2, y0 + 4, x1 + 2, y1 + 4), radius=r + 1, fill=_rgba(th.shadow_tint, (sh_op + 0.1) * a))
    fill = th.card_alt if alt else th.card
    du.rounded_rectangle(box, radius=r, fill=_rgba(fill, (0.90 if th.is_dark else 0.96) * a), outline=_rgba(accent or th.border_lo, (0.50 if accent else 0.85) * a), width=2)
    hi = _blend(th.border_hi, accent, 0.40) if accent else th.border_hi
    du.line([(x0 + r, y0 + 1), (x1 - r, y0 + 1)], fill=_rgba(hi, 0.72 * a), width=2)


def _draw_pill(du: ImageDraw.ImageDraw, x: float, y: float, text: str, font: Any, fg: RGB, bg: RGB, border: RGB, a: float = 1.0, dot: RGB | None = None) -> tuple[float, float]:
    tb = du.textbbox((0, 0), text, font=font)
    tw, th_px = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = 16, 8
    dx = 18 if dot else 0
    w, h = tw + pad_x * 2 + dx, th_px + pad_y * 2
    du.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=_rgba(bg, 0.90 * a), outline=_rgba(border, 0.55 * a), width=2)
    if dot:
        du.ellipse((x + pad_x - 1, y + h / 2 - 4, x + pad_x + 7, y + h / 2 + 4), fill=_rgba(dot, a))
    du.text((x + pad_x + dx, y + pad_y - tb[1]), text, font=font, fill=_rgba(fg, a))
    return w, h


def _draw_center(du: ImageDraw.ImageDraw, cx: float, y: float, text: str, font: Any, col: RGB, a: float = 1.0) -> None:
    tb = du.textbbox((0, 0), text, font=font)
    du.text((cx - (tb[2] - tb[0]) / 2.0, y - tb[1]), text, font=font, fill=_rgba(col, a))


def render_reel(
    spec: dict[str, Any],
    out_mp4: Path,
    *,
    aspect_override: str | None = None,
    theme_override: str | None = None,
    fast_preview: bool = False,
) -> dict[str, object]:
    """Render full MP4 video + hero thumbnail PNG + 3x2 QA contact sheet PNG."""
    t_start = time.time()
    meta = spec["meta"]
    aspect = aspect_override or str(meta.get("aspect", "4:5"))
    if aspect not in ASPECT_DIMS:
        raise ValueError(f"Unsupported aspect '{aspect}'. Use 4:5, 9:16, or 16:9.")
    w, h = ASPECT_DIMS[aspect]
    if fast_preview:
        w, h = (w // 2 // 2) * 2, (h // 2 // 2) * 2

    th = load_theme(theme_override or str(meta.get("theme", "obsidian")))
    fps = 24 if fast_preview else int(meta.get("fps", 30))
    dur = float(meta.get("duration_sec", 20.0))
    mood = str(meta.get("mood", "pulse"))
    total_frames = int(round(fps * dur))
    s = min(w / 1080.0, h / (1350.0 if aspect == "4:5" else (1920.0 if aspect == "9:16" else 720.0)))
    is_wide = aspect == "16:9"

    # Normalized 5-act timeline
    act_starts = [0.0, dur * 0.21, dur * 0.44, dur * 0.67, dur * 0.82]

    # Fonts scaled proportionally to output resolution
    sc = (h / 720.0) * 0.72 if is_wide else (w / 1080.0)
    f_disp = _pick_font(_FONT_CANDIDATES_DISPLAY, max(24, int(82 * sc)))
    f_disp_md = _pick_font(_FONT_CANDIDATES_DISPLAY, max(20, int(62 * sc)))
    f_bento = _pick_font(_FONT_CANDIDATES_DISPLAY, max(18, int(52 * sc)))
    f_ui = _pick_font(_FONT_CANDIDATES_UI, max(12, int(24 * sc)))
    f_ui_sm = _pick_font(_FONT_CANDIDATES_UI, max(11, int(19 * sc)))
    f_mono = _pick_font(_FONT_CANDIDATES_MONO, max(10, int(18 * sc)))
    f_mono_sm = _pick_font(_FONT_CANDIDATES_MONO, max(9, int(15 * sc)))

    out_dir = out_mp4.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    audio_wav = out_dir / f"{out_mp4.stem}_audio.wav"
    thumb_png = out_dir / f"{out_mp4.stem}_thumb.png"
    qa_png = out_dir / f"{out_mp4.stem}_qa.png"

    arch = spec["architecture"]
    chips: list[str] = list(arch["chips"])[:6]
    term = spec["terminal"]
    term_lines: list[str] = list(term["lines"])[:7]
    bars = spec.get("bars", {"title": "SNAPSHOT", "badge": "OK", "items": []})
    summary = spec["summary"]

    render_launch_soundtrack(dur, act_starts, len(chips), len(term_lines), audio_wav, mood=mood)

    backdrop = _build_backdrop(w, h, th)
    rng = np.random.default_rng(1337)
    grain_pool = rng.normal(0.0, 1.9 if th.is_dark else 0.9, size=(h + 256, w)).astype(np.float32)

    pad_x = int(w * 0.068)
    cw = w - pad_x * 2
    pill_bg = _blend(th.bg, th.accent, 0.14) if th.is_dark else _blend(th.card, th.accent, 0.10)
    pill_bg2 = _blend(th.bg, th.accent_2, 0.14) if th.is_dark else _blend(th.card, th.accent_2, 0.10)

    # Precompute Act II spline pipes
    def chip_layout() -> tuple[list[tuple[float, float, float, float]], tuple[float, float]]:
        top_y = h * (0.31 if is_wide else 0.30)
        cols = 3 if (len(chips) >= 3 and (is_wide or len(chips) > 4)) else 2
        rows = math.ceil(len(chips) / cols)
        gap_x = cw * 0.032
        chip_w = (cw - gap_x * (cols - 1)) / cols
        chip_h = max(34.0, h * (0.10 if is_wide else 0.048))
        boxes: list[tuple[float, float, float, float]] = []
        for idx in range(len(chips)):
            r, c = idx // cols, idx % cols
            bx = pad_x + c * (chip_w + gap_x)
            by = top_y + r * (chip_h + h * (0.04 if is_wide else 0.022))
            boxes.append((bx, by, bx + chip_w, by + chip_h))
        hub_mouth = (w / 2.0, h * (0.64 if is_wide else 0.56))
        return boxes, hub_mouth

    c_boxes, hub_mouth = chip_layout()
    splines = [
        ArcLengthSpline([((b[0] + b[2]) / 2, b[3]), ((b[0] + b[2]) / 2, b[3] + 22), (lerp((b[0] + b[2]) / 2, hub_mouth[0], 0.5), lerp(b[3], hub_mouth[1], 0.55)), hub_mouth], samples_per_seg=12)
        for b in c_boxes
    ]

    qa_targets = [
        (int(total_frames * 0.10), "Act I · Hook"),
        (int(total_frames * 0.33), "Act II · Flow"),
        (int(total_frames * 0.57), "Act III · Terminal"),
        (int(total_frames * 0.75), "Act IV · Metrics"),
        (int(total_frames * 0.90), "Act V · Lockup"),
        (int(total_frames * 0.97), "End Hold"),
    ]
    qa_frames: list[tuple[str, Image.Image]] = []
    qa_map = {idx: lbl for idx, lbl in qa_targets}

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
        "-i", "-", "-i", str(audio_wav), "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast" if fast_preview else "medium",
        "-crf", "24" if fast_preview else "22", "-maxrate", "4500k", "-bufsize", "9000k",
        "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    for fi in range(total_frames):
        t = fi / fps
        ui = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        du, ds, dg = ImageDraw.Draw(ui), ImageDraw.Draw(sh), ImageDraw.Draw(gl)

        # ── ACT I: Hook + 3D Orbital Radar + KPIs ──────────────────────────
        if t < act_starts[1] + 0.15:
            a = _win_alpha(t, 0.0, act_starts[1] + 0.10, fin=0.18, fout=0.30)
            if a > 0.01:
                _draw_pill(du, pad_x, h * 0.075, str(meta.get("eyebrow", "LAUNCHCUT")), f_mono_sm, th.accent, pill_bg, th.accent, a=a, dot=th.accent)
                s1 = analytical_spring(t - 0.10, preset="silky")
                s2 = analytical_spring(t - 0.24, preset="silky")
                hy1 = h * (0.19 if is_wide else 0.145) + (1 - s1) * 28
                hy2 = hy1 + h * (0.135 if is_wide else 0.076) + (1 - s2) * 18
                du.text((pad_x, hy1), str(meta["hook_top"]), font=f_disp, fill=_rgba(th.text_hi, a * clamp(s1 * 1.25)))
                du.text((pad_x, hy2), str(meta["hook_accent"]), font=f_disp, fill=_rgba(th.accent, a * clamp(s2 * 1.25)))
                dg.text((pad_x, hy2), str(meta["hook_accent"]), font=f_disp, fill=_rgba(th.accent, 0.45 * a))
                sub_y = hy2 + h * (0.14 if is_wide else 0.088)
                # Word-safe subtitle wrap (single crisp line)
                raw_sub = str(meta.get("subtitle", ""))
                sub_disp = raw_sub if len(raw_sub) <= 56 else raw_sub[:56].rsplit(" ", 1)[0] + "…"
                du.text((pad_x, sub_y), sub_disp, font=f_ui_sm, fill=_rgba(th.text_mid, a))
                du.text((pad_x, sub_y + h * (0.055 if is_wide else 0.032)), str(meta.get("pipeline_line", "")), font=f_mono_sm, fill=_rgba(th.accent_2, a))

                # 3D tilted orbital radar dish
                rcx = w * (0.76 if is_wide else 0.50)
                rcy = h * (0.50 if is_wide else 0.62)
                rr_max = min(w, h) * (0.27 if is_wide else 0.30)
                pitch = 56.0 + math.sin(t * 0.6) * 2.5
                yaw = math.sin(t * 0.4) * 5.0
                for rf in (0.30, 0.60, 1.0):
                    pts = [_proj3d(math.cos(k / 48 * math.tau) * rr_max * rf, 0, math.sin(k / 48 * math.tau) * rr_max * rf, rcx, rcy, pitch, yaw)[:2] for k in range(49)]
                    du.line(pts, fill=_rgba(th.accent if rf == 1.0 else th.border_hi, (0.68 if rf == 1.0 else 0.32) * a), width=2 if rf == 1.0 else 1)
                sw = (t * 98.0 + 30.0) % 360.0
                for si in range(10):
                    ang0, ang1 = math.radians(sw - (10 - si) * 4.5), math.radians(sw - (9 - si) * 4.5)
                    pa = _proj3d(math.cos(ang0) * rr_max, 0, math.sin(ang0) * rr_max, rcx, rcy, pitch, yaw)[:2]
                    pb = _proj3d(math.cos(ang1) * rr_max, 0, math.sin(ang1) * rr_max, rcx, rcy, pitch, yaw)[:2]
                    du.polygon([(rcx, rcy), pa, pb], fill=_rgba(th.accent, (0.02 + (si / 9) ** 2.2 * 0.22) * a))
                tip = _proj3d(math.cos(math.radians(sw)) * rr_max, 0, math.sin(math.radians(sw)) * rr_max, rcx, rcy, pitch, yaw)[:2]
                du.line([(rcx, rcy), tip], fill=_rgba(th.accent, 0.92 * a), width=3)
                dg.line([(rcx, rcy), tip], fill=_rgba(th.accent, 0.85 * a), width=5)
                du.ellipse((rcx - 6, rcy - 5, rcx + 6, rcy + 5), fill=_rgba(th.accent, a))

                # Bottom KPI strip
                ky = h * (0.75 if is_wide else 0.82)
                kh = max(62, int(h * (0.145 if is_wide else 0.088)))
                _draw_card(du, ds, (pad_x, ky, w - pad_x, ky + kh), th, r=20, a=a, accent=th.accent)
                kpis = list(spec["hook_kpis"])[:3]
                seg_w = cw / max(1, len(kpis))
                for ki, kp in enumerate(kpis):
                    kx = pad_x + seg_w * ki + seg_w / 2
                    if ki > 0:
                        du.line([(pad_x + seg_w * ki, ky + 14), (pad_x + seg_w * ki, ky + kh - 14)], fill=_rgba(th.border_lo, a), width=2)
                    _draw_center(du, kx, ky + kh * 0.20, str(kp["value"]), f_ui, th.accent_2 if ki == 1 else th.text_hi, a)
                    _draw_center(du, kx, ky + kh * 0.62, str(kp["label"]), f_mono_sm, th.text_dim, a)

        # ── ACT II: Architecture Chips -> Hub Flow ─────────────────────────
        if act_starts[1] - 0.12 <= t < act_starts[2] + 0.15:
            a = _win_alpha(t, act_starts[1] - 0.10, act_starts[2] + 0.10, fin=0.32, fout=0.28)
            lt = t - act_starts[1]
            if a > 0.01:
                _draw_pill(du, pad_x, h * 0.068, "01 · ARCHITECTURE", f_mono_sm, th.accent, pill_bg, th.accent, a=a)
                du.text((pad_x, h * 0.125), str(arch["heading_top"]), font=f_disp_md, fill=_rgba(th.text_hi, a))
                du.text((pad_x, h * (0.205 if is_wide else 0.180)), str(arch["heading_accent"]), font=f_disp_md, fill=_rgba(th.accent_2, a))
                for i, sp in enumerate(splines):
                    pts = [sp.sample(k / 16.0) for k in range(17)]
                    du.line(pts, fill=_rgba(th.accent if i % 2 == 0 else th.accent_2, 0.34 * a), width=2)
                    px, py = sp.sample((lt * 0.68 + i * 0.17) % 1.0)
                    du.ellipse((px - 4, py - 4, px + 4, py + 4), fill=_rgba(th.accent if i % 2 == 0 else th.accent_2, a))
                    dg.ellipse((px - 6, py - 6, px + 6, py + 6), fill=_rgba(th.accent, 0.55 * a))
                for i, (bx0, by0, bx1, by1) in enumerate(c_boxes):
                    cs = analytical_spring(lt - 0.08 - i * 0.08, preset="taut")
                    ca = a * clamp(cs * 1.3)
                    off = (1 - cs) * 20
                    _draw_card(du, ds, (bx0, by0 + off, bx1, by1 + off), th, r=14, a=ca, accent=th.accent if i % 2 == 0 else None, alt=True, elev=0.6)
                    _draw_center(du, (bx0 + bx1) / 2, by0 + off + (by1 - by0) * 0.30, chips[i], f_mono_sm, th.text_hi, ca)
                hy = hub_mouth[1]
                hh = max(72, int(h * (0.20 if is_wide else 0.135)))
                _draw_card(du, ds, (pad_x + cw * 0.08, hy, w - pad_x - cw * 0.08, hy + hh), th, r=24, a=a, accent=th.accent, elev=1.2)
                _draw_center(du, w / 2, hy + hh * 0.25, str(arch["hub_label"]), f_ui, th.accent, a)
                _draw_center(du, w / 2, hy + hh * 0.62, str(arch["hub_sub"]), f_mono_sm, th.text_mid, a)

        # ── ACT III: Live Typing Glass Terminal ────────────────────────────
        if act_starts[2] - 0.12 <= t < act_starts[3] + 0.15:
            a = _win_alpha(t, act_starts[2] - 0.10, act_starts[3] + 0.10, fin=0.28, fout=0.28)
            lt = t - act_starts[2]
            if a > 0.01:
                _draw_pill(du, pad_x, h * 0.068, "02 · VERIFIED RUN", f_mono_sm, th.accent_2, pill_bg2, th.accent_2, a=a)
                du.text((pad_x, h * 0.125), str(term["heading_top"]), font=f_disp_md, fill=_rgba(th.text_hi, a))
                du.text((pad_x, h * (0.205 if is_wide else 0.180)), str(term["heading_accent"]), font=f_disp_md, fill=_rgba(th.accent, a))

                ty = h * (0.315 if is_wide else 0.285)
                th_box = h * (0.43 if is_wide else 0.36)
                _draw_card(du, ds, (pad_x, ty, w - pad_x, ty + th_box), th, r=22, a=a, accent=th.border_hi, elev=1.2)
                bar_h = max(32, int(th_box * 0.13))
                du.line([(pad_x, ty + bar_h), (w - pad_x, ty + bar_h)], fill=_rgba(th.border_lo, a), width=2)
                for di, dc in enumerate([(251, 113, 133), (245, 158, 11), (52, 211, 153)]):
                    cx = pad_x + 24 + di * 22
                    du.ellipse((cx - 5, ty + bar_h / 2 - 5, cx + 5, ty + bar_h / 2 + 5), fill=_rgba(dc, a))
                du.text((pad_x + 96, ty + bar_h * 0.30), str(term.get("window_title", "terminal")), font=f_mono_sm, fill=_rgba(th.text_mid, a))
                step_y = (th_box - bar_h - 24) / max(1, len(term_lines))
                for li, line_txt in enumerate(term_lines):
                    on_t = 0.24 + li * 0.34
                    if lt < on_t:
                        continue
                    prog = clamp((lt - on_t) / 0.24)
                    vis = line_txt[: max(1, int(round(len(line_txt) * prog)))]
                    col = th.accent if li == len(term_lines) - 1 else (th.accent_2 if li == 0 else th.text_hi)
                    du.text((pad_x + 24, ty + bar_h + 14 + li * step_y), vis, font=f_mono, fill=_rgba(col, a))

                # Toast confirmation pill below terminal
                toast_t = 0.35 + len(term_lines) * 0.34
                ts_val = analytical_spring(lt - toast_t, preset="buoyant")
                if ts_val > 0.05:
                    tby = ty + th_box + h * 0.035 + (1 - ts_val) * 26
                    tbh = max(62, int(h * (0.14 if is_wide else 0.095)))
                    _draw_card(du, ds, (pad_x, tby, w - pad_x, tby + tbh), th, r=20, a=a * clamp(ts_val * 1.2), accent=th.accent)
                    du.text((pad_x + 28, tby + tbh * 0.22), str(term["toast_title"]), font=f_mono_sm, fill=_rgba(th.accent, a))
                    du.text((pad_x + 28, tby + tbh * 0.56), str(term["toast_body"]), font=f_ui_sm, fill=_rgba(th.text_hi, a))

        # ── ACT IV: Proof Bar Chart ────────────────────────────────────────
        if act_starts[3] - 0.12 <= t < act_starts[4] + 0.15:
            a = _win_alpha(t, act_starts[3] - 0.10, act_starts[4] + 0.10, fin=0.28, fout=0.25)
            lt = t - act_starts[3]
            if a > 0.01:
                _draw_pill(du, pad_x, h * 0.075, "03 · BY THE NUMBERS", f_mono_sm, th.accent, pill_bg, th.accent, a=a)
                du.text((pad_x, h * 0.14), str(bars.get("title", "PROJECT SNAPSHOT")), font=f_disp_md, fill=_rgba(th.text_hi, a))
                _draw_card(du, ds, (pad_x, h * 0.28, w - pad_x, h * 0.84), th, r=26, a=a, accent=th.accent)
                items = list(bars.get("items") or [])[:5]
                if items:
                    max_v = max(1, max(float(it["value"]) for it in items))
                    slot = (cw - 60) / len(items)
                    bw = slot * 0.58
                    base_y = h * 0.74
                    max_bh = h * 0.34
                    for bi, it in enumerate(items):
                        p = EASE_ARR(clamp((lt - 0.12 - bi * 0.10) / 0.52))
                        bh = max(8.0, (float(it["value"]) / max_v) * max_bh * p)
                        bx = pad_x + 30 + bi * slot + (slot - bw) / 2
                        col = th.accent if bi % 2 == 0 else th.accent_2
                        du.rounded_rectangle((bx, base_y - bh, bx + bw, base_y), radius=12, fill=_rgba(col, a))
                        if p > 0.45:
                            _draw_center(du, bx + bw / 2, base_y - bh - 26 * sc, str(it["value"]), f_mono, th.text_hi, a)
                        _draw_center(du, bx + bw / 2, base_y + 14, str(it["label"]), f_mono_sm, th.text_mid, a)

        # ── ACT V: 2x2 Bento Summary & Creator Lockup ──────────────────────
        if t >= act_starts[4] - 0.12:
            a = _win_alpha(t, act_starts[4] - 0.10, dur + 1.0, fin=0.30, fout=0.0)
            lt = t - act_starts[4]
            if a > 0.01:
                _draw_pill(du, pad_x, h * 0.068, "READY TO SHIP", f_mono_sm, th.accent, pill_bg, th.accent, a=a)
                du.text((pad_x, h * 0.125), str(summary["heading_top"]), font=f_disp_md, fill=_rgba(th.text_hi, a))
                du.text((pad_x, h * (0.205 if is_wide else 0.180)), str(summary["heading_accent"]), font=f_disp_md, fill=_rgba(th.accent, a))

                cards = list(summary["cards"])[:4]
                gap = cw * 0.032
                gcw = (cw - gap) / 2.0
                gy0 = h * (0.285 if is_wide else 0.280)
                gch = h * (0.205 if is_wide else 0.19)
                for idx, card in enumerate(cards):
                    cs = analytical_spring(lt - 0.08 - idx * 0.08, preset="weighted")
                    ca = a * clamp(cs * 1.3)
                    c_i, r_i = idx % 2, idx // 2
                    cx0 = pad_x + c_i * (gcw + gap)
                    cy0 = gy0 + r_i * (gch + h * (0.022 if is_wide else 0.025)) + (1 - cs) * 28
                    col = th.accent if idx in (0, 3) else th.accent_2
                    _draw_card(du, ds, (cx0, cy0, cx0 + gcw, cy0 + gch), th, r=22, a=ca, accent=col if idx == 0 else None)
                    du.text((cx0 + 24, cy0 + gch * 0.16), str(card["value"]), font=f_bento, fill=_rgba(col, ca))
                    du.text((cx0 + 24, cy0 + gch * 0.56), str(card["label"]), font=f_ui_sm, fill=_rgba(th.text_hi, ca))
                    du.text((cx0 + 24, cy0 + gch * 0.77), str(card["note"]), font=f_mono_sm, fill=_rgba(th.text_dim, ca))

                ly = gy0 + 2 * (gch + h * (0.022 if is_wide else 0.025)) + h * 0.012
                lh = max(56, int(h * (0.14 if is_wide else 0.125)))
                _draw_card(du, ds, (pad_x, ly, w - pad_x, min(h - 38, ly + lh)), th, r=24, a=a, accent=th.accent, alt=True)
                actual_lh = min(h - 38, ly + lh) - ly
                du.text((pad_x + 28, ly + actual_lh * 0.18), str(meta["title"]), font=f_ui, fill=_rgba(th.text_hi, a))
                du.text((pad_x + 28, ly + actual_lh * 0.56), f"{meta.get('author', '')}  ·  {meta.get('url', '')}", font=f_mono_sm, fill=_rgba(th.accent, a))

        # Bottom progress hairline
        pw = int((t / dur) * cw)
        du.rounded_rectangle((pad_x, h - 22, w - pad_x, h - 18), radius=2, fill=_rgba(th.border_lo, 0.55))
        if pw > 2:
            du.rounded_rectangle((pad_x, h - 22, pad_x + pw, h - 18), radius=2, fill=_rgba(th.accent, 0.92))

        # Composite backdrop + blurred tinted shadows + optional quarter-res bloom + UI + grain
        base = backdrop.copy()
        sh_arr = np.asarray(sh.resize((max(1, w // 4), max(1, h // 4)), Image.BILINEAR), dtype=np.float32)
        sh_a = gaussian_filter(sh_arr[:, :, 3] / 255.0, sigma=3.0)
        sh_up = np.asarray(Image.fromarray(np.clip(sh_a * 255, 0, 255).astype(np.uint8), mode="L").resize((w, h), Image.BILINEAR), dtype=np.float32) / 255.0
        base = base * (1.0 - sh_up[:, :, None] * 0.65)

        if th.bloom_strength > 0.05:
            gl_arr = np.asarray(gl.resize((max(1, w // 4), max(1, h // 4)), Image.BILINEAR), dtype=np.float32)
            rgb_g = gl_arr[:, :, :3] * (gl_arr[:, :, 3:4] / 255.0)
            bl = np.stack([gaussian_filter(rgb_g[:, :, c], sigma=4.5) for c in range(3)], axis=-1)
            up = np.asarray(Image.fromarray(np.clip(bl * 2.1, 0, 255).astype(np.uint8), mode="RGB").resize((w, h), Image.BILINEAR), dtype=np.float32)
            base = np.clip(base + up * th.bloom_strength, 0, 255)

        ui_arr = np.asarray(ui, dtype=np.float32)
        ua = ui_arr[:, :, 3:4] / 255.0
        base = ui_arr[:, :, :3] * ua + base * (1.0 - ua)

        g_off = (fi * 61) % max(1, grain_pool.shape[0] - h)
        base += grain_pool[g_off : g_off + h, :, None]
        frame = np.clip(base, 0, 255).astype(np.uint8)
        proc.stdin.write(frame.tobytes())

        if fi == int(total_frames * 0.09):
            Image.fromarray(frame, mode="RGB").save(thumb_png, optimize=True)
        if fi in qa_map:
            qa_frames.append((qa_map[fi], Image.fromarray(frame, mode="RGB")))

    proc.stdin.close()
    err_txt = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed ({rc}): {err_txt[-600:]}")

    # 3x2 QA contact sheet
    tw, th_tile = 420, int(420 * (h / w))
    sheet = Image.new("RGB", (tw * 3, th_tile * 2), th.bg)
    sd = ImageDraw.Draw(sheet)
    fm = _pick_font(_FONT_CANDIDATES_MONO, 16)
    for i, (lbl, im) in enumerate(qa_frames[:6]):
        c, r = i % 3, i // 3
        sheet.paste(im.resize((tw, th_tile), Image.LANCZOS), (c * tw, r * th_tile))
        sd.rounded_rectangle((c * tw + tw - 186, r * th_tile + 8, c * tw + tw - 8, r * th_tile + 34), radius=6, fill=th.shadow_tint)
        sd.text((c * tw + tw - 176, r * th_tile + 13), lbl, font=fm, fill=th.accent)
    sheet.save(qa_png, optimize=True)

    return {
        "video": str(out_mp4),
        "bytes": out_mp4.stat().st_size,
        "thumbnail": str(thumb_png),
        "qa_sheet": str(qa_png),
        "audio_wav": str(audio_wav),
        "width": w,
        "height": h,
        "fps": fps,
        "duration_sec": dur,
        "theme": th.name,
        "render_seconds": round(time.time() - t_start, 2),
    }
