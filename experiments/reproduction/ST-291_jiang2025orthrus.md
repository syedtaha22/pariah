# Reproduction changelog

This file records everything done in a checkout of the upstream repository to run Orthrus: the steps, and every
deviation from the upstream instructions. Commands run from the root of the upstream checkout made under Steps.

## Upstream

- Repository: https://github.com/ubc-provenance/orthrus (cloned 2026-11-25)
- Commit: e7f25dfee1ddd182a955b88f8a90a8cbd4a8e543 (2026-05-11)
- Submodule `Ground_Truth/darpa`: 012f321f46137650496e639b0ad7e0a66db07a73
- Scope: detection with the authors' pre-trained weights (`--from_weights`, the README's "Reproduce results from the
  paper" commands) on DARPA TC E3 CLEARSCOPE and E3 CADETS. No training from scratch.
- Patches: `experiments/reproduction/ST-291_jiang2025orthrus/` holds `cpu_weights.patch` (one line,
  [Deviation 1][d1]) and `run_orthrus.sh`, which runs the README commands.

## Machine

- OS: Ubuntu 24.04.5 LTS (cloud container)
- Processor: Intel Xeon @ 2.10 GHz, 4 vCPU
- RAM: 15 GiB, of which 14.3 GB (14,338,355,200 bytes) usable by the run, shared with PostgreSQL
- GPU: none
- Software: Python 3.9.25, PyTorch 2.1.2, torch_geometric 2.6.1 (no PyG extensions), gensim 4.4.0, scikit-learn
  1.6.1, numpy 1.26.4, nltk 3.8.1, PostgreSQL 17.12. Upstream's Dockerfile uses PyTorch 1.13.1 + CUDA 11.7,
  torch_geometric 2.5.3, gensim 4.3.1 and scikit-learn 1.2.0 ([Deviation 2][d2]).

## Steps

Get the upstream code at the commit named above, with its ground-truth submodule. Every later command runs from the
root of the upstream checkout, `orthrus/`:

```bash
git clone https://github.com/ubc-provenance/orthrus.git
cd orthrus
git checkout e7f25dfee1ddd182a955b88f8a90a8cbd4a8e543
git submodule update --init
```

1. Databases. The README points to PIDSMaker's database dumps. Install PostgreSQL 17 (the dumps are in PG17 format),
   create the databases `clearscope_e3` and `cadets_e3`, and restore the dumps (`clearscope_e3.dump`, 616 MB;
   `cadets_e3.dump`, 1.47 GB):

   ```bash
   sudo -u postgres createdb clearscope_e3 && sudo -u postgres createdb cadets_e3
   for d in clearscope_e3 cadets_e3; do pg_restore -h 127.0.0.1 -U postgres -j 4 -d $d $d.dump; done
   ```

   `src/config.py` connects to host `postgres` with user and password `postgres`. Without Docker, map the name:

   ```bash
   echo "127.0.0.1 postgres" | sudo tee -a /etc/hosts
   ```

