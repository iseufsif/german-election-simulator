import matplotlib.pyplot as plt
import numpy as np
from typing import Dict, Optional

from helpers import party_shares_for_year, shares_to_nested_dict

# Clean Energy Wire–style colors (approx.)
PARTY_COLORS = {
    "CDU": "#000000",        # black
    "CSU": "#000000",        # black
    "SPD": "#E41E26",        # red
    "GRÜNE": "#2E8B57",      # green
    "FDP": "#F2C200",        # yellow
    "DIE LINKE": "#9B59B6",  # purple
    "AfD": "#2BA4E7",        # blue
    "Sonstige": "#9E9E9E",   # grey
}

def _merge_cdu_csu(pcts: Dict[str, float]) -> Dict[str, float]:
    """Return a copy with CDU and CSU merged into 'CDU/CSU' (black)."""
    out = dict(pcts)
    cdu = out.pop("CDU", 0.0)
    csu = out.pop("CSU", 0.0)
    if (cdu + csu) > 0:
        out["CDU/CSU"] = cdu + csu
    return out

def _color_for_party(party: str) -> str:
    if party == "CDU/CSU":
        return "#000000"
    return PARTY_COLORS.get(party, "#9E9E9E")

def plot_sim_vs_real_total(
    result: dict,
    voting_behavior_df,
    year: int,
    *,
    merge_cdu_csu: bool = True,
    min_pct: float = 0.1,
    title: Optional[str] = None,
    save_path: Optional[str] = None,
) -> None:
    """
    One chart comparing TOTAL simulated vs. TOTAL real result (percent by party).
    - result: your simulate_election(...) output
    - voting_behavior_df: the wide CSV already loaded as DataFrame
    - year: election year
    - merge_cdu_csu: merge CDU and CSU into a single black 'CDU/CSU' bar
    - min_pct: filter parties below this percentage (both sides considered)
    - save_path: if given, saves the figure to this path
    """

    # --- simulated total (already aggregated) ---
    sim_pct = dict(result["total"]["pct"])  # {party: percent}

    # --- real (from CSV) ---
    df_year = party_shares_for_year(voting_behavior_df, year)
    shares = shares_to_nested_dict(df_year)

    if "total" in shares:
        real_pct = dict(shares["total"])
    else:
        # Derive total weighted by the *simulated* age-group vote counts (best match to your electorate)
        total_votes = sum(result[ag]["total_votes"] for ag in result if ag not in ("meta", "total"))
        parties = set().union(*[shares.get(ag, {}).keys() for ag in shares.keys() if ag != "total"])
        real_abs = {p: 0.0 for p in parties}
        for ag in [k for k in result.keys() if k not in ("meta", "total")]:
            w = result[ag]["total_votes"]
            for p in parties:
                real_abs[p] += (shares.get(ag, {}).get(p, 0.0) / 100.0) * w
        real_pct = {p: (v / total_votes) * 100.0 if total_votes > 0 else 0.0 for p, v in real_abs.items()}

    # --- optional merge CDU/CSU ---
    if merge_cdu_csu:
        sim_pct = _merge_cdu_csu(sim_pct)
        real_pct = _merge_cdu_csu(real_pct)

    # --- filter by threshold ---
    all_parties = { *sim_pct.keys(), *real_pct.keys() }
    filtered = [p for p in all_parties if max(sim_pct.get(p, 0.0), real_pct.get(p, 0.0)) >= min_pct]

    # sort by simulated % (desc), but put 'Sonstige' at the end
    parties = sorted(
        [p for p in filtered if p != "Sonstige"],
        key=lambda p: sim_pct.get(p, 0.0),
        reverse=True
    )
    if "Sonstige" in filtered:
        parties.append("Sonstige")


    # --- build bar positions ---
    x = np.arange(len(parties))
    width = 0.42

    sim_vals = [sim_pct.get(p, 0.0) for p in parties]
    real_vals = [real_pct.get(p, 0.0) for p in parties]
    colors = [_color_for_party(p) for p in parties]

    fig, ax = plt.subplots(figsize=(np.maximum(6, len(parties) * 1.2), 5))

    # bars
    sim_bars = ax.bar(x - width/2, sim_vals, width, label="Simulated", color=colors, edgecolor="white", linewidth=0.6)
    real_bars = ax.bar(x + width/2, real_vals, width, label=f"Real {year}", color=colors, alpha=0.35, edgecolor="white", linewidth=0.6)

    # labels on top of bars
    for bars in (sim_bars, real_bars):
        for b in bars:
            h = b.get_height()
            if h >= min_pct:
                ax.text(b.get_x() + b.get_width()/2, h + 0.3, f"{h:.1f}%", ha="center", va="bottom", fontsize=9)

    # axes & title
    ax.set_xticks(x)
    ax.set_xticklabels(parties, rotation=0)
    ax.set_ylabel("Vote share (%)")
    ax.set_ylim(0, max(sim_vals + real_vals + [15]) + 4)
    ax.legend()
    ax.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.6)

    if title is None:
        title = f"Election result comparison – simulated vs. real ({year})"
    ax.set_title(title)

    fig.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.show()