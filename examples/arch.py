"""Reproduce the projection diagram with Matplotlib and pgfprint."""
from itertools import product
import numpy as np
import matplotlib.pyplot as plt
from pgfprint import savepdf


def arch():
    fig = plt.figure(figsize=(5.4, 4.1))
    ax = fig.add_subplot(projection="3d")
    ax.view_init(elev=18, azim=-68)
    ax.set(xlim=(-.5, 1.5), ylim=(-.3, 1.3), zlim=(-.58, 1.25))
    ax.set(xticks=[0, .5, 1], yticks=[0, .5, 1], zticks=[0, .5, 1])
    ax.set(xlabel=r"\(x_1\)", ylabel=r"\(x_2\)", zlabel=r"\(x_3\)")
    blue, slate, gray, ink = "#064DA5", "#52697F", "#A5B2BF", "#101820"
    lower, upper = np.array([0., 0., .5]), np.ones(3)
    a = -.04 * np.array([8., 4., 1.])

    def segment(p, q, color, width, ls="-", **kw):
        ax.plot(*np.array([p, q]).T, color=color, lw=width, ls=ls, **kw)

    def project(p):
        return a * (a @ p) / (a @ a)

    t = np.linspace(0, 1, 121)
    curve = np.column_stack((t, 1-t, .5 + 2*t*(1-t)))
    ax.plot(*curve.T, lw=2, color=blue, label=r"\(\mathcal{M}\)")
    ax.text(.5, .5, 1.095, r"\(M(\theta)\)")
    box_label = r"\(\mathrm{Box}(\mathcal{M})\)"
    interval = r"\([\underline{x}_i,\overline{x}_i]\)"
    for i in range(3):
        for bits in product([0, 1], repeat=2):
            pick = list(bits)
            pick.insert(i, 0)
            p = np.where(pick, upper, lower)
            q = p.copy()
            q[i] = upper[i]
            segment(p, q, "#7E91A5", .63, "--", label=box_label)
            box_label = None
    for i in range(3):
        p = np.array([-.5, -.3, -.58])
        if i == 1:
            p[0] = 1.5
        p[i] = lower[i]
        q = p.copy()
        q[i] = upper[i]
        segment(p, q, slate, 2.2, marker="o", ms=3, label=interval)
        interval = None

    segment(a, -4.7*a, slate, .6)
    segment(np.zeros(3), a, ink, 1.3)
    for offset in [-.028, .028]:
        segment(a, .8*a + [0, 0, offset], ink, 1.15)
    ax.text(*(.75*a + [0, 0, .087]), r"\(a\)")
    ax.text(1.49, .765, .27, r"\(\mathrm{span}(a)\)")
    for p in (lower, upper):
        segment(p, project(p), slate, .9, ":")
    for p in curve[[0, -1]]:
        segment(p, project(p), blue, 1, ":")
    segment(project(lower), project(upper), gray, 5, label=r"\(\mathrm{proj}_a(\mathrm{Box}(\mathcal{M}))\)")
    segment(project(curve[0]), project(curve[-1]), ink, 3.6, label=r"\(\mathrm{proj}_a(\mathcal{M})\)")
    for points, c, marker in [([lower, upper, project(lower), project(upper)], slate, "s"),
                              (curve[[0, -1]], blue, "o")]:
        ax.plot(*np.array(points).T, linestyle="none", marker=marker, ms=4, color=c)
    ax.legend(loc="center left", bbox_to_anchor=(1.03, .52))
    return fig


if __name__ == "__main__":
    print(savepdf("gallery/AlgoSiL-Arch-PGFPlots.pdf", arch(), palette="original"))
