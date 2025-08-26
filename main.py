import pandas as pd
import sys

from weights import calclate_weights
from visuals import plot_sim_vs_real_total
from helpers import party_shares_for_year, shares_to_nested_dict, list_parties, _normalize_weights, _natural_weights_for_year, _make_weighted_total_by_reweighting_votes, _make_weighted_total_from_pct


DATA_BEHAVIOR = "data/voting_behavior_by_age_2005-2025.csv"
DATA_TURNOUT = "data/turnout_by_age_2005-2025.csv"
AGE_GROUPS = ["18-24", "25-34", "35-44", "45-59", "60-69", "70+"]


# -------------------- DIFF CALC --------------------

def calculate_result_diff(simulation_results: dict, voting_behavior_df: pd.DataFrame):
    """
    Returns %-point differences (simulated minus real) per age group and for 'total'.
    simulation_results format:
    {
      'meta': {'year': int, 'simulation_name': str},
      '<age_group>': {'abs': {party: votes}, 'pct': {party: share%}, 'total_votes': int},
      'total': {...}
    }
    """
    year = simulation_results["meta"]["year"]
    df_year = party_shares_for_year(voting_behavior_df, year)
    real_shares = shares_to_nested_dict(df_year)  # {age_group: {party: percent}}

    # If 'total' doesn’t exist in CSV for older years, compute unweighted average of groups
    if "total" not in real_shares:
        parties = sorted({p for d in real_shares.values() for p in d})
        groups = [g for g in real_shares if g != "total"]
        avg = {p: 0.0 for p in parties}
        for g in groups:
            for p in parties:
                avg[p] += real_shares[g].get(p, 0.0)
        if groups:
            for p in parties:
                avg[p] /= len(groups)
        real_shares["total"] = avg

    diff = {}
    for group, payload in simulation_results.items():
        if group in ("meta",):
            continue
        if not isinstance(payload, dict):
            continue

        sim_pct = payload.get("pct", {})
        real_pct = real_shares.get(group, {})
        parties = set(sim_pct) | set(real_pct)

        def _clean_diff(d: dict, tol: float = 0.05) -> dict:
            return {
                k: 0.0 if abs(v) < tol else round(v, 2)
                for k, v in d.items()
            }

        diff[group] = _clean_diff({p: sim_pct.get(p, 0.0) - real_pct.get(p, 0.0) for p in parties})

    return diff

# -------------------- Printer --------------------

def _print_simulation_summary(result: dict, parties: list, weights: pd.DataFrame):
    print("\n=== Simulation Results ===")
    for ag in AGE_GROUPS:
        payload = result[ag]
        print(f"\n[{ag}] total_votes={payload['total_votes']}")
        print("Abs:")
        print(pd.Series(payload["abs"]).astype(int).to_string())
        print("Pct:")
        print(pd.Series(payload["pct"]).round(2).astype(float).to_string())

    # Natural total
    print("\n[total] total_votes={}".format(result["total"]["total_votes"]))
    print("Abs (sum):")
    print(pd.Series(result["total"]["abs"]).astype(int).to_string())
    print("Pct (overall):")
    print(pd.Series(result["total"]["pct"]).round(2).astype(float).to_string())

    # Weighted total (if present)
    if "total_weighted" in result:
        tw = result["total_weighted"]
        print("\n[total_weighted] total_votes={}".format(tw["total_votes"]))
        print("Abs (weighted):")
        print(pd.Series(tw["abs"]).astype(int).to_string())
        print("Pct (weighted):")
        print(pd.Series(tw["pct"]).round(2).astype(float).to_string())

    print("\n", weights)

# -------------------- RUN SIMULATION --------------------

