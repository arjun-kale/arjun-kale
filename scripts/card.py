"""Render the neofetch-style profile card with live GitHub stats.

    GITHUB_TOKEN=... python3 scripts/card.py

Standard library only, so the daily workflow needs no install step. Stats cover
public repositories only, so a local run with a personal token and the CI run
with the workflow token produce the same numbers. Any API failure exits non-zero
instead of publishing partial counts; the previous card then stays in place.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eclipse  # noqa: E402  (sibling module; keeps the workflow dependency-free)

LOGIN = "arjun-kale"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

# ── Card content (static part) ──
TITLE = "arjun@kale"
INFO: list[tuple[str, str] | None] = [
    ("OS", "Linux, Android"),
    ("Host", "MIT Chhatrapati Sambhajinagar"),
    ("Kernel", "Computer Science, class of 2028"),
    ("Role", "AI Engineer"),
    None,
    ("Languages", "Python, TypeScript, Rust, Kotlin, C++"),
    ("Stack.Backend", "FastAPI, PostgreSQL, Redis, Docker"),
    ("Stack.Frontend", "Next.js, React, Tailwind, Three.js"),
    None,
    ("Projects.Desktop", "HyperLink, Voxy"),
    ("Projects.Web", "SatQuery, A.E.G.I.S"),
    ("Projects.Hardware", "DreamVision"),
]
CONTACT = [
    ("Email", "connectwitharjun7@gmail.com"),
    ("LinkedIn", "kalearjun"),
    ("X", "kalearjun7"),
]

# ── Layout: a terminal grid, 16px glyphs on 20px lines ──
FONT_SIZE, LINE_H = 16, 20
ART_X, INFO_X, TOP = 15, 405, 30
INFO_COLS = 60
WIDTH = 1000
FRAME_SECONDS = 0.15

# GitHub's Primer syntax colours, so the card sits naturally on either theme.
THEMES = {
    "dark": {"bg": "#161b22", "text": "#c9d1d9", "key": "#ffa657", "value": "#a5d6ff",
             "add": "#3fb950", "del": "#f85149", "cc": "#616e7f"},
    "light": {"bg": "#f6f8fa", "text": "#24292f", "key": "#953800", "value": "#0a3069",
              "add": "#1a7f37", "del": "#cf222e", "cc": "#c2cfde"},
}


# ── GitHub API ──
class ApiError(RuntimeError):
    pass


def _request(url: str, token: str, body: dict | None = None) -> tuple[int, object]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-card",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise ApiError(f"{url}: HTTP {e.code} {e.read()[:200]!r}") from e


def graphql(token: str, query: str, variables: dict) -> dict:
    _, data = _request("https://api.github.com/graphql", token, {"query": query, "variables": variables})
    assert isinstance(data, dict)
    if data.get("errors"):
        raise ApiError(f"graphql: {data['errors']}")
    return data["data"]


def contributor_stats(token: str, repo: str) -> tuple[int, int, int]:
    """(commits, additions, deletions) by LOGIN in one repo.

    GitHub computes these stats lazily and answers 202 until they are ready.
    """
    url = f"https://api.github.com/repos/{repo}/stats/contributors"
    for attempt in range(10):
        status, data = _request(url, token)
        if status == 204:  # empty repository
            return 0, 0, 0
        if status == 200 and isinstance(data, list):
            for entry in data:
                if (entry.get("author") or {}).get("login", "").lower() == LOGIN.lower():
                    weeks = entry["weeks"]
                    return entry["total"], sum(w["a"] for w in weeks), sum(w["d"] for w in weeks)
            return 0, 0, 0
        time.sleep(2 + attempt)
    raise ApiError(f"{repo}: contributor stats still computing after retries")


QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes { nameWithOwner stargazerCount isFork isEmpty }
    }
    repositoriesContributedTo(first: 1, privacy: PUBLIC, includeUserRepositories: true,
                              contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) {
      totalCount
    }
  }
}
"""


