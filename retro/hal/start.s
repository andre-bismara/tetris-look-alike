| Mega Drive vectors, header and startup
    .section .vectors, "a"
    .long 0x00FFFE00, _start
    .rept 62
    .long ignore
    .endr
    .ascii "SEGA MEGA DRIVE "
    .ascii "(C)ANDRE 2026   "
    .ascii "@NAME@"
    .ascii "@NAME@"
    .ascii "GM 00000000-00"
    .word 0                       | checksum, filled by build.py
    .ascii "J               "
    .long 0, 0x0001FFFF, 0x00FF0000, 0x00FFFFFF
    .rept 64
    .byte 0x20
    .endr
    .ascii "JUE             "

    .text
    .globl _start
| _start: disables interrupts, unlocks video, clears RAM and calls main
_start:
    move.w  #0x2700, %sr
    move.b  0xA10001, %d0
    andi.b  #0x0F, %d0
    beq.s   1f
    move.l  #0x53454741, 0xA14000  | "SEGA": unlocks the video chip
1:  lea     0x00FF0000, %a0        | clear RAM
    move.w  #0x3FFF, %d0
2:  clr.l   (%a0)+
    dbra    %d0, 2b
    move.l  #0x00FFFE00, %sp
    jsr     main
3:  bra.s   3b
| ignore: handler for unused interrupts
ignore:
    rte
