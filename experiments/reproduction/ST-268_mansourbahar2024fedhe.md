> [!NOTE]
> This file was written by Claude Opus 5.5. The steps were validated by [Fatima Kaleem](https://github.com/fatzzi).

# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run FedHE-Graph: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://gitlab.liris.cnrs.fr/gladis/graphfl (cloned 2026-11-15), linked in footnote 5 of the paper.
  The GitHub repository the README tells users to clone (`kamelferrahi/MAGIC_FEDERATED_FedML`) returns 404.
- Commit: c504c183c7050a638a62341dd52b19794f22159f (2024-03-12, the last commit)
- Patches: `experiments/reproduction/ST-268_mansourbahar2024fedhe/` holds `run.patch` ([Deviation 2][d2]),
  `config.yaml` ([Deviation 3][d3]), `mpi_launch.py` ([Deviations 4][d4] and [5][d5]), `score_distances.py`
  ([Deviation 6][d6]) and `requirements-frozen.txt`, the full package list of the environment.

## Machine

- OS: Ubuntu 24.04.3 LTS (WSL 2)
- Processor: Intel Core i5-13420H
- RAM: 7.6 GiB
- GPU: NVIDIA GeForce RTX 3050 6GB Laptop GPU, used only for MAGIC's `eval.py` in step 4

## Data used

The release's own preprocessed DARPA E3 graphs (`data/<dataset>/graphs.zip` for Cadets, Theia and Trace), not graphs
rebuilt from the raw logs. The results cover the model, federated training and evaluation code; log parsing and graph
construction are not tested. The zips are byte-identical to those in the MAGIC release. Wget and StreamSpot data are
not in the release, so those results of the paper are not reproduced.

## Steps

Get the upstream code at the commit named above. Every later command runs from the root of the upstream checkout,
`graphfl/`:

```bash
git clone https://gitlab.liris.cnrs.fr/gladis/graphfl.git
cd graphfl
git checkout c504c183c7050a638a62341dd52b19794f22159f
export FILES=$PARIAH/experiments/reproduction/ST-268_mansourbahar2024fedhe
```

`$PARIAH` is a checkout of https://github.com/syedtaha22/pariah.

1. Create the environment ([Deviation 1][d1]), with Open MPI installed on the system:

   ```bash
   uv venv --python 3.11 .venv
   grep -v '^mpi4py' requirement.txt > /tmp/fedhe-req.txt
   echo 'mpi4py==3.1.5' >> /tmp/fedhe-req.txt
   echo 'setuptools<70' > /tmp/fedhe-build.txt
   uv pip install --python .venv/bin/python -r /tmp/fedhe-req.txt \
     -f https://data.pyg.org/whl/torch-2.1.0+cu121.html --build-constraint /tmp/fedhe-build.txt
   uv pip install --python .venv/bin/python setuptools==69.0.3
   ```

2. Unpack the data in place:

   ```bash
   for d in cadets theia trace; do python -c "import zipfile; zipfile.ZipFile('data/$d/graphs.zip').extractall('data/$d')"; done
   ```

3. Score the shipped distance files in `save_results/`, `eval_result/` and the repository root with correct labels
   ([Deviation 6][d6]), in an environment with DGL (the MAGIC environment was used):

   ```bash
   python $FILES/score_distances.py . cadets save_results/distance_save_cadets_*.pkl eval_result/distance_save_cadets.pkl distance_save_cadets.pkl
   python $FILES/score_distances.py . theia save_results/distance_save_theia_*.pkl
   python $FILES/score_distances.py . trace save_results/distance_save_trace_*.pkl
   ```

4. Evaluate each of the 9 shipped checkpoints in `result/` with distances recomputed: remove
   `eval_result/distance_save_<dataset>.pkl` first ([Finding 4][f]), then run the authors' `eval.py` after setting
   `dataset_name` (line 16) and the checkpoint path (line 42) to the checkpoint under test. The same checkpoints were
   also evaluated with MAGIC's unchanged `eval.py` (MAGIC v1.0.6, its own environment, GPU) on this release's data.

5. Federated training at the paper's settings, 3 clients and 1 round, on CPU ([Deviations 2 to 5][d2]). Copy
   `config.yaml` over `fedml_config.yaml`, set `dataset` and `federated_optimizer` for the run (`FedAvg_seq` or
   `FedOpt_seq`). Move the shipped files in `result/` and `eval_result/` aside first: the run writes the global model
   to `result/FedAvg-<dataset>.pt` whatever the optimizer, and the evaluation would otherwise read the shipped
   distance file ([Finding 4][f]).

   ```bash
   git apply $FILES/run.patch
   cp $FILES/config.yaml config.yaml
   export FEDHE_SEQ_SERVER_TEST=1
   mpirun -np 2 --oversubscribe python $FILES/mpi_launch.py main.py --cf config.yaml
   ```

   `FEDHE_SEQ_SERVER_TEST=1` makes `mpi_launch.py` replace the server test hook ([Deviation 5][d5]), so the run saves
   the global model and evaluates it. Run for Cadets and Theia, FedAvg and FedOpt.

## Results

Counts are TP / FN / FP / TN with correct labels ([Finding 2][f]). Table 2 prints its TP and TN columns swapped;
below they are restated with correct names.

### Shipped distance files (step 3)

| Dataset | Row | Table 2 | From shipped file | Match |
| --- | --- | --- | --- | --- |
| Cadets | FedOpt | 12816 / 30 / 741 / 343586 | 12816 / 30 / 741 / 343586 | yes |
| Cadets | FedProx | 12816 / 30 / 716 / 343611 | 12816 / 30 / 716 / 343611 | yes |
| Cadets | FedAvg | 12817 / 29 / 703 / 343624 | 12816 / 30 / 709 / 343618 | no |
| Cadets | MAGIC | 12816 / 30 / 759 / 343568 | MAGIC's file: 12816 / 30 / 759 / 343568 | yes |
| Theia | FedOpt | 25318 / 1 / 462 / 318986 | 25318 / 1 / 462 / 318986 | yes |
| Theia | FedProx | 25318 / 1 / 431 / 319017 | 25318 / 1 / 431 / 319017 | yes |
| Theia | FedAvg | 25318 / 1 / 433 / 319015 | 25318 / 1 / 433 / 319015 | yes |
| Theia | MAGIC | 25318 / 1 / 456 / 318992 | MAGIC's file: 25318 / 1 / 456 / 318992 | yes |
| Trace | FedOpt | 68072 / 14 / 5354 / 610667 | 68072 / 14 / 5354 / 610667 | yes |
| Trace | FedProx | 68072 / 14 / 4003 / 612018 | 68072 / 14 / 4003 / 612018 | yes |
| Trace | FedAvg | 68072 / 14 / 4008 / 612013 | 68072 / 14 / 4008 / 612013 | yes |
| Trace | MAGIC | 68072 / 14 / 5354 / 610667 | MAGIC's file: 68072 / 14 / 569 / 615452 | no |

The shipped files give 10 of the 12 DARPA rows. Table 2's Trace MAGIC row is identical to its FedOpt row; MAGIC's own
Trace result is 569 FP. Table 4's FPR is FP divided by all test nodes (for example Trace 4003 / 684107 = 0.585%,
paper 0.58), not FP / (FP + TN).

