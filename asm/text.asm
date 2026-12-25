; Proportional one-byte English text for SLPS_024.15.
;
; Strings may mix two-byte Shift-JIS with ASCII. An ASCII byte c is turned into code 0x85xx (see tools/font.py), whose
; glyph is in the dialogue font and whose advance is in the width table below. Everything else draws as before.
; The new code sits inside the old balloon measuring routine, which it replaces.
;
; Bytes 0xA0..0xDF stand for the pieces of text in dict.bin (chosen by tools/font.py), which keeps the English inside
; the game's fixed script buffers.
;
; tools/build.py runs this with armips from build/, which holds slps.in, widths.bin and dict.bin.

.psx
.open "slps.in", "slps.out", 0x14F800

PUTCHAR         equ 0x1580A0
KINSOKU         equ 0x1581FC
CODE_NEWLINE    equ 0x0A0D      ; codes are little-endian halfwords: first byte in the low half
CODE_OPTION     equ 0x3F40      ; "@?"
CODE_SPACE      equ 0x4085
CHOICES         equ 0x1E2850    ; word count, then the y offset of each choice
BOX_WIDTH       equ 0xE4
BOX_HEIGHT      equ 0x50
CHOICE_INDENT   equ 24

; ---- glyph entries reserved for each of the four text objects (originally 96, 96, 128, 160)
.org 0x1BCCA0
    .halfword 192, 192, 256, 192

; ---- putchar: spaces, kinsoku and advance
.org 0x158100
    j       put_start
    nop

.org 0x158140                   ; v1 = x; the advance decides whether the glyph still fits
    jal     put_advance
    nop

.org 0x1581CC
    j       put_done
    nop
    nop
    nop
    nop

; ---- print_string loop
.org 0x15829C
    jal     print_one
    move    a1,s0
    nop
.org 0x1582C4
    nop                         ; print_one has already moved s1

; ---- balloon typing loop (VM native 0x99)
.org 0x16A004
    lw      a0,0x10(fp)
    jal     next_code
    nop
    sh      v0,0x1C(fp)
    sw      a0,0x10(fp)
.org 0x16A10C
    addiu   v0,v1,0

; ---- balloon measuring (VM native 0x98), now in pixels
; 0x14(fp) string, 0x24(fp) text object; leaves the width in 0x28(fp) and the height in 0x2C(fp)
.org 0x16985C
measure:
    lw      a2,0x24(fp)
    lw      a0,0x14(fp)
    li      t1,0                ; width of the current line
    li      t2,0                ; choices so far
    lhu     t3,0x10(a2)         ; widest line
    li      t4,1                ; rows
@@loop:
    lbu     v0,0(a0)
    nop
    beqz    v0,@@end
    nop
    jal     next_code
    nop
    move    t7,v0
    li      t5,CODE_NEWLINE
    beq     v0,t5,@@newline
    li      t5,CODE_OPTION
    beq     v0,t5,@@newline
    nop
    jal     advance_of
    move    a1,v0
    b       @@loop
    addu    t1,t1,v0
@@newline:
    jal     close_line
    nop
    addiu   t4,t4,1
    li      t5,CODE_OPTION
    bne     t7,t5,@@loop
    li      t1,0
    sltiu   t5,t2,3
    beqz    t5,@@loop
    nop
    addiu   t2,t2,1
    lhu     t5,0x12(a2)
    nop
    mult    t4,t5
    mflo    t5
    sll     t6,t2,2
    lui     t7,hi(CHOICES)
    addu    t7,t7,t6
    b       @@loop
    sw      t5,lo(CHOICES)(t7)
@@end:
    lui     t7,hi(CHOICES)
    jal     close_line
    sw      t2,lo(CHOICES)(t7)
    sltiu   t5,t3,BOX_WIDTH+1
    bnez    t5,@@width_ok
    nop
    li      t3,BOX_WIDTH
@@width_ok:
    lhu     t6,0x12(a2)
    li      t5,BOX_HEIGHT
    divu    r0,t5,t6
    mflo    t5
    sltu    t7,t5,t4
    beqz    t7,@@height_ok
    nop
    move    t4,t5
@@height_ok:
    mult    t4,t6
    mflo    t4
    sw      t3,0x28(fp)
    j       0x169D80
    sw      t4,0x2C(fp)

; End of a line: widen the box and add the rows the line wraps onto.
close_line:
    blez    t1,@@done
    nop
    beqz    t2,@@plain
    nop
    addiu   t1,t1,CHOICE_INDENT
@@plain:
    slt     t5,t3,t1
    beqz    t5,@@rows
    nop
    move    t3,t1
