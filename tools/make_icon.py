#!/usr/bin/env python3
"""TuxoLogo app icon: a top-down Tuxo penguin drawing a colorful star/spiral path.

Writes data/icons/tuxologo.svg, data/icons/hicolor/scalable/apps/tuxologo.svg,
and the hicolor PNGs (rendered with ImageMagick "convert"). Original work, CC0 1.0.
"""
import subprocess
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "icons"
SIZES = (16, 22, 24, 32, 48, 64, 128, 256, 512)

SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="tileBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fdf4ff"/>
      <stop offset="55%" stop-color="#eef7ff"/>
      <stop offset="100%" stop-color="#dceeff"/>
    </linearGradient>
    <linearGradient id="trailGrad" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#e84462"/>
      <stop offset="35%" stop-color="#f59e0b"/>
      <stop offset="68%" stop-color="#14b8a6"/>
      <stop offset="100%" stop-color="#3b82f6"/>
    </linearGradient>
    <linearGradient id="bodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3b4d7d"/>
      <stop offset="55%" stop-color="#222c48"/>
      <stop offset="100%" stop-color="#161e34"/>
    </linearGradient>
    <linearGradient id="scarfGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#a8e1ff"/>
      <stop offset="100%" stop-color="#69bdf5"/>
    </linearGradient>
    <linearGradient id="beakGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffb347"/>
      <stop offset="100%" stop-color="#f47c20"/>
    </linearGradient>
    <clipPath id="tileClip">
      <rect x="6" y="6" width="116" height="116" rx="26" ry="26"/>
    </clipPath>
  </defs>

  <!-- Soft outer shadow -->
  <rect x="8" y="10" width="114" height="114" rx="26" ry="26" fill="#9c8ec4" opacity="0.24"/>

  <!-- Pastel icy-white rounded tile -->
  <rect x="6" y="6" width="116" height="116" rx="26" ry="26"
        fill="url(#tileBg)" stroke="#cbbbe8" stroke-width="3"/>

  <!-- Subtle canvas coordinate grid -->
  <g clip-path="url(#tileClip)" stroke="#c7d8f2" stroke-width="1" opacity="0.55">
    <line x1="34" y1="6" x2="34" y2="122"/>
    <line x1="64" y1="6" x2="64" y2="122"/>
    <line x1="94" y1="6" x2="94" y2="122"/>
    <line x1="6" y1="34" x2="122" y2="34"/>
    <line x1="6" y1="64" x2="122" y2="64"/>
    <line x1="6" y1="94" x2="122" y2="94"/>
  </g>

  <!-- Colorful Logo star-spiral path drawn on the canvas -->
  <g clip-path="url(#tileClip)" fill="none" stroke-linecap="round" stroke-linejoin="round">
    <!-- Subtle lavender star underlay -->
    <polygon points="56,22 65,45 90,45 70,60 77,84 56,69 35,84 42,60 22,45 47,45"
             stroke="#a78bfa" stroke-width="3.2" opacity="0.38"/>
    <!-- Vibrant geometric spiral trail leading right up to Tuxo -->
    <polyline points="24,96 24,50 62,24 96,48 80,90 38,88 32,58 56,42 74,56"
              stroke="url(#trailGrad)" stroke-width="6.2"/>
    <!-- Crisp inner highlight along the trail -->
    <polyline points="24,96 24,50 62,24 96,48 80,90 38,88 32,58 56,42 74,56"
              stroke="#ffffff" stroke-width="1.5" opacity="0.45"/>
    <!-- Decorative colored Logo dots at key vertices -->
    <circle cx="24" cy="96" r="4.5" fill="#e84462"/>
    <circle cx="62" cy="24" r="4.5" fill="#f59e0b"/>
    <circle cx="96" cy="48" r="4.5" fill="#14b8a6"/>
    <circle cx="38" cy="88" r="4" fill="#9b59b6"/>
  </g>

  <!-- Top-down Tuxo penguin actively drawing, facing upper-right -->
  <g transform="translate(76, 62) rotate(36)">
    <!-- Soft drop shadow -->
    <ellipse cx="2" cy="5" rx="22" ry="25" fill="#1e223e" opacity="0.20"/>

    <!-- Little orange webbed feet peeking behind -->
    <polygon points="-7,19 -16,29 -5,28" fill="#f8922e" stroke="#c85e16" stroke-width="1.6" stroke-linejoin="round"/>
    <polygon points="7,19 16,29 5,28" fill="#f8922e" stroke="#c85e16" stroke-width="1.6" stroke-linejoin="round"/>

    <!-- Outstretched dark-navy flippers -->
    <polygon points="-15,-5 -35,5 -31,15 -14,12" fill="url(#bodyGrad)" stroke="#141b2f" stroke-width="1.8" stroke-linejoin="round"/>
    <polygon points="15,-5 35,5 31,15 14,12" fill="url(#bodyGrad)" stroke="#141b2f" stroke-width="1.8" stroke-linejoin="round"/>

    <!-- Main oval body -->
    <ellipse cx="0" cy="2" rx="19" ry="22" fill="url(#bodyGrad)" stroke="#141b2f" stroke-width="2"/>

    <!-- White belly peeking at front/shoulders -->
    <ellipse cx="0" cy="-9" rx="13.5" ry="11.5" fill="#f8fbff"/>

    <!-- Pastel ice-blue scarf fluttering behind + collar -->
    <polygon points="5,8 13,26 19,23 11,6" fill="url(#scarfGrad)" stroke="#4c9eda" stroke-width="1.4" stroke-linejoin="round"/>
    <polygon points="0,10 5,24 10,22 5,8" fill="url(#scarfGrad)" stroke="#4c9eda" stroke-width="1.4" stroke-linejoin="round"/>
    <ellipse cx="0" cy="1" rx="16.5" ry="9" fill="url(#scarfGrad)" stroke="#4c9eda" stroke-width="1.6"/>

    <!-- Glossy dark-navy head -->
    <circle cx="0" cy="-6" r="14.5" fill="url(#bodyGrad)" stroke="#141b2f" stroke-width="1.8"/>
    <!-- Subtle head highlight -->
    <ellipse cx="-4" cy="-10" rx="5" ry="3.2" fill="#5e76b2" opacity="0.45"/>

    <!-- Bright orange beak pointing forward (up in local coords) -->
    <polygon points="-6.5,-17 0,-31 6.5,-17" fill="url(#beakGrad)" stroke="#c85e16" stroke-width="1.6" stroke-linejoin="round"/>

    <!-- Cute eyes with specular highlights -->
    <circle cx="-6" cy="-13" r="3.4" fill="#ffffff"/>
    <circle cx="6" cy="-13" r="3.4" fill="#ffffff"/>
    <circle cx="-5.8" cy="-14" r="1.9" fill="#141b2f"/>
    <circle cx="5.8" cy="-14" r="1.9" fill="#141b2f"/>
    <circle cx="-6.5" cy="-14.8" r="0.8" fill="#ffffff"/>
    <circle cx="5.1" cy="-14.8" r="0.8" fill="#ffffff"/>
  </g>
</svg>
"""


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    svg = DATA / "tuxologo.svg"
    svg.write_text(SVG, encoding="utf-8")
    scalable = DATA / "hicolor" / "scalable" / "apps" / "tuxologo.svg"
    scalable.parent.mkdir(parents=True, exist_ok=True)
    scalable.write_text(SVG, encoding="utf-8")
    for size in SIZES:
        out = DATA / "hicolor" / f"{size}x{size}" / "apps" / "tuxologo.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        density = max(72, size * 72 * 2 // 128)
        subprocess.run(
            [
                "convert",
                "-background",
                "none",
                "-density",
                str(density),
                str(svg),
                "-resize",
                f"{size}x{size}",
                "-strip",
                f"PNG32:{out}",
            ],
            check=True,
        )
    print("icons written to", DATA)


if __name__ == "__main__":
    main()
