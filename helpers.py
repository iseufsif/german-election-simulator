import pandas as pd
from typing import Dict, List


CANONICAL_AGE_GROUPS: List[str] = ["18-24", "25-34", "35-44", "45-59", "60-69", "70+", "total"]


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