### Shipped checkpoints, distances recomputed (step 4)

| Dataset | Checkpoint | Counts | Table 2 row | Match |
| --- | --- | --- | --- | --- |
| Cadets | `FedAvg-cadets.pt` | 12816 / 30 / 682 / 343645 | FedAvg (703 FP) | no |
| Cadets | `FedProx-cadets.pt` | 12816 / 30 / 716 / 343611 | FedProx | yes |
| Cadets | `FedOpt-cadets.pt` | 12816 / 30 / 741 / 343586 | FedOpt | yes |
| Theia | `FedAvg-theia.pt` | 25318 / 1 / 431 / 319017 | FedAvg (433 FP) | no |
| Theia | `FedProx-theia.pt` | 25318 / 1 / 431 / 319017 | FedProx | yes |
| Theia | `FedOpt-theia.pt` | 25318 / 1 / 462 / 318986 | FedOpt | yes |
| Trace | `checkpoint-trace.pt` | 68072 / 14 / 5354 / 610667 | FedOpt row, not FedAvg | no |
| Trace | `FedProx-trace.pt` | 68072 / 14 / 4003 / 612018 | FedProx | yes |
| Trace | `FedOpt-trace.pt` | 68073 / 13 / 9561 / 606460 | FedOpt (5354 FP) | no |

