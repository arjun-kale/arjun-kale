# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools>=4.55", "brotli>=1.1"]
# ///
"""Generate the profile README's SVGs: one theme-adaptive file per graphic.

Run from the repo root:  uv run scripts/build.py

Every SVG embeds a subset of Geist (variable, OFL) as a data URI, because an SVG
shown through <img> cannot load external fonts; without it GitHub would fall back
to whatever sans-serif the viewer has. Text is measured against the real font
metrics so columns never collide; the build fails instead of overlapping.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "scripts" / "fonts" / "Geist-latin-wght.woff2"
OUT = ROOT / "assets"

W = 880  # viewBox width; README sets width="100%" so it scales to the column

# ── Tokens (from the portfolio: paper / ink, with flame as the only accent) ──
THEMES = {
    "light": {"fg": "#111111", "muted": "#6E6E6B", "faint": "#A3A3A0", "rule": "#E4E2DC", "accent": "#FF5A1F"},
    "dark": {"fg": "#F2EFE6", "muted": "#9C9A93", "faint": "#5F5E5A", "rule": "#2A2A28", "accent": "#FF5A1F"},
}

# ── Content ──
NAME = "Arjun Kale"
EYEBROW = "AI ENGINEER  ·  B.TECH CSE ’28"
STATEMENT = [
    "I build multi-agent LLM systems, and the models,",
    "backends and protocols around them.",
]

LINKS = [
    ("linkedin", "LinkedIn", "https://www.linkedin.com/in/kalearjun"),
    ("x", "X", "https://x.com/kalearjun7"),
    ("email", "Email", "mailto:connectwitharjun7@gmail.com"),
]


@dataclass(frozen=True)
class Work:
    slug: str
    name: str
    url: str
    line: str
    tags: str
    note: str = ""


WORK = [
    Work("hyperlink", "HyperLink", "https://github.com/arjun-kale/hyperlink",
         "Your Android phone on your Linux desktop, over one QUIC / TLS 1.3 tunnel.", "Rust · Kotlin"),
    Work("satquery", "SatQuery AI", "https://github.com/arjun-kale/satquery",
         "Plain-language questions over satellite imagery. LLaVA-1.5 tuned with QLoRA.", "Python · Next.js"),
    Work("sql-analyst", "SQLAnalyst-Env", "https://github.com/arjun-kale/sql-analyst",
         "An RL environment where an agent works as a BI analyst against a live DB.", "Python · OpenEnv"),
    Work("arex", "AREX Agentic", "https://github.com/arjun-kale/Invincible",
         "Real-time multi-agent emergency dispatch on a Redis event bus.", "FastAPI · PostGIS"),
    Work("aegis", "A.E.G.I.S", "https://github.com/arjun-kale/aegis",
         "Agent-native 3D robotics workbench on W3C WebMCP, human-approved motion.", "TypeScript · Three.js"),
    Work("voxy", "Voxy", "https://github.com/arjun-kale/voxy",
         "Offline voice typing for Linux. Local transcription in 16 languages.", "Python · Vosk"),
    Work("dreamvision", "DreamVision", "https://github.com/arjun-kale/Omega",
         "Real-time thermal anomaly detection on an ESP32-S3 with a live heatmap.", "C++ · ESP32-S3", "Winner"),
]

RECOGNITION = [
    ("Winner", "ETL Enduraverse 2026", "DreamVision"),
    ("Competed", "Meta PyTorch OpenEnv Hackathon", "SQLAnalyst-Env"),
    ("Accepted", "Built with Claude: Life Sciences", "Claim Robustness Auditor"),
    ("Selected", "Google DeepMind Bangalore Hackathon", ""),
    ("Selected", "USAII Global AI Hackathon", ""),
]

NOW = ("Project Engineer", "fastX Studio, AI client services", "Jun – Dec 2026")

TOOLKIT = [
    ("Languages", ["Python", "TypeScript", "Rust", "Kotlin", "C++"]),
    ("AI", ["LangGraph", "Gemini", "Groq", "LLaVA + QLoRA"]),
    ("Backend", ["FastAPI", "PostgreSQL", "PostGIS", "Redis", "Docker"]),
    ("Frontend", ["Next.js", "React", "Tailwind", "Three.js"]),
]


# ── Font: measuring and embedding ──
class Font:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._metrics: dict[int, tuple[dict[int, str], dict[str, tuple[int, int]], int]] = {}

    def _instance(self, weight: int):
        if weight not in self._metrics:
            f = instancer.instantiateVariableFont(TTFont(self.path), {"wght": weight})
            self._metrics[weight] = (f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm)
        return self._metrics[weight]

    def width(self, text: str, size: float, weight: int = 400, tracking: float = 0) -> float:
        cmap, hmtx, upem = self._instance(weight)
        missing = [c for c in text if ord(c) not in cmap]
        if missing:
            raise ValueError(f"glyphs missing from Geist: {missing!r} in {text!r}")
        adv = sum(hmtx[cmap[ord(c)]][0] for c in text)
        return adv * size / upem + tracking * max(len(text) - 1, 0)

    def data_uri(self, chars: str) -> str:
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga", "calt"]
        opts.name_IDs = []
        opts.notdef_outline = True
        font = TTFont(self.path)
        sub = subset.Subsetter(opts)
        sub.populate(text=chars + " ")
        sub.subset(font)
        buf = io.BytesIO()
        font.flavor = "woff2"
        font.save(buf)
        return "data:font/woff2;base64," + base64.b64encode(buf.getvalue()).decode()


GEIST = Font(FONT)


class Svg:
    """Collects text runs so the embedded font subset covers exactly what is drawn."""

    def __init__(self, height: float, label: str, motion: bool = False) -> None:
        self.height = height
        self.label = label
        self.motion = motion
        self.parts: list[str] = []
        self.chars: set[str] = set()

    def text(self, x: float, y: float, s: str, cls: str, *, size: float, weight: int = 400,
             tracking: float = 0, anchor: str = "start", extra: str = "") -> float:
        self.chars.update(s)
        width = GEIST.width(s, size, weight, tracking)
        ls = f' letter-spacing="{tracking}"' if tracking else ""
        an = f' text-anchor="{anchor}"' if anchor != "start" else ""
        self.parts.append(
            f'<text x="{x:g}" y="{y:g}" class="{cls}" font-size="{size:g}" font-weight="{weight}"{ls}{an}{extra}>'
            f"{escape(s)}</text>"
        )
        return width

    def raw(self, s: str) -> None:
        self.parts.append(s)

    def rule(self, y: float, x1: float = 0, x2: float = W) -> None:
        self.parts.append(f'<path class="rule" d="M{x1:g} {y + 0.5:g}H{x2:g}"/>')

    def arrow(self, x: float, y: float, cls: str = "faint") -> None:
        # A 10px north-east arrow drawn as strokes; Geist's latin subset has no ↗.
        self.parts.append(
            f'<path class="{cls}-stroke" d="M{x:g} {y + 10:g}L{x + 10:g} {y:g}M{x + 3:g} {y:g}H{x + 10:g}V{y + 7:g}" '
            'fill="none" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def render(self, width: int = W) -> str:
        def palette(t: dict[str, str]) -> str:
            return (
                f".fg {{ fill: {t['fg']}; }} .muted {{ fill: {t['muted']}; }} .faint {{ fill: {t['faint']}; }}"
                f".accent {{ fill: {t['accent']}; }} .rule {{ stroke: {t['rule']}; }}"
                f".faint-stroke {{ stroke: {t['faint']}; }}"
            )

        motion = ""
        if self.motion:
            motion = (
                "@media (prefers-reduced-motion: no-preference) {"
                ".in { opacity: 0; animation: in .9s cubic-bezier(.22,1,.36,1) forwards; }"
                ".d1 { animation-delay: .08s; } .d2 { animation-delay: .22s; }"
                ".d3 { animation-delay: .36s; } .d4 { animation-delay: .5s; }"
                ".draw { stroke-dasharray: 880; stroke-dashoffset: 880; animation: draw 1.4s cubic-bezier(.22,1,.36,1) .5s forwards; }"
                "@keyframes in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }"
                "@keyframes draw { to { stroke-dashoffset: 0; } }"
                "}"
            )
        # One file serves both themes. An SVG in <img> resolves prefers-color-scheme
        # against the embedding page's color-scheme, which GitHub sets from the
        # viewer's GitHub theme, so this tracks GitHub and not only the OS.
        style = (
            f"@font-face {{ font-family: 'Geist'; font-weight: 100 900; "
            f"src: url({GEIST.data_uri(''.join(sorted(self.chars)))}) format('woff2'); }}"
            "text { font-family: 'Geist', ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif; "
            "font-kerning: normal; }"
            ".rule { stroke-width: 1; fill: none; }"
            + palette(THEMES["light"])
            + "@media (prefers-color-scheme: dark) {" + palette(THEMES["dark"]) + "}"
            + motion
        )
        h = f"{self.height:g}"
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="0 0 {width} {h}" '
            f'role="img" aria-label="{escape(self.label)}">'
            f"<title>{escape(self.label)}</title><style>{style}</style>"
            + "".join(self.parts)
            + "</svg>\n"
        )


def write(name: str, svg: Svg, width: int = W) -> None:
    (OUT / f"{name}.svg").write_text(svg.render(width), encoding="utf-8")


# ── Graphics ──
def header() -> Svg:
    s = Svg(248, f"{NAME}, AI engineer. " + " ".join(STATEMENT), motion=True)
    s.raw('<g class="in d1">')
    s.raw('<circle class="accent" cx="4" cy="35" r="4"/>')
    s.text(18, 40, EYEBROW, "muted", size=13, weight=500, tracking=1.6)
    s.raw("</g>")
    s.text(-3, 118, NAME, "fg in d2", size=76, weight=600, tracking=-3.2)
    for i, line in enumerate(STATEMENT):
        w = s.text(0, 172 + i * 30, line, "muted in d3", size=22, weight=400, tracking=-0.3)
        assert w < W, line
    s.raw(f'<path class="rule draw" d="M0 247.5H{W}"/>')
    return s


def link(label: str) -> tuple[Svg, int]:
    """A text link sized to its content, so several sit side by side on one line."""
    s = Svg(36, label)
    w = s.text(0, 23, label, "fg", size=15, weight=500)
    s.arrow(w + 6, 11, "faint")
    return s, int(w + 6 + 12 + 2)


def section(label: str) -> Svg:
    s = Svg(72, label)
    s.text(0, 52, label.upper(), "muted", size=12, weight=500, tracking=1.8)
    return s


def work_row(i: int, item: Work) -> Svg:
    s = Svg(92, f"{item.name}: {item.line} ({item.tags})")
    s.rule(0)
    s.text(0, 40, f"{i:02d}", "faint", size=13, weight=500, tracking=0.4)
    name_w = s.text(48, 40, item.name, "fg", size=19, weight=600, tracking=-0.3)
    s.arrow(W - 10, 29, "faint")
    tags_w = s.text(W - 26, 40, item.tags, "muted", size=13, weight=400, anchor="end")
    right_edge = 48 + name_w
    if item.note:
        x = 48 + name_w + 14
        s.raw(f'<circle class="accent" cx="{x + 3:g}" cy="35" r="3"/>')
        note_w = s.text(x + 12, 40, item.note, "fg", size=13, weight=500)
        right_edge = x + 12 + note_w
    assert right_edge + 24 < W - 26 - tags_w, f"{item.slug}: name collides with tags"
    line_w = s.text(48, 68, item.line, "muted", size=15.5, weight=400)
    assert 48 + line_w < W, f"{item.slug}: description overflows"
    return s


def recognition() -> Svg:
    rows = len(RECOGNITION) + 1
    row_h = 48
    s = Svg(rows * row_h + 1, "Recognition: " + "; ".join(f"{a} — {b}" for a, b, _ in RECOGNITION))
    entries = [(k, t, d, k == "Winner") for k, t, d in RECOGNITION]
    for i, (kind, title, detail, hot) in enumerate(entries):
        y = i * row_h
        s.rule(y)
        if hot:
            s.raw(f'<circle class="accent" cx="3" cy="{y + 25:g}" r="3"/>')
        s.text(14 if hot else 0, y + 30, kind, "fg" if hot else "muted", size=14, weight=500)
        title_w = s.text(160, y + 30, title, "fg", size=15.5, weight=500)
        if detail:
            d_w = s.text(W, y + 30, detail, "muted", size=14, anchor="end")
            assert 160 + title_w + 24 < W - d_w, title
    y = len(entries) * row_h
    s.rule(y)
    s.text(0, y + 30, "Now", "muted", size=14, weight=500)
    t_w = s.text(160, y + 30, f"{NOW[0]}, {NOW[1]}", "fg", size=15.5, weight=500)
    d_w = s.text(W, y + 30, NOW[2], "muted", size=14, anchor="end")
    assert 160 + t_w + 24 < W - d_w
    s.rule(rows * row_h)
    return s


def toolkit() -> Svg:
    cols = len(TOOLKIT)
    col_w = W / cols
    longest = max(len(items) for _, items in TOOLKIT)
    s = Svg(44 + longest * 28 + 12, "Toolkit: " + "; ".join(f"{h}: {', '.join(i)}" for h, i in TOOLKIT))
    s.rule(0)
    for c, (head, items) in enumerate(TOOLKIT):
        x = c * col_w
        s.text(x, 34, head, "muted", size=13, weight=500)
        for r, item in enumerate(items):
            w = s.text(x, 66 + r * 28, item, "fg", size=15.5, weight=400)
            assert w < col_w - 12, item
    return s


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    write("header", header())
    for slug, label, _ in LINKS:
        svg, width = link(label)
        write(f"link-{slug}", svg, width)
    write("section-work", section("Selected work"))
    write("section-recognition", section("Recognition"))
    write("section-toolkit", section("Toolkit"))
    for i, item in enumerate(WORK, 1):
        row = work_row(i, item)
        if i == len(WORK):
            row.height += 1
            row.rule(92)
        write(f"work-{item.slug}", row)
    write("recognition", recognition())
    write("toolkit", toolkit())
    total = sum(p.stat().st_size for p in OUT.glob("*.svg"))
    print(f"wrote {len(list(OUT.glob('*.svg')))} svgs, {total / 1024:.0f} KiB")


if __name__ == "__main__":
    main()
