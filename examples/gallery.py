"""Run from the repository root with python examples/gallery.py after installation."""
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from pgfprint import savepdf, style

gallery = Path("gallery")


def curves():
    t = np.linspace(0, 1, 121)
    fig, ax = plt.subplots(figsize=(4.8, 3.1))
    ax.fill_between(t, -.52, -.02, alpha=.10, label="Box range")
    ax.plot(t, -.18 - .24*t + .08*t**2, lw=1.8, label="Arch")
    ax.plot(t, -.18 - .16*t, "--", lw=1.15, label="Secant")
    ax.set(xlabel=r"\(\theta\)", ylabel=r"\(a^\top M(\theta)\)", xlim=(0, 1), ylim=(-.55, .01))
    ax.legend(loc="lower left")
    return fig


def trajectory():
    t = np.linspace(0, 4*np.pi, 200)
    fig = plt.figure(figsize=(5.0, 3.65))
    ax = fig.add_subplot(projection="3d")
    ax.plot(np.cos(t), np.sin(t), t/(4*np.pi), lw=1.6, label="Trajectory")
    s = np.linspace(0, 4*np.pi, 17)
    ax.scatter(np.cos(s), np.sin(s), s/(4*np.pi), s=19, label="Samples", depthshade=False)
    ax.view_init(elev=22, azim=-56)
    ax.set(xlabel=r"\(x_1\)", ylabel=r"\(x_2\)", zlabel=r"\(x_3\)")
    return fig


def surface():
    x, y = np.meshgrid(np.linspace(-2, 2, 20), np.linspace(-2, 2, 20))
    z = np.exp(-.6*(x*x+y*y)) - .4*np.exp(-2*((x-1)**2+(y-.5)**2))
    fig = plt.figure(figsize=(5.2, 3.8))
    ax = fig.add_subplot(projection="3d")
    ax.plot_surface(x, y, z, cmap="Blues", rstride=1, cstride=1)
    ax.set(xlabel=r"\(x_1\)", ylabel=r"\(x_2\)", zlabel=r"\(f(x)\)")
    ax.view_init(elev=25, azim=-50)
    return fig


def bars():
    fig, ax = plt.subplots(figsize=(4.8, 3.0))
    ax.bar(["Standard", "Uniform", "Adaptive"], [10, 7, 4], width=.54)
    ax.set_ylabel("Illustrative cost")
    return fig


if __name__ == "__main__":
    with style():
        for example in (curves, trajectory, surface, bars):
            fig = example()
            print(savepdf(gallery / (example.__name__ + ".pdf"), fig))
            plt.close(fig)
