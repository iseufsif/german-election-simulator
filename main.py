import pandas as pd
from weights import calclate_weights
from visuals import *
from helpers import party_shares_for_year, shares_to_nested_dict, list_parties


DATA_PATH = "data/voting_behavior_by_age_2005-2025.csv"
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
        diff[group] = {p: sim_pct.get(p, 0.0) - real_pct.get(p, 0.0) for p in parties}

    return diff


# -------------------- RUN SIMULATION --------------------

def simulate_election(simulation_name, year, turnout, voting_behavior_df=voting_behavior_df, save_results=False):

    ####################### Run Election #######################

    df_weights, votes_by_age_group = calclate_weights(turnout_pct=turnout)
    result = {}

    # take the number of votes per age group and assign them to the party according to the voting behavior df
    # sum up all votes accross all age groups
    # result should be a dict in the following structure: 
        # key -> the age group
        # value -> abs. number of votes cast by this age group
        # value -> relative votes cast by this age group (in %) has to be calculated by each age group
    # the last key after all age groups should be "total", the total election result, which sums up the abs. votes cast accross all age groups
    # the relative value (in %) for the "total" key has to be calculated as well


    ####################### Print Results #######################

    ### Print Stats ###
    print(df_weights, votes_by_age_group)

    ### Print Simulation Results ###
    print(result)

    ### Print Difference to Real World
    diff = calculate_result_diff(result, voting_behavior_df)
    print(diff)


    ####################### Save Results #######################

    if save_results:
        pass


    ####################### Visualize Results #######################
    if True:
        pass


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

def prompt_turnout() -> dict:
    print("\nEnter turnout (0–100) for each age group. Example: 78.5")
    turnout = {}
    for ag in AGE_GROUPS:
        while True:
            s = input(f"Turnout for {ag}: ").strip().replace(",", ".")
            try:
                v = float(s)
                if 0.0 <= v <= 100.0:
                    turnout[ag] = v
                    break
                else:
                    print("Please enter a value between 0 and 100.")
            except ValueError:
                print("Please enter a numeric value (e.g., 78.5).")
    return turnout

# -------------------- ENTRY POINT --------------------

def main():
    try:
        voting_behavior_df = pd.read_csv(DATA_PATH)
    except Exception as e:
        print(f"Failed to read CSV at {DATA_PATH}: {e}")
        sys.exit(1)

    print("=== Election Simulation ===")
    year = prompt_year(voting_behavior_df)
    turnout = prompt_turnout()

    simulate_election(
        simulation_name="cli-sim",
        year=year,
        turnout=turnout,
        voting_behavior_df=voting_behavior_df,
        save_results=False,
    )

if __name__ == "__main__":
    main()



