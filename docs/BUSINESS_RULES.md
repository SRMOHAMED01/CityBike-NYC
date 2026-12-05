# Business rules

A station is empty when installed and open for renting with zero bikes. It is full when installed and open for returns with zero docks. It can satisfy both predicates. A station closed for both actions is unavailable. Disabled bikes and docks are recorded separately.

Measure duration from the first archived observation in the current continuous run. Break runs across gaps longer than three minutes or changes in state. Mark an observation stale after three minutes by default. This age checks both collection and station reporting time. Status categories are mutually exclusive for summary counts. A station observed as both empty and full has its own category.

Future lost-trip estimates should multiply a historical departure rate by supported shortage minutes and report coverage. GBFS observations are inventory snapshots. Historical departures are completed rides.

Split empty intervals at each business-hour boundary. For 07:40–08:30 at 12 then
60 expected departures per hour, the contributions are 4 and 30, totaling 34.
Use UTC elapsed time for minutes and America/New_York for profile keys. Indicate
both the fraction of monitoring time observed and the fraction of observed
empty minutes with a usable demand profile. A rainy/dry comparison describes
association across comparable hours. Live inventory changes cannot supply an
exact completed-trip count for today.

A station report already more than three minutes old at acquisition breaks
the shortage run even when snapshots arrive on schedule. An unknown station
report time also breaks the run.
