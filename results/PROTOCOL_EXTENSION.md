# Protocol for five more seasons (2018-2022), written before any of them was opened
Written: 2026-12-25 02:44
Why: the 2025 holdout is one season. These five seasons were never used for design, tuning, or testing.
Design: exactly the design frozen on 2026-12-24 (see FROZEN_PROTOCOL.md). src/sim.py is used unchanged. Nothing is tuned on these seasons.
District list, release points, smoke climatology: from the original seasons, as before.
Forecast: no GFS archive exists for these years, so the schedule uses the weather of two days earlier, as was done for 2023. This is a handicap for the schedule and the wind rule.
Farmers: rule-based, 10 seeds a season. Outcome: change in Lahore exposure to smoke from Pakistani fires relative to the ban, scored with ERA5 and a second particle seed.
Tests, on the mean of the five seasons (each season weighs the same):
- E1-E5 repeat H1-H5: schedule vs ban; vs wind rule; vs midday rule; targeted vs random machines (10%) under the schedule; schedule + targeted vs midday + targeted.
- E6 (new, practical): the midday rule loses less than 5 points against the schedule (upper end of the 95% interval below 5).
Uncertainty: 7-day block bootstrap within each season, 2000 draws. Supported if the interval excludes 0 (E1-E5) or stays below 5 (E6).
Also reported: every season on its own. All results are reported whatever the outcome. No design change after scoring.
sha256 of src/sim.py: 5d6170a90d8e9b8cb39c54ffd23c26ede0396d5839564140b34ee81e2c8ed4fc

## Air quality check on the same seasons (added 02:48, before any of this data was opened)
Monitor: the same Lahore monitor as before (OpenAQ location 8664), days with at least 18 hourly values, any of the seasons 2018-2022 with at least 30 such days.
- V1: rank correlation between modelled smoke from the observed fires and daily PM2.5, per season and as the mean over seasons.
- V2 (main): the same, after removing the effect of stagnant air (1/ventilation) and a linear trend within the season (partial rank correlation). Interval: 7-day block bootstrap within seasons.
The model is not changed whatever the result.

## Reading note (added 02:49, before scoring)
Published satellite work reports that burning in Indian Punjab peaked near 13:30 in 2020 and near 17:00 in 2024. The assumed late burning therefore fits recent years. The five older seasons test the design under other weather and other fire calendars with today's burning hours, and are not a reconstruction of those years.
