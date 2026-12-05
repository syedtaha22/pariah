"""Stage 1: run a trained GNN-NIDS checkpoint on an IGNNITION dataset directory and save per-flow
softmax outputs and labels. Metrics are computed by repro/score_predictions.py.

The release has no evaluation script for Table 1. This uses IGNNITION's own predict() with the
authors' model files unchanged (model_description.yaml, global_variables.yaml, main.py), copied
into a run directory whose train_options.yaml is the authors' plus two settings:
  predict_dataset: the data directory (the authors' file has none; predict() needs it), and
  load_model_path: the checkpoint as an absolute path.
Two IGNNITION 1.4.1 behaviours this works around:
  - predict(prediction_samples=...) fails (find_dataset_dimensions returns None for samples), so
    the dataset path is used.
  - load_model_path is read relative to the current directory, and a path that does not resolve
    only prints a notice, after which predict() runs with untrained weights. The run therefore
    stops unless IGNNITION reports "Restoring saved model".
IGNNITION reads the files in glob order without shuffling when predicting; labels are read in the
same order, and the number of flows per graph is checked against every prediction.

Usage (authors' env): python predict_checkpoint.py <model dir> <data dir> <checkpoint> <run dir> <out.npz>
"""
import contextlib, glob, io, json, os, shutil, sys, time
import numpy as np, yaml
model_dir, data_dir, ckpt, run_dir, out = [os.path.abspath(a) for a in sys.argv[1:6]]
t0 = time.time()
os.makedirs(run_dir, exist_ok=True)
for f in ("model_description.yaml", "global_variables.yaml", "main.py"):
    shutil.copy(os.path.join(model_dir, f), run_dir)
cfg = yaml.safe_load(open(os.path.join(model_dir, "train_options.yaml")))
cfg["predict_dataset"] = data_dir
cfg["load_model_path"] = ckpt
yaml.safe_dump(cfg, open(os.path.join(run_dir, "train_options.yaml"), "w"), sort_keys=False)
os.chdir(run_dir)
labels, sizes = [], []
for f in glob.glob(data_dir + "/*.json"):          # the order IGNNITION's generate_from_dataset uses
    for g in json.load(open(f)):
        lab = [v["Label"] for v in g["nodes"] if v.get("entity") == "connection"]
        labels += lab; sizes.append(len(lab))
labels = np.asarray(labels, dtype=np.float32)
print(len(sizes), "graphs,", len(labels), "flows", flush=True)
import ignnition
model = ignnition.create_model(model_dir=run_dir)
buf = io.StringIO()
class Tee:
    def write(self, s): buf.write(s); sys.__stdout__.write(s)
    def flush(self): sys.__stdout__.flush()
with contextlib.redirect_stdout(Tee()):
    preds = model.predict(verbose=True)
if "Restoring saved model from" not in buf.getvalue():
    sys.exit("checkpoint was not restored; refusing to score untrained weights")
preds = [np.asarray(p).reshape(-1, 15) for p in preds]
assert [p.shape[0] for p in preds] == sizes, "graph sizes of predictions and labels differ"
probs = np.concatenate(preds)
np.savez_compressed(out, probs=probs.astype(np.float32), labels=labels, graph_sizes=np.asarray(sizes))
print("saved", out, probs.shape, "in %.0f s" % (time.time() - t0))