2. Python environment (instead of the Docker image, [Deviation 2][d2]). The run reused the environment built for
   NK-005 (PIDSMaker's `tests/requirements.txt` with torch 2.1.2). The install below is an untested equivalent that
   covers Orthrus' imports:

   ```bash
   uv venv -p 3.9 ../py39 && . ../py39/bin/activate
   uv pip install torch==2.1.2 torch_geometric==2.6.1 gensim psycopg2-binary yacs xxhash nltk scikit-learn networkx pandas tqdm pytz
   ```

3. Apply the CPU patch ([Deviation 1][d1]). `$PARIAH` is a checkout of https://github.com/syedtaha22/pariah:

   ```bash
   export FILES=$PARIAH/experiments/reproduction/ST-291_jiang2025orthrus
   git apply $FILES/cpu_weights.patch
   ```

4. Run the README commands, one dataset at a time ([Deviation 3][d3]):

   ```bash
   LOGDIR=$PWD/logs bash $FILES/run_orthrus.sh
   ```

   This runs, exactly as in the README:

   ```bash
   PYTHONHASHSEED=0 python src/orthrus.py CLEARSCOPE_E3 --from_weights --graph_construction.build_graphs.time_window_size=1.0 --detection.gnn_training.encoder.graph_attention.dropout=0.1 --seed=2
   PYTHONHASHSEED=0 python src/orthrus.py CADETS_E3 --from_weights --detection.gnn_training.encoder.graph_attention.dropout=0.25 --detection.gnn_training.node_hid_dim=256 --detection.gnn_training.node_out_dim=256 --detection.gnn_training.lr=0.001 --detection.gnn_training.num_epochs=20 --seed=4
   ```

## Added files

| File | Purpose |
|---|---|
| `cpu_weights.patch` | Loads the shipped weights on a CPU ([Deviation 1][d1]) |
| `run_orthrus.sh` | Runs the README commands one dataset at a time and logs each run |

The run logs (`*.log`, gitignored) are kept outside the repository: one per attempt, named
`attempt<N>_<DATASET>_<outcome>.log`.

## Results

`--from_weights` still runs the whole pipeline: graph construction, a new word2vec model, edge embedding, one
throwaway training epoch, then the shipped GNN weights replace the trained ones for testing, evaluation and attack
reconstruction. The run prints two result blocks: before and after attack reconstruction. The README's table has a
`_ano` and a `_full` row per dataset. It does not define them; we read `_ano` as before and `_full` as after attack
reconstruction, because the `_ano` row and our "before" block have the same TP and FN.

### CLEARSCOPE_E3: ran (attempt 3)

All steps ran in 354 s: graphs 98 s, word2vec 34 s, edge embedding 80 s, training epoch 48 s, testing 56 s,
evaluation 30 s, attack reconstruction 7 s. Threshold 4.403. The evaluation set has 111,403 nodes, the same total as
the README's rows.

| | TP | FP | TN | FN | Precision | Recall | MCC |
|---|---|---|---|---|---|---|---|
| README, `CLEARSCOPE_E3_ano` | 1 | 5 | 111,357 | 40 | 0.17 | | 0.06 |
| Ours, before attack reconstruction | 1 | 11 | 111,351 | 40 | 0.083 | 0.024 | 0.045 |
| README, `CLEARSCOPE_E3_full` | 1 | 647 | 110,715 | 40 | 0.00 | | 0.00 |
| Ours, after attack reconstruction | 21 | 983 | 110,379 | 20 | 0.021 | 0.512 | 0.102 |

Detection alone is close to the README: TP and FN are identical, FP is 11 against 5. After attack reconstruction the
counts differ: reconstruction adds 20 true positives (21 against 1) and 972 false positives (983 against 647). Precision
stays near zero in both. Most missed attack nodes are Firefox cache files with a loss of 1.2 to 1.7, below the
threshold. 8 of the 11 false positives (73%) fall in time windows that contain attack activity. AUC is 0.708.

The cause of the difference was not isolated. The README itself warns that results cannot be replicated exactly
because word2vec is retrained on every run and depends on `PYTHONHASHSEED`, which the original run did not set. The
other candidates are the different library versions ([Deviation 2][d2]) and CPU instead of GPU arithmetic.

### CADETS_E3: did not run (attempts 2 to 4)

The run is killed by the kernel for lack of memory every time. Graph construction (4 min), word2vec (3 min) and edge
embedding (7 min) complete. The process is then killed while it loads the training graphs, before the training
epoch and before the shipped weights are read:

| Attempt | Setting | Killed at (anon RSS) |
|---|---|---|
| 2 | Run in parallel with CLEARSCOPE_E3 (operator error) | 11.7 GB |
| 3 | Alone; PostgreSQL `shared_buffers=2GB` | 11.7 GB |
| 4 | Alone; PostgreSQL `shared_buffers=256MB` | 13.8 GB, against a limit of 14.3 GB |

The process grows to the available memory. CADETS_E3 with the shipped weights therefore needs more than about 14 GB of
RAM on CPU, although the weights alone are 15 MB. The README and the paper state no memory requirement. No result was
obtained for CADETS_E3. The README expects TP 22 / FP 10 / precision 0.69 / MCC 0.47 (`_full`) and TP 15 / FP 0 /
precision 1.00 / MCC 0.47 (`_ano`).

### Not run

THEIA_E3, CADETS_E5, THEIA_E5 and CLEARSCOPE_E5: their databases were not downloaded (time and disk). The README gives a
`--from_weights` command for CADETS_E5, but `weights/` has no `CADETS_E5.pkl`, so that command cannot run as written.

## Deviations

### 1. CPU weights (`cpu_weights.patch`)

**Problem:** with the README command, CLEARSCOPE_E3 stops at testing with `RuntimeError: Attempting to deserialize
object on a CUDA device but torch.cuda.is_available() is False` (attempt 1). The shipped `.pkl` weights were saved
from a GPU, and `src/detection/orthrus_gnn_testing.py` loads them with `torch.load` without `map_location`. The rest of
the code falls back to the CPU on its own (`Warning: the device is CPU instead of CUDA`).

**Fix:** `map_location="cpu"` in that one `torch.load` call. Nothing else changes.

### 2. Environment instead of the Docker image

The upstream Docker image installs PyTorch 1.13.1 with CUDA 11.7 and the PyG extensions from data.pyg.org. Without a
GPU, and with data.pyg.org unreachable from the machine, we used the Python 3.9 environment listed under Machine:
PyTorch 2.1.2 from PyPI and no PyG extensions (torch_geometric runs without them).

### 3. One dataset at a time

**Problem:** attempt 2 ran CLEARSCOPE_E3 and CADETS_E3 at the same time, by mistake: a job queued before the fix of
Deviation 1 started CADETS_E3 while the rerun started CLEARSCOPE_E3. The kernel killed both (6.5 GB and 11.7 GB).

**Fix:** `run_orthrus.sh` runs the datasets one after the other. This is not a change to Orthrus.

### 4. PostgreSQL memory (attempt 4 only)

To give CADETS_E3 more memory, PostgreSQL was restarted with `shared_buffers=256MB` instead of `2GB`. CADETS_E3 still
ran out of memory (see Results).

## Checksums

The authors publish no checksums. The shipped weights, as cloned:

```
71aef0763e4da9b77ef503c40e1eb617e4387ab5767ea4bf8379745f8936e419  weights/CADETS_E3.pkl
84180c3592bbc7ed7ebcc341c6554844a07d26de1a6cb5c5f48b07820b6d6c1b  weights/CLEARSCOPE_E3.pkl
014b7c17a99403a6b799bc11769b8e3208e3554be61d4de7e2251ddf0783f00a  weights/CLEARSCOPE_E5.pkl
090391933c54d57e99486fc61664bacd38b76a16153012ad7b373c4c0140ed4a  weights/THEIA_E3.pkl
da6b3772d6462f3d2092798ec5d6ab26b9f1f1a6d087ab7ae3cfaaaa41d74ea2  weights/THEIA_E5.pkl
```

[d1]: #1-cpu-weights-cpu_weightspatch
[d2]: #2-environment-instead-of-the-docker-image
[d3]: #3-one-dataset-at-a-time
