#!/usr/bin/env python3
"""Render a lightweight SVG summary plot from an IOT sweep summary.json."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


WIDTH = 920
HEIGHT = 560
MARGIN_LEFT = 78
MARGIN_RIGHT = 38
MARGIN_TOP = 78
MARGIN_BOTTOM = 82


def _as_float(value: Any, *, field: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"summary row field '{field}' must be numeric") from exc


def load_summary(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("summary.json must contain a non-empty 'rows' list")
    for row in rows:
        if "area" not in row or "reward" not in row:
            raise ValueError("each summary row must contain 'area' and 'reward'")
    return data


def scale(value: float, src_min: float, src_max: float, dst_min: float, dst_max: float) -> float:
    if src_max == src_min:
        return (dst_min + dst_max) / 2
    ratio = (value - src_min) / (src_max - src_min)
    return dst_min + ratio * (dst_max - dst_min)


def status_color(status: str) -> str:
    if status == "pass":
        return "#0f766e"
    if status == "fail":
        return "#b91c1c"
    return "#6b7280"


def render_svg(summary: dict[str, Any], *, title: str, source: Path) -> str:
    rows = summary["rows"]
    areas = [_as_float(row["area"], field="area") for row in rows]
    rewards = [_as_float(row["reward"], field="reward") for row in rows]
    statuses = [str(row.get("verification_status", "unknown")) for row in rows]

    x_min, x_max = min(areas), max(areas)
    y_min, y_max = min(rewards), max(rewards)
    x0, x1 = MARGIN_LEFT, WIDTH - MARGIN_RIGHT
    y0, y1 = HEIGHT - MARGIN_BOTTOM, MARGIN_TOP

    pass_count = sum(1 for status in statuses if status == "pass")
    fail_count = sum(1 for status in statuses if status == "fail")
    unknown_count = len(rows) - pass_count - fail_count
    subtitle = (
        f"rows={len(rows)}  verification={summary.get('verification', 'unknown')}  "
        f"pass={pass_count} fail={fail_count} unknown={unknown_count}"
    )

    parts: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{1}" viewBox="0 0 {0} {1}">'.format(WIDTH, HEIGHT),
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{MARGIN_LEFT}" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#111827">{html.escape(title)}</text>',
        f'<text x="{MARGIN_LEFT}" y="58" font-family="Arial, sans-serif" font-size="13" fill="#4b5563">{html.escape(subtitle)}</text>',
        f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y0}" stroke="#111827" stroke-width="1.2"/>',
        f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="#111827" stroke-width="1.2"/>',
        f'<text x="{(x0+x1)/2:.1f}" y="{HEIGHT-30}" text-anchor="middle" font-family="Arial, sans-serif" font-size="14" fill="#111827">Area</text>',
        f'<text x="24" y="{(y0+y1)/2:.1f}" text-anchor="middle" transform="rotate(-90 24 {(y0+y1)/2:.1f})" font-family="Arial, sans-serif" font-size="14" fill="#111827">Reward</text>',
    ]

    for tick in range(5):
        frac = tick / 4
        x = x0 + frac * (x1 - x0)
        value = x_min + frac * (x_max - x_min)
        parts.append(f'<line x1="{x:.1f}" y1="{y0}" x2="{x:.1f}" y2="{y0+5}" stroke="#111827"/>')
        parts.append(f'<text x="{x:.1f}" y="{y0+24}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11" fill="#374151">{value:.2f}</text>')

        y = y0 - frac * (y0 - y1)
        reward_value = y_min + frac * (y_max - y_min)
        parts.append(f'<line x1="{x0-5}" y1="{y:.1f}" x2="{x0}" y2="{y:.1f}" stroke="#111827"/>')
        parts.append(f'<text x="{x0-10}" y="{y+4:.1f}" text-anchor="end" font-family="Arial, sans-serif" font-size="11" fill="#374151">{reward_value:.3f}</text>')

    for row in rows:
        area = _as_float(row["area"], field="area")
        reward = _as_float(row["reward"], field="reward")
        status = str(row.get("verification_status", "unknown"))
        x = scale(area, x_min, x_max, x0, x1)
        y = scale(reward, y_min, y_max, y0, y1)
        label = html.escape(str(row.get("design_name", row.get("index", ""))))
        color = status_color(status)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{color}" opacity="0.88"><title>{label}: area={area:.4g}, reward={reward:.4g}, status={html.escape(status)}</title></circle>')

    legend_x = WIDTH - 250
    legend_y = 30
    for offset, (name, color) in enumerate((("pass", "#0f766e"), ("fail", "#b91c1c"), ("unknown", "#6b7280"))):
        y = legend_y + offset * 20
        parts.append(f'<circle cx="{legend_x}" cy="{y}" r="5" fill="{color}"/>')
        parts.append(f'<text x="{legend_x+12}" y="{y+4}" font-family="Arial, sans-serif" font-size="12" fill="#374151">{name}</text>')

    footer = f"source: {source}"
    parts.append(f'<text x="{MARGIN_LEFT}" y="{HEIGHT-8}" font-family="Arial, sans-serif" font-size="10" fill="#6b7280">{html.escape(footer)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Render an SVG area-vs-reward plot from sweep summary.json.")
    parser.add_argument("--summary", required=True, help="Path to sweep summary.json")
    parser.add_argument("--out", required=True, help="Output SVG path")
    parser.add_argument("--title", default="EDA Sweep Summary", help="Figure title")
    args = parser.parse_args()

    summary_path = Path(args.summary)
    out_path = Path(args.out)
    summary = load_summary(summary_path)
    svg = render_svg(summary, title=args.title, source=summary_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"wrote_svg: {out_path}")
    print(f"row_count: {len(summary['rows'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

