# Stage 2 checks: reads split.py output (DST/<t>.txt lines "ts,src_id,dst_id,label", DST/nmap.pkl)
# and redteam.txt, compares with Table V, and checks which red-team events end up labelled.
# Usage: check_split.py <split dir> <redteam.txt> <out.json>
import sys, os, glob, json, pickle, math
from collections import Counter

D, RED, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
nmap = pickle.load(open(os.path.join(D, "nmap.pkl"), "rb"))
nid = {n: i for i, n in enumerate(nmap)}

lines = 0; anom_lines = 0; max_ts = 0; min_ts = None
anom_tsd = set()          # (ts, src, dst) with label 1
anom_pairs = set()        # (src, dst) with label 1
anom_snap = set()         # (0.5 h snapshot, src, dst) with label 1
n_edges_snap = 0          # distinct (src, dst) per 0.5 h snapshot, summed (lines are in time order)
cur_snap = None; cur_edges = set()
pairs = set()
nodes = set()
files = sorted(glob.glob(os.path.join(D, "*.txt")), key=lambda p: int(os.path.basename(p)[:-4]))
present = {}              # (ts, src, dst) -> label, only for the red-team lookups below
red = [l.strip().split(",") for l in open(RED) if l.strip()]
red_keys = set()
for ts, user, s, d in red:
    if s in nid and d in nid:
        red_keys.add((int(ts), nid[s], nid[d]))

for f in files:
    for l in open(f):
        ts, s, d, lab = l.rstrip("\n").split(",")
        ts = int(ts); s = int(s); d = int(d)
        lines += 1
        max_ts = max(max_ts, ts); min_ts = ts if min_ts is None else min(min_ts, ts)
        nodes.add(s); nodes.add(d)
        snap = ts // 1800
        if snap != cur_snap:
            n_edges_snap += len(cur_edges); cur_edges = set(); cur_snap = snap
        cur_edges.add((s, d)); pairs.add((s, d))
        k = (ts, s, d)
        if k in red_keys:
            present[k] = max(present.get(k, 0), int(lab))
        if lab == "1":
            anom_lines += 1; anom_tsd.add(k); anom_pairs.add((s, d)); anom_snap.add((snap, s, d))

n_edges_snap += len(cur_edges)
red_status = Counter()
first = red[0]
for i, (ts, user, s, d) in enumerate(red):
    k = (int(ts), nid.get(s), nid.get(d))
    if k not in present: red_status["not in NTLM output"] += 1
    elif present[k] == 1: red_status["labelled 1"] += 1
    else: red_status["in output, labelled 0"] += 1
fk = (int(first[0]), nid.get(first[2]), nid.get(first[3]))
res = {
    "files": len(files),
    "lines (NTLM events)": lines,
    "nodes in nmap": len(nmap), "nodes seen in lines": len(nodes),
    "min ts": min_ts, "max ts": max_ts, "days (max ts / 86400, rounded up)": math.ceil(max_ts / 86400),
    "distinct (src,dst) pairs": len(pairs),
    "distinct edges per 0.5 h snapshot, summed": n_edges_snap,
    "label-1 lines": anom_lines,
    "distinct label-1 (ts,src,dst)": len(anom_tsd),
    "distinct label-1 (src,dst)": len(anom_pairs),
    "distinct label-1 edges per 0.5 h snapshot": len(anom_snap),
    "redteam events": len(red),
    "redteam events by status": dict(red_status),
    "first redteam line (skipped by split.py as a header)": ",".join(first),
    "first redteam event in NTLM output": fk in present,
}
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps(res, indent=1))
