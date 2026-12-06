---
name: hpc-dispatch-handoff
description: Run this server's heavy kernel (kernels.fetch_gaia_sample - the full Gaia DR4 (default) or DR2 archive query with 2MASS cross-match) on ALCF Polaris or NERSC Perlmutter through the hep-genesis IRI engine - client-side pack export (hosted) or server-side set_dispatch (own machine)
---

# HPC dispatch handoff

This server holds NO facility credentials, project, workdir or environment
settings. All facility access goes through IRI (job submission) and Globus /
the IRI filesystem API (staging) via the hep-genesis engine; nothing here
writes batch scripts or opens SSH sessions. Tool names `set_dispatch`,
`get_dispatch`, `auth_status`, `export_dispatch_pack` are a cross-server
convention matched by the hep-genesis harness.

## Kernels in this server
| kernel | when worth dispatching | duration_hint_s |
|---|---|---|
| `kernels.fetch_gaia_sample` | live archive queries: full-table scans take ~13 min for the 100 pc sample and longer for looser parallax floors (< 10 mas, beyond the bundled snapshot) | 1800 |

Args (JSON): `{"min_parallax_mas": 10.0, "min_parallax_snr": 10.0}`.
pip_deps: numpy, astroquery (the node needs outbound HTTPS to
gea.esac.esa.int). The kernel writes `gaia_sample.csv` into the job directory
(same columns as the local tool) and returns `n_rows`, `file`, `adql`.
Plotting and filtering stay local: they take seconds on the 100 pc sample.

## Client-side (hosted servers - recommended)
1. `export_dispatch_pack` -> the client saves `files` locally (do NOT echo
   their contents) and reads `kernels`: each has `function`, `args_shape`,
   `pip_deps`, `duration_hint_s`, `returns`.
2. On the client's facility server call
   `run_pack_kernel(pack=<saved>/tools, function="kernels.fetch_gaia_sample",
   args={"min_parallax_mas": 5.0, "min_parallax_snr": 10.0},
   pip_deps=["numpy","astroquery"], duration>=1800, artifact_dir=<run dir>)`.
3. The returned `gaia_sample.csv` is a normal sample CSV: on a server-side or
   local install pass it to `apply_gaia_quality_filters` as `input_file`.
   Long jobs: `wait=False`, then `find_dispatched_jobs` /
   `collect_dispatched_job(record=...)`.

## Server-side (server runs on the user's own machine)
1. `auth_status` -> IRI + transfer tokens must be "available".
2. `set_dispatch("perlmutter" | "polaris")`. `fetch_gaia_sample` with
   `source="archive"` or `"auto"` now runs the query as one facility job and
   moves the CSV into `output_dir`; `metadata["computed_on"]` reports the
   host. `source="bundled"` always runs locally. `set_dispatch("local")` to
   undo. The node needs Gaia archive credentials in its own environment
   (GAIA_ARCHIVE_USER etc., see the README): anonymous archive jobs stop
   after ~1 min, and credentials never travel in the kernel arguments.
3. Never blind-retry a failed dispatch: surface the error. A walltime
   rejection may be resubmitted ONCE with a shorter duration.
