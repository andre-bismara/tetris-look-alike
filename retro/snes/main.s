; Blockfall for the SNES (LoROM). A = 8 bits, X/Y = 16 bits everywhere.
.p816
.smart

; Controller bits and game constants
; joypad bits
J_B     = $8000
J_Y     = $4000
J_START = $1000
J_UP    = $0800
J_DOWN  = $0400
J_LEFT  = $0200
J_RIGHT = $0100
J_A     = $0080
J_HOLD  = $0070          ; X, L, R

FIRST_ROW = 4            ; first visible row
FLOOR_ROW = 24
ST_TITLE = 0
ST_PLAY  = 1
ST_PAUSE = 2
ST_OVER  = 3
TXT = $3C00              ; palette 7, high priority

; Fast direct-page variables
.zeropage
nmi_count: .res 1
ready:     .res 1
joy:       .res 2
joyold:    .res 2
pressed:   .res 2
src:       .res 2

; Work RAM: screen buffer, board and game state
.bss
screen:  .res 2048
board:   .res 448        ; 28 rows x 16 columns; 0 = empty, 1..7 piece, 8 wall
state:   .res 1
ptype:   .res 1
prot:    .res 1
ppos:    .res 2
npos:    .res 2          ; position being tested
nrot:    .res 1
gpos:    .res 2          ; ghost
queue:   .res 16
qlen:    .res 1
bag:     .res 7
held:    .res 1          ; $FF = empty
canhold: .res 1
score:   .res 4          ; BCD
best:    .res 4          ; BCD
lines:   .res 2          ; binary
linebcd: .res 2
level:   .res 1          ; binary
lvlbcd:  .res 2
tens:    .res 1
fall:    .res 1
locktm:  .res 1
resets:  .res 1
lowest:  .res 1
das:     .res 1
softtm:  .res 1
cleared: .res 1
seed:    .res 2
sndseq:  .res 1
tmp:     .res 2
tmp2:    .res 2
cnt:     .res 1
cnt2:    .res 1
cell:    .res 2          ; tile word being drawn
base:    .res 2
dirty:   .res 1

; Macros: 16/8-bit accumulator, play a sound, print a text
.macro a16
  rep #$20
.endmacro
.macro a8
  sep #$20
.endmacro
.macro sfx id
  lda #id
  jsr sound
.endmacro
.macro text row, col, str
  ldy #((row*32+col)*2)
  ldx #str
  jsr print
.endmacro

.code
; reset: initialises the CPU, video, sound and VRAM, then shows the title screen
reset:
  sei
  clc
  xce
  rep #$38
  ldx #$1FFF
  txs
  lda #$0000
  tcd
  sep #$20
  phk
  plb
  lda #$80
  sta $2100
  stz $4200
  stz $420B
  stz $420C
  ldx #$2101
: stz $00,x
  stz $00,x
  inx
  cpx #$2134
  bne :-
  ldx #0
: stz $00,x
  inx
  cpx #$1F00
  bne :-
  jsr spc_boot
  lda #$80
  sta $2115
  ldx #0
  stx $2116
  ldy #$8000
: stx $2118
  dey
  bne :-
  ldx #$1000               ; tiles
  stx $2116
  ldx #$1801
  stx $4300
  ldx #tiles
  stx $4302
  stz $4304
  ldx #TILES_SIZE
  stx $4305
  lda #1
  sta $420B
  stz $2121
  ldx #$2200
  stx $4300
  ldx #palette
  stx $4302
  ldx #64
  stx $4305
  lda #1
  sta $420B
  stz $2105                ; mode 0, BG1 only
  stz $2107                ; map at $0000
  lda #$01
  sta $210B                ; tiles at $1000
  lda #$FF
  sta $210E
  sta $210E
  lda #$01
  sta $212C
  ldx #$01FF
  stx joyold
  ldx #$ACE1
  stx seed
  lda #ST_TITLE
  sta state
  jsr new_game
  jsr draw_all
  jsr upload
  lda #$0F
  sta $2100
  lda #$81
  sta $4200

; main_loop: once per frame, waits for START on the title, pause and game-over screens
main_loop:
  jsr wait_frame
  a16
  inc seed                 ; extra randomness from the player's timing
  bne :+
  inc seed
: a8
  lda state
  cmp #ST_PLAY
  beq playing
  lda pressed+1
  bit #>J_START
  beq main_loop
  lda state
  cmp #ST_PAUSE
  beq @resume
  jsr new_game
