"""Timing of the dynamic trace on a 5-stage in-order pipeline: IF, ID, EX, MEM, WB.

Assumptions (the classic textbook pipeline):
  * One instruction enters the pipeline per cycle when nothing stalls.
  * The register file is written in the first half of WB and read in the
    second half of ID, so a reader in ID and a writer in WB in the same cycle
    is fine.
  * Branches and JR resolve in EX. Fetch continues sequentially (predict not
    taken); a taken branch flushes the two younger instructions, a 2-cycle
    penalty.
  * Without forwarding, an instruction waits in ID until every register it
    reads has been written back.
  * With forwarding, ALU results go from EX/MEM and MEM/WB straight to the
    next EX, so only a load followed by an immediate use stalls (1 cycle).

Two independent models compute the same numbers:
  * analytic(): a closed-form schedule, one formula per instruction
  * cycle_by_cycle(): steps the five pipeline registers one clock at a time
The tests check that they agree on every program, which is how a verification
engineer would trust a reference model: two different implementations of one spec.
"""
from dataclasses import dataclass

HAZARD_WINDOW = 2   # without forwarding, producers 1 or 2 instructions back cause stalls


@dataclass
class Timing:
    cycles: int
    instructions: int
    stall_cycles: int
    raw_hazards: int
    taken_branches: int
    branch_penalty_cycles: int

    @property
    def cpi(self):
        return self.cycles / self.instructions


def count_raw_hazards(trace):
    """Instructions that read a register written by one of the 2 instructions before them.

    That is the window in which a 5-stage pipeline without forwarding must stall.
    Each such instruction counts once, however many of its sources are involved.
    Instructions right after a taken branch are not counted: the 2-cycle flush
    already separates them from the producer.
    """
    hazards = 0
    for i, e in enumerate(trace):
        srcs = set(e.instr.sources)
        if not srcs:
            continue
        for back in range(1, HAZARD_WINDOW + 1):
            j = i - back
            if j < 0:
                break
            if any(trace[k].taken for k in range(j, i)):
                break                      # a flush lies between producer and reader
            if trace[j].instr.dest in srcs:
                hazards += 1
                break
    return hazards


def id_schedule(trace, forwarding):
    """Closed-form schedule: the cycle in which each instruction is in ID (after any stalls)."""
    id_cycle = []
    last_writer = {}                      # register -> index of its latest producer
    for i, e in enumerate(trace):
        if i == 0:
            t = 2                         # IF in cycle 1, ID in cycle 2
        elif trace[i - 1].taken:
            t = id_cycle[i - 1] + 3       # target is fetched the cycle after the branch's EX
        else:
            t = id_cycle[i - 1] + 1       # in order, one per cycle
        for r in e.instr.sources:
            p = last_writer.get(r)
            if p is None:
                continue
            ex_p = id_cycle[p] + 1
            if not forwarding:
                t = max(t, ex_p + 2)      # read in ID no earlier than the producer's WB
            elif trace[p].instr.op == "LDW":
                t = max(t, ex_p + 1)      # use the load's data after its MEM: 1 stall if adjacent
            # ALU producers forward to EX with no stall
        id_cycle.append(t)
        if e.instr.dest is not None:
            last_writer[e.instr.dest] = i
    return id_cycle


def analytic(trace, forwarding):
    id_cycle = id_schedule(trace, forwarding)
    n = len(trace)
    taken = sum(1 for e in trace if e.taken)
    cycles = id_cycle[-1] + 3             # ID -> EX -> MEM -> WB
    penalty = 2 * taken
    return Timing(cycles, n, cycles - (n + 4) - penalty, count_raw_hazards(trace), taken, penalty)


def cycle_by_cycle(trace, forwarding):
    """Clock-by-clock model of the five pipeline registers. Same spec, separate code."""
    n = len(trace)
    IF = ID = EX = MEM = WB = None        # trace index held by each stage, None = bubble
    IF, fetch = 0, 1                      # cycle 1 fetches the first instruction
    blocked = trace[0].taken              # fetch waits behind a taken branch until its EX
    cycle = stalls = taken = 0
    while True:
        cycle += 1
        if WB == n - 1:
            break                         # the last instruction is writing back this cycle

        # Hazard check for the instruction in ID, against the producers ahead of it.
        stall = False
        if ID is not None:
            for r in trace[ID].instr.sources:
                for stage in (EX, MEM):   # EX holds the younger producer, so check it first
                    if stage is None or trace[stage].instr.dest != r:
                        continue
                    if not forwarding:
                        stall = True      # value not written back yet
                    elif stage == EX and trace[stage].instr.op == "LDW":
                        stall = True      # load data exists only after MEM
                    break

        # A taken branch in EX resolves at the end of this cycle.
        if EX is not None and trace[EX].taken:
            taken += 1
            blocked = False

        # Clock edge: move everything one stage.
        WB, MEM = MEM, EX
        if stall:
            EX = None                     # insert a bubble; ID and IF hold their instructions
            stalls += 1
        else:
            EX, ID, IF = ID, IF, None
        if IF is None and fetch < n and not blocked:
            IF = fetch
            blocked = trace[fetch].taken
            fetch += 1
    return Timing(cycle, n, stalls, count_raw_hazards(trace), taken, 2 * taken)


def schedule_table(trace, forwarding, limit=12):
    """Text pipeline diagram of the first `limit` instructions."""
    trace = trace[:limit]
    id_cycle = id_schedule(trace, forwarding)
    width = id_cycle[-1] + 3
    rows = []
    if_cycle = []
    for i, e in enumerate(trace):
        if i == 0:
            f = 1
        elif trace[i - 1].taken:
            f = id_cycle[i - 1] + 2       # fetched the cycle after the branch's EX
        else:
            f = if_cycle[i - 1] + 1       # next sequential fetch
        if_cycle.append(f)
        cells = [" ."] * width
        cells[f - 1] = "IF"
        for c in range(f + 1, id_cycle[i]):
            cells[c - 1] = "--"           # held in IF or ID by a stall
        cells[id_cycle[i] - 1] = "ID"
        for k, name in enumerate(("EX", "ME", "WB"), 1):
            cells[id_cycle[i] - 1 + k] = name
        rows.append(f"{str(e.instr):<22}" + " ".join(cells))
    header = " " * 22 + " ".join(f"{c:>2}" for c in range(1, width + 1))
    return "\n".join([header] + rows)
