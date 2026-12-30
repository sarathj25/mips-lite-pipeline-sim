# Dot product of two 8-element vectors, with the loop body unrolled by two.
# Unrolling puts independent instructions between each load and its use,
# so forwarding hides almost every hazard.
        ADDI R1, R0, 512       # R1 -> vector A
        ADDI R2, R0, 544       # R2 -> vector B
        ADDI R3, R0, 4         # 4 iterations of 2 elements
        ADDI R10, R0, 0        # R10 = dot product
loop:   LDW  R4, 0(R1)
        LDW  R5, 0(R2)
        LDW  R6, 4(R1)
        LDW  R7, 4(R2)
        MUL  R8, R4, R5
        MUL  R9, R6, R7
        ADD  R10, R10, R8
        ADD  R10, R10, R9
        ADDI R1, R1, 8
        ADDI R2, R2, 8
        SUBI R3, R3, 1
        BZ   R3, done
        BEQ  R0, R0, loop
done:   STW  R10, 576(R0)
        HALT

        .org 512               # vector A
        .word 1
        .word 2
        .word 3
        .word 4
        .word -5
        .word 6
        .word 7
        .word 8
        .org 544               # vector B
        .word 8
        .word 7
        .word -6
        .word 5
        .word 4
        .word 3
        .word 2
        .word 1
