"""Greyscale figure: distance gradient around large reserves and around unreserved woodland (model M3).
Usage: python -I 05_figure.py <repo root>. Reads output/table_main.csv, writes output/fig_gradient.png."""
import os, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter
OUT = os.path.join(sys.argv[1], "reserves_sanctuaries", "output")
t = pd.read_csv(os.path.join(OUT, "table_main.csv")); t = t[t["model"] == "M3"].set_index(["outcome", "term"])
fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.2), sharey=True); x = np.arange(4)
for ax, (y, ttl) in zip(axes, (("ev", "All events"), ("ev_p1", "Precisely located events"))):
    for off, pre, mk, fc, lab in ((-0.12, "res", "o", "black", "large reserves"), (0.12, "wood", "s", "white", "unreserved woodland")):
        r = t.loc[[(y, f"{pre}_{k}") for k in range(4)]]; b = r["coef"].values; s1 = r["se_cluster"].values; s2 = r["se_conley"].values
        ax.errorbar(x + off, np.exp(b), yerr=[np.exp(b) - np.exp(b - 1.96 * s2), np.exp(b + 1.96 * s2) - np.exp(b)], fmt="none", ecolor="0.65", elinewidth=3, zorder=1)
        ax.errorbar(x + off, np.exp(b), yerr=[np.exp(b) - np.exp(b - 1.96 * s1), np.exp(b + 1.96 * s1) - np.exp(b)], fmt=mk, color="black", mfc=fc, ms=6, elinewidth=1, capsize=2, label=lab, zorder=2)
    ax.axhline(1, color="0.4", lw=0.8, ls="--"); ax.set_xticks(x); ax.set_xticklabels(["inside", "0-5", "5-10", "10-25"]); ax.set_yscale("log")
    ax.set_yticks([0.5, 1, 2, 3]); ax.set_yticklabels(["0.5", "1", "2", "3"]); ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("km from the edge"); ax.set_title(ttl, fontsize=10)
axes[0].set_ylabel("rate ratio against 25+ km away"); axes[0].legend(frameon=False, fontsize=8, loc="upper right")
fig.suptitle("Violence 2010-25 by distance from large reserves and from unreserved woodland, northern Nigeria\n"
             "same model, canopy and terrain controls, state effects; thin bars clustered by reserve, thick grey bars Conley 100 km", fontsize=8.5)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_gradient.png"), dpi=200)