The authors' `eval.py` and MAGIC's `eval.py` give identical counts for all 9 checkpoints. 5 of 9 reproduce their
Table 2 row. No checkpoint gives a FedAvg row. `FedAvg-theia.pt` has the same weights as `FedProx-theia.pt`.
Evaluation took about 16 min (Cadets, Theia) and 60 min (Trace) per checkpoint on CPU.

### Federated training (step 5)

| Dataset | Run | Counts | AUC | Precision | Table 2 | Match |
| --- | --- | --- | --- | --- | --- | --- |
| Cadets | FedAvg | 12816 / 30 / 709 / 343618 | 0.99788 | 0.9476 | 12817 / 29 / 703 / 343624 | no (6 FP, 1 FN) |
| Cadets | FedOpt | 12816 / 30 / 741 / 343586 | 0.99779 | 0.9453 | 12816 / 30 / 741 / 343586 | yes |
| Theia | FedAvg | 25318 / 1 / 436 / 319012 | 0.99872 | 0.9831 | 25318 / 1 / 433 / 319015 | no (3 FP) |
| Theia | FedOpt | 25318 / 1 / 462 / 318986 | 0.99868 | 0.9821 | 25318 / 1 / 462 / 318986 | yes |

The FedOpt models are within 7.5e-05 of the untrained seed-0 model, as are the shipped `FedOpt-cadets.pt` and
`FedOpt-theia.pt` ([Finding 5][f]); the FedOpt rows reproduce exactly because they depend only on the seed. Our FedAvg
models differ from the shipped FedAvg and FedProx checkpoints by up to 0.062 (Cadets) and 0.013 (Theia) in weights.
Each run took 1 h 20 min to 2 h (training 20 to 30 min, the rest CPU k-NN evaluation). Trace was not trained
([Deviation 4][d4]).

## Findings

1. The release has no AES or RSA code; no file mentions encryption or a crypto library. The hybrid encryption of
   Sections 5 and 6.6 cannot be tested.
2. `model/eval.py` swaps TP and TN when counting, and Table 2's TN and TP columns hold the swapped values. FP and FN
   are correct.
3. `fedml_config.yaml` sets 4 clients and 100 rounds; the paper reports 3 clients and 1 round. FedML trains one client
   per MPI process besides the server, so the README's `mpirun -np 4` with 4 clients trains only 3.
4. The evaluation reuses `eval_result/distance_save_<dataset>.pkl` when present, and one ships for Cadets, so a newly
   trained Cadets model is scored with old distances unless the file is removed. The training subsample for the mean
   distance is meant to be random, but `random.shuffle` shuffles a copy, so the first 50,000 training nodes are always
   used.
5. With `server_lr` 0.001 and one round, FedOpt moves the global model 0.1% of the way to the clients' average, so the
   FedOpt rows of Table 2 score an untrained MAGIC. FedOpt also needs `server_optimizer`, which the config does not
   set.
6. The trainer has no proximal term, so FedProx trains and aggregates exactly as FedAvg.
7. The aggregator saves every model under a FedAvg name, so the shipped files were renamed by hand, and some names are
   wrong: `checkpoint-trace.pt` is the FedOpt model, `FedOpt-trace.pt` matches no row, `FedAvg-theia.pt` has the same
   weights as `FedProx-theia.pt`.
8. Thresholds come from recall targets checked against the test labels, as in MAGIC.
9. `trainer/magic_trainer.py` calls `input("start?")` before DARPA training; under `mpirun` the client ranks have no
   stdin, so it raises `EOFError`.
10. The Wget loader reads absolute paths on the authors' machine (`data/data_loader.py`, `utils/loaddata.py`).
11. `fedml_config.yaml` contains a wandb API key (wandb is disabled).

## Deviations

### 1. Environment

