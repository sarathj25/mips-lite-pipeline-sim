"""Functional simulator: runs the program and records what each instruction did.

It executes one instruction at a time, the way the ISA defines them, with no
notion of a pipeline. The list of executed instructions (the dynamic trace)
is what the timing models in timing.py consume, so the two concerns stay apart:
this file decides WHAT happens, timing.py decides HOW LONG it takes.
"""
from collections import Counter
from dataclasses import dataclass, field

from .isa import MASK32, decode, to_signed32


@dataclass
class TraceEntry:
    pc: int
    instr: object
    taken: bool = False           # for control instructions: did PC jump?


@dataclass
class RunResult:
    trace: list
    regs: list
    memory: list
    initial_memory: list
    pc: int
    counts: Counter = field(default_factory=Counter)

    def changed_registers(self):
        return {i: v for i, v in enumerate(self.regs) if v != 0}

    def changed_memory(self):
        return {4 * i: v for i, (v, v0) in enumerate(zip(self.memory, self.initial_memory)) if v != v0}


MEMORY_WORDS = 1024          # 4 KB, as in the course's memory images


def run(memory_words, max_instructions=1_000_000):
    """Execute from PC 0 until HALT. Memory is padded with zeros to 4 KB."""
    if len(memory_words) > MEMORY_WORDS:
        raise ValueError(f"program is larger than {MEMORY_WORDS} words")
    mem = [w & MASK32 for w in memory_words] + [0] * (MEMORY_WORDS - len(memory_words))
    initial = list(mem)
    regs = [0] * 32
    pc = 0
    trace = []
    counts = Counter()

    def load(addr):
        if addr % 4 or not 0 <= addr < 4 * len(mem):
            raise ValueError(f"bad load address {addr} at PC {pc}")
        return mem[addr // 4]

    def store(addr, value):
        if addr % 4 or not 0 <= addr < 4 * len(mem):
            raise ValueError(f"bad store address {addr} at PC {pc}")
        mem[addr // 4] = value & MASK32

    while len(trace) < max_instructions:
        ins = decode(load(pc))
        entry = TraceEntry(pc, ins)
        trace.append(entry)
        counts[ins.cls] += 1
        counts["total"] += 1
        a = to_signed32(regs[ins.rs])
        b = to_signed32(regs[ins.rt])
        next_pc = pc + 4
        op = ins.op

        if op == "ADD":
            regs[ins.rd] = (a + b) & MASK32
        elif op == "ADDI":
            regs[ins.rt] = (a + ins.imm) & MASK32
        elif op == "SUB":
            regs[ins.rd] = (a - b) & MASK32
        elif op == "SUBI":
            regs[ins.rt] = (a - ins.imm) & MASK32
        elif op == "MUL":
            regs[ins.rd] = (a * b) & MASK32
        elif op == "MULI":
            regs[ins.rt] = (a * ins.imm) & MASK32
        elif op == "OR":
            regs[ins.rd] = (regs[ins.rs] | regs[ins.rt]) & MASK32
        elif op == "ORI":
            regs[ins.rt] = (regs[ins.rs] | (ins.imm & MASK32)) & MASK32
        elif op == "AND":
            regs[ins.rd] = regs[ins.rs] & regs[ins.rt]
        elif op == "ANDI":
            regs[ins.rt] = regs[ins.rs] & (ins.imm & MASK32)
        elif op == "XOR":
            regs[ins.rd] = regs[ins.rs] ^ regs[ins.rt]
        elif op == "XORI":
            regs[ins.rt] = (regs[ins.rs] ^ (ins.imm & MASK32)) & MASK32
        elif op == "LDW":
            regs[ins.rt] = load((a + ins.imm) & MASK32)
        elif op == "STW":
            store((a + ins.imm) & MASK32, regs[ins.rt])
        elif op == "BZ":
            if a == 0:
                next_pc, entry.taken = pc + 4 * ins.imm, True
        elif op == "BEQ":
            if a == b:
                next_pc, entry.taken = pc + 4 * ins.imm, True
        elif op == "JR":
            next_pc, entry.taken = regs[ins.rs] & MASK32, True
        elif op == "HALT":
            return RunResult(trace, regs, mem, initial, pc + 4, counts)
        pc = next_pc
    raise RuntimeError(f"no HALT within {max_instructions} instructions")
