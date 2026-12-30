"""Run a MIPS-lite program and report what it did and how long it took.

    python3 mips_lite_sim.py programs/sum_array.mem
    python3 mips_lite_sim.py programs/sum_array.asm --diagram

Input is either a memory image (one 32-bit hex word per line) or an assembly
file (.asm), which is assembled first.
"""
import argparse
import sys

from mips_lite import analytic, assemble, cycle_by_cycle, run, schedule_table, to_signed32


def load_program(path):
    with open(path) as f:
        text = f.read()
    if path.endswith(".asm"):
        return assemble(text)
    return [int(tok, 16) for tok in text.split()]


def report(path, words, diagram=False):
    res = run(words)
    slow = analytic(res.trace, forwarding=False)
    fast = analytic(res.trace, forwarding=True)
    # The clock-by-clock model must agree with the closed-form one.
    for fwd, t in ((False, slow), (True, fast)):
        c = cycle_by_cycle(res.trace, forwarding=fwd)
        assert (c.cycles, c.stall_cycles) == (t.cycles, t.stall_cycles), "timing models disagree"

    out = []
    out.append(f"Program: {path}")
    out.append("")
    out.append("Instruction counts")
    out.append(f"  total            {res.counts['total']}")
    for cls in ("arithmetic", "logical", "memory", "control"):
        out.append(f"  {cls:<16} {res.counts[cls]}")
    out.append("")
    out.append("Final state")
    out.append(f"  PC               {res.pc}")
    regs = res.changed_registers()
    out.append("  registers        " + ", ".join(f"R{i}={to_signed32(v)}" for i, v in regs.items()))
    mem = res.changed_memory()
    out.append("  memory changed   " + (", ".join(f"[{a}]={to_signed32(v)}" for a, v in mem.items()) or "none"))
    out.append("")
    out.append(f"Timing                       {'no forwarding':>14} {'forwarding':>11}")
    rows = [("total cycles", "cycles"), ("stall cycles", "stall_cycles"), ("RAW hazards", "raw_hazards"),
            ("taken branches", "taken_branches"), ("branch penalty cycles", "branch_penalty_cycles")]
    for label, attr in rows:
        out.append(f"  {label:<26} {getattr(slow, attr):>14} {getattr(fast, attr):>11}")
    out.append(f"  {'CPI':<26} {slow.cpi:>14.2f} {fast.cpi:>11.2f}")
    out.append("")
    out.append(f"Speedup from forwarding: {slow.cycles / fast.cycles:.2f}x")
    if diagram:
        for fwd in (False, True):
            out.append("")
            out.append(f"Pipeline, first instructions, {'with' if fwd else 'without'} forwarding (-- = stall)")
            out.append(schedule_table(res.trace, fwd))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program", help="memory image (.mem) or assembly (.asm)")
    ap.add_argument("--diagram", action="store_true", help="print pipeline diagrams")
    args = ap.parse_args(argv)
    print(report(args.program, load_program(args.program), args.diagram))
    return 0


if __name__ == "__main__":
    sys.exit(main())
