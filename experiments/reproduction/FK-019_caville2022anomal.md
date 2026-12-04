# Reproduction changelog

This file records everything done to run Anomal-E: the steps, and every deviation from the released notebook.
Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/waimorris/Anomal-E
- Commit: 60510826dc28b131af304cb146aea0eb6f3a5c73 (2022-12-16)
- Release contents: one notebook, `Anomal_E_cicids2017.ipynb`, a README and a licence. The README lists PyTorch, DGL
  and PyOD as prerequisites, with no versions. There is no requirements file and no trained model.
- Despite its name, the notebook loads `NF-CSE-CIC-IDS2018-v2.csv` (cell 1).
- Scope: the notebook, adapted to NF-UNSW-NB15 v1 ([Deviation 1][d1]), with the DGI encoder trained from scratch
  ([Deviation 2][d2]) and all four detectors (CBLOF, HBOS, PCA, IsolationForest) on embeddings and on raw features.

## Machine

- OS: Windows
- GPU: none (CPU only)
- Software: Python 3.9 conda environment `anomale`; PyTorch (CPU build), DGL < 2, PyOD, category_encoders,
  pandas, scikit-learn, networkx

## Steps

Get the upstream code at the commit named above:

```bash
git clone https://github.com/waimorris/Anomal-E.git
cd Anomal-E
git checkout 60510826dc28b131af304cb146aea0eb6f3a5c73
```

1. Environment. The release names no versions; DGL 2 and later no longer provide the CPU wheels this notebook was
   written against, so DGL is kept below 2:

   ```bash
   conda create -n anomale python=3.9
   conda activate anomale
   pip install torch --index-url https://download.pytorch.org/whl/cpu
   pip install "dgl<2" pyod category_encoders pandas scikit-learn networkx tqdm seaborn matplotlib jupyter
   ```

2. Dataset. Download NF-UNSW-NB15 (v1) from the University of Queensland NIDS datasets page
   (https://staff.itee.uq.edu.au/marius/NIDS_datasets/) and place the CSV in the root of the checkout.

3. Adapt the notebook to the dataset ([Deviation 1][d1]) and enable training ([Deviation 2][d2]).

4. Run all cells:

   ```bash
   jupyter notebook Anomal_E_cicids2017.ipynb
   ```

## Results

Dataset: NF-UNSW-NB15 v1, 10% stratified sample per attack class (`random_state=13`), 70/30 stratified split
(`random_state=13`). Best macro-F1 per detector, as selected by the notebook:

| Detector | Anomal-E embeddings | Raw features |
|---|---|---|
| CBLOF | 0.865 | 0.716 |
| HBOS | 0.863 | 0.789 |
| PCA | 0.865 | 0.776 |
| IsolationForest | 0.840 | 0.783 |

The embeddings beat the raw features for every detector, which is the paper's main claim. The numbers are not
comparable to the paper's tables, which use NF-UNSW-NB15-v2 and NF-CSE-CIC-IDS2018-v2. The best results came from
fitting the detectors on all training data; the notebook also fits them on benign training data only.

## Deviations

### 1. Dataset

**Problem:** the notebook is written for NF-CSE-CIC-IDS2018-v2 (43 NetFlow features). The run used NF-UNSW-NB15 v1,
which has 8 NetFlow features plus the addresses and ports. Several columns the notebook names do not exist in v1.

**Change:** cell 1 reads the NF-UNSW-NB15 v1 CSV, and the target encoder of cell 9 is given only the categorical
columns that v1 has. A faithful match needs a rerun on NF-UNSW-NB15-v2.

### 2. DGI training enabled

**Problem:** the training loop (cell 23) is commented out, and cell 24 loads `best_dgi.pkl`, which is not in the
release.

**Change:** cell 23 is uncommented, so the DGI encoder is trained from scratch (4,000 epochs, learning rate 0.001, as
in cell 19) and saves `best_dgi.pkl`, which cell 24 then loads.

## Problems found in the released code (not changed)

1. **Test-set tuning.** Every detector's hyperparameters (number of clusters, bins, components or trees, and the
   contamination) are chosen by the best macro-F1 on the test set (cells 35 to 68). The reported scores are therefore
   optimistic.
2. **Unequal test sets.** The graph is made directed with `to_directed()` (cell 14), which doubles every flow, so the
   embedding detectors are scored on 97,387 test samples against 48,694 for the raw-feature detectors.
3. **Seeds.** `random_state=13` fixes only the sampling and the split. The DGI training (PyTorch) and
   IsolationForest set no seed, so a rerun gives different embeddings and scores. One run was made.

## Time

About 3.5 hours.

[d1]: #1-dataset
[d2]: #2-dgi-training-enabled
