#!/bin/bash
# Orthrus (Jiang et al., USENIX Sec 2025) from the authors' shipped weights, exact commands of the upstream README.
# Run from the root of the upstream checkout (https://github.com/ubc-provenance/orthrus @ e7f25dfe).
# LOGDIR: where the logs go.
LOGDIR="${LOGDIR:-$PWD/logs}"; mkdir -p "$LOGDIR"
for DS in ${DSETS:-CLEARSCOPE_E3 CADETS_E3}; do
  case $DS in
    CLEARSCOPE_E3) ARGS="--graph_construction.build_graphs.time_window_size=1.0 --detection.gnn_training.encoder.graph_attention.dropout=0.1 --seed=2" ;;
    CADETS_E3) ARGS="--detection.gnn_training.encoder.graph_attention.dropout=0.25 --detection.gnn_training.node_hid_dim=256 --detection.gnn_training.node_out_dim=256 --detection.gnn_training.lr=0.001 --detection.gnn_training.num_epochs=20 --seed=4" ;;
  esac
  SECONDS=0
  PYTHONHASHSEED=0 python src/orthrus.py $DS --from_weights $ARGS > "$LOGDIR/orthrus_${DS}_weights.log" 2>&1
  echo "$DS exit=$? ${SECONDS}s"
done