@resume:
  lda #ST_PLAY
  sta state
  lda #MUS_THEME
  jsr sound
  jsr draw_all
  bra main_loop

; playing: one frame of the match (pause, controls, gravity, drawing)
playing:
  lda pressed+1
  bit #>J_START
  beq :+
  lda #ST_PAUSE
  sta state
  lda #MUS_SILENCE
  jsr sound
  jsr draw_all
  jmp main_loop
: jsr controls
  lda state
  cmp #ST_PLAY
  bne :+
  jsr gravity_step
: jsr draw_all
  jmp main_loop

; ---------------- rules ----------------
; new_game: builds the walled board, resets counters and deals the first piece
new_game:
  ldx #0
@wall:
  txa
  and #15
  cmp #3
  bcc @solid
  cmp #13
  bcs @solid
  cpx #(2*16)
  bcc @solid
  cpx #(FLOOR_ROW*16)
  bcs @solid
  lda #0
  bra @put
@solid:
  lda #8
@put:
  sta board,x
  inx
  cpx #448
  bne @wall
  ldx #0
: stz score,x
  inx
  cpx #4
  bne :-
  ldx #0
  stx lines
  stx linebcd
  stz tens
  lda #1
  sta level
  sta lvlbcd
  stz lvlbcd+1
  lda #$FF
  sta held
  stz qlen
  jsr fill_queue
  jmp next_piece

; random: next pseudo-random value in seed
random:                    ; 16-bit LFSR
  a16
  lda seed
  asl
  bcc :+
  eor #$002D
: sta seed
  a8
  rts

; fill_queue: adds shuffled bags of seven pieces until the queue holds at least 7
fill_queue:
  lda qlen
  cmp #7
  bcc :+
  rts
: ldx #0
: txa
  sta bag,x
  inx
  cpx #7
  bne :-
  lda #6                   ; shuffle: i = 6..1
  sta cnt
@shuffle:
  ldy #8
: jsr random
  dey
  bne :-
  lda cnt
  inc a
  sta tmp
  lda seed+1
@mod:
  cmp tmp
  bcc @swap
  sbc tmp
  bra @mod
@swap:
  a16
  and #$00FF
  tax
  a8
  lda cnt
  a16
  and #$00FF
  tay
  a8
  lda bag,x
  pha
  lda bag,y
  sta bag,x
  pla
  sta bag,y
  dec cnt
  bne @shuffle
  ldy #0
: lda qlen
  a16
  and #$00FF
  tax
  a8
  lda bag,y
  sta queue,x
  inc qlen
  iny
  cpy #7
  bne :-
  bra fill_queue

; next_piece: moves the queue forward and allows holding again
next_piece:                ; takes the first piece of the queue
  lda queue
  sta ptype
  ldx #0
: lda queue+1,x
  sta queue,x
  inx
  cpx #15
  bne :-
  dec qlen
  jsr fill_queue
  lda #1
  sta canhold
; spawn_piece: places the current piece at the top; game over if blocked
spawn_piece:
  lda ptype
  a16
  and #$00FF
  asl
  tax
  lda spawn,x
  sta ppos
  sta npos
  a8
  stz prot
  stz nrot
  stz fall
  stz locktm
  stz resets
  jsr row_of
  sta lowest
  jsr fits
  bcc :+
  jmp game_over
: rts

; row_of: board row of the current piece
row_of:                    ; A = row of ppos
  a16
  lda ppos
  lsr
  lsr
  lsr
  lsr
  a8
  rts

; X = index into "shapes" for ptype and the rotation in A
; shape_index: locates the cell offsets of a piece rotation
shape_index:
  a16
  and #$00FF
  asl
  asl
  asl
  sta tmp
  lda ptype
  and #$00FF
  asl
  asl
  asl
  asl
  asl
  clc
  adc tmp
  tax
  a8
  rts

; carry = 0 if the piece fits at npos with rotation nrot
; fits: tests the requested position against the board
fits:
  lda nrot
  jsr shape_index
  lda #4
  sta cnt2
@l:
  a16
  lda shapes,x
  clc
  adc npos
  tay
  a8
  lda board,y
  bne @no
  inx
  inx
  dec cnt2
  bne @l
  clc
  rts
@no:
  sec
  rts

