> [!NOTE]
> This file was written by Claude Opus 5.5. The steps were validated by [Fatima Kaleem](https://github.com/fatzzi).

# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run EULER: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/iHeartGraph/Euler (cloned 2026-11-23), reference [36] of the paper
- Commit: b6ab8fdf (2023-11-06, the last commit on `main`). The upstream `acm` branch is later work (OpTC, timing)
  and is not part of this paper, so it was not used.
- Patches: `experiments/reproduction/ST-078_king2022euler/` holds `rpc_timeout.patch` ([Deviation 4][d4]),
  `check_overlap.py` ([Finding 1][f]), `check_split.py` ([Finding 20][f]) and `requirements-frozen.txt`, the full
  package list of the environment.

## Machine

- OS: Ubuntu 24.04.3 LTS (WSL 2)
- Processor: Intel Core i5-13420H, 12 threads
- RAM: 7.6 GiB
- GPU: not used (the authors' conda list is a CPU build: `cpuonly`, `pytorch 1.13.1 py3.10_cpu_0`)

## Data used

- Benchmarks (Tables II to IV): the pickles shipped in the release, `benchmarks/data/{enron10,fb,dblp}`. `dblp` is
  the paper's COLAB.
- LANL (Tables V and VI): `auth.txt.gz` and `redteam.txt.gz` from https://csr.lanl.gov/data/cyber1/, which are
  given out through a download form. They are not in the release. Checksums are under Checksums.

## Steps

Get the upstream code at the commit named above. Every later command runs from the root of the upstream checkout,
`Euler/`:

```bash
git clone https://github.com/iHeartGraph/Euler.git
cd Euler
git checkout b6ab8fdf
export FILES=$PARIAH/experiments/reproduction/ST-078_king2022euler
```

`$PARIAH` is a checkout of https://github.com/syedtaha22/pariah.

1. Create the environment ([Deviation 1][d1]):

   ```bash
   uv venv --python 3.10.8 .venv
   uv pip install --python .venv/bin/python --index-url https://download.pytorch.org/whl/cpu torch==1.13.1+cpu
   uv pip install --python .venv/bin/python -f https://data.pyg.org/whl/torch-1.13.0+cpu.html \
     torch-scatter==2.1.0 torch-sparse==0.6.16 torch-cluster==1.6.0
   uv pip install --python .venv/bin/python torch_geometric==2.2.0 numpy==1.23.5 pandas==1.4.3 \
     scikit-learn==1.1.1 scipy==1.9.3 joblib==1.1.0
   ```

2. Benchmarks ([Deviation 2][d2]). Point the loader at the shipped data, then run the authors' script once per
   learning rate:

   ```bash
   cd benchmarks
   sed -i "s#/mnt/raid0_24TB/isaiah/code/TGCN/src/data#$PWD/data#" loaders/load_vgrnn.py
   python euler_test.py --lr 0.02          # detection, also 0.01
   python euler_test.py -p --lr 0.02       # prediction and new-link prediction, also 0.2, 0.1, 0.005
   ```

   Each invocation runs all three datasets, with 5 tests each. Then run the overlap check for Finding 1:

   ```bash
   python $FILES/check_overlap.py . overlap.json
   ```

3. LANL preprocessing ([Deviation 3][d3]). Fill in the three blank paths in `lanl_experiments/loaders/split.py`.
   `auth.txt` is 69 GB unpacked, so it is streamed through a named pipe instead of written to disk:

   ```bash
   cd lanl_experiments/loaders
   zcat redteam.txt.gz > $LANL/redteam.txt
   mkfifo $LANL/auth.fifo && (zcat auth.txt.gz > $LANL/auth.fifo &)
   sed -i "s#^RED = ''.*#RED = '$LANL/redteam.txt'#; s#^SRC = ''.*#SRC = '$LANL/auth.fifo'#; s#^DST = ''.*#DST = '$LANL/split/'#" split.py
   python split.py
   python $FILES/check_split.py $LANL/split $LANL/redteam.txt checks.json
   ```

4. LANL training ([Deviation 4][d4]). Set `LANL_FOLDER` and run the first detection command of
   `runall_LANL.sh` with one run and two workers:

   ```bash
   cd lanl_experiments
   sed -i "s#^LANL_FOLDER = None#LANL_FOLDER = '$LANL/split/'#" loaders/load_lanl.py
   python run.py -t 1 -d 0.5 -e GCN -w 2
   git apply $FILES/rpc_timeout.patch && python run.py -t 1 -d 0.5 -e GCN -w 2
   ```

   `lanl_experiments/` must be copied with `cp -rL` if it is run from a copy ([Finding 21][f]).

## Results

### Benchmarks (step 2)

Mean ± standard error over the 5 tests of one invocation, in percent, as `euler_test.py` prints it. Learning rate =
the value the script's comment gives for that dataset and task.

| Table | Dataset | lr | Paper AUC | Ours AUC | Paper AP | Ours AP |
| --- | --- | --- | --- | --- | --- | --- |
| II detection | Enron | 0.02 | 97.34 ± 0.41 | 96.23 ± 0.41 | 97.06 ± 0.48 | 95.95 ± 0.37 |
| II detection | COLAB | 0.02 | 91.89 ± 0.76 | 89.46 ± 0.55 | 92.85 ± 0.88 | 90.64 ± 0.83 |
| II detection | Facebook | 0.01 | 92.20 ± 0.56 | 91.34 ± 0.47 | 91.74 ± 0.71 | 90.65 ± 0.60 |
| III prediction | Enron | 0.02 | 93.15 ± 0.42 | 92.36 ± 0.31 | 94.10 ± 0.32 | 93.05 ± 0.37 |
| III prediction | COLAB | 0.02 | 86.54 ± 0.20 | 85.87 ± 0.21 | 89.03 ± 0.08 | 87.83 ± 0.29 |
| III prediction | Facebook | 0.02 | 90.88 ± 0.12 | 88.25 ± 0.79 | 89.98 ± 0.19 | 86.52 ± 0.94 |
| IV new link | Enron | 0.2 | 87.92 ± 0.64 | 60.06 ± 3.70 | 88.49 ± 0.55 | 57.26 ± 2.78 |
| IV new link | COLAB | 0.005 | 78.39 ± 0.68 | 75.99 ± 0.77 | 81.34 ± 0.62 | 78.29 ± 1.00 |
| IV new link | Facebook | 0.1 | 89.02 ± 0.09 | 77.35 ± 0.47 | 87.54 ± 0.11 | 73.43 ± 0.65 |

- Detection is 0.9 to 2.4 points below Table II, and prediction 0.7 to 3.5 points below Table III.
- New-link prediction at the comment's learning rates is far below Table IV for Enron and Facebook. At the script
  default of 0.02 it is closer: AUC 86.96 (Enron), 77.69 (COLAB), 86.40 (Facebook).
- Each invocation took 16 to 26 minutes on CPU.

### LANL preprocessing (step 3)

| Item | Table V | Ours |
| --- | --- | --- |
| Nodes | 17,685 | 15,610 |
| Events | 45,871,390 | 49,341,299 (NTLM lines of 1,051,430,459 in `auth.txt`) |
| Anomalous edges | 518 | 524 distinct label-1 edges per 0.5 h snapshot |
| Days | 58 | 58 |

- 734 of the 749 red-team events are labelled. One is labelled 0 ([Finding 12][f]). 14 have no NTLM event with the
  same time, source and destination.
- The run took 18 minutes on one core. The output is 502 files and `nmap.pkl`, 823 MB.

### LANL training (step 4)

No LANL result was obtained.

| Run | Code | Outcome |
| --- | --- | --- |
| 1 | release | Epoch 0 finished: validation AP 0.9919, AUC 0.9942, after about 2 min. Epoch 1 then failed: `RPC ran for more than set timeout (60000 ms)` ([Finding 22][f]). |
| 2 | `rpc_timeout.patch` | Killed for lack of memory about 13 min in, before epoch 0 finished: 7,755 MB of RAM used, 7 MB available, 7.0 GB summed RSS of the EULER processes ([Finding 23][f]). |

Not reproduced: Table VI (LANL detection and prediction, 18 configurations), and the UA rule, GL-LV and GL-GV rows,
for which the release has no code. The VGRNN and EvolveGCN baselines of Tables II to IV were not run.

## Findings

1. `benchmarks/loaders/load_vgrnn.py:78` makes each snapshot undirected (`to_undirected`) before `edge_tvt_split`
   splits the edge columns 85/5/10 at random. So the reverse of a test edge can be a training edge. On the shipped
   data (`check_overlap.py`), the reverse of 85.9% (Enron), 85.0% (Facebook) and 88.1% (COLAB) of test edges is a
   training edge of the same snapshot, and 83 to 88% of validation edges. The paper describes the graphs as directed.
2. The edge counts of Table I (Enron 4,784, COLAB 5,104, Facebook 23,394) equal the counts after `to_undirected`, so
   each undirected link is counted twice. Node counts match Table I (184, 315, 663).
3. `load_vgrnn.py:62` reads the data from an absolute path on the authors' machine.
4. `euler_test.py` makes the data split once per dataset, and all 5 tests start from a copy of the same initial
   model (line 201). The 5 tests therefore differ only by dropout, edge dropout and negative sampling. No seed is set
   anywhere.
5. `euler_test.py:50` clips gradients after `opt.step()` (line 47), so clipping has no effect on the update.
6. The learning-rate comment in `euler_test.py` gives 0.2 (Enron) and 0.1 (Facebook) for new-link prediction. These
   are outside the values the paper searches (0.03, 0.02, 0.01, 0.005). The script default is 0.02 for every dataset
   and task, and one invocation uses one learning rate for all three datasets.
7. Tables III and IV come from the same `-p` run, and model selection uses only the link-prediction validation
   score.
8. Early stopping counts only after epoch 100, with patience 100 and at most 1,500 epochs, as the paper states.
9. LANL edge weights: the default `std_edge_w` truncates count/std to an integer and takes a sigmoid, without
   subtracting the mean. Equation 13 subtracts it, and so does `standardized` in the same file.
10. LANL node features are identity only (`load_lanl.py:117`). The paper adds a user/computer/admin one-hot.
11. `split.py:107` keeps only lines containing NTLM. This is not in the paper.
12. `split.py:31` and `:72` skip the first line of `redteam.txt` and of `auth.txt` as a header, but neither file has
    one. The first red-team event (150885, C17693 to C1003), which is also the code's training cutoff, is labelled
    0 in the output, and the first `auth.txt` line, an NTLM logon at time 1, is dropped.
13. `split.py` labels an edge by (source, destination, time) and ignores the user.
14. LANL: patience 5 (paper: 10) and 8 workers by default (paper: 4).
15. `run.py -i D` gives a detector encoder with a predictor recurrent part (`impl==DETECT` in `spinup.py:163, 229`).
16. `load_partial_lanl` drops the last, unfinished snapshot when the files run out.
17. Precision is not computed. TP and FP are printed, so P = TP / (TP + FP).
18. `LANL_FOLDER`, `RED`, `SRC` and `DST` are blank placeholders.
19. `numpy` must be below 1.24, because the code uses `np.long`.
20. On the real data `split.py` keeps 49,341,299 NTLM events on 15,610 nodes. Table V gives 45,871,390 events and
    17,685 nodes; 17,685 is one more than the 17,684 computers on the dataset page.
21. `lanl_experiments/models` has three symlinks (`egcn_h.py`, `egcn_o.py`, `egcn_utils.py`) that point outside the
    folder, so they break when the folder is copied.
22. `spinup.py:136` leaves the RPC timeout at the PyTorch default of 60 s. With 2 workers, one distributed backward
    pass takes longer than that.
23. LANL training does not fit in 7.6 GiB, even with 2 workers. The identity features (an `eye` over 17,688 nodes,
    Finding 10) take about 1.25 GB per process. The paper ran on a 512 GB server, and the release states no memory
    requirement.
24. `requirements.txt` is a conda list added in 2023, after the paper.

Findings 9, 13 and 15 to 17 come from reading the code only. The LANL models did not get far enough to test them.

## Deviations

### 1. Environment

**Problem:** `requirements.txt` is a conda environment list ([Finding 24][f]), and conda is not installed on this
machine.

**Change:** Python 3.10.8 and the same pins, installed with uv: torch 1.13.1+cpu, torch_geometric 2.2.0,
torch-scatter 2.1.0, torch-sparse 0.6.16, torch-cluster 1.6.0, numpy 1.23.5, pandas 1.4.3, scikit-learn 1.1.1,
scipy 1.9.3, joblib 1.1.0. The PyG extension wheels are those for torch 1.13.0+cpu, the build tag the conda list
names.

### 2. Benchmark data path

**Problem:** [Finding 3][f]: the loader reads from the authors' machine.

**Change:** The path in `load_vgrnn.py:62` is replaced with the release's own `benchmarks/data`. Nothing else is
changed.

### 3. LANL preprocessing paths

**Problem:** [Finding 18][f]: `RED`, `SRC` and `DST` in `split.py` are blank, and unpacked `auth.txt` (69 GB) does
not fit on the disk.

**Change:** The three paths are filled in. `SRC` is a named pipe fed by `zcat auth.txt.gz`, and `split.py` reads it
line by line from the start, so it gets the same bytes. Nothing else is changed. The header skip of Finding 12 is
kept as released.

### 4. LANL training: data folder, workers, RPC timeout (`rpc_timeout.patch`)

**Problem:** [Finding 18][f]: `LANL_FOLDER` is blank. The default is 8 worker processes (paper: 4), each with its own
features ([Finding 23][f]), which is more than 7.6 GiB can hold, so 2 workers were used. With 2 workers, run 1 hit the 60 s RPC timeout
([Finding 22][f]).

**Change:** `LANL_FOLDER` is set to the step 3 output. The command is `runall_LANL.sh`'s first line with `-t 1`
(one run instead of 5) and `-w 2`. Run 2 adds `rpc_timeout.patch`, which sets `rpc_backend_options.rpc_timeout =
3600` in `spinup.py`. Run 2 was then killed for lack of memory ([Finding 23][f]), and training was not continued.

## Checksums

The authors publish no checksums. The LANL files as downloaded:

| File | Lines | SHA-256 |
| --- | --- | --- |
| `auth.txt.gz` | 1,051,430,459 | `9c6b0cc261b0edd19324f6fd1839743224938a7f644ed202ca70bd70a89bf672` |
| `redteam.txt.gz` | 749 | `606635837c684ad11e464075ecf97bc5df325ff7d7f64614d2d8c8af18051669` |

[f]: #findings
[d1]: #1-environment
[d2]: #2-benchmark-data-path
[d3]: #3-lanl-preprocessing-paths
[d4]: #4-lanl-training-data-folder-workers-rpc-timeout-rpc_timeoutpatch
