# visuals.py

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from colorsys import rgb_to_hls, hls_to_rgb
from matplotlib.patches import Patch

from helpers import party_shares_for_year, shares_to_nested_dict

# Base party colors (CDU/CSU use black)
PARTY_COLORS = {
    "CDU": "#000000",
    "CSU": "#000000",
    "CDU/CSU": "#000000",
    "SPD": "#E3000F",
    "GRÜNE": "#64A12D",
    "FDP": "#FFED00",
    "AfD": "#009EE0",
    "DIE LINKE": "#BE3075",
    "Sonstige": "#9E9E9E",
}

def _merge_cdu_csu(d: dict | None, do_merge: bool) -> dict:
    """Optionally merge CDU+CSU to CDU/CSU in a copy of dict d."""
    if d is None:
        return {}
    if not do_merge:
        return dict(d)
    merged = dict(d)
    cdu = merged.pop("CDU", 0.0)
    csu = merged.pop("CSU", 0.0)
    if cdu or csu:
        merged["CDU/CSU"] = cdu + csu
    return merged

def _get_real_total_pct(voting_behavior_df: pd.DataFrame, year: int) -> dict:
    """Return official total % per party for the year, or unweighted avg across groups if missing."""
    df_year = party_shares_for_year(voting_behavior_df, year)
    real = shares_to_nested_dict(df_year)  # {age_group/total: {party: percent}}
    if "total" in real:
        return real["total"]
    groups = [g for g in real if g != "total"]
    parties = sorted({p for g in groups for p in real[g].keys()})
    avg = {p: 0.0 for p in parties}
    if groups:
        for g in groups:
            for p in parties:
                avg[p] += real[g].get(p, 0.0) / len(groups)
    return avg

def _adjust_lightness(hex_color: str, factor: float) -> str:
    """Return lighter/darker shade of hex_color. factor>1 = lighter, <1 = darker."""
    hex_color = hex_color.lstrip("#")
    r, g, b = tuple(int(hex_color[i:i+2], 16)/255.0 for i in (0, 2, 4))
    h, l, s = rgb_to_hls(r, g, b)
    l = max(0, min(1, l * factor))
    r, g, b = hls_to_rgb(h, l, s)
    return "#{:02x}{:02x}{:02x}".format(int(r*255), int(g*255), int(b*255))

def _shade_for_series(base: str, series_name: str, party: str) -> str:
    """
    Return the color for a bar given the base party color and which series it is:
    - real: base color
    - sim: lighter shade
    - weighted: darker shade
    Special-case CDU/CSU: use grayscale so black is distinguishable.
    """
    if party in ("CDU", "CSU", "CDU/CSU") and base.lower() == "#000000":
        if series_name == "real":
            return "#000000"   # black
        elif series_name == "sim":
            return "#555555"   # medium gray
        elif series_name == "weighted":
            return "#AAAAAA"   # light gray
        return base

    if series_name == "real":
        return base
    elif series_name == "sim":
        return _adjust_lightness(base, 1.3)   # lighter
    elif series_name == "weighted":
        return _adjust_lightness(base, 0.75)  # darker
    return base

def plot_sim_vs_real_total(
    result: dict,
    voting_behavior_df: pd.DataFrame,
    year: int,
    merge_cdu_csu: bool = True,
    min_pct: float = 0.1,
    save_path: str | None = None,
    total_key: str = "total",  # kept for backward compat (unused when weighted exists)
):
    """
    Draws bars per party. If result['total_weighted'] exists, draws three bars:
      Real (left), Simulated (middle), Weighted (right).
    Otherwise draws two bars: Real (left), Simulated (right).
    Colors: base party color for Real; lighter for Simulated; darker for Weighted.
    CDU/CSU uses grayscale to avoid the all-black problem.
    """
    # --- Collect series ---
    real_pct_raw = _get_real_total_pct(voting_behavior_df, year)
    sim_nat_pct_raw = result.get("total", {}).get("pct", {})
    weighted_exists = "total_weighted" in result
    sim_wgt_pct_raw = result["total_weighted"]["pct"] if weighted_exists else None

    # Merge CDU/CSU if requested
    real_pct    = _merge_cdu_csu(real_pct_raw, merge_cdu_csu)
    sim_nat_pct = _merge_cdu_csu(sim_nat_pct_raw, merge_cdu_csu)
    sim_wgt_pct = _merge_cdu_csu(sim_wgt_pct_raw, merge_cdu_csu) if weighted_exists else None

    # Parties to plot: union across available series
    parties = set(real_pct) | set(sim_nat_pct)
    if weighted_exists:
        parties |= set(sim_wgt_pct)

    # Filter by min_pct (keep if any series >= min_pct); always keep "Sonstige" if present
    def max_val(p):
        vals = [real_pct.get(p, 0.0), sim_nat_pct.get(p, 0.0)]
        if weighted_exists:
            vals.append(sim_wgt_pct.get(p, 0.0))
        return max(vals)

    parties = [p for p in parties if (max_val(p) >= min_pct or p == "Sonstige")]

    # Sort by simulated "natural" descending; "Sonstige" always last
    def sort_key(p):
        if p == "Sonstige":
            return (1, 0)  # force last
        return (0, -sim_nat_pct.get(p, 0.0))

    parties = sorted(parties, key=sort_key)

    # Data arrays
    series_order = ["real", "sim", "weighted"] if weighted_exists else ["real", "sim"]
    data = {
        "real": np.array([real_pct.get(p, 0.0) for p in parties]),
        "sim":  np.array([sim_nat_pct.get(p, 0.0) for p in parties]),
    }
    if weighted_exists:
        data["weighted"] = np.array([sim_wgt_pct.get(p, 0.0) for p in parties])

    # --- Plot ---
    n = len(parties)
    x = np.arange(n)
    group_width = 0.8
    k = len(series_order)
    bar_width = group_width / k

    fig, ax = plt.subplots(figsize=(max(8, n * 0.9), 6))

    # Offsets so that the middle series stays centered: k=3 -> [-w, 0, +w]
    start = - (k - 1) / 2.0 * bar_width
    offsets = [start + i * bar_width for i in range(k)]

    for off, name in zip(offsets, series_order):
        heights = data[name]
        colors = [
            _shade_for_series(PARTY_COLORS.get(p, "#666666"), name, p)
            for p in parties
        ]
        ax.bar(x + off, heights, width=bar_width, color=colors)

    # Axes & labels
    ax.set_xticks(x)
    ax.set_xticklabels(parties, rotation=0, fontsize=10)
    ax.set_ylabel("Vote share (%)")
    ax.set_title(f"Election {year}: Real vs Simulated{' vs Weighted' if weighted_exists else ''}")
    ymax = max(30, np.nanmax([v for arr in data.values() for v in arr]) + 5)
    ax.set_ylim(0, ymax)
    ax.grid(axis="y", linestyle="--", linewidth=0.6, alpha=0.5)

    # Legend explains series (not parties), so CDU/CSU grey trick doesn't confuse it
    legend_order = ["Real", "Simulated"] + (["Weighted"] if weighted_exists else [])
    legend_faces = ["#999999", "#CCCCCC"] + (["#666666"] if weighted_exists else [])
    legend_patches = [
        Patch(facecolor=fc, edgecolor="black", label=lab)
        for fc, lab in zip(legend_faces, legend_order)
    ]
    ax.legend(handles=legend_patches, loc="upper right", frameon=True)

    fig.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=200, bbox_inches="tight")
    else:
        plt.show()