; grounded: tests the position one row below
grounded:                  ; carry = 1 if the piece cannot fall
  a16
  lda ppos
  clc
  adc #16
  sta npos
  a8
  lda prot
  sta nrot
  jmp fits

; moves to npos/nrot when possible (carry = 0)
; try_place: applies the move and manages the lock delay (up to 15 resets)
try_place:
  jsr fits
  bcc :+
  rts
: a16
  lda npos
  pha
  a8
  lda nrot
  pha
  jsr grounded
  lda #0
  rol                      ; was grounded?
  sta tmp2
  pla
  sta prot
  a16
  pla
  sta ppos
  a8
  jsr row_of
  cmp lowest
  bcc @same
  beq @same
  sta lowest
  stz resets
  stz locktm
  clc
  rts
@same:
  lda tmp2
  beq :+
  lda resets
  cmp #15
  bcs :+
  inc resets
  stz locktm
: clc
  rts

; shift: moves the piece one column
shift:                     ; A = -1 or +1
  a16
  and #$00FF
  cmp #$0080
  bcc :+
  ora #$FF00
: clc
  adc ppos
  sta npos
  a8
  lda prot
  sta nrot
  jsr try_place
  bcs :+
  sfx SFX_MOVE
: rts

; rotate: rotates the piece, trying each wall kick
rotate:                    ; A = 1 (clockwise) or 3
  clc
  adc prot
  and #3
  sta base
  ldx #0
@kick:
  phx
  a16
  lda kicks,x
  clc
  adc ppos
  sta npos
  a8
  lda base
  sta nrot
  jsr try_place
  plx
  bcc @done
  inx
  inx
  cpx #18
  bne @kick
  rts
@done:
  sfx SFX_ROTATE
  rts

; soft_drop: moves down one row and adds 1 point
soft_drop:
  jsr grounded
  bcs :+
  a16
  lda npos
  sta ppos
  a8
  stz fall
  ldx #$0001
  jsr add_score
: rts

; ghost: moves down until blocked to find the landing position
ghost:                     ; gpos = where the piece would land
  a16
  lda ppos
  sta npos
  a8
  lda prot
  sta nrot
: a16
  lda npos
  sta gpos
  clc
  adc #16
  sta npos
  a8
  jsr fits
  bcc :-
  rts

; hard_drop: drops the piece, adds 1 point per row and locks it
hard_drop:
  jsr ghost
  a16
  lda gpos
  sec
  sbc ppos
  lsr
  lsr
  lsr
  lsr
  sta tmp2                 ; rows dropped
  lda gpos
  sta ppos
  ldx tmp2
  a8
  cpx #0
  beq @lock
: phx
  ldx #$0001
  jsr add_score
  plx
  dex
  bne :-
@lock:
  sfx SFX_DROP
  lda #1
  jmp lock_piece

; do_hold: stores or swaps the held piece, once per piece
do_hold:
  lda canhold
  bne :+
  rts
: sfx SFX_HOLD
  lda held
  cmp #$FF
  bne @swap
  lda ptype
  sta held
  jsr next_piece
  stz canhold
  rts
@swap:
  pha
  lda ptype
  sta held
  pla
  sta ptype
  stz canhold
  jmp spawn_piece

; lock_piece: writes the piece to the board, clears lines, scores and levels up
lock_piece:                ; A = 1 after a hard drop (keeps its sound)
  sta dirty
  lda prot
  jsr shape_index
  lda #4
  sta cnt2
  stz cnt                  ; cells in the visible area
@l:
  a16
  lda shapes,x
  clc
  adc ppos
  tay
  a8
  lda ptype
  inc a
  sta board,y
  cpy #(FIRST_ROW*16)
  bcc :+
  inc cnt
: inx
  inx
  dec cnt2
  bne @l
  jsr clear_lines
  lda cleared
  bne @score
  lda cnt
  bne :+
  jmp game_over
: lda dirty
  bne :+
  sfx SFX_LOCK
: jmp next_piece
@score:
  lda level
  sta cnt2
@mul:
  lda cleared
  a16
  and #$00FF
  asl
  tax
  lda points-2,x
  tax
  a8
  jsr add_score
  dec cnt2
  bne @mul
  stz tmp2                 ; level up?
  lda cleared
  sta cnt2
