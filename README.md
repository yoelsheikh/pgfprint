# pgfprint

Export a Matplotlib plot as a standalone vector PDF typeset by PGFPlots. Keep your plotting code and change the export call. The default palette uses blue, slate and ink.

| [2D bounds](gallery/curves.pdf) | [3D surface](gallery/surface.pdf) |
| --- | --- |
| ![Projected arch and box range](gallery/curves.png) | ![Blue surface](gallery/surface.png) |

## Install

Use Python 3.10 or later. From the extracted repository, run

```sh
python -m pip install .
```

If you have the wheel, install it directly with `python -m pip install ./pgfprint-0.1.1-py3-none-any.whl`.

For PGFPlots, install a TeX distribution separately. Make sure `pdflatex --version` works from your Python terminal. The distribution needs PGFPlots 1.18 or newer, PGF/TikZ, standalone and amsmath.

- Windows — Install MiKTeX or TeX Live. Use the package manager to install the packages above and restart the terminal.
- macOS — A full MacTeX installation includes the required packages.
- Ubuntu or Debian — Run `sudo apt install texlive-latex-extra texlive-pictures` on a release with a recent TeX Live.

## Quick start

```python
import matplotlib.pyplot as plt
import numpy as np
from pgfprint import savepdf

x = np.linspace(0, 1, 100)
fig, ax = plt.subplots(figsize=(4.8, 3.1))
ax.plot(x, x**2, label=r"\(x^2\)")
ax.plot(x, x, "--", label=r"\(x\)")
ax.set(xlabel="Input", ylabel="Output")
ax.legend(loc="upper left")
savepdf("curves.pdf", fig)
```

For an existing plot, call `savepdf("figure.pdf")` before `plt.show()` to use the current figure. Pass a single Axes to export one panel, for example `savepdf("left.pdf", axs[0])`.

### 3D

```python
import matplotlib.pyplot as plt
import numpy as np
from pgfprint import savepdf

t = np.linspace(0, 1, 120)
fig = plt.figure(figsize=(5, 3.8))
ax = fig.add_subplot(projection="3d")
ax.plot(t, 1-t, .5 + 2*t*(1-t), lw=2)
ax.set(xlabel=r"\(x_1\)", ylabel=r"\(x_2\)", zlabel=r"\(x_3\)")
ax.view_init(elev=18, azim=-60)
savepdf("arch.pdf", fig)
```

### Fast export without TeX

For a complex figure or an immediate preview, use Matplotlib's native PDF backend. It exports the entire figure with the existing Matplotlib layout and colors. For the blue cycle, create the plot inside the style context.

```python
import matplotlib.pyplot as plt
from pgfprint import savepdf, style

with style():
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [1, 3, 2])
    ax.plot([0, 1, 2], [2, 1, 3])
    savepdf("preview.pdf", fig, engine="matplotlib")
```

## Export options

`savepdf(filename, fig=None, *, engine="auto", palette="blue", width=None, height=None, grid=None, timeout=90, cache=True)` returns a `pathlib.Path`. Missing directories are created and a missing extension becomes `.pdf`. Each build uses a temporary directory. Only a successful build replaces the destination.

| Option | Behavior |
| --- | --- |
| `engine` | `auto` finds pdflatex, lualatex or xelatex in that order. Choose one explicitly or use `matplotlib` for native export. |
| `palette` | `blue` maps each distinct series color to the next of six shades. `original` preserves line, scatter, bar and band colors. Surfaces always use the blue gradient. |
| `width`, `height` | PGFPlots dimensions in inches, each greater than 1. Defaults follow the figure size. The final page is cropped around the content including labels. |
| `grid` | Set to True or False to override the PGFPlots grid. By default 2D follows the plot and 3D has no grid. |
| `timeout`, `cache` | Limit compiler time in seconds. Reuse up to eight identical builds in memory during the same Python session. Set `cache=False` after a TeX configuration change. |

## Conversion scope

PGFPlots rebuilds the axes from numerical data. It chooses its own automatic ticks, spacing, fonts and projection. Review the result before publication.

- One Cartesian Axes at a time. Supports ordinary lines, common line markers, uniform scatter, bars, filled bands, linear and log axes, fixed ticks, titles, simple text in data coordinates and basic legends. Use a named legend corner for predictable placement.
- 3D supports curves, uniform scatter and rectangular meshgrid surfaces. Use `ax.plot_surface(X, Y, Z, rstride=1, cstride=1)` with a modest grid. Large meshes are expensive in TeX. Choose a smaller grid explicitly if needed. Matplotlib's internal 3D storage can vary with version.
- Scatter points use round markers. Artist styling, custom formatters, aspect ratios, depth sorting across objects and custom legend handles can differ. For multiple panels, heatmaps, colorbars, annotations, per-point colors or exact Matplotlib layout, use `engine="matplotlib"`. This mode takes size and grid from the figure.
- Most plain label punctuation is escaped. Use trusted inline TeX math, for example `r"\(a^\top M(\theta)\)"`. For Unicode symbols, prefer TeX commands. TeX compilation runs with shell escape disabled. Only compile trusted inputs.
- `UnsupportedPlot` identifies recognized conversion limitations. `RenderError` reports a missing compiler, timeout or LaTeX error. No silent renderer switch occurs.

## Reproduce the examples

Run from the repository root after installing the package.

```sh
python examples/gallery.py
python examples/arch.py
python -m unittest discover -s tests -v
```

