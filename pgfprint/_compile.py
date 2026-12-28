"""Private, one-pass TeX builds. No auxiliary files in the caller's directory."""
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


class RenderError(RuntimeError):
    """The compiler is missing or failed to produce a PDF."""


def output_path(filename):
    path = Path(filename).expanduser()
    if not path.suffix:
        path = path.with_suffix(".pdf")
    if path.suffix.lower() != ".pdf":
        raise ValueError("Choose a .pdf file or omit the extension.")
    return path


def write_pdf(path, data):
    if not data.startswith(b"%PDF-"):
        raise RenderError("Invalid PDF. The destination was left unchanged.")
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


_cached = lru_cache(maxsize=8)(_run)


def compile_pdf(source, filename, *, engine="auto", timeout=90, cache=False):
    """Compile a trusted, self-contained TeX document. Return the PDF path."""
    path = output_path(filename)
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    run = _cached if cache else _run
    return write_pdf(path, run(source, _compiler(engine), timeout))
