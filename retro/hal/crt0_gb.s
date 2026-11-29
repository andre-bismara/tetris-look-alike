	.module crt0
	.globl _main
	.area _HEADER (ABS)
	.org 0x100
	nop
	jp init
	.org 0x150
; init: sets the stack, clears RAM and calls main
init:
	di
	ld sp, #0xE000
	ld hl, #0xC000
	ld bc, #0x1F00
1$:
	xor a, a
	ld (hl+), a
	dec bc
	ld a, b
	or a, c
	jr NZ, 1$
	call _main
2$:
	jr 2$
	.area _HOME
	.area _CODE
	.area _INITIALIZER
	.area _GSINIT
	.area _GSFINAL
	.area _DATA
	.area _INITIALIZED
	.area _BSEG
	.area _BSS
	.area _HEAP
