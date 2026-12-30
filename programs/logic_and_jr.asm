# Logical instructions, negative results and an indirect jump (JR).
# Every arithmetic result is printed as a signed 32-bit value, so the
# negative ones below show up as negative numbers, not as 4294967xxx.
        ADDI R1, R0, 0x0F0F    # R1 = 3855
        ORI  R2, R1, 0x00F0    # R2 = 0x0FFF
        ANDI R3, R2, 0x0F00    # R3 = 0x0F00
        XORI R4, R3, 0x00FF    # R4 = 0x0FFF
        OR   R5, R1, R3
        AND  R6, R2, R4
        XOR  R7, R5, R6
        SUBI R8, R0, 100       # R8 = -100
        MULI R9, R8, 3         # R9 = -300
        SUB  R10, R9, R1       # R10 = -4155
        ADDI R11, R0, 64       # R11 = address of 'target' (instruction 16)
        JR   R11               # jump to target, skipping the four below
        ADDI R12, R0, 999      # skipped
        ADDI R13, R0, 999      # skipped
        HALT                   # skipped
        HALT                   # skipped
target: STW  R10, 128(R0)
        STW  R9, 132(R0)
        HALT
