"""Per-class F1 from saved predictions (repro/predict_checkpoint.py), numpy only.
Predicted class = argmax of the softmax output, true class = the one-hot label. Flows whose label
is not one-hot (the CSV header rows that the release's data turned into graph nodes, labeled as
every class) are left out and counted. Reports per-class precision, recall, F1 and support, the
weighted F1 over all classes, and the weighted F1 over the 12 classes of Table 1.
Usage: python score_predictions.py <preds.npz> [more.npz ...]  (prints one JSON line per file)"""
import json, sys
import numpy as np
NAMES = ['SSH-Patator', 'DoS GoldenEye', 'PortScan', 'DoS Slowhttptest', 'Web Attack Brute Force', 'Bot',
         'Web Attack Sql Injection', 'Web Attack XSS', 'Infiltration', 'DDoS', 'DoS slowloris', 'Heartbleed',
         'FTP-Patator', 'DoS Hulk', 'BENIGN']   # index order of attack_names in the authors' migrate.py
TABLE1 = ['BENIGN', 'SSH-Patator', 'FTP-Patator', 'DoS GoldenEye', 'DoS Hulk', 'DoS slowloris', 'DoS Slowhttptest',
          'DDoS', 'Web Attack Brute Force', 'Web Attack XSS', 'Bot', 'PortScan']
def score(path):
    d = np.load(path)
    lab, prob = d["labels"], d["probs"]
    ok = lab.sum(1) == 1
    y, p = lab[ok].argmax(1), prob[ok].argmax(1)
    per = {}
    for c, n in enumerate(NAMES):
        tp = int(((p == c) & (y == c)).sum()); fp = int(((p == c) & (y != c)).sum()); fn = int(((p != c) & (y == c)).sum())
        per[n] = {"support": int((y == c).sum()), "precision": tp / (tp + fp) if tp + fp else 0.0,
                  "recall": tp / (tp + fn) if tp + fn else 0.0, "f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0}
    def wf1(names):
        s = sum(per[n]["support"] for n in names)
        return sum(per[n]["f1"] * per[n]["support"] for n in names) / s
    m12 = np.isin(y, [NAMES.index(n) for n in TABLE1])
    return {"file": path, "flows": int(len(lab)), "not_one_hot": int((~ok).sum()), "accuracy": float((y == p).mean()),
            "weighted_f1_all15": wf1(NAMES), "weighted_f1_table1_12": wf1(TABLE1),
            "accuracy_table1_12_true": float((y[m12] == p[m12]).mean()),
            "per_class": {n: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in per[n].items()} for n in NAMES}}
for f in sys.argv[1:]:
    print(json.dumps(score(f)))
