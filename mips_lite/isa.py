"""The MIPS-lite instruction set: 18 instructions in two 32-bit formats.

R-type:  | opcode 6 | Rs 5 | Rt 5 | Rd 5 | unused 11 |      Rd = Rs op Rt
I-type:  | opcode 6 | Rs 5 | Rt 5 | immediate 16 (signed) |

Registers are 32 bits wide, R0 to R31. Memory is byte-addressed, word-aligned.
"""
from dataclasses import dataclass

# opcode -> (mnemonic, format, class)
OPCODES = {
    0b000000: ("ADD", "R", "arithmetic"),
    0b000001: ("ADDI", "I", "arithmetic"),
    0b000010: ("SUB", "R", "arithmetic"),
    0b000011: ("SUBI", "I", "arithmetic"),
    0b000100: ("MUL", "R", "arithmetic"),
    0b000101: ("MULI", "I", "arithmetic"),
    0b000110: ("OR", "R", "logical"),
    0b000111: ("ORI", "I", "logical"),
    0b001000: ("AND", "R", "logical"),
    0b001001: ("ANDI", "I", "logical"),
    0b001010: ("XOR", "R", "logical"),
    0b001011: ("XORI", "I", "logical"),
    0b001100: ("LDW", "I", "memory"),      # Rt = MEM[Rs + imm]
    0b001101: ("STW", "I", "memory"),      # MEM[Rs + imm] = Rt
    0b001110: ("BZ", "I", "control"),      # if Rs == 0: PC = PC + 4*imm
    0b001111: ("BEQ", "I", "control"),     # if Rs == Rt: PC = PC + 4*imm
    0b010000: ("JR", "I", "control"),      # PC = Rs
    0b010001: ("HALT", "I", "control"),    # stop
}
MNEMONIC_TO_OPCODE = {v[0]: k for k, v in OPCODES.items()}

MASK32 = 0xFFFFFFFF


def to_signed32(x):
    """Interpret a 32-bit pattern as a two's-complement integer."""
    x &= MASK32
    return x - (1 << 32) if x & 0x80000000 else x


def sign_extend16(x):
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


@dataclass(frozen=True)
class Instr:
    word: int
    op: str
    fmt: str
    cls: str
    rs: int
    rt: int
    rd: int
    imm: int          # sign-extended

    @property
    def dest(self):
        """Register this instruction writes, or None."""
        if self.op in ("STW", "BZ", "BEQ", "JR", "HALT"):
            return None
        return self.rd if self.fmt == "R" else self.rt

    @property
    def sources(self):
        """Registers this instruction reads (needed by the hazard model)."""
        if self.fmt == "R":
            return (self.rs, self.rt)
        if self.op in ("STW", "BEQ"):
            return (self.rs, self.rt)
        if self.op == "HALT":
            return ()
        return (self.rs,)          # I-type ALU ops, LDW, BZ, JR

    def __str__(self):
        if self.op == "HALT":
            return "HALT"
        if self.fmt == "R":
            return f"{self.op} R{self.rd}, R{self.rs}, R{self.rt}"
        if self.op == "LDW":
            return f"LDW R{self.rt}, {self.imm}(R{self.rs})"
        if self.op == "STW":
            return f"STW R{self.rt}, {self.imm}(R{self.rs})"
        if self.op == "BZ":
            return f"BZ R{self.rs}, {self.imm}"
        if self.op == "BEQ":
            return f"BEQ R{self.rs}, R{self.rt}, {self.imm}"
        if self.op == "JR":
            return f"JR R{self.rs}"
        return f"{self.op} R{self.rt}, R{self.rs}, {self.imm}"


def decode(word):
    opcode = (word >> 26) & 0x3F
    if opcode not in OPCODES:
        raise ValueError(f"unknown opcode {opcode:06b} in word 0x{word:08X}")
    op, fmt, cls = OPCODES[opcode]
    return Instr(word, op, fmt, cls,
                 rs=(word >> 21) & 0x1F, rt=(word >> 16) & 0x1F, rd=(word >> 11) & 0x1F,
                 imm=sign_extend16(word))


def encode(op, rs=0, rt=0, rd=0, imm=0):
    opcode = MNEMONIC_TO_OPCODE[op]
    word = (opcode << 26) | (rs << 21) | (rt << 16)
    if OPCODES[opcode][1] == "R":
        word |= rd << 11
    else:
        word |= imm & 0xFFFF
    return word
