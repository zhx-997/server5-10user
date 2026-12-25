"""Rebuild the editable figures with Python 3 and Matplotlib. See the development guide."""
import argparse
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle

ROOT = Path(__file__).resolve().parents[1]
INK, DIM, GRID = "#182733", "#425665", "#9babb5"
BLUE, TEAL, RUST = "#165993", "#00675e", "#a13e11"
B, G, O, GRAY = "#e1effc", "#d8f2ea", "#ffe6ce", "#eff2f5"
WHITE = "#ffffff"
mpl.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "rtl-figures",
                     "font.family": ["DejaVu Sans", "Arial", "sans-serif"], "font.sans-serif": ["DejaVu Sans", "Arial"], "font.size": 12,
                     "axes.unicode_minus": False, "lines.solid_capstyle": "butt"})
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--proof", type=Path, help="Also render PNG proofs at README scale")
args = parser.parse_args()


def canvas(height):
    global fig, ax
    fig = plt.figure(figsize=(820 / 72, height / 72), facecolor=WHITE)
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 820), ylim=(height, 0))
    ax.set_axis_off()


def save(name, title):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Date": None, "Creator": "Matplotlib", "Title": title})
    if args.proof:
        args.proof.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.proof / (path.stem + ".png"), dpi=76)
    plt.close(fig)


def label(x, y, s, size=12, color=INK, bold=False, align="center", angle=0):
    ax.text(x, y, s, fontsize=size, ha=align, va="center", color=color,
            weight="bold" if bold else "normal", rotation=angle, linespacing=1.22, zorder=6)


def rect(x, y, w, h, face=WHITE, edge=INK, lw=1, ls="-", z=2):
    ax.add_patch(Rectangle((x, y), w, h, fc=face, ec=edge, lw=lw, ls=ls, zorder=z))


def box(x, y, w, h, title, detail="", face=WHITE, edge=INK, fs=12):
    rect(x, y, w, h, face, edge)
    mid = y + h / 2
    label(x + w / 2, mid - (8 if detail else 0), title, fs, bold=True)
    if detail:
        label(x + w / 2, mid + 8, detail, fs - 1, DIM)


def line(*points, color=INK, width=1.2, dashed=False, z=3):
    ax.plot(*zip(*points), color=color, lw=width, solid_joinstyle="miter",
            ls=(0, (4, 3)) if dashed else "-", zorder=z)


def arrow(*pts, color=INK, width=1.25, both=False, dashed=False, head=6):
    def tip(p, q):
        x, y = q
        dx, dy = x - p[0], y - p[1]
        k = head / (dx * dx + dy * dy)**0.5
        dx, dy = dx * k, dy * k
        ax.add_patch(Polygon([q, (x-dx+dy*.46, y-dy-dx*.46), (x-dx-dy*.46, y-dy+dx*.46)],
                             closed=True, color=color, linewidth=0, zorder=5))
    line(*pts, color=color, width=width, dashed=dashed)
    tip(pts[-2], pts[-1])
    if both:
        tip(pts[1], pts[0])


def dot(x, y, color=INK):
    ax.add_patch(Circle((x, y), 2.2, color=color, linewidth=0, zorder=5))


def panel(x, y, tag, heading):
    label(x, y, "(" + tag + ")", 15, INK, True, "left")
    label(x+32, y, heading, 15, INK, True, "left")


