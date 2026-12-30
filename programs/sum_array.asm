# Sum 16 numbers stored at byte address 256 and store the total after them.
# Shows the classic hazards: a load followed by its use, a counter that feeds
# a branch, and a taken branch on every loop iteration.
        ADDI R1, R0, 256       # R1 = pointer to the array
        ADDI R2, R0, 16        # R2 = elements left
        ADDI R3, R0, 0         # R3 = running sum
loop:   LDW  R4, 0(R1)         # load the next element
        ADD  R3, R3, R4        # uses R4 right away: load-use hazard
        ADDI R1, R1, 4         # advance the pointer
        SUBI R2, R2, 1         # one fewer left
        BZ   R2, done          # reads R2 one instruction later: RAW hazard
        BEQ  R0, R0, loop      # always taken: back to the top
done:   STW  R3, 0(R1)         # total goes right after the array
        HALT

        .org 256
        .word 5
        .word -3
        .word 12
        .word 7
        .word 0
        .word 21
        .word -8
        .word 4
        .word 9
        .word 15
        .word -1
        .word 6
        .word 2
        .word 30
        .word -11
        .word 3
