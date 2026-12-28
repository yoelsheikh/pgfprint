"""PGFPlots PDFs from ordinary Matplotlib figures."""
from io import BytesIO

import matplotlib as mpl
from cycler import cycler

from ._compile import RenderError, compile_pdf, output_path, write_pdf
from ._plot import COLORS, UnsupportedPlot, document

__all__ = ["savepdf", "style", "compile_pdf", "RenderError", "UnsupportedPlot"]
__version__ = "0.1.1"


def style():
    """Optional context for blue and slate colors in Matplotlib previews too."""
    return mpl.rc_context({"axes.prop_cycle": cycler(color=COLORS),
                           "font.family": "serif", "mathtext.fontset": "cm",
                           "axes.grid": False, "pdf.fonttype": 42})


def savepdf(filename, fig=None, *, engine="auto", palette="blue", width=None,
            height=None, grid=None, timeout=90, cache=True):
    """Save a Figure or Axes as a PDF and return its pathlib.Path.

    With no fig, use the active pyplot figure. Dimensions are in inches.
    The standard route typesets real PGFPlots axes. engine='matplotlib'
    delegates the entire figure to Matplotlib's PDF backend without TeX.
    Only compile trusted labels. See the README for supported artists.
    """
    path = output_path(filename)
    if fig is None:
        from matplotlib import pyplot as plt
        if not plt.get_fignums():
            raise ValueError("Create a Matplotlib figure before calling savepdf.")
        fig = plt.gcf()
    if engine == "matplotlib":
        if width is not None or height is not None or grid is not None:
            raise ValueError("For native PDF set size and grid on the Matplotlib figure.")
        stream = BytesIO()
        with mpl.rc_context({"pdf.fonttype": 42}):
            fig.get_figure().savefig(stream, format="pdf", bbox_inches="tight")
        return write_pdf(path, stream.getvalue())
    source = document(fig, palette=palette, width=width, height=height, grid=grid)
    return compile_pdf(source, path, engine=engine, timeout=timeout, cache=cache)