def architecture():
    canvas(482)
    panel(18, 22, "a", "E203 system integration")
    panel(341, 22, "b", "8 × 16 output-stationary array")
    line((321, 10), (321, 311), color=GRID, width=.8)
    box(18, 53, 107, 46, "E203", "RV32 firmware", B, BLUE)
    box(191, 53, 112, 46, "FC1 core", "128 MACs", G, TEAL)
    arrow((125, 77), (191, 77), color=RUST, both=True, dashed=True)
    label(158, 64, "NICE", 11.5, RUST, True)
    box(18, 135, 107, 44, "LSU / BIU", "CPU + NICE", B, BLUE)
    arrow((72, 99), (72, 135), both=True)
    arrow((247, 99), (247, 157), (125, 157), both=True, color=TEAL, width=1.7)
    label(182, 143, "ICB · 32 bit", 12, TEAL, True)
    box(18, 211, 139, 42, "Arbiter", "Panel fence + route", O, RUST)
    box(199, 211, 104, 42, "Loader", "X, W, bias", GRAY)
    arrow((72, 179), (72, 211), both=True)
    arrow((199, 232), (157, 232), both=True)
    box(18, 278, 285, 29, "512 KiB shared SRAM", face=GRAY)
    arrow((88, 253), (88, 278), both=True)
    label(101, 266, "32-bit system bus", 11.5, DIM, align="left")

    # Every square is one physical lane, not a sample of the array.
    box(445, 48, 256, 44, "Weight banks  ·  W[k, j]", "2 pages × 16 banks", B, BLUE)
    rect(342, 118, 67, 144, G, TEAL)
    label(375, 165, "X[i, k]", 12, TEAL, True)
    label(375, 196, "8 row\nbanks", 12)
    rect(744, 118, 58, 144, O, RUST)
    label(773, 164, "Y[i, j]", 12, RUST, True)
    label(773, 197, "2\npages", 11.5)
    rect(439, 114, 268, 152, "#f5f8fa", GRID, .8, z=1)
    for j in range(16):
        x = 453 + j * 16
        arrow((x, 92), (x, 120), color=BLUE, width=1, head=4.5)
        line((x, 120), (x, 253), color=BLUE, width=.75)
    for i in range(8):
        y = 127 + i * 18
        arrow((409, y), (447, y), color=TEAL, width=1, head=5)
        line((447, y), (694, y), color=TEAL, width=.8)
        arrow((699, y), (720, y), color=RUST, width=.9, head=4)
        for j in range(16):
            x = 453 + j * 16
            hot = (i, j) == (4, 10)
            rect(x-5.5, y-5.5, 11, 11, RUST if hot else WHITE, RUST if hot else INK, .85, z=4)
    ax.add_patch(Polygon([(720, 119), (731, 132), (731, 248), (720, 261)],
                         fc=O, ec=RUST, lw=1, zorder=4))
    arrow((731, 190), (744, 190), color=RUST, head=5)
    label(574, 283, "16 weights per cycle   ×   8 inputs per cycle", 12, INK, True)
    label(574, 301, "64 terms per dot product   ·   13 row tiles   ·   16 column groups", 11.5, DIM)
    line((18, 323), (802, 323), color=GRID, width=.8)
    panel(18, 345, "c", "One MAC lane")
    rect(200, 339, 11, 11, RUST, RUST)
    label(221, 345, "Selected lane in (b)", 11.5, DIM, align="left")
    label(20, 398, "X  F11", 12, TEAL, True, "left")
    label(20, 433, "W F16", 12, BLUE, True, "left")
    arrow((69, 398), (95, 398), color=TEAL)
    arrow((69, 433), (95, 433), color=BLUE)
    box(95, 385, 111, 61, "16 × 16 MUL", "Pipelined", B, BLUE, 11.5)
    arrow((206, 415), (255, 415))
    label(230, 402, "F27", 11.5)
    rect(255, 385, 188, 61, G, TEAL)
    label(349, 399, "40-bit accumulator", 12, TEAL, True)
    for i, s in enumerate(("13", "13", "14")):
        rect(266+56*i, 414, 54, 23, WHITE, TEAL, .9)
        label(293+56*i, 425, s, 11.5)
    arrow((349, 364), (349, 385), color=RUST)
    label(359, 369, "Bias on first term", 11.5, RUST, align="left")
    arrow((443, 415), (475, 415))
    box(475, 385, 105, 61, "Carry fold", "Final term", GRAY)
    arrow((580, 415), (613, 415))
    box(613, 385, 112, 61, "RNE + clip", "Shift by 16", O, RUST)
    arrow((725, 415), (752, 415), color=RUST)
    label(757, 415, "Y F11", 12, RUST, True, "left")
    arrow((415, 446), (415, 464), (284, 464), (284, 446), color=TEAL)
    save("docs/architecture.svg", "FC1 accelerator: system, parallel array and MAC lane")


def performance():
    from runpy import run_path
    data_dir = ROOT / "analysis" / "fc1"
    parse = run_path(str(data_dir / "compare.py"))["parse"]
    runs = [parse(data_dir / f"{s}.log") for s in ("p8", "p81", "p82")]
    fig_width, fig_height = 820, 310
    canvas(fig_height)
    legend = []
    for i, key in enumerate(("worst", "base")):
        for data in runs[1:]:
            if runs[0][key][1:] != data[key][1:]:
                raise ValueError("Traffic changed")
        a = fig.add_axes(((66+391*i)/fig_width, 53/fig_height, 335/fig_width, 194/fig_height))
        panel(50+391*i, 30, "ab"[i], key)
        for j,(name,color,marker,ls) in enumerate((("P8",DIM,"s","--"),("P8.1",BLUE,"^","-."),
                                                    ("P8.2",RUST,"o","-"))):
            cycles = [v/1000 for v in runs[j][key][0]]
            stroke, = a.plot(range(12), cycles, marker=marker, ls=ls, color=color, lw=1.75,
                             ms=6, mew=1.2, mfc=WHITE if j!=2 else color, label=name)
            if i==0:
                legend.append(stroke)
        a.set(xlim=(-.4,11.4), xticks=range(12), xlabel="Encoder layer")
        a.spines[["top","right"]].set_visible(False)
        a.spines[["bottom","left"]].set_color(INK)
        a.tick_params(axis="both", direction="out", length=3, colors=INK, labelsize=11)
        a.set_axisbelow(True)
        a.grid(axis="y", lw=.7, c="#d6dfe5")
        if not i:
            a.set_ylabel("Cycles per task (×1000)", labelpad=4)
            a0=a
        else:
            lo = min(a0.get_ylim()[0],a.get_ylim()[0])
            hi = max(a0.get_ylim()[1],a.get_ylim()[1])
            for axes in (a0,a):
                axes.set_ylim(lo-3,hi+3)
    fig.legend(handles=legend, loc="center right", bbox_to_anchor=(.984,.9), ncol=3,
               frameon=False, fontsize=12, handlelength=2.5, columnspacing=1.5)
    save("docs/performance.svg","FC1 cycles from load start to final write response, by encoder layer")


architecture()
performance()
