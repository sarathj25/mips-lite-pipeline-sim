"""A tiny assembler, so test programs can be written as text instead of hex.

Syntax (one instruction per line, '#' starts a comment, 'name:' defines a label):
    ADD  R3, R1, R2          R-type
    ADDI R1, R0, 10          I-type ALU: Rt, Rs, imm
    LDW  R4, 8(R2)           load / store: Rt, imm(Rs)
    BZ   R1, done            branch target as a label or an instruction offset
    BEQ  R1, R2, loop
    JR   R5
    HALT
    .word 42                 a data word at this address
    .org 256                 continue at byte address 256 (zero-filled gap)

Branch offsets are counted in instructions from the branch itself:
target = branch address + 4 * offset.
"""
import re

from .isa import encode

_REG = r"R(\d+)"


def _reg(tok):
    m = re.fullmatch(_REG, tok.strip(), re.IGNORECASE)
    if not m or not 0 <= int(m.group(1)) <= 31:
        raise ValueError(f"bad register {tok!r}")
    return int(m.group(1))


def assemble(text):
    """Return a list of 32-bit words (word 0 at address 0)."""
    lines = []                 # (address index, text) for every instruction or .word
    labels = {}
    position = 0
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        while ":" in line:                               # labels, possibly several
            label, line = line.split(":", 1)
            labels[label.strip()] = position
            line = line.strip()
        if not line:
            continue
        if line.upper().startswith(".ORG"):
            addr = int(line.split()[1], 0)
            if addr % 4 or addr // 4 < position:
                raise ValueError(f".org {addr} is unaligned or goes backwards")
            position = addr // 4
            continue
        lines.append((position, line))
        position += 1

    size = max((i for i, _ in lines), default=-1) + 1
    words = [0] * size
    for index, line in lines:
        op, _, rest = line.partition(" ")
        op = op.upper()
        args = [a.strip() for a in rest.split(",")] if rest.strip() else []

        def target(tok):
            return labels[tok] - index if tok in labels else int(tok, 0)

        if op == ".WORD":
            words[index] = int(args[0], 0) & 0xFFFFFFFF
        elif op in ("ADD", "SUB", "MUL", "OR", "AND", "XOR"):
            rd, rs, rt = map(_reg, args)
            words[index] = encode(op, rs=rs, rt=rt, rd=rd)
        elif op in ("ADDI", "SUBI", "MULI", "ORI", "ANDI", "XORI"):
            words[index] = encode(op, rs=_reg(args[1]), rt=_reg(args[0]), imm=int(args[2], 0))
        elif op in ("LDW", "STW"):
            m = re.fullmatch(r"(-?\w+)\((" + _REG + r")\)", args[1].replace(" ", ""), re.IGNORECASE)
            if not m:
                raise ValueError(f"bad address {args[1]!r} in {line!r}")
            words[index] = encode(op, rs=_reg(m.group(2)), rt=_reg(args[0]), imm=int(m.group(1), 0))
        elif op == "BZ":
            words[index] = encode(op, rs=_reg(args[0]), imm=target(args[1]))
        elif op == "BEQ":
            words[index] = encode(op, rs=_reg(args[0]), rt=_reg(args[1]), imm=target(args[2]))
        elif op == "JR":
            words[index] = encode(op, rs=_reg(args[0]))
        elif op == "HALT":
            words[index] = encode(op)
        else:
            raise ValueError(f"unknown instruction {line!r}")
    return words


def to_memory_image(words, size_words=1024):
    """The course-style image: one 8-digit hex word per line, padded with zeros."""
    padded = list(words) + [0] * (size_words - len(words))
    return "\n".join(f"{w & 0xFFFFFFFF:08X}" for w in padded) + "\n"
