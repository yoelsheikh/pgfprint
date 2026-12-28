import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pgfprint import RenderError, UnsupportedPlot, compile_pdf, savepdf, style
from pgfprint._plot import document


class TestExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(plt.close, "all")

    def check_pdf(self, path):
        self.assertTrue(path.read_bytes().startswith(b"%PDF-"))
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_native(self):
        fig, (a, b) = plt.subplots(1, 2)
        a.plot([0, 1])
        b.imshow([[1, 2], [0, 1]])
        with self.assertRaises(UnsupportedPlot):
            savepdf(self.root / "multi", fig)
        self.check_pdf(savepdf(self.root / "multi", fig, engine="matplotlib"))

    def test_style_and_labels(self):
        before = matplotlib.rcParams["axes.prop_cycle"]
        with style():
            fig, ax = plt.subplots()
            ax.plot([0, 1], color="#ff7f0e")
            ax.set(xlabel="test_1 & 50%", ylabel=r"\(x_2\)")
            ax.invert_xaxis()
        self.assertEqual(before, matplotlib.rcParams["axes.prop_cycle"])
        tex = document(ax, palette="blue", width=4, height=3, grid=True)
        for part in (r"test\_1 \& 50\%", r"\(x_2\)", "064DA5", "x dir=reverse", "grid=major"):
            self.assertIn(part, tex)
        self.assertNotIn("FF7F0E", tex)

    def test_missing_compiler(self):
        plt.plot([1, 2])
        with patch("pgfprint._compile.shutil.which", return_value=None):
            with self.assertRaisesRegex(RenderError, "TeX Live"):
                savepdf(self.root / "test")
        self.assertFalse(list(self.root.iterdir()))

    def test_invalid_filename(self):
        with self.assertRaises(ValueError):
            savepdf(self.root / "output.txt")

    @unittest.skipUnless(shutil.which("pdflatex"), "requires pdflatex")
    def test_failed_build_preserves_previous_file(self):
        path = self.root / "kept.pdf"
        path.write_bytes(b"old content")
        with self.assertRaises(RenderError):
            compile_pdf(r"\documentclass{article}\begin{document}\undefinedcommandxyz\end{document}", path)
        self.assertEqual(path.read_bytes(), b"old content")
        self.assertEqual(list(self.root.iterdir()), [path])

    @unittest.skipUnless(shutil.which("pdflatex"), "requires pdflatex")
    def test_lines_and_fill(self):
        fig, ax = plt.subplots()
        ax.plot([0, 1, 2], [0, 1, 4], "o--", label=r"\(x^2\)")
        ax.fill_between([0, 1, 2], 0, [0, 1, 4], alpha=.12)
        ax.set_ylabel("Fraction (%)")
        ax.legend(loc="upper left")
        path = savepdf(self.root / "curve")
        self.assertEqual(path.name, "curve.pdf")
        self.check_pdf(path)
        with patch("pgfprint._compile.subprocess.run", side_effect=AssertionError):
            self.check_pdf(savepdf(path, fig))

    @unittest.skipUnless(shutil.which("pdflatex"), "requires pdflatex")
    def test_3d_after_draw(self):
        ax = plt.figure().add_subplot(projection="3d")
        t = np.linspace(0, 1, 10)
        ax.plot(t, t**2, 1-t)
        ax.scatter(t, t**2, 1-t)
        ax.set_ylabel(r"\(x_2\)")
        ax.figure.canvas.draw()
        source = document(ax, palette="blue", width=None, height=None, grid=None)
        self.assertIn("ylabel style={rotate=-90}", source)
        self.assertNotIn("y dir=reverse", source)
        self.check_pdf(savepdf(self.root / "line3d", ax))

    @unittest.skipUnless(shutil.which("pdflatex"), "requires pdflatex")
    def test_surface(self):
        ax = plt.figure().add_subplot(projection="3d")
        x, y = np.meshgrid(np.arange(6), np.arange(5))
        ax.plot_surface(x, y, x*y)
        self.check_pdf(savepdf(self.root / "surface", ax))


if __name__ == "__main__":
    unittest.main()
