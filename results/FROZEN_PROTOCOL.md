# Protocol frozen before the 2025 season was scored
Written: 2026-12-24 22:39
Development seasons: 2023, 2024 (all design choices). Holdout: 2025, scored once with 20 farmer seeds, rule-based farmers.
Design: behaviour-aware scheduler, blend 0.7 toward 2023-24 slot means, no spatial smoothing, holding allowed, archived GFS forecast (2-day lead).
District list, smoke climatology and wind centroids come from 2023-24 only.
Outcome: change in Lahore exposure to smoke from Pakistani fires, relative to the ban as simulated.
- H1: scheduler lower than ban.
- H2: scheduler lower than wind rule.
- H3: scheduler lower than fixed 11-14 h rule (dev gap was about 3 points on average; may fail).
- H4: machines for 10% of fields, targeted by smoke climatology, beat the same number offered at random, under the scheduler.
- H5: scheduler + targeted machines beats midday rule + targeted machines (dev: mixed; may fail).
Uncertainty: 7-day block bootstrap over days (2000 draws) on the paired difference of seed-mean daily exposure. A hypothesis is supported if the 95% interval excludes 0.
All results are reported whatever the outcome. No design change after scoring.
sha256 of code: f08e64225a4a3418659bd4fece6aa0f9cb1a75455878ac1fdf8f345cadfe81f5
