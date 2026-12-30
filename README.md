# MIPS-lite Pipeline Simulator

A Python simulator for the 18-instruction MIPS-lite ISA. It runs a program from a memory image, then times the executed instruction stream on a five-stage pipeline (IF, ID, EX, MEM, WB) with and without forwarding: data hazards, stall cycles, branch penalties, total cycles and CPI.

> **About this repository.** This is a clean, fully commented rebuild of the ECE 586 Computer Architecture team project (Portland State, Spring 2025), written with AI assistance in December 2026. In the original team of four (Nithesh Kamireddy, Sambhu Prasad Gangapatnam, Hareesh Reddy Emani and me), my part was the hazard and stall model, branch penalties and pipeline flush, and the fix that prints 32-bit results as signed values. On the course's test program our simulator counted 307 RAW hazards and 555 stall cycles over 1,645 cycles without forwarding, and 1,150 cycles with it (1.43x). The course's program is not included here, so the results below come from three programs written for this repository.

## Results from this code

| Program | Instructions | Cycles, no forwarding | Cycles, forwarding | Speedup | Stall cycles (no fwd / fwd) |
| --- | --- | --- | --- | --- | --- |
| [sum_array](programs/sum_array.asm): sum 16 words in a loop | 100 | 200 | 152 | 1.32x | 64 / 16 |
| [dot_product](programs/dot_product.asm): 8-element dot product, unrolled by 2 | 57 | 89 | 69 | 1.29x | 20 / 0 |
| [logic_and_jr](programs/logic_and_jr.asm): logical ops, negative results, JR | 15 | 36 | 21 | 1.71x | 15 / 0 |

- Every program's computed answer is checked by the tests (sum 91, dot product 44, and the signed results -4155 and -300).
- Two independent timing models, a closed-form schedule and a clock-by-clock pipeline, agree exactly on all three programs and on 500 random programs.
- 34 of 34 tests pass. Full reports with pipeline diagrams are in [`results/`](results/).

## The pipeline being modelled

| Rule | Effect |
| --- | --- |
| One instruction enters per cycle when nothing stalls | A program with no hazards takes N + 4 cycles |
| The register file is written in the first half of WB and read in the second half of ID | A reader can sit in ID in the same cycle its producer writes back |
| No forwarding: a reader waits in ID until its producer has written back | 2 stall cycles back to back, 1 at a distance of 2 |
| Forwarding: results go from EX/MEM and MEM/WB straight to EX | Only a load followed at once by a use stalls, for 1 cycle |
| Branches and JR resolve in EX; fetch assumes not taken | A taken branch flushes 2 instructions: a 2-cycle penalty |

The first loop iteration of `sum_array`, from [`results/sum_array.txt`](results/sum_array.txt) (`--` marks a stall):

```
Without forwarding           1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16
LDW R4, 0(R1)                .  .  . IF ID EX ME WB  .  .  .  .  .  .  .  .
ADD R3, R3, R4               .  .  .  . IF -- -- ID EX ME WB  .  .  .  .  .
ADDI R1, R1, 4               .  .  .  .  . IF -- -- ID EX ME WB  .  .  .  .
SUBI R2, R2, 1               .  .  .  .  .  . IF -- -- ID EX ME WB  .  .  .
BZ R2, 2                     .  .  .  .  .  .  . IF -- -- -- -- ID EX ME WB
BEQ R0, R0, -5               .  .  .  .  .  .  .  . IF -- -- -- -- ID EX ME
LDW R4, 0(R1)  (next pass)   2 more cycles: the BEQ resolves in EX at cycle 15, so fetch restarts at 16

With forwarding              1  2  3  4  5  6  7  8  9 10 11 12
LDW R4, 0(R1)                .  .  . IF ID EX ME WB  .  .  .  .
ADD R3, R3, R4               .  .  .  . IF -- ID EX ME WB  .  .     the load-use stall is the only one left
```

## ISA

| Format | Bits |
| --- | --- |
| R-type | opcode (6), Rs (5), Rt (5), Rd (5), unused (11): `Rd = Rs op Rt` |
| I-type | opcode (6), Rs (5), Rt (5), immediate (16, signed) |

| Class | Instructions |
| --- | --- |
| Arithmetic | ADD, ADDI, SUB, SUBI, MUL, MULI |
| Logical | OR, ORI, AND, ANDI, XOR, XORI |
| Memory | LDW `Rt = MEM[Rs + imm]`, STW `MEM[Rs + imm] = Rt` |
| Control | BZ `if Rs == 0`, BEQ `if Rs == Rt` (target = PC + 4 x imm), JR `PC = Rs`, HALT |

Registers are 32 bits and results wrap at 32 bits. Memory is 4 KB, byte-addressed and word-aligned.

## How to run

```
python3 mips_lite_sim.py programs/sum_array.mem              # memory image: one hex word per line
python3 mips_lite_sim.py programs/sum_array.asm --diagram    # assembly works too
pip install pytest && python3 -m pytest -v
```

The report lists instruction counts by class, the final PC, every non-zero register and every changed memory word (as signed values), and the timing table for both pipeline modes.

## Code tour

| File | What it holds |
| --- | --- |
| [`mips_lite/isa.py`](mips_lite/isa.py) | Opcode table, decode and encode, each instruction's source and destination registers |
| [`mips_lite/functional.py`](mips_lite/functional.py) | Executes the program and records the dynamic trace (what ran, and which branches were taken) |
| [`mips_lite/timing.py`](mips_lite/timing.py) | The hazard counter, the closed-form schedule, the clock-by-clock pipeline and the pipeline diagram |
| [`mips_lite/asm.py`](mips_lite/asm.py) | A small assembler, so programs are readable text; writes course-style memory images |
| [`mips_lite_sim.py`](mips_lite_sim.py) | The command-line report |
| [`tests/test_mips_lite.py`](tests/test_mips_lite.py) | ISA, semantics, stall rules and the two-model cross-check |

Keeping execution (what happens) apart from timing (how long it takes) means the timing models only see the instruction stream, so they can be checked against each other without re-running the program.

## Definitions used in the counts

- **RAW hazard:** an instruction that reads a register written by one of the two instructions just before it, with no taken branch in between. That is the window where a pipeline without forwarding has to stall. Each instruction counts once.
- **Stall cycles:** bubbles inserted for data hazards. Branch penalties are counted separately.

## License

MIT, see [LICENSE](LICENSE).
