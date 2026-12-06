---
name: solar-neighbourhood-populations
description: Stellar populations of the Gaia 100 pc sample - thin disc vs halo kinematics, the Hyades cluster, the white dwarf sequence, variables, the infrared HRD and the luminosity function with its completeness test
---

# Populations of the solar neighbourhood

Start from the CLEAN sample: `fetch_gaia_sample(output_dir, source="bundled", data_release="dr2")`
-> `apply_gaia_quality_filters(input_file, output_dir)`. All tools below take
that CSV as `input_file` (the 3-column CMD table lacks the columns they need
and is rejected with a clear error).

## Kinematics (Fig. 7)
`plot_kinematics_cmd(input_file, output_dir, slow_max_km_s=40,
mid_range_km_s=[60, 150], halo_min_km_s=200)` -> velocity-sliced HRDs plus a
mean tangential-velocity map. v_T = 4.74 * mu / parallax (km/s). Expect the
slow slice to show the young thin disc (upper main sequence), the fast slice
a bluer, metal-poor halo main sequence (100 pc: ~472 halo stars).

## Hyades (Sect. 4)
`plot_hyades(input_file, output_dir)`: selection by parallax 19-24 mas,
pmra 80-140, pmdec -60..-10 mas/yr and the sky box; 100 pc sample -> 315
members at 47 pc, a thin single-age main sequence. Check with
`plot_gaia_sky_map` (the cluster stands out at l = 180, b = -22 deg).

## White dwarfs (Fig. 13)
`plot_white_dwarfs(input_file, output_dir)`: M_G > 3.25(BP-RP) + 9.63 ->
11,007 white dwarfs; look for the H/He (DA/DB) bifurcation.

## Variables and infrared
`plot_variable_stars_cmd` (1,103 DR2-flagged variables: instability strip,
long-period giants) and `plot_infrared_cmd` (G-Ks vs M_Ks for 2MASS-matched
stars, 200,814 of 212,728).

## Luminosity function (summary statistic)
`plot_gaia_luminosity_function(input_file, output_dir)` -> PNG plus a CSV of
stars per 0.5 mag M_G bin (abs_g_lo, abs_g_hi, n_stars, n_stars_inner,
n_stars_inner_x64). The inner R/4 sphere scaled by 64 tests completeness:
where it exceeds the full sample, the outer shell is incomplete (faint end,
G-limited). Headline: ~93% of neighbours are fainter than the Sun (M_G = 4.67).

## Report
Counts per population, the PNG/CSV paths, and the physical reading of each
figure. Say explicitly that these are measured Gaia data (name the release: DR2 for the bundled sample), not simulations. For DR4, fetch with `source="archive"` (default `data_release="dr4"`); the counts quoted here are DR2 numbers.
