What I need:

Data:
- voting behavior by age group
- voting participation by age group
- share of votes by age group -> to determine age group weights

Functionality:

weights.py
- calculation of weights per age group for a given year
- calculation of absolute votes for each age group to simulate elections

main.py
- run election simulation

visuals.py
- visualize election results


-----------------------------------------------------------------------------------------------
Next up:
- fix CLI 
    - turnout input (enter should skip -> and select a default fallback solution from the csv)
    - when running main, the CLI should ask not just for year and turnout, but also for saving
    - the name should be using an iid
- implement simulation logic
- implement print logic
- build graphical visualization