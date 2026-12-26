.section .text.init
.globl _start
.option norvc
_start:
    la t0, trap
    csrw mtvec, t0
    li s0, 0x10012000
    li s1, 0x10040000
    sw zero, 28(s0)
    sw zero, 0(s0)
    sw zero, 28(s1)
    sw zero, 8(s1)
    li t0, -208
    sw t0, 0(s1)
next:
    # 清 37128 个共享字、两页偏置及所有本地缓存。
    .insn r 0x7b, 6, 0x41, a0, s0, zero
    bnez a0, error
    li t0, 32
    sw t0, 8(s1)
poll:
    lw t1, 4(s1)
    andi t0, t1, 1
    beqz t0, poll
    lw s2, 4(s0)
    li t0, 12
    bgeu s2, t0, bad
    andi s3, t1, 14
    li t0, 256
    sw t0, 8(s1)
    li t0, 2
    beq s3, t0, burst
    li t0, 4
    beq s3, t0, padded
    li t0, 6
    beq s3, t0, stream
    .insn r 0x7b, 6, 0x42, a0, s0, zero
    j loaded
burst:
    .insn r 0x7b, 6, 0x43, a0, s0, zero
    j loaded
stream:
    .insn r 0x7b, 6, 0x45, a0, s0, zero
    j loaded
padded:
    .insn r 0x7b, 6, 0x44, a0, s0, zero
loaded:
    bnez a0, error
    li t0, 512
    sw t0, 8(s1)
    li a1, 0xa0000200
    li t0, 0x3154574b
    sw t0, 0(a1)
    li t0, 0x00010004
    sw t0, 4(a1)
    sw s2, 8(a1)
    li t0, 0xa0001000
    sw t0, 12(a1)
    li t0, 0xa0005000
    sw t0, 16(a1)
    li t0, 0xa0016000
    sw t0, 20(a1)
    li t0, 0xa0018000
    sw t0, 24(a1)
    la t0, profiles
    slli t1, s2, 2
    add t0, t0, t1
    lw t0, 0(t0)
    sw t0, 28(a1)
    fence rw,rw
    .insn r 0x7b, 6, 0x40, a0, a1, zero
    bnez a0, error
    li t0, 1024
    sw t0, 8(s1)
wait_receipt:
    lw t0, 4(s1)
    andi t0, t0, 1
    beqz t0, wait_receipt
    li t0, 2048
    sw t0, 8(s1)
wait_low:
    lw t0, 4(s1)
    andi t0, t0, 1
    bnez t0, wait_low
    j next
bad:
    li a0, 0x25
    j error
trap:
    csrr a0, mcause
error:
    li t1, 0x10040000
    slli a0, a0, 12
    li t0, 0x80000000
    or t0, t0, a0
    sw t0, 8(t1)
1:  j 1b
.balign 4
profiles:
    .include "shifts.inc"
