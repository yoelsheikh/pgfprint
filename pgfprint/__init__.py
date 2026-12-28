"""PGFPlots PDF and SVG exports from ordinary Matplotlib figures."""
from io import BytesIO

import matplotlib as mpl
from cycler import cycler

from ._compile import RenderError, compile_pdf, compile_svg, output_path, write_output
from ._plot import COLORS, UnsupportedPlot, document

__all__ = ["savepdf", "savesvg", "style", "compile_pdf", "compile_svg",
           "RenderError", "UnsupportedPlot"]
__version__ = "0.1.1"


def style():
    """Optional context for blue and slate colors in Matplotlib previews too."""
    return mpl.rc_context({"axes.prop_cycle": cycler(color=COLORS),
                           "font.family": "serif", "mathtext.fontset": "cm",
                           "axes.grid": False, "pdf.fonttype": 42})


def savepdf(filename, fig=None, *, engine="auto", palette="blue", width=None,
            height=None, grid=None, timeout=90, cache=True):
    """Save a Figure or Axes as PDF. Omit fig to use the current figure.

    Defaults to PGFPlots; engine='matplotlib' exports without TeX.
    Dimensions are in inches. Only compile trusted labels.
    """
    return _save(filename, fig, "pdf", engine=engine, palette=palette,
                 width=width, height=height, grid=grid, timeout=timeout, cache=cache)


def savesvg(filename, fig=None, *, engine="auto", palette="blue", width=None,
            height=None, grid=None, timeout=90, cache=True):
    """Save a Figure or Axes as SVG, with the same options as savepdf.

    Defaults to PGFPlots plus dvisvgm, with text outlined for portability.
    Use engine='matplotlib' to export without TeX or dvisvgm.
    """
    return _save(filename, fig, "svg", engine=engine, palette=palette,
                 width=width, height=height, grid=grid, timeout=timeout, cache=cache)


def _save(filename, fig, fmt, *, engine, palette, width, height, grid, timeout, cache):
    path = output_path(filename, "." + fmt)
    if fig is None:
        from matplotlib import pyplot as plt
        if not plt.get_fignums():
            raise ValueError(f"Create a Matplotlib figure before calling save{fmt}.")
        fig = plt.gcf()
    if engine == "matplotlib":
        if width is not None or height is not None or grid is not None:
            raise ValueError(f"For native {fmt.upper()} set size and grid on the Matplotlib figure.")
        stream = BytesIO()
        with mpl.rc_context({"pdf.fonttype": 42, "svg.fonttype": "path"}):
            fig.get_figure().savefig(stream, format=fmt, bbox_inches="tight")
        return write_output(path, stream.getvalue())
    source = document(fig, palette=palette, width=width, height=height, grid=grid)
    compile_output = compile_pdf if fmt == "pdf" else compile_svg
    return compile_output(source, path, engine=engine, timeout=timeout, cache=cache)
