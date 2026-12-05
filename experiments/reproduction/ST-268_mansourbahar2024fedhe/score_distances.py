"""Score saved k-NN distance files (FedHE-Graph and MAGIC) without running a model.

Each file holds [mean_train_distance, mean_test_distance_per_node], as written by
evaluate_entity_level_using_knn. Labels are rebuilt the way that function's callers
build them. The threshold is the authors' recall cut-off. Counts use the correct
labels (FedHE-Graph's model/eval.py swaps TP and TN when printing).

Usage: python repro/score_distances.py <repo_dir> <dataset> <file> [<file> ...]
<repo_dir> holds data/<dataset>/ (this repository: FedHE-Graph's own unpacked graphs).
Run with the MAGIC environment active (DGL is needed to read the test graphs).
"""
import json
import os
import pickle as pkl
import sys

import numpy as np
from sklearn.metrics import roc_auc_score, precision_recall_curve

RECALL_CUT = {"trace": 0.99979, "theia": 0.99996, "cadets": 0.9976}


def labels(repo_dir, name):
    d = os.path.join(repo_dir, "data", name)
    meta = json.load(open(os.path.join(d, "metadata.json")))
    malicious, _ = meta["malicious"]
    sizes = []
    for i in range(meta["n_test"]):
        with open(os.path.join(d, "test{}.pkl".format(i)), "rb") as f:
            sizes.append(pkl.load(f).number_of_nodes())
    n = sum(sizes)
    skip_benign = sum(sizes[:-1])
    y = np.zeros(n)
    y[malicious] = 1.0
    keep = [i for i in range(n) if i >= skip_benign or y[i] == 1.0]
    return y[keep]


def score(name, y, path):
    mean_distance, distances = pkl.load(open(path, "rb"))
    distances = np.asarray(distances)
    if len(distances) != len(y):
        return {"file": path, "error": "length {} != labels {}".format(len(distances), len(y))}
    s = distances / mean_distance
    auc = roc_auc_score(y, s)
    prec, rec, thr = precision_recall_curve(y, s)
    best = -1
    for i in range(len(rec)):
        if rec[i] < RECALL_CUT[name]:
            best = i - 1
            break
    t = thr[best]
    tp = int(((y == 1) & (s >= t)).sum())
    fn = int(((y == 1) & (s < t)).sum())
    fp = int(((y == 0) & (s >= t)).sum())
    tn = int(((y == 0) & (s < t)).sum())
    return {"file": path, "auc": round(float(auc), 6),
            "precision": round(tp / (tp + fp), 4), "recall": round(tp / (tp + fn), 5),
            "fpr_pct": round(100 * fp / (fp + tn), 3),
            "TP": tp, "FN": fn, "FP": fp, "TN": tn,
            "mean_train_dist": round(float(mean_distance), 6)}


if __name__ == "__main__":
    repo_dir, name, files = sys.argv[1], sys.argv[2], sys.argv[3:]
    y = labels(repo_dir, name)
    print(json.dumps({"dataset": name, "n_test_nodes": len(y), "n_attack": int(y.sum())}))
    for p in files:
        print(json.dumps(score(name, y, p)))
