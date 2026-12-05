# Finding 1: load_vgrnn makes each snapshot undirected (both u->v and v->u) and then splits the
# columns 85/5/10 at random, so the reverse of a test edge can be a training edge.
# Counts, per dataset and snapshot, test (and val) edges whose reverse is in that snapshot training edges.
# Uses the authors loader from the stage-1 copy (path fix only). Splits are unseeded, as in the code;
# the seed here only makes this count repeatable.
import sys, json, torch
sys.path.insert(0, sys.argv[1])
import loaders.load_vgrnn as vd
torch.manual_seed(0)
out = {}
for d in ["enron10", "fb", "dblp"]:
    data = vd.load_vgrnn(d)
    tot = {"te": 0, "te_rev_in_tr": 0, "va": 0, "va_rev_in_tr": 0, "edges": 0}
    for t in range(data.T):
        tr = set(map(tuple, data.tr(t).t().tolist()))
        tot["edges"] += data.eis[t].size(1)
        for k, ei in (("te", data.te(t)), ("va", data.va(t))):
            for u, v in ei.t().tolist():
                tot[k] += 1
                tot[k + "_rev_in_tr"] += (v, u) in tr
    tot["nodes"] = data.num_nodes; tot["snapshots"] = data.T
    tot["te_frac"] = round(tot["te_rev_in_tr"] / tot["te"], 4)
    tot["va_frac"] = round(tot["va_rev_in_tr"] / tot["va"], 4)
    out[d] = tot
    print(d, tot)
json.dump(out, open(sys.argv[2], "w"), indent=1)