def simulate_election(
    simulation_name,
    year,
    turnout,
    voting_behavior_df,
    save_results=False,
    total_mode: str = "natural",            # "natural" | "weighted_avg_pct" | "reweight_votes"
    custom_weights: dict | None = None,
):
    # 1) Weights & absolute votes per age group (natural, turnout-based)
    turnout_pct = {year: turnout}
    df_weights, votes_by_age_group = calclate_weights(turnout_pct=turnout_pct)
    year_votes = votes_by_age_group[year]   # {age_group: absolute_votes}

    # 2) Party shares for that year
    df_year = party_shares_for_year(voting_behavior_df, year)
    parties = sorted(df_year["party"].unique())
    shares = shares_to_nested_dict(df_year)  # {age_group: {party: percent}}

    # 3) Build per-age-group results
    result = {"meta": {"year": year, "simulation_name": simulation_name}}
    for ag in AGE_GROUPS:
        total_votes = int(year_votes.get(ag, 0))
        ag_shares = shares.get(ag, {})  # percent (0..100) per party

        # abs votes by party
        abs_by_party = {
            p: int(round(total_votes * (ag_shares.get(p, 0.0) / 100.0)))
            for p in parties
        }

        # pct from abs
        pct_by_party = (
            {p: (abs_by_party[p] / total_votes) * 100.0 for p in parties}
            if total_votes > 0 else {p: 0.0 for p in parties}
        )

        result[ag] = {
            "abs": abs_by_party,
            "pct": pct_by_party,
            "total_votes": total_votes,
        }

    # 4a) Natural total (sum abs across groups)
    parties_sorted = parties
    total_abs = {p: 0 for p in parties_sorted}
    total_votes_all = 0
    for ag in AGE_GROUPS:
        payload = result[ag]
        total_votes_all += payload["total_votes"]
        for p in parties_sorted:
            total_abs[p] += payload["abs"][p]

    total_pct = (
        {p: (total_abs[p] / total_votes_all) * 100.0 for p in parties_sorted}
        if total_votes_all > 0 else {p: 0.0 for p in parties_sorted}
    )
    result["total"] = {
        "abs": total_abs,
        "pct": total_pct,
        "total_votes": int(total_votes_all),
    }

    # 4b) Optional: custom-weighted totals
    if custom_weights is not None and total_mode in {"weighted_avg_pct", "reweight_votes"}:
        user_w = _normalize_weights(custom_weights, AGE_GROUPS)
        nat_w = _natural_weights_for_year(df_weights, year)

        if total_mode == "weighted_avg_pct":
            result["total_weighted"] = _make_weighted_total_from_pct(
                {g: result[g] for g in AGE_GROUPS},
                parties_sorted,
                user_w,
                notional_votes=result["total"]["total_votes"],  # keep same total for comparability
            )
        else:  # "reweight_votes"
            result["total_weighted"] = _make_weighted_total_by_reweighting_votes(
                {g: result[g] for g in AGE_GROUPS},
                parties_sorted,
                nat_w,
                user_w,
            )

    # 5) Print & diff
    _print_simulation_summary(result, parties_sorted, df_weights)

    diff = calculate_result_diff(result, voting_behavior_df)
    print("\n=== Difference vs Real (%) ===")
    for ag in ["total", "total_weighted"]:
        if ag in result:
            print(f"\n[{ag}]")
            print(pd.Series(diff.get(ag, {})).round(2).astype(float).to_string())

    # 6) Visualize (ensure visuals.plot_sim_vs_real_total accepts total_key)
    plot_sim_vs_real_total(
        result,
        voting_behavior_df=voting_behavior_df,
        year=year,
        merge_cdu_csu=True,
        min_pct=0.1,
        save_path=None,
        total_key=("total_weighted" if "total_weighted" in result else "total"),
    )

    return result

# -------------------- CLI INPUT --------------------

def prompt_year(voting_behavior_df: pd.DataFrame) -> int:
    years = sorted(voting_behavior_df["election_year"].unique().tolist())
    print("Available election years:", ", ".join(map(str, years)))
    while True:
        s = input("Choose election year: ").strip()
        if not s.isdigit():
            print("Please enter a number from the list.")
            continue
        y = int(s)
        if y in years:
            return y
        print("Year not in list. Try again.")

def prompt_turnout(defaults: dict) -> dict:
    """
    Ask for turnout per age group. Press Enter to accept default for that group.
    Returns a full dict {age_group: percent}.
    """
    print("\nEnter turnout (0–100) for each age group.")
    print("Press Enter to use the default shown in brackets.\n")
    turnout = {}
    for ag in AGE_GROUPS:
        default_str = f"{defaults.get(ag, 0):.1f}"
        while True:
            s = input(f"Turnout for {ag} [{default_str}%]: ").strip().replace(",", ".")
            if s == "":
                turnout[ag] = float(default_str)
                break
            try:
                v = float(s)
                if 0.0 <= v <= 100.0:
                    turnout[ag] = v
                    break
                print("Please enter a value between 0 and 100.")
            except ValueError:
                print("Please enter a numeric value (e.g., 78.5) or press Enter for default.")
    return turnout

def turnout_defaults_for_year(turnout_csv: pd.DataFrame, year: int) -> dict:
    """Return {age_group: turnout_percent} for the given year (ignores region, drops 'total')."""
    dfy = turnout_csv[turnout_csv["election_year"] == year]
    dfy = dfy[dfy["age_group"] != "total"]
    # keep only our aggregated groups
    dfy = dfy[dfy["age_group"].isin(AGE_GROUPS)]
    return dict(zip(dfy["age_group"], dfy["turnout_percent"]))

def prompt_custom_weights() -> dict | None:
    print("\nOptional: enter custom aggregation weights for age groups (sum will be normalized).")
    print("Press Enter immediately to skip and use natural (turnout-based) aggregation.")
    raw = {}
    any_input = False
    for ag in AGE_GROUPS:
        s = input(f"Weight for {ag} (e.g., 1.0) [skip]: ").strip().replace(",", ".")
        if s == "":
            continue
        try:
            v = float(s)
            if v < 0:
                print("  Negative not allowed; using 0.")
                v = 0.0
            raw[ag] = v
            any_input = True
        except ValueError:
            print("  Not a number; treating as 0.")
            raw[ag] = 0.0
    return raw if any_input else None


# -------------------- ENTRY POINT --------------------

def main():
    try:
        voting_behavior_df = pd.read_csv(DATA_BEHAVIOR)
        turnout_csv = pd.read_csv(DATA_TURNOUT)
    except Exception as e:
        print(f"Failed to read CSVs: {e}")
        sys.exit(1)

    print("=== Election Simulation ===")
    year = prompt_year(voting_behavior_df)

    defaults = turnout_defaults_for_year(turnout_csv, year)
    turnout = prompt_turnout(defaults)

    custom_w = prompt_custom_weights()
    if custom_w:
        # Pick a mode:
        total_mode = "reweight_votes"       # or "weighted_avg_pct"
    else:
        total_mode = "natural"

    simulate_election(
        simulation_name="cli-sim",
        year=year,
        turnout=turnout,
        voting_behavior_df=voting_behavior_df,
        save_results=False,
        total_mode=total_mode,
        custom_weights=custom_w,
    )

if __name__ == "__main__":
    main()

