.section .text.init
.globl _start
.option norvc
_start:
    la t0, trap
    csrw mtvec, t0
#ifdef FC1_WAIT_IRQ
    /* MEIE lets a pending external interrupt wake WFI. Keep global
       interrupts masked so the status read completes the handshake. */
    csrci mstatus, 8
    li t0, 0x800
    csrw mie, t0
#endif
    li s0, 0x10012000
    li s1, 0x10040000
    li s2, 0xa0080000
    sw zero, 28(s0)
    sw zero, 0(s0)
    sw zero, 28(s1)
    sw zero, 8(s1)
    li t0, -208
    sw t0, 0(s1)
next:
    li a0, 1
    jal ra, transfer
    andi t0, a0, 2
    beqz t0, invalid
    li t0, 32
    sw t0, 8(s1)
poll:
    lw t1, 4(s1)
    andi t0, t1, 1
    beqz t0, poll
    lw t2, 4(s0)
    andi t3, t2, 255
    li t4, 12
#ifdef FC1_STREAM24
    bgeu t3, t4, reject_header
#else
    bgeu t3, t4, invalid
#endif
    la t4, shifts
    slli t5, t3, 2
    add t4, t4, t5
    lw a0, 0(t4)
    slli a0, a0, 12
    slli t3, t3, 8
    or a0, a0, t3
    srli t2, t2, 8
    slli t2, t2, 24
    or a0, a0, t2
    andi t0, t1, 2
    slli t0, t0, 6
    or a0, a0, t0
    andi t0, t1, 4
    slli t0, t0, 4
    or a0, a0, t0
    ori a0, a0, 2
    li t0, 256
    sw t0, 8(s1)
    jal ra, transfer
    li t0, 1024
    sw t0, 8(s1)
receipt:
    lw t0, 4(s1)
    andi t0, t0, 1
    beqz t0, receipt
    li t0, 2048
    sw t0, 8(s1)
release:
    lw t0, 4(s1)
    andi t0, t0, 1
    bnez t0, release
    j next
transfer:
    fence rw,rw
    sw a0, 0(s2)
    fence rw,rw
busy:
#ifdef FC1_WAIT_IRQ
    wfi
#endif
    lw a0, 0(s2)
    andi t0, a0, 1
    bnez t0, busy
    srli t0, a0, 8
    bnez t0, error
    ret
#ifdef FC1_STREAM24
reject_header:
    /* Complete the request handshake before reporting an invalid layer.
       The original high request must never acknowledge its own error. */
    li t0, 256
    sw t0, 8(s1)
drop_request:
    lw t0, 4(s1)
    andi t0, t0, 1
    bnez t0, drop_request
#endif
invalid:
    li t0, 0x25
    j error
trap:
    csrr t0, mcause
error:
    li t1, 0x80000000
    slli t0, t0, 12
    or t0, t0, t1
    sw t0, 8(s1)
#ifdef FC1_STREAM24
    /* Retain the error until the host acknowledges it. A fresh clear
       is required before the next task can start. */
    j receipt
#else
1:  j 1b
#endif
.balign 4
shifts:
#ifdef FC1_WEIGHT_SHIFT
    .equ wb, FC1_WEIGHT_SHIFT * 16
    .word 514+wb, 514+wb, 514+wb, 514+wb, 259+wb, 259+wb
    .word 258+wb, 259+wb, 259+wb, 513+wb, 514+wb, 514+wb
#else
    .word 578, 578, 562, 562, 307, 307, 306, 307, 307, 561, 562, 578
#endif