def fetch_stats(token: str) -> dict[str, int]:
    user = graphql(token, QUERY, {"login": LOGIN})["user"]
    repos = user["repositories"]
    if repos["totalCount"] > len(repos["nodes"]):
        raise ApiError("more than 100 repositories: add pagination")
    commits = adds = dels = 0
    for node in repos["nodes"]:
        if node["isFork"] or node["isEmpty"]:
            continue
        c, a, d = contributor_stats(token, node["nameWithOwner"])
        commits, adds, dels = commits + c, adds + a, dels + d
    return {
        "repos": repos["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "stars": sum(n["stargazerCount"] for n in repos["nodes"]),
        "followers": user["followers"]["totalCount"],
        "commits": commits,
        "adds": adds,
        "dels": dels,
    }


# ── Rendering ──
Span = tuple[str, str]  # (css class, text)


def pair(key: str, value: str, width: int, value_cls: str = "value") -> list[Span]:
    """'. Key: ...... value' padded with dot leaders to exactly `width` cells."""
    gap = width - (2 + len(key) + 1) - len(value)
    if gap < 3:
        raise ValueError(f"{key!r}: value too long for {width} columns")
    return [("cc", ". "), ("key", f"{key}:"), ("cc", " " + "." * (gap - 2) + " "), (value_cls, value)]


def rule(title: str) -> list[Span]:
    return [("text", f"- {title} "), ("cc", "─" * (INFO_COLS - len(title) - 3))]


def info_lines(stats: dict[str, int]) -> list[list[Span]]:
    lines: list[list[Span]] = [[("text", f"{TITLE} "), ("cc", "─" * (INFO_COLS - len(TITLE) - 1))]]
    for item in INFO:
        lines.append([] if item is None else pair(*item, INFO_COLS))
    lines.append(rule("Contact"))
    lines += [pair(k, v, INFO_COLS) for k, v in CONTACT]
    lines.append(rule("GitHub Stats"))
    left = 34
    lines.append(
        pair("Repos", f"{stats['repos']:,} {{Contributed: {stats['contributed']:,}}}", left)
        + [("cc", " | ")]
        + pair("Stars", f"{stats['stars']:,}", INFO_COLS - left - 1)[1:]
    )
    lines.append(
        pair("Commits", f"{stats['commits']:,}", left)
        + [("cc", " | ")]
        + pair("Followers", f"{stats['followers']:,}", INFO_COLS - left - 1)[1:]
    )
    net = stats["adds"] - stats["dels"]
    loc = [("value", f"{net:,} ( "), ("add", f"{stats['adds']:,}++"), ("value", ", "),
           ("del", f"{stats['dels']:,}--"), ("value", " )")]
    loc_text = "".join(t for _, t in loc)
    lines.append(pair("Lines of Code on GitHub", loc_text, INFO_COLS)[:3] + loc)
    for spans in lines:
        n = sum(len(t) for _, t in spans)
        if spans and n != INFO_COLS:
            raise ValueError(f"line is {n} columns, expected {INFO_COLS}: {''.join(t for _, t in spans)!r}")
    return lines


def render(theme: str, frames: list[list[str]], lines: list[list[Span]], alt: str) -> str:
    t = THEMES[theme]
    rows = max(max(len(f) for f in frames), len(lines))
    height = TOP + (rows - 1) * LINE_H + 25
    n = len(frames)
    loop = n * FRAME_SECONDS
    # Each frame is visible for one step of the loop; with reduced motion only frame 0 shows.
    css = (
        "text, tspan { white-space: pre; }"
        f".text {{ fill: {t['text']}; }} .key {{ fill: {t['key']}; }} .value {{ fill: {t['value']}; }}"
        f".add {{ fill: {t['add']}; }} .del {{ fill: {t['del']}; }} .cc {{ fill: {t['cc']}; }}"
        f".f {{ opacity: 0; animation: frame {loop:g}s step-end infinite; }}"
        f"@keyframes frame {{ 0% {{ opacity: 1; }} {100 / n:.4f}% {{ opacity: 0; }} 100% {{ opacity: 0; }} }}"
        "@media (prefers-reduced-motion: reduce) { .f { animation: none; } .f0 { opacity: 1; } }"
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" font-size="{FONT_SIZE}" '
        "font-family=\"ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', "
        "'Liberation Mono', monospace\" role=\"img\" "
        f'aria-label="{escape(alt)}">',
        f"<title>{escape(alt)}</title><style>{css}</style>",
        f'<rect width="{WIDTH}" height="{height}" rx="15" fill="{t["bg"]}"/>',
    ]
    for k, art in enumerate(frames):
        out.append(f'<text class="text f f{k}" style="animation-delay: {k * FRAME_SECONDS:.2f}s">')
        for i, row in enumerate(art):
            if row:
                out.append(f'<tspan x="{ART_X}" y="{TOP + i * LINE_H}">{escape(row)}</tspan>')
        out.append("</text>")
    out.append("<text>")
    for i, spans in enumerate(lines):
        if not spans:
            continue
        y = TOP + i * LINE_H
        inner = "".join(f'<tspan class="{c}">{escape(s)}</tspan>' for c, s in spans)
        out.append(f'<tspan x="{INFO_X}" y="{y}">{inner}</tspan>')
    out.append("</text></svg>\n")
    return "\n".join(out)


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 1
    try:
        stats = fetch_stats(token)
    except ApiError as e:
        print(f"stats unavailable, card left unchanged: {e}", file=sys.stderr)
        return 1
    frames = eclipse.frames()
    lines = info_lines(stats)
    alt = (
        f"Arjun Kale, AI Engineer. Computer Science, class of 2028. "
        f"Languages: {dict(i for i in INFO if i)['Languages']}. Projects: HyperLink, Voxy, SatQuery, A.E.G.I.S, DreamVision. "
        f"{stats['repos']} public repos, {stats['commits']:,} commits, {stats['followers']} followers."
    )
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        (OUT / f"card-{theme}.svg").write_text(render(theme, frames, lines, alt), encoding="utf-8")
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    sys.exit(main())