@count:
  a16
  inc lines
  sed
  lda linebcd
  clc
  adc #1
  sta linebcd
  cld
  a8
  inc tens
  lda tens
  cmp #10
  bne :+
  stz tens
  inc tmp2
  inc level
  a16
  sed
  lda lvlbcd
  clc
  adc #1
  sta lvlbcd
  cld
  a8
: dec cnt2
  bne @count
  lda tmp2
  beq :+
  sfx SFX_LEVEL
  jmp next_piece
: lda cleared
  cmp #4
  bne :+
  sfx SFX_QUAD
  jmp next_piece
: sfx SFX_CLEAR
  jmp next_piece

; points: score for 1 to 4 cleared lines
points: .word $0100, $0300, $0500, $0800   ; BCD

; clear_lines: removes full rows and counts them in 'cleared'
clear_lines:
  stz cleared
  ldx #((FLOOR_ROW-1)*16)  ; start of the row being checked
@row:
  a16
  txa
  clc
  adc #3
  tay
  a8
  lda #10
  sta cnt2
: lda board,y
  beq @next
  iny
  dec cnt2
  bne :-
  inc cleared              ; full: move everything above down one row
  phx
@move:
  lda #10
  sta cnt2
  a16
  txa
  clc
  adc #3
  tay
  a8
: lda board-16,y
  sta board,y
  iny
  dec cnt2
  bne :-
  a16
  txa
  sec
  sbc #16
  tax
  a8
  cpx #(3*16)
  bcs @move
  ldy #(2*16+3)
  lda #10
  sta cnt2
  lda #0
: sta board,y
  iny
  dec cnt2
  bne :-
  plx
  bra @row                 ; check the same row again
@next:
  a16
  txa
  sec
  sbc #16
  tax
  a8
  cpx #(2*16)
  bcs @row
  rts

; add_score: adds BCD points and updates the best score
add_score:                 ; X = BCD points
  stx tmp
  a16
  sed
  lda score
  clc
  adc tmp
  sta score
  lda score+2
  adc #0
  sta score+2
  cld
  ; new best?
  lda score+2
  cmp best+2
  bcc @no
  bne @yes
  lda score
  cmp best
  bcc @no
@yes:
  lda score
  sta best
  lda score+2
  sta best+2
@no:
  a8
  rts

; game_over: switches state and plays the closing effect
game_over:
  lda #ST_OVER
  sta state
  lda #MUS_SILENCE
  jsr sound
  sfx SFX_OVER
  rts

; controls: handles drop, hold, rotation, movement with auto-repeat and soft drop
controls:
  lda pressed+1
  bit #>J_UP
  beq :+
  jmp hard_drop
: lda pressed
  bit #J_HOLD
  beq :+
  jsr do_hold
  lda state
  cmp #ST_PLAY
  beq :+
  rts
: lda pressed
  bit #J_A
  beq :+
  lda #1
  jsr rotate
: lda pressed+1
  bit #>(J_B|J_Y)
  beq :+
  lda #3
  jsr rotate
: lda pressed+1
  bit #>J_LEFT
  beq :+
  lda #10
  sta das
  lda #$FF
  jsr shift
  bra @down
: bit #>J_RIGHT
  beq @held
  lda #10
  sta das
  lda #1
  jsr shift
  bra @down
@held:
  lda joy+1
  bit #>(J_LEFT|J_RIGHT)
  beq @down
  dec das
  bne @down
  lda #3
  sta das
  lda joy+1
  bit #>J_LEFT
  beq :+
  lda #$FF
  jsr shift
  bra @down
: lda #1
  jsr shift
@down:
  lda joy+1
  bit #>J_DOWN
  bne :+
  stz softtm
  rts
: lda softtm
  beq :+
  dec softtm
  rts
: lda #2
  sta softtm
  jmp soft_drop

; gravity_step: applies the lock delay or lets the piece fall at the level speed
gravity_step:
  jsr grounded
  bcc @falling
  inc locktm
  lda locktm
  cmp #30
  bcc :+
  lda #0
  jmp lock_piece
: rts
@falling:
  lda level
  cmp #21
  bcc :+
  lda #20
: a16
  and #$00FF
  tax
  a8
  inc fall
  lda fall
  cmp gravity-1,x
  bcc :+
  stz fall
  a16
  lda ppos
  clc
  adc #16
  sta npos
  a8
  lda prot
  sta nrot
  jsr try_place
: rts

