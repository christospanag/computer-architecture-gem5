"""Μέρος 1, ερώτημα 4: ARM σύστημα σε SE mode με τη gem5 standard library.

Σύστημα: ένας MinorCPU, ιδιωτικές L1I/L1D, L2, ένα κανάλι DDR3-1600.

Παράδειγμα:
    gem5.opt -d out scripts/my_se.py --cpu-clock 2GHz \
        --l1d-size 64KiB --l1i-size 32KiB --l2-size 2MiB bin/sum_O2 1000

Τα προεπιλεγμένα μεγέθη, associativities και συχνότητα είναι ίδια με του
configs/deprecated/example/se.py. Οι υπόλοιπες παράμετροι (latencies, MSHRs,
prefetchers) μένουν σκόπιμα στις τιμές της standard library, επειδή το
ερώτημα 4b ζητάει να εντοπίσουμε ακριβώς αυτές τις διαφορές.
"""

import argparse

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires

parser = argparse.ArgumentParser(description="MinorCPU + L1 + L2 + DDR3 (SE)")
parser.add_argument("--cpu-clock", default="2GHz")
parser.add_argument("--l1i-size", default="32KiB")
parser.add_argument("--l1d-size", default="64KiB")
parser.add_argument("--l2-size", default="2MiB")
parser.add_argument("--l1i-assoc", type=int, default=2)
parser.add_argument("--l1d-assoc", type=int, default=2)
parser.add_argument("--l2-assoc", type=int, default=8)
parser.add_argument("--mem-size", default="512MiB")
parser.add_argument("binary", help="στατικό AArch64 εκτελέσιμο")
# REMAINDER: ό,τι ακολουθεί το binary ανήκει στο πρόγραμμα, όχι στο script.
parser.add_argument("arguments", nargs=argparse.REMAINDER)
args = parser.parse_args()

requires(isa_required=ISA.ARM)

board = SimpleBoard(
    # Στο SimpleBoard το clk_freq χρονίζει ό,τι δεν είναι πυρήνας, άρα ΚΑΙ τις
    # caches. Το δίνουμε ίσο με τη συχνότητα της CPU, όπως κάνει το se.py.
    clk_freq=args.cpu_clock,
    processor=SimpleProcessor(
        cpu_type=CPUTypes.MINOR,
        isa=ISA.ARM,
        num_cores=1,
        clk_freq=args.cpu_clock,
    ),
    memory=SingleChannelDDR3_1600(size=args.mem_size),
    cache_hierarchy=PrivateL1SharedL2CacheHierarchy(
        l1i_size=args.l1i_size,
        l1i_assoc=args.l1i_assoc,
        l1d_size=args.l1d_size,
        l1d_assoc=args.l1d_assoc,
        l2_size=args.l2_size,
        l2_assoc=args.l2_assoc,
    ),
)

# BinaryResource: τοπικό αρχείο, δεν γίνεται καμία λήψη από το gem5 resources.
board.set_se_binary_workload(
    BinaryResource(local_path=args.binary),
    arguments=args.arguments,
)

simulator = Simulator(board=board)
simulator.run()
print(
    f"Exit: {simulator.get_last_exit_event_cause()} "
    f"@ tick {simulator.get_current_tick()}"
)
