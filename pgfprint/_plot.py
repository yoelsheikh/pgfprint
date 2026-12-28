"""Matplotlib artists to PGFPlots. Keep data in its original coordinate system."""
import math
import re
import warnings

import numpy as np
from matplotlib import colors as mc
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection, PolyCollection
from matplotlib.container import BarContainer
from matplotlib.ticker import FixedLocator
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

COLORS = ["#064DA5", "#52697F", "#111C2B", "#538BC4", "#8796A8", "#273C62"]
ESCAPE = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_", "{": r"\{",
          "}": r"\}", "$": r"\$", "^": r"\textasciicircum{}",
          "~": r"\textasciitilde{}", "\\": r"\textbackslash{}",
          "−": "-", "°": r"\(^{\circ}\)", "π": r"\(\pi\)", "θ": r"\(\theta\)"}
MATH = re.compile(r"(\\\(.*?\\\)|(?<!\\)\$(?:\\.|[^$])+\$)")
MARKERS = {"o": "*", "s": "square*", "^": "triangle*", "D": "diamond*",
           "d": "diamond*", "+": "+", "x": "x", "*": "star", ".": "*", ",": "*"}
DASH = {"--": "dashed", ":": "dotted", "-.": "dashdotted"}


class UnsupportedPlot(ValueError):
    """An artist cannot safely be represented by this converter."""


def unsupported(what):
    raise UnsupportedPlot(f"Unsupported PGFPlots conversion for {what}. "
                          "Use engine='matplotlib' for the original figure.")


def label(text):
    """Escape ordinary text. Preserve trusted inline TeX math."""
    parts = MATH.split(str(text))
    for i in range(0, len(parts), 2):
        parts[i] = "".join(ESCAPE.get(c, c) for c in parts[i].replace("\n", " "))
    return "".join(parts)


def num(x):
    return format(float(x), ".13g") if np.isfinite(x) else "nan"


def coordinates(points):
    return "\n".join("(" + ",".join(num(x) for x in p) + ")" for p in points)


def array(values):
    return np.ma.asarray(values, dtype=float).filled(np.nan)


def _surface_grid(poly):
    # Matplotlib stores the perimeter of each quad, not the original meshgrid.
    # Fail explicitly if a release or a non-rectangular mesh has another layout.
    if hasattr(poly, "_faces"):
        faces = array(poly._faces)
    elif hasattr(poly, "_vec") and hasattr(poly, "_segslices"):
        if not all(s.stop - s.start == 4 for s in poly._segslices):
            unsupported("downsampled surface polygons (use rstride=1, cstride=1)")
        faces = array(poly._vec[:3].T).reshape(-1, 4, 3)
    else:
        unsupported("this Matplotlib surface format")
    if faces.ndim != 3 or faces.shape[1:] != (4, 3) or not np.isfinite(faces).all():
        unsupported("non-quadrilateral surfaces or missing values")
    vertices = np.unique(faces.reshape(-1, 3), axis=0)
    x, y = (np.unique(vertices[:, j]) for j in (0, 1))
    if len(vertices) != len(x)*len(y) or len(faces) != (len(x)-1)*(len(y)-1):
        unsupported("non-rectangular or incomplete surface")
    ix, iy = np.searchsorted(x, faces[:, :, 0]), np.searchsorted(y, faces[:, :, 1])
    if not (np.all(np.ptp(ix, axis=1) == 1) and np.all(np.ptp(iy, axis=1) == 1)):
        unsupported("irregular surface cells")
    cells = np.stack((iy.min(1), ix.min(1)), axis=1)
    if len(np.unique(cells, axis=0)) != len(faces):
        unsupported("overlapping surface cells")
    return vertices[np.lexsort((vertices[:, 0], vertices[:, 1]))], len(x)


def _axis_options(ax, dims, width, height, grid):
    opts = [f"width={width:.5g}in", f"height={height:.5g}in",
            "axis lines=box", "tick align=inside", "unbounded coords=jump",
            r"tick label style={font=\footnotesize}", r"label style={font=\small}",
            "axis line style={black!75,thin}", "tick style={black!60}",
            "grid style={black!13,thin}", "legend cell align=left",
            r"legend style={draw=none,fill=white,font=\footnotesize}"]
    if dims == 3:
        if getattr(ax, "roll", 0):
            unsupported("camera roll")
        opts += [f"view={{{num(ax.azim+90)}}}{{{num(ax.elev)}}}", "3d box=background", "ylabel style={rotate=-90}"]
    if grid is None:
        grid = (any(line.get_visible() for line in ax.get_xgridlines()+ax.get_ygridlines())
                if dims == 2 else False)
    opts.append("grid=major" if grid else "grid=none")
    if ax.get_title():
        opts.append("title={" + label(ax.get_title()) + "}")
    for key in "xyz"[:dims]:
        axis = getattr(ax, key+"axis")
        lo, hi = getattr(ax, "get_"+key+"lim")()
        if lo > hi:
            lo, hi = hi, lo
            opts.append(key+" dir=reverse")
        opts += [key+"min="+num(lo), key+"max="+num(hi)]
        if axis.get_scale() == "log":
            opts.append(key+"mode=log")
        elif axis.get_scale() != "linear":
            unsupported(axis.get_scale()+" axes")
        if axis.get_label_text():
            opts.append(key+"label={"+label(axis.get_label_text())+"}")
        locator = axis.get_major_locator()
        if isinstance(locator, FixedLocator) or type(locator).__name__ == "StrCategoryLocator":
            ticks = axis.get_majorticklocs()
            texts = axis.get_major_formatter().format_ticks(ticks)
            opts += [key+"tick={"+",".join(map(num, ticks))+"}",
                     key+"ticklabels={"+",".join("{"+label(t)+"}" for t in texts)+"}"]
    legend = ax.get_legend()
    if legend:
        corners = {1: "north east", 2: "north west", 3: "south west", 4: "south east"}
        loc = getattr(legend, "_loc", 0)
        if loc == 6 and getattr(legend, "_bbox_to_anchor", None) is not None:
            x, y = ax.transAxes.inverted().transform(legend.get_bbox_to_anchor().p0)
            opts.append("legend style={at={("+num(x)+","+num(y)+")},anchor=west,row sep=3pt}")
        else:
            opts.append("legend pos="+corners.get(loc, "north east"))
    return opts


class Plot:
    def __init__(self, ax, palette):
        self.ax = ax
        self.dim = 3 if ax.name == "3d" else 2
        self.colors = {}
        self.palette = palette
        self.lines = []
        self.labels = {}
        self.legend = ax.get_legend()
        if self.legend:
            handles, names = ax.get_legend_handles_labels()
            displayed = [t.get_text() for t in self.legend.get_texts()]
            if len(names) == len(displayed):
                self.labels = dict(zip(handles, displayed))
            else:
                self.labels = {h: n for h, n in zip(handles, names) if n in displayed}

    def color(self, value):
        key = mc.to_hex(value)
        if key not in self.colors:
            i = len(self.colors)
            value = key if self.palette == "original" else COLORS[i % len(COLORS)]
            self.colors[key] = (f"Series{i}", value[1:].upper())
        return self.colors[key][0]

    def plot(self, obj, data, opts, close=False):
        if not len(data):
            return
        if obj not in self.labels:
            opts.append("forget plot")
        cmd = r"\addplot3" if self.dim == 3 else r"\addplot"
        finish = " \\closedcycle;" if close else ";"
        self.lines.append(cmd+"["+",".join(opts)+"] coordinates {\n"+coordinates(data)+"\n}"+finish)
        if obj in self.labels:
            self.lines.append(r"\addlegendentry{"+label(self.labels.pop(obj))+"}")

    def line(self, obj):
        if self.dim == 3:
            data = np.column_stack([array(v) for v in obj.get_data_3d()])
        else:
            data = obj.get_xydata().copy()
            transform = obj.get_transform()
            if transform != self.ax.transData:
                data = self.ax.transData.inverted().transform(transform.transform(data))
        if obj.get_drawstyle() != "default":
            unsupported("step plots")
        opts = ["color="+self.color(obj.get_color()), "line width="+num(obj.get_linewidth())+"pt"]
        ls = obj.get_linestyle()
        if ls in DASH:
            opts.append(DASH[ls])
        elif ls in ("None", "", " "):
            opts.append("only marks")
        marker = obj.get_marker()
        if marker in (None, "None", "", " "):
            opts.append("no marks")
        elif marker in MARKERS:
            if obj.get_markevery() is not None:
                unsupported("markevery")
            mark = MARKERS[marker]
            if str(obj.get_markerfacecolor()).lower() == "none":
                mark = "o" if mark == "*" else mark.rstrip("*")
            opts += ["mark="+mark, "mark size="+num(obj.get_markersize()/2)+"pt"]
        else:
            unsupported(f"marker {marker!r}")
        if obj.get_alpha() is not None:
            opts.append("opacity="+num(obj.get_alpha()))
        self.plot(obj, data, opts)

    def collection(self, obj):
        if isinstance(obj, Poly3DCollection):
            data, cols = _surface_grid(obj)
            self.plot(obj, data, ["surf", "shader=interp", "z buffer=sort", "mesh/cols="+str(cols),
                                  "colormap={steel}{rgb255=(225,236,248) rgb255=(83,139,196) rgb255=(12,46,87)}"])
            return
        if not isinstance(obj, (PathCollection, PolyCollection)):
            unsupported(type(obj).__name__)
        # 3D depth shading expands a single face color after a canvas draw.
        colors = getattr(obj, "_facecolors", None) if self.dim == 3 else None
        if colors is None:
            colors = obj.get_facecolors()
        if not len(colors):
            colors = obj.get_edgecolors()
        if not len(colors):
            unsupported("invisible scatter markers")
        if obj.get_array() is not None or (len(colors) > 1 and not np.allclose(colors, colors[0])):
            unsupported("per-point colors")
        color = self.color(colors[0])
        opts = ["color="+color]
        if obj.get_alpha() is not None:
            opts.append("opacity="+num(obj.get_alpha()))
        if isinstance(obj, PathCollection):
            if self.dim == 3:
                if not hasattr(obj, "_offsets3d"):
                    unsupported("this 3D scatter format")
                data = np.column_stack([array(v) for v in obj._offsets3d])
            else:
                data = array(obj.get_offsets())
            sizes = obj.get_sizes()
            if len(sizes) > 1 and np.ptp(sizes):
                unsupported("variable marker sizes")
            radius = math.sqrt(sizes[0])/2 if len(sizes) else 2
            opts += ["only marks", "mark=*", "mark size="+num(radius)+"pt"]
            self.plot(obj, data, opts)
        elif self.dim == 2 and hasattr(obj, "get_paths"):
            for path in obj.get_paths():
                self.plot(obj, path.vertices, opts+["area legend", "draw=none", "fill="+color], True)
        else:
            unsupported(type(obj).__name__)

    def bars(self, bars):
        for rect in bars.patches:
            if not rect.get_visible():
                continue
            x, y, w, h = rect.get_bbox().bounds
            c = self.color(rect.get_facecolor())
            points = [(x,y), (x+w,y), (x+w,y+h), (x,y+h)]
            self.plot(bars, points, ["area legend", "draw=none", "fill="+c,
                                     "fill opacity="+num(rect.get_facecolor()[3])], True)

    def draw(self):
        ax = self.ax
        if ax.images or ax.artists or ax.child_axes or ax.tables:
            unsupported("images, extra artists, inset axes or tables")
        groups = [c for c in ax.containers if isinstance(c, BarContainer)]
        bar_patches = {p for group in groups for p in group.patches}
        if any(p.get_visible() and p not in bar_patches for p in ax.patches):
            unsupported("custom patches")
        jobs = [(g.patches[0].get_zorder(), self.bars, g) for g in groups if g.patches]
        for obj in ax.lines:
            if obj.get_visible():
                jobs.append((obj.get_zorder(), self.line, obj))
        for obj in ax.collections:
            if obj.get_visible():
                jobs.append((obj.get_zorder(), self.collection, obj))
        for _, fn, obj in sorted(jobs, key=lambda item: item[0]):
            fn(obj)
        if not self.lines:
            unsupported("empty axes")
        for t in ax.texts:
            if not t.get_visible():
                continue
            if type(t).__name__ == "Annotation" or t.get_rotation():
                unsupported("annotations or rotated text")
            if self.dim == 3 and hasattr(t, "get_position_3d"):
                p = t.get_position_3d()
            elif self.dim == 2 and t.get_transform() == ax.transData:
                p = t.get_position()
            else:
                unsupported("text outside data coordinates")
            self.lines.append(r"\node[font=\small] at (axis cs:"+",".join(map(num,p))+") {"+label(t.get_text())+"};")
        if self.labels:
            warnings.warn("Some legend handles could not be matched.", stacklevel=3)


def document(fig, *, palette, width, height, grid):
    if palette not in ("blue", "original"):
        raise ValueError("palette must be 'blue' or 'original'")
    if isinstance(fig, Axes):
        ax = fig
        fig = ax.get_figure()
    else:
        if len(fig.axes) != 1 or fig.texts or fig.legends:
            unsupported("multiple axes or figure-level labels (pass one Axes instead)")
        ax = fig.axes[0]
    if ax.name not in ("rectilinear", "3d"):
        unsupported(ax.name)
    w, h = fig.get_size_inches()
    width = float(w if width is None else width)
    height = float(h*width/w if height is None else height)
    if not (math.isfinite(width) and math.isfinite(height) and width > 1 and height > 1):
        raise ValueError("width and height must be finite inches larger than 1.")
    plot = Plot(ax, palette)
    opts = _axis_options(ax, plot.dim, width, height, grid)
    plot.draw()
    defines = [r"\definecolor{"+name+"}{HTML}{"+value+"}" for name, value in plot.colors.values()]
    return "\n".join([r"\documentclass[10pt,border=3pt]{standalone}",
                      r"\usepackage{amsmath,pgfplots}", r"\usetikzlibrary{plotmarks}",
                      r"\pgfplotsset{compat=1.18}", *defines, r"\begin{document}",
                      r"\begin{tikzpicture}", r"\begin{axis}["+",\n".join(opts)+"]",
                      *plot.lines, r"\end{axis}", r"\end{tikzpicture}", r"\end{document}"])
