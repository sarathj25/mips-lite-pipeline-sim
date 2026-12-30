"""Tests for the MIPS-lite simulator and its two timing models.

Run:  python3 -m pytest -v
"""
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from mips_lite import analytic, assemble, cycle_by_cycle, decode, encode, run, to_signed32  # noqa: E402
from mips_lite.isa import OPCODES  # noqa: E402

PROGRAMS = os.path.join(os.path.dirname(__file__), "..", "programs")


def asm_run(src):
    return run(assemble(src))


def timing(src, fwd):
    return analytic(asm_run(src).trace, forwarding=fwd)


# ------------------------------------------------------------------- ISA
@pytest.mark.parametrize("opcode", sorted(OPCODES))
def test_encode_decode_round_trip(opcode):
    op, fmt, _ = OPCODES[opcode]
    word = encode(op, rs=3, rt=17, rd=29, imm=-5)
    ins = decode(word)
    assert (ins.op, ins.rs, ins.rt) == (op, 3, 17)
    if fmt == "R":
        assert ins.rd == 29
    else:
        assert ins.imm == -5


def test_alu_semantics_and_signed_results():
    r = asm_run("""
        ADDI R1, R0, 7
        SUBI R2, R0, 9
        MUL  R3, R1, R2
        SUB  R4, R2, R1
        MULI R5, R2, -4
        ORI  R6, R0, 0x00F0
        ANDI R7, R6, 0x0030
        XOR  R8, R6, R7
        HALT""")
    s = [to_signed32(v) for v in r.regs]
    assert s[1:9] == [7, -9, -63, -16, 36, 0xF0, 0x30, 0xC0]


def test_overflow_wraps_at_32_bits():
    r = asm_run("""
        ADDI R1, R0, 0x4000
        MUL  R2, R1, R1        # 2^28
        MULI R3, R2, 16        # 2^32 wraps to 0
        HALT""")
    assert r.regs[3] == 0


def test_load_store_and_branches():
    r = asm_run("""
        ADDI R1, R0, 5
        STW  R1, 400(R0)
        LDW  R2, 400(R0)
        BEQ  R1, R2, skip      # taken
        ADDI R3, R0, 1         # skipped
skip:   BZ   R3, end           # R3 is still 0: taken
        ADDI R4, R0, 1         # skipped
end:    HALT""")
    assert r.regs[2] == 5 and r.regs[3] == 0 and r.regs[4] == 0
    assert [e.taken for e in r.trace if e.instr.cls == "control"] == [True, True, False]


def test_example_program_results():
    def results(name):
        with open(os.path.join(PROGRAMS, name)) as f:
            return run(assemble(f.read()))
    assert to_signed32(results("sum_array.asm").memory[320 // 4]) == 91
    assert to_signed32(results("dot_product.asm").memory[576 // 4]) == 44
    r = results("logic_and_jr.asm")
    assert to_signed32(r.memory[128 // 4]) == -4155 and r.regs[12] == 0


# ------------------------------------------------------------ timing rules
@pytest.mark.parametrize("src, stalls_no_fwd, stalls_fwd", [
    ("ADDI R1, R0, 1\nADD R2, R1, R1\nHALT", 2, 0),                     # back to back
    ("ADDI R1, R0, 1\nADDI R5, R0, 2\nADD R2, R1, R1\nHALT", 1, 0),     # distance 2
    ("ADDI R1, R0, 1\nADDI R5, R0, 2\nADDI R6, R0, 3\nADD R2, R1, R1\nHALT", 0, 0),
    ("LDW R1, 400(R0)\nADD R2, R1, R1\nHALT", 2, 1),                    # load-use
    ("LDW R1, 400(R0)\nADDI R5, R0, 2\nADD R2, R1, R1\nHALT", 1, 0),
    ("ADDI R1, R0, 1\nSTW R1, 400(R0)\nHALT", 2, 0),                    # store data
])
def test_stall_counts(src, stalls_no_fwd, stalls_fwd):
    assert timing(src, False).stall_cycles == stalls_no_fwd
    assert timing(src, True).stall_cycles == stalls_fwd


def test_taken_branch_costs_two_cycles():
    straight = timing("ADDI R1, R0, 1\nADDI R2, R0, 2\nHALT", True)
    branchy = timing("BEQ R0, R0, 2\nADDI R9, R0, 9\nADDI R1, R0, 1\nADDI R2, R0, 2\nHALT", True)
    # one more instruction (the branch) plus the 2-cycle penalty
    assert branchy.cycles == straight.cycles + 1 + 2


def test_no_hazard_program_runs_at_n_plus_4():
    t = timing("ADDI R1, R0, 1\nADDI R2, R0, 2\nADDI R3, R0, 3\nHALT", False)
    assert t.cycles == 4 + 4 and t.stall_cycles == 0


# ----------------------------------------- the two timing models agree
def random_program(rng, length):
    """Straight-line code with forward branches and loads/stores, ending in HALT."""
    regs = [f"R{i}" for i in range(1, 6)]
    lines = []
    for i in range(length):
        kind = rng.random()
        rd, rs, rt = (rng.choice(regs) for _ in range(3))
        if kind < 0.45:
            op = rng.choice(["ADD", "SUB", "MUL", "OR", "AND", "XOR"])
            lines.append(f"{op} {rd}, {rs}, {rt}")
        elif kind < 0.65:
            op = rng.choice(["ADDI", "SUBI", "ORI", "ANDI", "XORI"])
            lines.append(f"{op} {rd}, {rs}, {rng.randint(0, 50)}")
        elif kind < 0.80:
            lines.append(f"LDW {rd}, {4 * rng.randint(200, 220)}(R0)")
        elif kind < 0.90:
            lines.append(f"STW {rs}, {4 * rng.randint(200, 220)}(R0)")
        else:
            skip = rng.randint(1, 3)
            if i + skip <= length:
                if rng.random() < 0.5:
                    lines.append(f"BEQ {rs}, {rt}, {skip}")
                else:
                    lines.append(f"BZ {rs}, {skip}")
            else:
                lines.append(f"ADD {rd}, {rs}, {rt}")
    lines.append("HALT")
    lines.append("HALT")
    lines.append("HALT")
    return "\n".join(lines)


def test_analytic_and_cycle_models_agree_on_500_random_programs():
    rng = random.Random(586)
    for _ in range(500):
        trace = asm_run(random_program(rng, rng.randint(5, 40))).trace
        for fwd in (False, True):
            a = analytic(trace, fwd)
            c = cycle_by_cycle(trace, fwd)
            assert (a.cycles, a.stall_cycles, a.taken_branches) == (c.cycles, c.stall_cycles, c.taken_branches)


@pytest.mark.parametrize("name", ["sum_array.asm", "dot_product.asm", "logic_and_jr.asm"])
def test_models_agree_on_example_programs(name):
    with open(os.path.join(PROGRAMS, name)) as f:
        trace = run(assemble(f.read())).trace
    for fwd in (False, True):
        a, c = analytic(trace, fwd), cycle_by_cycle(trace, fwd)
        assert (a.cycles, a.stall_cycles) == (c.cycles, c.stall_cycles)
