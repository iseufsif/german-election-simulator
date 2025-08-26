import pandas as pd
from typing import Dict, List


CANONICAL_AGE_GROUPS: List[str] = ["18-24", "25-34", "35-44", "45-59", "60-69", "70+", "total"]
AGE_GROUPS = ["18-24", "25-34", "35-44", "45-59", "60-69", "70+"]


def prepare_behavior_df(df_wide: pd.DataFrame) -> pd.DataFrame:
    drop_cols = [c for c in ["region", "FREIE WÄHLER", "BSW"] if c in df_wide.columns]
    return df_wide.drop(columns=drop_cols)


def party_shares_for_year(df_wide: pd.DataFrame, year: int) -> pd.DataFrame:
    """
    Convert your wide CSV to a tidy DataFrame for a given year with columns:
      ['election_year', 'age_group', 'party', 'share_percent']

    Rules:
      - Uses the fixed schema (after prepare_behavior_df)
      - If '60 und mehr' exists, duplicate it to '60-69' and also map it to '70+'
      - Keeps only canonical age groups required by the simulation
    """
    # Prepare & filter year
    df = prepare_behavior_df(df_wide)
    df = df[df["election_year"] == year].copy()

    # Melt wide -> long (all remaining non-fixed columns are parties)
    fixed = ["election_year", "age_group"]
    party_cols = [c for c in df.columns if c not in fixed]
    long_df = df.melt(
        id_vars=["election_year", "age_group"],
        value_vars=party_cols,
        var_name="party",
        value_name="share_percent",
    ).fillna({"share_percent": 0.0})

    # Seniors handling: '60 und mehr' -> duplicate to '60-69' and '70+'
    seniors_mask = long_df["age_group"] == "60 und mehr"
    if seniors_mask.any():
        seniors = long_df[seniors_mask].copy()

        seniors_6069 = seniors.copy()
        seniors_6069["age_group"] = "60-69"

        long_df.loc[seniors_mask, "age_group"] = "70+"
        long_df = pd.concat([long_df, seniors_6069], ignore_index=True)

    # Keep only canonical age groups
    long_df = long_df[long_df["age_group"].isin(CANONICAL_AGE_GROUPS)].reset_index(drop=True)

    # Final schema
    return long_df[["election_year", "age_group", "party", "share_percent"]]


def shares_to_nested_dict(df_year: pd.DataFrame) -> Dict[str, Dict[str, float]]:
    """
    Turn tidy shares into:
      { age_group: { party: share_percent (0..100) } }
    """
    out: Dict[str, Dict[str, float]] = {}
    for ag, g in df_year.groupby("age_group"):
        out[ag] = dict(zip(g["party"], g["share_percent"]))
    return out


def list_parties(df_year: pd.DataFrame) -> List[str]:
    """
    Convenience: list the party names present in a tidy year frame.
    """
    return sorted(df_year["party"].unique())

def _normalize_weights(raw: dict, groups: list) -> dict:
    """Ensure weights cover all groups and sum to 1 (if not all zero)."""
    w = {g: float(raw.get(g, 0.0)) for g in groups}
    s = sum(w.values())
    if s > 0:
        return {g: w[g] / s for g in groups}
    # if all zeros, keep zeros (caller decides what to do)
    return w

def _natural_weights_for_year(df_weights: pd.DataFrame, year: int) -> dict:
    """Return the turnout-derived weights for AGE_GROUPS for the given year."""
    row = df_weights[df_weights["year"] == year]
    if row.empty:
        return {g: 0.0 for g in AGE_GROUPS}
    r = row.iloc[0]
    return {g: float(r[g]) for g in AGE_GROUPS}

def _make_weighted_total_from_pct(result_by_group: dict, parties: list, agg_w: dict, notional_votes: int) -> dict:
    """
    Total pct = sum_g weight_g * pct_g; abs derived from pct * notional_votes.
    """
    total_pct = {p: 0.0 for p in parties}
    for g, payload in result_by_group.items():
        gpct = payload["pct"]
        wg = agg_w.get(g, 0.0)
        for p in parties:
            total_pct[p] += wg * gpct.get(p, 0.0)

    total_abs = {p: int(round((total_pct[p] / 100.0) * notional_votes)) for p in parties}
    return {
        "abs": total_abs,
        "pct": total_pct,
        "total_votes": int(notional_votes),
    }

def _make_weighted_total_by_reweighting_votes(result_by_group: dict, parties: list, nat_w: dict, target_w: dict) -> dict:
    """
    Scale each group's ABS votes by factor = target_w / nat_w (safe if nat_w=0 -> factor=0),
    then sum and recompute pct.
    """
    # compute scaling factors
    factors = {}
    for g in result_by_group:
        nw = nat_w.get(g, 0.0)
        tw = target_w.get(g, 0.0)
        factors[g] = (tw / nw) if nw > 0 else 0.0

    total_abs = {p: 0 for p in parties}
    total_votes_all = 0
    for g, payload in result_by_group.items():
        f = factors[g]
        # scale abs per party
        for p in parties:
            total_abs[p] += int(round(payload["abs"][p] * f))
        total_votes_all += int(round(payload["total_votes"] * f))

    total_pct = (
        {p: (total_abs[p] / total_votes_all) * 100.0 for p in parties}
        if total_votes_all > 0 else {p: 0.0 for p in parties}
    )
    return {
        "abs": total_abs,
        "pct": total_pct,
        "total_votes": int(total_votes_all),
    }
