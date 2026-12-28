import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pgfprint import RenderError, UnsupportedPlot, compile_pdf, compile_svg, savepdf, savesvg, style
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


class TestSVGExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(plt.close, "all")

    def check_svg(self, path):
        root = ElementTree.parse(path).getroot()
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertTrue(root.findall(".//{http://www.w3.org/2000/svg}path"))
        return root

    def test_native_svg_supports_complex_figures(self):
        fig, (a, b) = plt.subplots(1, 2)
        a.plot([0, 1])
        b.imshow([[1, 2], [0, 1]])
        with self.assertRaises(UnsupportedPlot):
            savesvg(self.root / "multi", fig)
        path = savesvg(self.root / "multi", fig, engine="matplotlib")
        self.assertEqual(path.name, "multi.svg")
        self.check_svg(path)
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_current_figure_axes_and_directories(self):
        fig, ax = plt.subplots()
        ax.plot([0, 1, 2], [0, 1, 4])
        self.check_svg(savesvg(self.root / "nested" / "current", engine="matplotlib"))
        self.check_svg(savesvg(self.root / "axes.SVG", ax, engine="matplotlib"))

    def test_no_current_figure(self):
        plt.close("all")
        with self.assertRaisesRegex(ValueError, "Create a Matplotlib figure"):
            savesvg(self.root / "missing")
        self.assertFalse(list(self.root.iterdir()))

    def test_invalid_filenames_and_native_options(self):
        fig, ax = plt.subplots()
        ax.plot([0, 1])
        for save, suffix in ((savepdf, ".svg"), (savesvg, ".pdf")):
            with self.subTest(save=save.__name__):
                with self.assertRaises(ValueError):
                    save(self.root / ("wrong" + suffix), fig)
                for option in ({"width": 4}, {"height": 3}, {"grid": True}):
                    with self.assertRaisesRegex(ValueError, "set size and grid"):
                        save(self.root / "native", fig, engine="matplotlib", **option)
        with self.assertRaisesRegex(ValueError, "timeout must be positive"):
            compile_svg("unused", self.root / "timeout", timeout=0)
        self.assertFalse(list(self.root.iterdir()))

    def test_missing_converter(self):
        plt.plot([1, 2])
        with patch("pgfprint._compile.shutil.which", return_value=None):
            with self.assertRaisesRegex(RenderError, "No dvisvgm"):
                savesvg(self.root / "test")
        self.assertFalse(list(self.root.iterdir()))

    def test_failed_conversion_preserves_previous_file(self):
        path = self.root / "kept.svg"
        path.write_bytes(b"old content")
        with patch("pgfprint._compile._run", return_value=b"%PDF-test"), \
             patch("pgfprint._compile._compiler", return_value="pdflatex"), \
             patch("pgfprint._compile.shutil.which", return_value="dvisvgm"):
            for code in (0, 1):
                with self.subTest(returncode=code), \
                     patch("pgfprint._compile.subprocess.run") as run:
                    run.return_value.returncode = code
                    run.return_value.stdout = b"conversion error"
                    with self.assertRaisesRegex(RenderError, "SVG conversion failed"):
                        compile_svg("unused", path)
                    self.assertEqual(path.read_bytes(), b"old content")
            with patch("pgfprint._compile.subprocess.run",
                       side_effect=subprocess.TimeoutExpired("dvisvgm", 1)):
                with self.assertRaisesRegex(RenderError, "SVG conversion exceeded"):
                    compile_svg("unused", path, timeout=1)
            with patch("pgfprint._compile._convert_svg", return_value=b"<svg"):
                with self.assertRaisesRegex(RenderError, "Invalid SVG"):
                    compile_svg("unused", path)
        self.assertEqual(path.read_bytes(), b"old content")
        self.assertEqual(list(self.root.iterdir()), [path])

    @unittest.skipUnless(shutil.which("pdflatex") and shutil.which("dvisvgm"),
                         "requires pdflatex and dvisvgm")
    def test_pgfplots_svg_and_shared_pdf_cache(self):
        fig, ax = plt.subplots()
        ax.plot([0, 1, 2], [0, 1, 4], "o--", label=r"$x^2$")
        ax.fill_between([0, 1, 2], 0, [0, 1, 4], alpha=.12)
        ax.legend(loc="upper left")
        pdf = savepdf(self.root / "curve", fig)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
        with patch("pgfprint._compile.subprocess.run", wraps=subprocess.run) as run:
            path = savesvg(self.root / "curve", fig)
        self.assertEqual(run.call_count, 1)
        self.assertIn("--pdf", run.call_args.args[0])
        self.assertEqual(path.name, "curve.svg")
        root = self.check_svg(path)
        self.assertFalse(root.findall(".//{http://www.w3.org/2000/svg}text"))
        with patch("pgfprint._compile.subprocess.run", side_effect=AssertionError("cache missed")):
            self.check_svg(savesvg(path, fig))
        self.assertEqual(set(self.root.iterdir()), {pdf, path})

    @unittest.skipUnless(shutil.which("pdflatex") and shutil.which("dvisvgm"),
                         "requires pdflatex and dvisvgm")
    def test_pgfplots_3d_svg(self):
        ax = plt.figure().add_subplot(projection="3d")
        t = np.linspace(0, 1, 10)
        ax.plot(t, t**2, 1-t)
        self.check_svg(savesvg(self.root / "line3d", ax))
        plt.close(ax.figure)
        ax = plt.figure().add_subplot(projection="3d")
        x, y = np.meshgrid(np.arange(6), np.arange(5))
        ax.plot_surface(x, y, x*y)
        self.check_svg(savesvg(self.root / "surface", ax))

if __name__ == "__main__":
    unittest.main()
