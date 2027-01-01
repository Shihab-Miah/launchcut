"""Curated editorial color themes for LaunchCut (core + custom JSON loader)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class Theme:
    name: str
    is_dark: bool
    bg: RGB
    shadow_tint: RGB
    card: RGB
    card_alt: RGB
    text_hi: RGB
    text_mid: RGB
    text_dim: RGB
    accent: RGB
    accent_2: RGB
    danger: RGB
    border_hi: RGB
    border_lo: RGB
    key_glow: RGB
    rim_glow: RGB
    bloom_strength: float = 0.62


THEMES: dict[str, Theme] = {
    "obsidian": Theme(
        name="obsidian",
        is_dark=True,
        bg=(7, 11, 17),
        shadow_tint=(4, 7, 13),
        card=(15, 22, 34),
        card_alt=(23, 33, 49),
        text_hi=(244, 247, 251),
        text_mid=(168, 182, 201),
        text_dim=(108, 124, 146),
        accent=(52, 211, 153),
        accent_2=(245, 158, 11),
        danger=(251, 113, 133),
        border_hi=(116, 142, 174),
        border_lo=(35, 47, 67),
        key_glow=(12, 36, 44),
        rim_glow=(22, 14, 8),
        bloom_strength=0.65,
    ),
    "swiss": Theme(
        name="swiss",
        is_dark=False,
        bg=(245, 241, 232),
        shadow_tint=(186, 179, 166),
        card=(255, 253, 248),
        card_alt=(234, 228, 216),
        text_hi=(22, 24, 27),
        text_mid=(68, 72, 78),
        text_dim=(116, 118, 122),
        accent=(31, 122, 92),
        accent_2=(214, 58, 46),
        danger=(196, 44, 34),
        border_hi=(255, 255, 255),
        border_lo=(204, 198, 184),
        key_glow=(12, 10, 6),
        rim_glow=(10, 4, 2),
        bloom_strength=0.14,
    ),
}


def load_theme(name_or_path: str) -> Theme:
    key = name_or_path.strip()
    if key.lower() in THEMES:
        return THEMES[key.lower()]
    p = Path(key)
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        rgb = lambda v: (int(v[0]), int(v[1]), int(v[2]))
        return Theme(
            name=str(data.get("name", p.stem)),
            is_dark=bool(data.get("is_dark", True)),
            bg=rgb(data["bg"]),
            shadow_tint=rgb(data["shadow_tint"]),
            card=rgb(data["card"]),
            card_alt=rgb(data["card_alt"]),
            text_hi=rgb(data["text_hi"]),
            text_mid=rgb(data["text_mid"]),
            text_dim=rgb(data["text_dim"]),
            accent=rgb(data["accent"]),
            accent_2=rgb(data["accent_2"]),
            danger=rgb(data["danger"]),
            border_hi=rgb(data["border_hi"]),
            border_lo=rgb(data["border_lo"]),
            key_glow=rgb(data.get("key_glow", (10, 20, 26))),
            rim_glow=rgb(data.get("rim_glow", (12, 8, 6))),
            bloom_strength=float(data.get("bloom_strength", 0.50)),
        )
    raise ValueError(f"Unknown theme '{name_or_path}'. Built-in: {', '.join(THEMES)} (or pass path to custom theme JSON).")
