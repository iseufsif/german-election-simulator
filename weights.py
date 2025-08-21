import pandas as pd

eligible_totals = {
        2005: 61870711,
        2009: 62168489,
        2013: 61946900,
        2017: 61688485,
        2021: 61172771,
        2025: 60510631
    }

eligible_pct = {
        2005: [3.9, 5.6, 6.6, 6.6, 6.9, 9.4, 10.5, 15.5, 15.6, 16.8],
        2009: [3.8, 5.7, 6.9, 6.3, 7.1, 9.9, 10.4, 17.0, 13.9, 18.9],
        2013: [3.3, 5.4, 7.1, 6.9, 7.7, 10.2, 11.2, 18.6, 13.7, 20.7],
        2017: [3.2, 4.7, 6.8, 7.0, 6.9, 6.4, 8.5, 20.1, 15.4, 20.9],
        2021: [3.2, 4.9, 6.1, 7.1, 7.1, 6.9, 6.7, 19.3, 17.1, 21.7],
        2025: [2.4, 4.5, 6.1, 6.3, 7.5, 7.3, 6.9, 16.5, 19.1, 23.5]
    }

turnout_df = pd.read_csv("data/turnout_by_age_2005-2025.csv")
turnout_df = turnout_df[(turnout_df["age_group"] != "total")]
turnout_pct = {}
for (year, group), subdf in turnout_df.groupby(["election_year", "age_group"]):
    turnout_pct.setdefault(year, {})[group] = subdf["turnout_percent"].iloc[0]


"""
--- weight function ---

input:
- eligible_totals: will likely use real data
- eligible_pct: will likely use real data
- turnout_pct: open to change for simulation purposes

output:
- df_weights: dataframe with weights for each age group
- votes_by_age_group: dictionary with absolute votes for each age group to simulate elections
"""
def calclate_weights(eligible_totals=eligible_totals, 
                     eligible_pct=eligible_pct,
                     turnout_pct=turnout_pct):

    # mapping from aggregated groups to original bin indices
    bin_mapping = {
        "18-24": [0, 1],
        "25-34": [2, 3],
        "35-44": [4, 5],
        "45-59": [6, 7],
        "60-69": [8],
        "70+":   [9]
    }

    weights_data = []
    votes_by_age_group = {}  # {year: {group: absolute_votes}}

    for year in eligible_totals:
        total_votes = 0
        group_votes = {}

        # aggregate to our broader bins
        for group, idxs in bin_mapping.items():
            elig_group = sum(eligible_totals[year] * (eligible_pct[year][i] / 100) for i in idxs)
            turnout_group = turnout_pct[year][group] / 100
            votes_group = elig_group * turnout_group
            group_votes[group] = votes_group
            total_votes += votes_group

        votes_by_age_group[year] = {
            group: int(round(votes))
            for group, votes in group_votes.items()
        }
        
        # convert absolute votes to weights
        for group in group_votes:
            group_votes[group] /= total_votes

        row = {"year": year}
        row.update(group_votes)
        weights_data.append(row)

    df_weights = pd.DataFrame(weights_data)
    
    return df_weights, votes_by_age_group

a,b = calclate_weights()
print("df_weights: \n", a)
print("votes_by_age_group: \n", b)