; ---------------- drawing ----------------
; board column 3 / row 4 is drawn at screen column 11 / row 4
; draw_all: rebuilds the whole screen buffer (labels, board, numbers, pieces, messages)
draw_all:
  ldx #0
  lda #0
: sta screen,x
  inx
  cpx #2048
  bne :-
  text 1, 11, t_logo
  text 3, 2, t_hold
  text 10, 2, t_score
  text 13, 2, t_best
  text 16, 2, t_level
  text 19, 2, t_lines
  text 3, 23, t_next
  text 17, 22, t_c1
  text 19, 22, t_c2
  text 21, 22, t_c3
  text 23, 22, t_c4
  text 25, 22, t_c5
  ; walls
  ldx #(4*64+10*2)
  ldy #20
  a16
: lda #(4|TXT)
  sta screen,x
  sta screen+22,x
  txa
  clc
  adc #64
  tax
  dey
  bne :-
  a8
  ; playfield
  ldx #(FIRST_ROW*16+3)
  ldy #(4*64+11*2)
  lda #20
  sta cnt
@row:
  lda #10
  sta cnt2
@col:
  lda board,x
  jsr cell_word
  phx
  tyx
  a16
  lda cell
  sta screen,x
  a8
  plx
  inx
  iny
  iny
  dec cnt2
  bne @col
  a16
  txa
  clc
  adc #6
  tax
  tya
  clc
  adc #44
  tay
  a8
  dec cnt
  bne @row
  ; numbers
  ldy #(11*64+2*2)
  ldx #score
  jsr print_bcd32
  ldy #(14*64+2*2)
  ldx #best
  jsr print_bcd32
  ldy #(17*64+2*2)
  ldx lvlbcd
  jsr print_bcd16
  ldy #(20*64+2*2)
  ldx linebcd
  jsr print_bcd16
  lda state
  cmp #ST_TITLE
  bne :+
  text 11, 11, t_logo
  text 14, 11, t_press
  rts
: cmp #ST_OVER
  bne *+5
  jmp @over
  ; ghost and piece
  jsr ghost
  lda ptype
  a16
  and #$00FF
  xba
  asl
  asl                      ; palette bits
  sta tmp2
  ora #(2|$2000)
  sta cell
  a8
  lda prot
  ldy gpos
  jsr draw_piece
  a16
  lda tmp2
  ora #(1|$2000)
  sta cell
  a8
  lda prot
  ldy ppos
  jsr draw_piece
  ; held piece
  lda held
  cmp #$FF
  beq :+
  ldy #(5*64+2*2)
  jsr preview
: ldx #0
  ldy #(5*64+24*2)
@next:
  lda queue,x
  phx
  phy
  jsr preview
  ply
  plx
  a16
  tya
  clc
  adc #(3*64)
  tay
  a8
  inx
  cpx #3
  bne @next
  lda state
  cmp #ST_PAUSE
  bne :+
  text 11, 11, t_blank
  text 12, 13, t_paused
  text 13, 11, t_blank
  text 14, 11, t_resume
: rts
@over:
  text 11, 11, t_blank
  text 12, 11, t_over
  text 13, 11, t_blank
  text 14, 11, t_press
  rts

; cell_word: converts a board value into a screen tile
cell_word:                 ; A = board value -> cell
  cmp #0
  bne :+
  a16
  lda #(3|TXT)
  sta cell
  a8
  rts
: dec a
  a16
  and #$00FF
  xba
  asl
  asl
  ora #(1|$2000)
  sta cell
  a8
  rts

; A = rotation, Y = board position, cell = tile word
; draw_piece: draws the visible cells of a piece into the screen buffer
draw_piece:
  sty base
  jsr shape_index
  lda #4
  sta cnt2
@l:
  a16
  lda shapes,x
  clc
  adc base
  cmp #(FIRST_ROW*16)
  bcc @skip
  pha                      ; screen offset = (row*32 + col + 8) * 2
  and #$00F0
  asl
  asl                      ; row * 64
  sta tmp
  pla
  and #$000F
  clc
  adc #8
  asl
  clc
  adc tmp
  tay
  lda cell
  phx
  tyx
  sta screen,x
  plx
@skip:
  inx
  inx
  a8
  dec cnt2
  bne @l
  rts

; A = piece type, Y = screen offset: small preview
; preview: draws a piece in the hold or next box
preview:
  sty base
  sta cnt                  ; type
  a16
  and #$00FF
  xba
  asl
  asl
  ora #(1|$2000)
  sta cell
  lda cnt
  and #$00FF
  asl
  asl
  asl
  asl
  asl
  tax
  a8
  lda #4
  sta cnt2