@@rows:
    addiu   t5,t1,-1
    li      t6,BOX_WIDTH
    divu    r0,t5,t6
    mflo    t5
    addu    t4,t4,t5
@@done:
    jr      ra
    nop

; a0 = string (any alignment, not at its end) -> v0 = code, a0 = next character. Uses v1, t0.
; A piece is read by pointing a0 into the dictionary. Its last letter has bit 7 set; after it the string goes on at
; dict_return.
next_code:
    li      t0,pieces
    subu    t0,a0,t0
    sltiu   t0,t0,pieces_end-pieces
    lbu     v0,0(a0)
    beqz    t0,@@string
    addiu   a0,a0,1
@@piece:
    andi    t0,v0,0x80
    beqz    t0,@@ascii
    andi    v0,v0,0x7F
    lui     t0,hi(dict_return)
    b       @@ascii
    lw      a0,lo(dict_return)(t0)
@@string:
    addiu   t0,v0,-0xA0
    sltiu   t0,t0,0x40
    beqz    t0,@@single
    lui     t0,hi(dict_return)
    sw      a0,lo(dict_return)(t0)
    lui     t0,hi(piece_offsets-0xA0)
    addu    t0,t0,v0
    lbu     v0,lo(piece_offsets-0xA0)(t0)
    li      a0,pieces
    addu    a0,a0,v0
    lbu     v0,0(a0)
    b       @@piece
    addiu   a0,a0,1
@@single:
    lbu     v1,0(a0)
    sltiu   t0,v0,0x80
    beqz    t0,@@pair
    li      t0,0x0D
    beq     v0,t0,@@pair
    li      t0,0x40
    bne     v0,t0,@@ascii
    li      t0,0x3F
    beq     v1,t0,@@pair
    nop
@@ascii:
    addiu   v0,v0,0x20          ; 0x20..0x7E -> second byte 0x40..0x9F, never 0x7F
    sltiu   t0,v0,0x7F
    bnez    t0,@@low
    nop
    addiu   v0,v0,1
@@low:
    sll     v0,v0,8
    jr      ra
    ori     v0,v0,0x85
@@pair:
    addiu   a0,a0,1
    sll     v1,v1,8
    jr      ra
    or      v0,v0,v1

; a1 = code, a2 = text object -> v0 = advance in pixels. Uses t0; keeps v1.
advance_of:
    andi    t0,a1,0xFF
    li      v0,0x85
    bne     t0,v0,@@fixed
    srl     t0,a1,8
    sltiu   v0,t0,0x7F
    bnez    v0,@@index
    addiu   t0,t0,-0x40
    addiu   t0,t0,-1
@@index:
    lui     v0,hi(widths)
    addu    v0,v0,t0
    lbu     v0,lo(widths)(v0)
    jr      ra
    nop
@@fixed:
    lhu     v0,0x10(a2)
    jr      ra
    nop

; The rest runs inside putchar: s0 = text object, s1 = glyph entry, s2 = code; ra is already saved there.
put_advance:
    andi    a1,s2,0xFFFF
    j       advance_of
    move    a2,s0

put_start:                      ; a0 = code
    li      v0,CODE_SPACE
    beq     a0,v0,@@space       ; a space moves the pen and uses no glyph entry
    andi    v0,a0,0xFF
    li      v1,0x85
    beq     v0,v1,@@plain
    lhu     v0,0x1A(s0)
    nop
    andi    v0,v0,1
    beqz    v0,@@plain
    nop
    jal     KINSOKU
    nop
    beqz    v0,@@plain
    nop
    j       0x158124
    nop
@@plain:
    j       0x15813C
    nop
@@space:
    jal     put_advance
    nop
    lhu     v1,0x14(s0)
    nop
    addu    v1,v1,v0
    sh      v1,0x14(s0)
    j       0x1581E0
    li      v0,0

put_done:
    jal     put_advance
    nop
    lhu     v1,0x14(s0)
    nop
    addu    v1,v1,v0
    sh      v1,0x14(s0)
    j       0x1581E0
    li      v0,1

; From print_string: a0 = text object, s1 = string, a1 = glyph entry.
print_one:
    move    t9,ra
    move    t8,a0
    jal     next_code
    move    a0,s1
    move    s1,a0
    move    a2,v0
    move    a0,t8
    j       PUTCHAR
    move    ra,t9

widths:
    .incbin "widths.bin"
piece_offsets:                  ; 64 bytes, for 0xA0..0xDF
    .incbin "dict.bin", 0, 64
pieces:
    .incbin "dict.bin", 64
pieces_end:
    .align 4
dict_return:
    .word   0
.if org() > 0x169D80
    .error "the new text code does not fit in the old measuring routine"
.endif

.close
