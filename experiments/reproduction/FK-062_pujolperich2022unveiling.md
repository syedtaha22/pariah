> [!NOTE]
> This file was written by Claude Opus 5.5. The steps were validated by [Fatima Kaleem](https://github.com/fatzzi).

# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run GNN-NIDS: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/BNN-UPC/GNN-NIDS (cloned 2026-11-22), reference [7] of the paper
- Commit: cdef1cb1 (2021-11-11, the last commit). The paper's model is `GNN_NIDS_IGNNITION/`; the separate plain
  TensorFlow version in `GNN_NIDS_tensorflow/` was not used.
- Patches: `experiments/reproduction/FK-062_pujolperich2022unveiling/` holds `train_options.patch`
  ([Deviation 2][d2]), `predict_checkpoint.py` and `score_predictions.py` ([Deviation 3][d3]), and
  `requirements-frozen.txt`, the full package list of the environment.

## Machine

- OS: Ubuntu 24.04.3 LTS (WSL 2)
- Processor: Intel Core i5-13420H
- RAM: 7.6 GiB
- GPU: not used (`execute_gpu: False` in the authors' `train_options.yaml`)

## Data used

The release's own preprocessed CIC-IDS2017 data (`GNN_NIDS_IGNNITION/data.zip`, and
`preprocess_dataset/preprocessed_IDS2017.zip` for the checks in Findings 1 and 6), not the raw CIC-IDS2017 files,
which are not in the release. Preprocessing and graph construction are not tested. The release has one 80/20 split,
which every run uses.

## Steps

Get the upstream code at the commit named above. Every later command runs from the root of the upstream checkout,
`GNN-NIDS/`:

```bash
git clone https://github.com/BNN-UPC/GNN-NIDS.git
cd GNN-NIDS
git checkout cdef1cb1
export FILES=$PARIAH/experiments/reproduction/FK-062_pujolperich2022unveiling
```

`$PARIAH` is a checkout of https://github.com/syedtaha22/pariah.

1. Create the environment ([Deviation 1][d1]), with every pin in `requirements.txt`:

   ```bash
   uv venv --python 3.8 .venv
   uv pip install --python .venv/bin/python -r requirements.txt
   ```

2. Unpack the data in place, where the READMEs say:

   ```bash
   python -c "import zipfile; zipfile.ZipFile('GNN_NIDS_IGNNITION/data.zip').extractall('GNN_NIDS_IGNNITION')"
   python -c "import zipfile; zipfile.ZipFile('preprocess_dataset/preprocessed_IDS2017.zip').extractall('preprocess_dataset')"
   ```

3. Shipped checkpoint on the validation split, and on the training split ([Deviation 3][d3]):

   ```bash
   cd GNN_NIDS_IGNNITION
   python $FILES/predict_checkpoint.py . data/eval CheckPoint/experiment_2021_11_10_17_49_52/ckpt/weights.31-0.021 run-eval preds_eval.npz
   python $FILES/score_predictions.py preds_eval.npz
   ```

   The same with `data/train` and `preds_train.npz` for the training split.

4. Training from scratch ([Deviation 2][d2]), five times, each in a fresh copy of `GNN_NIDS_IGNNITION/` with the data
   linked in:

   ```bash
   git apply $FILES/train_options.patch
   cd GNN_NIDS_IGNNITION
   python main.py
   ```

   IGNNITION saves a checkpoint after every epoch under `CheckPoint/<experiment>/ckpt/`. The epoch-100 checkpoint of
   each run is scored as in step 3.

## Results

Per-class F1 on the validation split, against Table 1 ("Our proposal"). Predicted class is the argmax of the softmax
output. The 2 validation flows that are CSV header rows ([Finding 5][f]) are left out.

| Class | Table 1 | Shipped checkpoint | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Mean of runs | Min to max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Benign | 0.99 | 0.995 | 0.996 | 0.994 | 0.995 | 0.996 | 0.974 | 0.991 | 0.974 to 0.996 |
| SSH-Patator | 0.98 | 0.986 | 0.981 | 0.960 | 0.952 | 0.984 | 0.988 | 0.973 | 0.952 to 0.988 |
| FTP-Patator | 0.99 | 1.000 | 0.997 | 1.000 | 1.000 | 1.000 | 0.998 | 0.999 | 0.997 to 1.000 |
| DoS GoldenEye | 0.99 | 0.987 | 0.997 | 0.980 | 0.978 | 0.995 | 0.671 | 0.924 | 0.671 to 0.997 |
| DoS Hulk | 0.99 | 0.997 | 0.999 | 0.996 | 0.999 | 0.997 | 0.991 | 0.996 | 0.991 to 0.999 |
| DoS slowloris | 0.98 | 0.911 | 0.940 | 0.937 | 0.924 | 0.922 | 0.925 | 0.929 | 0.922 to 0.940 |
| DoS Slowhttptest | 0.97 | 0.880 | 0.944 | 0.923 | 0.883 | 0.825 | 0.793 | 0.874 | 0.793 to 0.944 |
| DDoS | 0.99 | 0.999 | 1.000 | 1.000 | 0.999 | 1.000 | 0.957 | 0.991 | 0.957 to 1.000 |
| Web Brute Force | 0.73 | 0.822 | 0.828 | 0.847 | 0.812 | 0.831 | 0.804 | 0.824 | 0.804 to 0.847 |
| Web XSS | 0.83 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 to 0.000 |
| Bot | 0.98 | 0.031 | 0.930 | 0.930 | 0.870 | 0.905 | 0.930 | 0.913 | 0.870 to 0.930 |
| Port Scan | 0.99 | 0.996 | 0.996 | 0.994 | 0.997 | 0.999 | 0.998 | 0.997 | 0.994 to 0.999 |
| Weighted F1 | 0.99 | 0.9916 | 0.9953 | 0.9929 | 0.9938 | 0.9944 | 0.9744 | 0.9902 | 0.9744 to 0.9953 |

- The shipped checkpoint gives the paper's weighted F1 and 7 of the 12 classes to within 0.01. It labels almost every
  Bot flow benign, on the training split too (Bot F1 0.16 there).
- Every trained run learns Bot (0.87 to 0.93), but none reaches Table 1 for Bot, DoS slowloris or DoS Slowhttptest.
- Web XSS is never predicted, by the checkpoint or by any run: 100 to 107 of the 108 XSS flows go to Web Brute Force
  in the trained runs. Web Brute Force is above Table 1 in every run.
- Run 5 is weaker on every class (weighted F1 0.974); the runs are unseeded ([Finding 2][f]).
- Each run took 1 h 44 min to 2 h 16 min on CPU. Scoring the shipped checkpoint took 2 min 49 s and 3.9 GB peak RAM
  on the validation split.

Not reproduced: the baselines of Table 1 (MLP, AdaBoost, RF, ID3) and the adversarial experiments of Figure 4, for
which the release has no code.

## Findings

1. The shipped split has 760,152 training and 189,757 validation flows; the paper states 895,400 and 223,850.
2. The paper averages 5 cross-validations. The release has one split, made with unseeded `random()` and `shuffle()`;
   no seed is set anywhere, and IGNNITION has no seed option.
3. Both message-passing directions (host to flow, flow to host) share one message function and one update function,
   and the message function is one Dense layer. The paper describes separate functions per edge and node type and a
   two-layer message function.
4. The model has 15 output classes, including Infiltration, Web SQL Injection and Heartbleed; the paper evaluates 12.
5. CSV header rows are in the data as flows (6 in training, 2 in validation), and `migrate.py` labels them with all
   15 classes at once; they are trained on.
6. `migrate.py` cuts the preprocessed CSV into windows of 200 rows again, which do not line up with the first
   windows, so 2,599 of 3,800 training graphs and 665 of 948 validation graphs mix flows from two or three days.
7. Both preprocessing scripts drop one flow per window (the row that starts a new window), so windows hold 199 flows.
8. `train_options.yaml` sets `load_model_path` to the shipped checkpoint, so `python main.py` as in the README
   resumes from it instead of training from scratch. If that path does not resolve, IGNNITION 1.4.1 prints a notice
   and continues with untrained weights.
9. `batch_size: 8` has no effect: IGNNITION 1.4.1 trains on one graph per step. An epoch is 1600 graphs.
10. The shipped checkpoint is from epoch 31 of a 100-epoch configuration; how it was chosen is not stated.
11. The release has no evaluation script for Table 1.
12. `requirements.txt` names no Python version.

## Deviations

### 1. Environment

**Problem:** No Python version is given ([Finding 12][f]).

**Change:** Python 3.8.20: TensorFlow 2.4.2 supports Python 3.6 to 3.8, and numpy 1.19.5 has no wheels after 3.9.
All pins as in `requirements.txt` (TensorFlow 2.4.2, IGNNITION 1.4.1, numpy 1.19.5, networkx 2.5.1).

### 2. Training from scratch (`train_options.patch`)

**Problem:** [Finding 8][f]: `main.py` resumes from the shipped checkpoint.

**Change:** The `load_model_path` line is removed from `GNN_NIDS_IGNNITION/train_options.yaml`. All other settings
and all code are unchanged (100 epochs of 1600 steps, 600 validation samples, Adam with exponential decay).

### 3. Scoring (`predict_checkpoint.py`, `score_predictions.py`)

**Problem:** [Finding 11][f]: there is no script that produces the per-class F1 of Table 1. Also, in IGNNITION 1.4.1
`predict(prediction_samples=...)` fails, and a checkpoint path that does not resolve silently gives untrained
weights ([Finding 8][f]).

**Change:** `predict_checkpoint.py` runs IGNNITION's own `predict()` with the authors' model files on a dataset
directory, stops unless IGNNITION reports that it restored the checkpoint, and saves per-flow softmax outputs and
labels. `score_predictions.py` computes per-class precision, recall and F1 and the weighted F1 from those outputs.
Usage: `python predict_checkpoint.py <model dir> <data dir> <checkpoint> <run dir> <out.npz>`, then
`python score_predictions.py <out.npz>`.

## Checksums

The authors publish no checksums. The data files in the repository:

| File | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `GNN_NIDS_IGNNITION/data.zip` | 103502246 | `aff28e6655e70a53574f2d7aeb06775aed80db55353cfbecd16c4be41f3a394d` |
| `preprocess_dataset/preprocessed_IDS2017.zip` | 81049394 | `0d5fd1b4d2523a8e94d26a545a54f8b29c49a1a2d0c3fed6c4c065e86df0249d` |

[f]: #findings
[d1]: #1-environment
[d2]: #2-training-from-scratch-train_optionspatch
[d3]: #3-scoring-predict_checkpointpy-score_predictionspy
