"""Build the investor page. Each figure draws one mark per case, from the published counts."""

import shutil
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "docs/design/investors"
LINKS = {
    "LIVE": "https://bohueilin.github.io/Kedalion/",
    "REPO": "https://github.com/bohueilin/Kedalion",
}


def marks(total, lit, columns, label, size=1.05, first=0):
    """One dot per case. `lit` dots are filled, starting at index `first`."""
    step = 20
    width, height = columns * step, -(-total // columns) * step
    dots = "".join(
        f'<circle class="{"on" if first <= i < first + lit else "off"}" '
        f'cx="{i % columns * step + 10}" cy="{i // columns * step + 10}" r="6.2"/>'
        for i in range(total)
    )
    return (
        f'<svg class="marks" viewBox="0 0 {width} {height}" width="{width * size:g}" '
        f'role="img" aria-label="{label}">{dots}</svg>'
    )


def shifted(total, early, label):
    """One tick per case. The first `early` ticks sit one step higher."""
    ticks = "".join(
        f'<path class="{name}" d="M{i * 6 + 3} {top}v32"/>'
        for i in range(total)
        for name, top in [("on", 4) if i < early else ("same", 28)]
    )
    return (
        f'<svg class="ticks" viewBox="0 0 {total * 6} 64" preserveAspectRatio="none" '
        f'role="img" aria-label="{label}">{ticks}</svg>'
    )


def figures():
    return {
        "BALL_IDEAL": marks(48, 2, 12, "48 trials, 2 filled", first=20),
        "BALL_FIXED": marks(48, 0, 12, "48 trials, none filled"),
        "POLICY": marks(12, 12, 12, "12 policies, all 12 filled"),
        "CARD_A": marks(128, 128, 32, "128 cards, all accepted"),
        "CARD_B": marks(128, 0, 32, "128 cards, none accepted"),
        "CAM_A": marks(25, 25, 25, "25 cases, all noticed at once"),
        "CAM_B": marks(25, 0, 25, "25 cases, none noticed"),
        "REACH": marks(16, 8, 16, "16 cases, 8 filled", size=0.75),
        "ROUTE": marks(80, 4, 40, "80 attempts, 4 filled", size=0.6),
        "FIX": shifted(175, 50, "175 cases: 50 reacted one step earlier, 125 were unchanged"),
    }


def build(destination):
    html = (SOURCE / "page.html.in").read_text()
    for name, value in {**figures(), **LINKS}.items():
        if "{{" + name + "}}" not in html:
            raise ValueError(f"The page no longer uses {name}")
        html = html.replace("{{" + name + "}}", value)
    if "{{" in html:
        raise ValueError("The page has an unfilled slot")
    (destination / "investors.html").write_text(html)
    for name in ("investors.css", "investors.js", "investors-card.png"):
        shutil.copyfile(SOURCE / name, destination / name)
    shutil.copytree(SOURCE / "fonts", destination / "fonts", dirs_exist_ok=True)
