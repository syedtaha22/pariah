"""Runs a script as __main__ after importing mpi4py.MPI.

fedml.init() (fedml 0.8.13.post2) does `import mpi4py` and then uses `mpi4py.MPI.COMM_WORLD`, which
only works if mpi4py.MPI was imported before. Nothing in the authors' code imports it, so this
launcher does, then runs their main.py unchanged, as `python <script>` would (script directory
first on sys.path). Usage: python mpi_launch.py <script> [args...]

With FEDHE_SEQ_SERVER_TEST=1 (sequential mode, FedAvg_seq / FedOpt_seq), the server-side test hook
of FedML's sequential aggregators is replaced by what the parallel FedAvg aggregator does: call the
server aggregator's test_all(). The authors' test_all() (trainer/magic_aggregator.py) evaluates the
global model and is also where it is saved to ./result/. FedML's sequential aggregators never call
it (FedAvg_seq returns at round 0, FedOpt_seq calls test(), which the authors left empty), so
without this the trained model would not be saved or evaluated. Training and aggregation are not
touched.
"""
import os
import runpy
import sys

from mpi4py import MPI  # noqa: F401  (the import is the point)

if os.environ.get("FEDHE_SEQ_SERVER_TEST") == "1":
    from fedml.simulation.mpi.fedavg_seq.FedAVGAggregator import FedAVGAggregator as _SeqAvg
    from fedml.simulation.mpi.fedopt_seq.FedOptAggregator import FedOptAggregator as _SeqOpt

    def _test_like_parallel_fedavg(self, round_idx):
        # As fedml/simulation/mpi/fedavg/FedAVGAggregator.py test_on_server_for_all_clients.
        self.aggregator.test_all(self.train_data_local_dict, self.test_data_local_dict, self.device, self.args)

    _SeqAvg.test_on_server_for_all_clients = _test_like_parallel_fedavg
    _SeqOpt.test_on_server_for_all_clients = _test_like_parallel_fedavg

script = os.path.abspath(sys.argv[1])
sys.argv = [script] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name="__main__")
