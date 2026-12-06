---
name: gaia-tour
description: Five-minute all-local tour of the Gaia server - datasets, the bundled 100 pc sample, the Babusiaux+18 quality cuts (212,728 stars), the HR diagram, distance shells, kinematics, variables, infrared, sky map, Hyades, white dwarfs and the luminosity function
---

# Gaia tour (bundled DR2 sample, all local, ~30 s of compute)

Goal: call every tool once on the published 100 pc sample so a new user sees
each capability and its headline number. Everything runs offline from the
bundled snapshot. Use one `output_dir`, e.g. `output/gaia-tour`.

## 1. Datasets
`list_gaia_datasets()` then `describe_gaia_dataset("gaia_dr2_100pc")`: units,
column conventions, access (bundled vs live archive), citation.

## 2. Fetch
`fetch_gaia_sample(output_dir, source="bundled", data_release="dr2")` -> 439,019 sources with
parallax >= 10 mas (d < 100 pc) and parallax_over_error > 10, CSV with Gaia
archive column names + `variable`, `j_m`, `ks_m`. (`source="auto"` tries the
live ESA archive first: ~13 min, heavy; `"bundled"` takes ~5 s.)
`metadata["adql"]` is the exact query - show it when explaining the sample.
The server's default release is Gaia DR4 (`data_release="dr4"`, live archive
only, needs a Gaia archive account on the server); the tour uses the bundled
DR2 snapshot so every number below is reproducible offline.

## 3. Quality cuts
`apply_gaia_quality_filters(input_file=<sample csv>, output_dir)` with the
defaults -> **212,728 stars, exactly the Babusiaux et al. (2018) Fig. 5c
count**. `metadata["removed_by_each_filter_alone"]` and `justifications`
explain each cut (G SNR > 50, BP/RP SNR > 20, excess factor, astrometry).

## 4. HR diagram
`compute_gaia_absolute_magnitudes(input_file=<clean csv>, output_dir)` ->
3-column CMD table (bp_rp, abs_g_mag, parallax). Then
`plot_gaia_cmd(input_file=<cmd csv>, output_dir)` -> Fig. 5c. Note:
plot_gaia_cmd takes the CMD table; every other plot tool takes the CLEAN
sample CSV.

## 5. The rest of the paper, one call each (on the clean CSV)
| call | headline (100 pc) | paper |
|---|---|---|
| `compare_distance_shells(input_file, output_dir)` | 3,724 / 29,683 / 212,728 stars within 25 / 50 / 100 pc | Fig. 5 |
| `plot_kinematics_cmd(input_file, output_dir)` | 134,733 slow (v_T < 40) / 34,183 intermediate / 472 halo (v_T > 200 km/s) | Fig. 7 |
| `plot_variable_stars_cmd(input_file, output_dir)` | 1,103 DR2-flagged variables | Fig. 15 |
| `plot_infrared_cmd(input_file, output_dir)` | 200,814 2MASS-matched stars | Fig. 6 |
| `plot_gaia_sky_map(input_file, output_dir)` | Hyades at (l, b) = (180, -22) deg | - |
| `plot_hyades(input_file, output_dir)` | 315 members, mean distance 47.0 pc | Sect. 4 |
| `plot_white_dwarfs(input_file, output_dir)` | 11,007 white dwarfs (M_G > 3.25(BP-RP) + 9.63) | Fig. 13 |
| `plot_gaia_luminosity_function(input_file, output_dir)` | 93% of stars fainter than the Sun; PNG + binned-count CSV | - |

Every plot tool takes `save_pdf=true` for a vector PDF next to the PNG.

## Report
The 212,728 vs published comparison, the table above with the PNG paths, and
one sentence per figure on what it shows (main sequence, binary sequence,
white dwarf H/He bifurcation, thin disc vs halo kinematics, the faint-end
incompleteness of the luminosity function).
