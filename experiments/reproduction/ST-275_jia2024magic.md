> [!NOTE]
> This file was written by Claude Opus 5.5. The steps were validated by [Fatima Kaleem](https://github.com/fatzzi).

# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run MAGIC: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/FDUDSDE/MAGIC (cloned 2026-11-06)
- Commit: aa0b647eea74b6faa0e52eb444370c4411a32cbe (2024-10-24, the last commit; after release 1.0.6, 2024-10-12)
- Patches: `experiments/reproduction/ST-275_jia2024magic/` holds `seed.patch` ([Deviation 2][d2]) and
  `wget_pre106.patch` ([Deviation 3][d3]), and `requirements-frozen.txt`, the full package list of the environment.

## Machine

- OS: Ubuntu 24.04.3 LTS (WSL 2)
- Processor: Intel Core i5-13420H
- RAM: 7.6 GiB
- GPU: NVIDIA GeForce RTX 3050 6GB Laptop GPU

## Data used

The authors' preprocessed graphs shipped in the repository (`data/<dataset>/graphs.zip`), not graphs rebuilt from the
raw DARPA E3, StreamSpot and Wget logs. The results cover the model, training and evaluation code; the authors' log
parsing and graph construction are not tested.

## Steps

Get the upstream code at the commit named above. Every later command runs from the root of the upstream checkout,
`MAGIC/`:

```bash
git clone https://github.com/FDUDSDE/MAGIC.git
cd MAGIC
git checkout aa0b647eea74b6faa0e52eb444370c4411a32cbe
export FILES=$PARIAH/experiments/reproduction/ST-275_jia2024magic
```

`$PARIAH` is a checkout of https://github.com/syedtaha22/pariah.

1. Create the environment ([Deviation 1][d1]):

   ```bash
   uv venv --python 3.8 .venv
   grep -v '^dgl' $FILES/requirements-frozen.txt > /tmp/magic-req.txt
   uv pip install --python .venv/bin/python -r /tmp/magic-req.txt \
     --extra-index-url https://download.pytorch.org/whl/cu116
   ```

   Then install DGL 1.0.0+cu116 from the conda package `dglteam/label/cu116/dgl-1.0.0.cu116-py38_0.tar.bz2`,
   unpacked into `.venv/lib/python3.8/site-packages`, and put the `nvidia/*/lib` folders of the venv and `torch/lib`
   on `LD_LIBRARY_PATH`:

   ```bash
   SP=.venv/lib/python3.8/site-packages
   export LD_LIBRARY_PATH=$(ls -d $SP/nvidia/*/lib | paste -sd:):$SP/torch/lib DGLBACKEND=pytorch
   ```

2. Unpack the data in place:

   ```bash
   for d in streamspot wget theia cadets trace; do python -c "import zipfile; zipfile.ZipFile('data/$d/graphs.zip').extractall('data/$d')"; done
   ```

3. Shipped checkpoints with the shipped distance files (README command):

   ```bash
   for d in streamspot wget theia cadets trace; do python eval.py --dataset $d --device 0; done
   ```

   For DARPA, `model/eval.py` loads `eval_result/distance_save_<dataset>.pkl` when it exists and skips the k-NN
   search, so this run only scores the authors' saved distances.

4. Shipped checkpoints with recomputed distances: move `eval_result/distance_save_{theia,cadets,trace}.pkl` out of
   the folder, run `python eval.py --dataset <dataset> --device 0` for the three DARPA datasets, then restore the
   authors' files.

5. Training from scratch with seed 0, in a second checkout of the same commit so that the shipped checkpoints and
   distance files are not overwritten (`train.py` writes to `checkpoints/`, `eval.py` to `eval_result/`):

   ```bash
   for d in streamspot wget theia cadets trace; do
     python train.py --dataset $d --device 0
     python eval.py --dataset $d --device 0
   done
   ```

6. Training seeds 1 to 4 ([Deviation 2][d2]), in the second checkout, with `eval_result/` emptied before each seed:

   ```bash
   git apply $FILES/seed.patch
   for s in 1 2 3 4; do for d in streamspot wget theia cadets trace; do
     MAGIC_SEED=$s python train.py --dataset $d --device 0
     python eval.py --dataset $d --device 0
   done; done
   ```

7. Wget with the evaluation code from before v1.0.6 ([Deviation 3][d3]), with the shipped Wget checkpoint:

   ```bash
   git apply $FILES/wget_pre106.patch
   python eval.py --dataset wget --device 0
   ```

   For the second variant in the Wget table, change `evaluate_batch_level_using_knn(-1, ...)` in `model/eval.py` to
   `evaluate_batch_level_using_knn(100, ...)` and run the same command.

## Results

FPR is FP / (FP + TN). Values in %. StreamSpot and Wget are means over the 100 k-NN reshuffles in `model/eval.py`;
DARPA values are one evaluation per model.

### Shipped checkpoints (steps 3 and 4)

| Dataset | Metric | Paper, Table 3 | Shipped distance files | Recomputed distances |
| --- | --- | --- | --- | --- |
| StreamSpot | AUC / F1 / FPR | 99.95 / 99.71 / 0.59 | 99.95 / 99.54 / 0.82 | |
| Wget | AUC / F1 / FPR | 96.32 / 96.98 / 2.00 | 97.39 / 94.36 / 9.52 | |
| THEIA | AUC / F1 / FPR | 99.87 / 99.11 / 0.14 | 99.87 / 99.11 / 0.14 | 99.87 / 99.11 / 0.14 |
| CADETS | AUC / F1 / FPR | 99.77 / 97.01 / 0.22 | 99.77 / 97.01 / 0.22 | 99.77 / 97.01 / 0.22 |
| Trace | AUC / F1 / FPR | 99.99 / 99.57 / 0.09 | 99.98 / 99.57 / 0.09 | 99.62 / 94.97 / 1.17 |

DARPA counts (TP / FN / FP / TN), recomputed distances: THEIA 25318 / 1 / 456 / 318992; CADETS 12816 / 30 / 759 /
343568; Trace 68074 / 12 / 7204 / 608817 (shipped distance file: 68072 / 14 / 569 / 615452).

The shipped distance files give Table 3's counts exactly for THEIA and CADETS. For Trace they give the same TP (68,072)
and FP (569), so precision, recall, FPR and F1 match, but 4 nodes are labelled differently (FN 14 and TN 615,452
against Table 3's 10 and 615,456) and AUC is 99.98 against 99.99. Recomputing the distances from the shipped
checkpoints gives the same counts for THEIA and CADETS, but not for Trace: per-node distances correlate 0.94 with the
shipped Trace file, and the shipped Trace file cannot be reproduced from the shipped checkpoint and data with this
code. GPU nondeterminism and later code changes were ruled out; the Trace data, checkpoint and distance file are
unchanged since upstream 1.0.0 (04ee1e4), and the only later change to the entity-level evaluation swaps the TP and TN
counters, which does not affect distances.

### Trained from scratch, seeds 0 to 4 (steps 5 and 6)

| Dataset | Metric | Paper | Seed 0 | Seed 1 | Seed 2 | Seed 3 | Seed 4 | Mean | Min to max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| StreamSpot | AUC | 99.95 | 99.95 | 99.94 | 99.95 | 99.96 | 99.95 | 99.95 | 99.94 to 99.96 |
| StreamSpot | F1 | 99.71 | 99.52 | 99.45 | 99.47 | 99.54 | 99.54 | 99.51 | 99.45 to 99.54 |
| StreamSpot | FPR | 0.59 | 0.86 | 1.00 | 0.96 | 0.82 | 0.82 | 0.89 | 0.82 to 1.00 |
| Wget | AUC | 96.32 | 97.47 | 97.90 | 97.24 | 96.50 | 96.80 | 97.18 | 96.50 to 97.90 |
| Wget | F1 | 96.98 | 94.34 | 95.16 | 94.14 | 93.93 | 93.94 | 94.30 | 93.93 to 95.16 |
| Wget | FPR | 2.00 | 6.76 | 7.92 | 6.20 | 4.32 | 5.12 | 6.06 | 4.32 to 7.92 |
| THEIA | AUC | 99.87 | 99.87 | 99.87 | 99.86 | 99.86 | 99.88 | 99.87 | 99.86 to 99.88 |
| THEIA | F1 | 99.11 | 99.11 | 98.85 | 97.73 | 98.85 | 98.38 | 98.58 | 97.73 to 99.11 |
| THEIA | FPR | 0.14 | 0.14 | 0.18 | 0.37 | 0.18 | 0.26 | 0.23 | 0.14 to 0.37 |
| CADETS | AUC | 99.77 | 99.78 | 96.47 | 98.08 | 99.79 | 99.72 | 98.77 | 96.47 to 99.79 |
| CADETS | F1 | 97.01 | 97.06 | 67.75 | 79.38 | 97.19 | 96.29 | 87.54 | 67.75 to 97.19 |
| CADETS | FPR | 0.22 | 0.22 | 3.54 | 1.93 | 0.21 | 0.28 | 1.23 | 0.21 to 3.54 |
| Trace | AUC | 99.99 | 99.59 | 99.66 | 99.69 | 99.76 | 99.49 | 99.64 | 99.49 to 99.76 |
| Trace | F1 | 99.57 | 96.37 | 97.01 | 98.38 | 97.97 | 96.78 | 97.30 | 96.37 to 98.38 |
| Trace | FPR | 0.09 | 0.83 | 0.68 | 0.36 | 0.46 | 0.73 | 0.61 | 0.36 to 0.83 |

False positives by seed (0 to 4): THEIA 454 / 589 / 1174 / 589 / 835; CADETS 748 / 12185 / 6631 / 711 / 959; Trace
5119 / 4182 / 2223 / 2804 / 4516. DARPA recall is the same for every seed (THEIA 100.00, CADETS 99.77 to 99.83,
Trace 99.98) because the threshold is set from recall targets, so the variation shows in precision and FPR.

Time per seed (train / eval, s, seed 0): StreamSpot 179 / 14; Wget 99 / 25; THEIA 188 / 998; CADETS 246 / 1039;
Trace 363 / 3798. Peak GPU memory about 5.9 GB, peak RAM 4.4 GB.

### Wget with the pre-1.0.6 evaluation code (step 7)

| Metric | Paper, Table 3 | 1.0.5 code, one split (seed 2022) | 1.0.5 pooling, 100 reshuffles | 1.0.6 code, 100 reshuffles |
| --- | --- | --- | --- | --- |
| AUC | 96.32 | 96.16 | 95.21 | 97.39 |
| Precision | 98.02 | 100.00 | 96.59 | 91.39 |
| Recall | 96.00 | 96.00 | 95.60 | 97.76 |
| FPR | 2.00 | 0.00 | 3.52 | 9.52 |
| F1 | 96.98 | 97.96 | 96.05 | 94.36 |

The 1.0.5 code is close to the paper (recall identical, AUC within 0.2 points), so most of the Wget gap with the
current code comes from the pooling change made in v1.0.6, after the paper. The paper's 0.5 false positives out of
25 is not an integer, so the paper averaged over more than one split; that protocol is not in the released code.

## Findings

1. DARPA thresholds come from recall targets hard-coded in `model/eval.py` and checked against the test labels;
   StreamSpot and Wget use the best-F1 threshold on the test labels.
2. The paper's 100 seeds only reshuffle the k-NN split for StreamSpot and Wget; the model is trained once, with
   seed 0.
3. The encoder trains on all benign graphs (500 StreamSpot, 125 Wget), while the paper states 400 and 100.
4. The shipped Trace distance file cannot be reproduced from the shipped checkpoint (recomputed FPR 1.17% against
   0.09%). The Trace values of Table 3 are reproduced only by the shipped distance file.
5. CADETS results depend strongly on the training seed: FPR 0.21% to 3.54%, F1 67.75% to 97.19%.
6. Wget evaluation changed in v1.0.6 (2024-10-12), after the paper: pooling over all node types instead of node
   type 2, and 100 k-NN reshuffles instead of one split with seed 2022.
7. `utils/utils.py` sets `torch.backends.cudnn.determinstic` (misspelt), so deterministic cuDNN mode is never
   enabled and GPU training is not deterministic.
8. `model/eval.py` reuses `eval_result/distance_save_<dataset>.pkl` when present, and the release ships these
   files, so a newly trained DARPA model is scored with the authors' distances unless the files are removed.

## Deviations

### 1. Environment

**Problem:** The README names no package versions beyond PyTorch and DGL, and `data.dgl.ai`, which serves the DGL
CUDA wheels, was unreachable.

**Change:** DGL 1.0.0+cu116 comes from the official conda package of the `dglteam/label/cu116` channel
(`dgl-1.0.0.cu116-py38_0.tar.bz2`, SHA-256 `2ea6465c8d400eee9cf656521dbea7ce3fc7525a45a2fe2454fa8b2b8dab0304`),
unpacked into the venv. It needs the `nvidia-*-cu11` wheels on `LD_LIBRARY_PATH` (these are CUDA 11.7 and 11.8
builds, not 11.6), and `packaging` and `setuptools<70`.

### 2. Training seed (`seed.patch`)

**Problem:** `train.py` fixes the seed with `set_random_seed(0)`, so training cannot be repeated with other seeds.

**Change:** `train.py` reads the seed from the environment variable `MAGIC_SEED`, default 0 as upstream. One line.
`eval.py` is unchanged, so evaluation keeps seed 0.

### 3. Wget evaluation before v1.0.6 (`wget_pre106.patch`)

**Problem:** v1.0.6 changed the Wget evaluation after the paper was published, so the current code does not
evaluate Wget the way the paper did.

**Change:** `model/eval.py` and `utils/poolers.py` as at upstream 47e49bb (v1.0.5, 2024-10-12, the last commit
before v1.0.6). Checkpoint and data are unchanged between the two versions. Used for step 7 only.

## Checksums

The authors publish no checksums. The data files in the repository:

| File | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `data/streamspot/graphs.zip` | 12815714 | `d20a5c09a0904733aef967abe84881d9e5812f3b67f088c156b7238206382a7e` |
| `data/wget/graphs.zip` | 35236636 | `1de60e2876f2d44a5df27822eccac12f24d45ffda1e306a0a30c7ca70b6a9dec` |
| `data/theia/graphs.zip` | 7877492 | `926b4e30a39b1680fe512ef015bfe03ab85760e12dc7d8ae88da40a346bd6864` |
| `data/cadets/graphs.zip` | 8198794 | `53991e4889e37681edc519a3b0d2268f4aad998148ab26116f56c0df9cb522a3` |
| `data/trace/graphs.zip` | 20319556 | `d97a2e8062695a717d58e4cfa5847bf9c47120669aff7675d96a464f99a53f15` |

[d1]: #1-environment
[d2]: #2-training-seed-seedpatch
[d3]: #3-wget-evaluation-before-v106-wget_pre106patch
