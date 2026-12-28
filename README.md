# pgfprint

Export Matplotlib plots as vector PDF and SVG files with PGFPlots typography.

| PDF / SVG export | 3D plots |
| --- | --- |
| ![Curves](gallery/curves.png) | ![Surface](gallery/surface.png) |

## Install

Requires Python 3.10+. In Ubuntu / WSL:

```sh
sudo apt update
sudo apt install texlive-latex-extra texlive-pictures dvisvgm
python -m pip install .
```

On other systems, install TeX Live or MiKTeX with `pgfplots`, `standalone`, and
`amsmath`. Ensure a LaTeX compiler and PDF-capable `dvisvgm` are on your PATH.

## Export

```python
import matplotlib.pyplot as plt
from pgfprint import savepdf, savesvg

fig, ax = plt.subplots()
ax.plot([0, 1, 2], [0, 1, 4], label=r"$x^2$")
ax.set(xlabel="x", ylabel="y")
ax.legend()

savepdf("plot.pdf", fig)
savesvg("plot.svg", fig)
```

Omit `fig` to export the current plot, or pass one Axes to export a single panel.
Both functions return a `pathlib.Path` and create missing output directories.
SVG keeps the PGFPlots appearance, with text converted to paths.

For export without TeX or dvisvgm, or for complex Matplotlib layouts, pass
`engine="matplotlib"` to either function. Only compile trusted TeX labels.
