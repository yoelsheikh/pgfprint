"""Private TeX builds and SVG conversion, with atomic output writes."""
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from xml.etree import ElementTree


class RenderError(RuntimeError):
    """A renderer is missing or failed to produce a valid output file."""


def output_path(filename, suffix=".pdf"):
    path = Path(filename).expanduser()
    if not path.suffix:
        path = path.with_suffix(suffix)
    if path.suffix.lower() != suffix:
        raise ValueError(f"Choose a {suffix} file or omit the extension.")
    return path


def write_output(path, data):
    if path.suffix.lower() == ".pdf":
        valid = data.startswith(b"%PDF-")
    else:
        try:
            valid = ElementTree.fromstring(data).tag == "{http://www.w3.org/2000/svg}svg"
        except ElementTree.ParseError:
            valid = False
    if not valid:
        raise RenderError(f"Invalid {path.suffix[1:].upper()}. The destination was left unchanged.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            os.replace(temp, path)
        finally:
            handle.close()
            temp.unlink(missing_ok=True)
    return path


def _compiler(engine):
    engines = ("pdflatex", "lualatex", "xelatex")
    if engine not in (*engines, "auto"):
        raise ValueError("Use auto, pdflatex, lualatex or xelatex.")
    for name in engines if engine == "auto" else [engine]:
        executable = shutil.which(name)
        if executable:
            return os.path.abspath(executable)
    raise RenderError(
        "No compatible LaTeX compiler on PATH. Install TeX Live or MiKTeX with "
        "pgfplots, pgf and standalone. For plain Matplotlib use engine='matplotlib'."
    )


def _run(source, compiler, timeout):
    with tempfile.TemporaryDirectory(prefix="pgfprint-") as directory:
        folder = Path(directory)
        (folder / "figure.tex").write_text(source, encoding="utf-8")
        args = [compiler, "-no-shell-escape", "-interaction=nonstopmode",
                "-file-line-error", "-halt-on-error", "figure.tex"]
        env = os.environ.copy()
        env.pop("TEXMFOUTPUT", None)
        try:
            proc = subprocess.run(args, cwd=folder, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  timeout=timeout, env=env)
        except subprocess.TimeoutExpired as exc:
            raise RenderError(f"Compilation exceeded {timeout} seconds.") from exc
        pdf = folder / "figure.pdf"
        if proc.returncode or not pdf.exists():
            log = proc.stdout.decode("utf-8", errors="replace")
            raise RenderError("LaTeX compilation failed. Check the labels and TeX packages.\n"
                              + "\n".join(log.splitlines()[-24:]))
        return pdf.read_bytes()


def _convert_svg(pdf, converter, timeout):
    with tempfile.TemporaryDirectory(prefix="pgfprint-") as directory:
        folder = Path(directory)
        (folder / "figure.pdf").write_bytes(pdf)
        args = [converter, "--pdf", "--no-fonts", "--output=figure.svg", "figure.pdf"]
        try:
            proc = subprocess.run(args, cwd=folder, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise RenderError(f"SVG conversion exceeded {timeout} seconds.") from exc
        svg = folder / "figure.svg"
        if proc.returncode or not svg.exists():
            log = proc.stdout.decode("utf-8", errors="replace")
            raise RenderError("SVG conversion failed. Check that dvisvgm supports PDF input.\n"
                              + "\n".join(log.splitlines()[-24:]))
        return svg.read_bytes()


_cached = lru_cache(maxsize=8)(_run)
_cached_svg = lru_cache(maxsize=8)(_convert_svg)


def compile_pdf(source, filename, *, engine="auto", timeout=90, cache=False):
    """Compile a trusted, self-contained TeX document. Return the PDF path."""
    path = output_path(filename)
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    run = _cached if cache else _run
    return write_output(path, run(source, _compiler(engine), timeout))


def compile_svg(source, filename, *, engine="auto", timeout=90, cache=False):
    """Compile trusted TeX, then convert its PDF to SVG with outlined fonts."""
    path = output_path(filename, ".svg")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    converter = shutil.which("dvisvgm")
    if not converter:
        raise RenderError("No dvisvgm on PATH. Install dvisvgm for PGFPlots SVG export, "
                          "or use engine='matplotlib' for native SVG export.")
    run = _cached if cache else _run
    convert = _cached_svg if cache else _convert_svg
    pdf = run(source, _compiler(engine), timeout)
    return write_output(path, convert(pdf, os.path.abspath(converter), timeout))