@l:
  a16
  lda shapes,x             ; dy*16+dx
  pha
  and #$00F0
  asl
  asl
  sta tmp
  pla
  and #$000F
  asl
  clc
  adc tmp
  adc base
  tay
  lda cell
  phx
  tyx
  sta screen,x
  plx
  inx
  inx
  a8
  dec cnt2
  bne @l
  rts

; print: writes a zero-terminated text
print:                     ; X = text, Y = screen offset
  stx src
@l:
  lda (src)
  beq @end
  tyx
  sta screen,x
  lda #>TXT
  sta screen+1,x
  iny
  iny
  ldx src
  inx
  stx src
  bra @l
@end:
  rts

; digit: writes one digit
digit:                     ; A = 0..9 at offset Y
  clc
  adc #CH_0
  tyx
  sta screen,x
  lda #>TXT
  sta screen+1,x
  iny
  iny
  rts

; two_digits: writes the two digits of a BCD byte
two_digits:                ; A = BCD byte
  pha
  lsr
  lsr
  lsr
  lsr
  jsr digit
  pla
  and #15
  jmp digit

; print_bcd32: writes an 8-digit number
print_bcd32:               ; X = address of a 4-byte BCD number
  stx base
  lda #4
  sta cnt2
: ldx base
  a16
  lda cnt2
  and #$00FF
  clc
  adc base
  dec a
  tax
  a8
  lda a:0,x
  jsr two_digits
  dec cnt2
  bne :-
  rts

; print_bcd16: writes a 4-digit number
print_bcd16:               ; X = BCD value
  stx base
  lda base+1
  jsr two_digits
  lda base
  jmp two_digits

; ---------------- system ----------------
; upload: copies the screen buffer to video memory by DMA
upload:
  lda #$80
  sta $2115
  ldx #0
  stx $2116
  ldx #$1801
  stx $4300
  ldx #screen
  stx $4302
  stz $4304
  ldx #2048
  stx $4305
  lda #1
  sta $420B
  rts

; nmi: vblank interrupt; uploads the screen if a new frame is ready
nmi:
  rep #$30
  pha
  phx
  phy
  sep #$20
  lda $4210
  lda ready
  beq :+
  jsr upload
  stz ready
: inc nmi_count
  rep #$30
  ply
  plx
  pla
irq:
  rti
.a8
.i16

; wait_frame: waits for the next frame and reads the controller
wait_frame:
  lda #1
  sta ready                ; the picture is complete: show it
  lda nmi_count
: wai
  cmp nmi_count
  beq :-
: lda $4212
  and #1
  bne :-
  a16
  lda joy
  sta joyold
  lda $4218
  sta joy
  lda joyold
  eor #$FFFF
  and joy
  sta pressed
  a8
  rts

; spc_boot: uploads the sound driver to the audio processor and starts it
spc_boot:
  a16
: lda $2140
  cmp #$BBAA
  bne :-
  lda #$0200
  sta $2142
  a8
  lda #1
  sta $2141
  lda #$CC
  sta $2140
: cmp $2140
  bne :-
  ldx #0
@send:
  lda spc,x
  sta $2141
  txa
  sta $2140
: cmp $2140
  bne :-
  inx
  cpx #SPC_SIZE
  bne @send
  ldy #$0200
  sty $2142
  stz $2141
  txa
  inc a
  bne :+
  inc a
: sta $2140
  sta sndseq
: cmp $2140
  bne :-
: lda $2140
  cmp #$A5
  bne :-
  rts

; sound: sends a sound command to the audio processor and waits for the reply (with timeout)
sound:                     ; A = effect or music; keeps X and Y
  phx
  sta $2141
  inc sndseq
  lda sndseq
  sta $2140
  ldx #0
: cmp $2140
  beq :+
  dex
  bne :-
: plx
  rts

; Game data, then the cartridge header and interrupt vectors
.segment "RODATA"
.include "data.inc"

.segment "HEADER"
  .byte "BLOCKFALL            "
  .byte $20, $00, $08, $00, $01, $00, $00
  .word $FFFF, $0000
  .word 0, 0, irq, irq, irq, nmi, 0, irq
  .word 0, 0, irq, 0, irq, irq, reset, irq
