---
name: reproduce-babusiaux-hrd
description: Reproduce the Gaia DR2 observational HR diagram of Babusiaux et al. (2018) Fig. 5c (212,728 stars within 100 pc) step by step, explaining each quality cut and checking the count, then vary the sample radius or the cuts
---

# Reproduce Babusiaux+18 Fig. 5c and explore the selection

Reference: Gaia Collaboration, Babusiaux et al. 2018, A&A 616, A10
(arXiv:1804.09378), Sect. 2.1 and Fig. 5c.

## 1. Sample
`fetch_gaia_sample(output_dir, min_parallax_mas=10, min_parallax_snr=10,
source="auto", data_release="dr2")` - the paper is DR2, and the server's
default release is now DR4. Prefer `"bundled"` when offline or in a hurry (identical
result for these cuts; looser cuts than 10 mas / SNR 10 need the live
archive). Quote `metadata["adql"]`: no `SELECT TOP` - a truncated result is
not a random sample.

## 2. Cuts, one at a time
Call `apply_gaia_quality_filters(input_file, output_dir)` with the defaults
(min_phot_g_snr=50, min_phot_bprp_snr=20, apply_excess_factor_cut=true,
apply_astrometry_cut=true) and check `n_output == 212728` and
`published_count_fig5c`. To show why each cut matters, rerun with one switched
off (e.g. `apply_excess_factor_cut=false`: a plume of blended sources crosses
the diagram) and plot both; file names carry an input hash, so runs never
overwrite each other.

## 3. Diagram
`compute_gaia_absolute_magnitudes` -> `plot_gaia_cmd(input_file=<cmd csv>,
output_dir, save_pdf=true)`. Axes match the paper (BP-RP -1..5, M_G 17..-5).

## 4. Variations
- Smaller sphere: `min_parallax_mas = 1000 / R_pc` (40 -> 25 pc, 200 -> 5 pc);
  small samples shrink a lot under the cuts (DR2 has spurious high-parallax
  sources) and plots switch to points below 5,000 stars.
- `compare_distance_shells(input_file, output_dir, distances_pc=[25, 50, 100])`
  for the full Fig. 5.
- Raising `min_parallax_snr` preferentially removes faint red stars: say the
  sample is biased, not just smaller.
- Same diagram from Gaia DR4: `fetch_gaia_sample(output_dir, source="archive")`
  (default `data_release="dr4"`; needs a Gaia archive account on the server).
  The astrometric cut becomes RUWE < 1.4, the count is NOT 212,728, and the
  excess-factor envelope is the DR2 calibration - report
  `removed_by_each_filter_alone` for both releases side by side.

## Pitfalls to state in the report
d = 1/parallax is only safe because parallax SNR > 10; no extinction
correction (negligible within 100 pc); the unit-weight-error cut is the DR2
precursor of RUWE < 1.4; the 212,728 comparison applies only to the 100 pc
sample.