**Problem:** The README asks for Python 3.8 and mpi4py 3.1.3, but numpy 1.26.3 in `requirement.txt` does not install
on 3.8, the shipped `__pycache__` files are `cpython-311`, and `requirement.txt` pins mpi4py to a local conda build
path.

**Change:** Python 3.11; mpi4py 3.1.5 (the 3.1.x release current at the conda build date, 2023-10-17, and the first to
support 3.11), built against the system Open MPI 4.1.6; setuptools 69.0.3 added because FedML imports
`pkg_resources`; the torch-cluster, torch-scatter, torch-sparse and torch-spline-conv wheels from PyG's index for torch
2.1 with CUDA 12.1. All other pins as in `requirement.txt`.

### 2. `input("start?")` (`run.patch`)

**Problem:** [Finding 9][f]: DARPA training fails under `mpirun`.

**Change:** The line is removed from `trainer/magic_trainer.py`. One line.

### 3. Configuration (`config.yaml`)

**Problem:** The shipped config does not use the paper's settings, lacks `server_optimizer` for FedOpt
([Findings 3 and 5][f]), and contains a wandb key.

**Change:** `config.yaml` is the authors' `fedml_config.yaml` with 3 clients, 1 round, `server_optimizer: "sgd"` (the
value in FedML's template config shipped in the release, `a.yaml`), `worker_num: 1` for sequential mode, and the wandb
key removed. All other values as in the authors' file (lr 0.001, server_lr 0.001, server_momentum 0.9, CPU,
random_seed 0).

### 4. Sequential training (`mpi_launch.py`)

**Problem:** One MPI process per client needs more than the 7.6 GiB of RAM available: three Cadets clients were killed by the
out-of-memory killer within a minute. Also, `fedml.init()` uses `mpi4py.MPI` after only `import mpi4py`, which fails
unless `mpi4py.MPI` was imported first.

**Change:** Training uses FedML's sequential FedAvg and FedOpt (`FedAvg_seq`, `FedOpt_seq`): one worker trains the 3
clients in turn from the same global model, and the server averages with the same sample-count weights. Within one
process the clients do not each start from a fresh random state, so the result is not bit-identical to a parallel run.
FedProx is not trained, since FedML has no sequential FedProx and FedProx equals FedAvg in this code ([Finding 6][f]).
`mpi_launch.py` imports `mpi4py.MPI` and then runs `main.py` unchanged. Trace ran out of memory in client 0's first
epoch in sequential mode too (7.4 GB resident) and was not trained.

### 5. Server test hook (`mpi_launch.py`)

**Problem:** FedML's sequential aggregators never call the authors' `test_all()`, which is where the global model is
saved and evaluated, so a sequential run saves no model.

**Change:** With `FEDHE_SEQ_SERVER_TEST=1`, `mpi_launch.py` makes the sequential servers call `test_all()` as FedML's
parallel FedAvg server does. Training and aggregation are not changed.

### 6. Scoring with correct labels (`score_distances.py`)

**Problem:** The authors' evaluation prints TP and TN swapped ([Finding 2][f]), and the shipped distance files can
only be scored by running a model.

**Change:** `score_distances.py` rebuilds the test labels as the authors' evaluation does, applies the same recall
cut-off threshold and counts TP, FN, FP and TN with correct labels, without running a model. Usage:
`python score_distances.py <repo dir> <dataset> <file> [<file> ...]`.

## Checksums

The authors publish no checksums. The data files in the repository:

| File | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `data/cadets/graphs.zip` | 8198794 | `53991e4889e37681edc519a3b0d2268f4aad998148ab26116f56c0df9cb522a3` |
| `data/theia/graphs.zip` | 7877492 | `926b4e30a39b1680fe512ef015bfe03ab85760e12dc7d8ae88da40a346bd6864` |
| `data/trace/graphs.zip` | 20319556 | `d97a2e8062695a717d58e4cfa5847bf9c47120669aff7675d96a464f99a53f15` |

[f]: #findings
[d1]: #1-environment
[d2]: #2-inputstart-runpatch
[d3]: #3-configuration-configyaml
[d4]: #4-sequential-training-mpi_launchpy
[d5]: #5-server-test-hook-mpi_launchpy
[d6]: #6-scoring-with-correct-labels-score_distancespy
