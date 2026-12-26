; Proportional one-byte English text for SLPS_024.15.
;
; Strings may mix two-byte Shift-JIS with ASCII. An ASCII byte c is turned into code 0x85xx (see tools/font.py), whose
; glyph is in the dialogue font and whose advance is in the width table below. Everything else draws as before.
; The new code sits inside the old balloon measuring routine, which it replaces.
;
; Bytes 0xA0..0xDF stand for the pieces of text in dict.bin (chosen by tools/font.py), which keeps the English inside
; the game's fixed script buffers.
;
; tools/build.py runs this with armips from build/, which holds slps.in, widths.bin, dict.bin and signs.bin.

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
FILLER          equ 0xA5        ; codes 85A5.. are blanks of 0, 1, 2... pixels, used to line up the word sheet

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
    beq     v0,v1,@@latin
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
@@latin:
    srl     v0,a0,8
    sltiu   v0,v0,FILLER
    bnez    v0,@@plain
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

; ---- names typed by the player: 12 codes for a ramen, 8 for the shop, two bytes each
POP             equ 0x15A29C    ; script natives take their arguments from the VM in a0
PUSH            equ 0x15A2B8
STRCPY          equ 0x178CC4
CLEARIMAGE      equ 0x17A674
LOADIMAGE       equ 0x17A79C
SHOP_NAME       equ 0x1E1268
PAD             equ 0x4081      ; the entry screens fill empty places with full-width spaces
SHOP_X          equ 192
RAMEN_X         equ 168

; VM native 0x9C: character i of a string. Full-width letters on the entry sheets come back as the narrow ones, and
; reading a name works out where the cursor goes.
.org 0x16A174
read_code:
    addiu   sp,sp,-0x20
    sw      ra,0x1C(sp)
    sw      s0,0x18(sp)
    sw      s1,0x14(sp)
    jal     POP
    move    s0,a0
    move    s1,v0
    jal     POP
    move    a0,s0
    move    t6,v0
    sll     v0,s1,1
    addu    v0,v0,t6
    lhu     a1,0(v0)
    jal     narrow
    move    t7,s1
    move    s1,a1
    srl     v0,t6,17            ; names lie in 0x1E0000..0x1FFFFF, the sheets in the heap (0x80000000 and up)
    li      v1,0x1E0000 >> 17
    bne     v0,v1,@@push
    nop
    jal     place_cursor
    nop
@@push:
    move    a0,s0
    jal     PUSH
    move    a1,s1
    li      v0,0
    lw      ra,0x1C(sp)
    lw      s0,0x18(sp)
    lw      s1,0x14(sp)
    jr      ra
    addiu   sp,sp,0x20

; VM native 0x9D: write count codes from an array of words into a name.
.org 0x16A1FC
write_name:
    addiu   sp,sp,-0x20
    sw      ra,0x1C(sp)
    sw      s0,0x18(sp)
    sw      s1,0x14(sp)
    sw      s2,0x10(sp)
    jal     POP
    move    s0,a0
    move    s1,v0
    jal     POP
    move    a0,s0
    move    s2,v0
    jal     POP
    move    a0,s0
    j       write_name_2
    move    t6,v0
.if org() > 0x16A2D0
    .error "write_name is too long"
.endif

; ---- "1,234 bowls" for the list of saves; replaces "00man0000 bowls". a0 = destination (18 bytes), a1 = number
.org 0x1767F4
    addiu   sp,sp,-0x18
    li      t6,10
    move    t5,a1
    addiu   t0,sp,0x16
    sb      r0,0(t0)
    li      t3,0
@@digit:
    divu    r0,a1,t6
    li      t1,3
    bne     t3,t1,@@no_comma
    nop
    li      t3,0
    li      t1,','
    addiu   t0,t0,-1
    sb      t1,0(t0)
@@no_comma:
    mfhi    t1
    mflo    a1
    addiu   t1,t1,'0'
    addiu   t0,t0,-1
    sb      t1,0(t0)
    bnez    a1,@@digit
    addiu   t3,t3,1
    li      t2,bowls
@@copy:
    lbu     t1,0(t0)
    addiu   t0,t0,1
    beqz    t1,@@word
    nop
    sb      t1,0(a0)
    b       @@copy
    addiu   a0,a0,1
@@word:
    lbu     t1,0(t2)
    addiu   t2,t2,1
    sb      t1,0(a0)
    bnez    t1,@@word
    addiu   a0,a0,1
    li      t1,1
    bne     t5,t1,@@done
    nop
    sb      r0,-2(a0)           ; "1 bowl"
@@done:
    jr      ra
    addiu   sp,sp,0x18
bowls:
    .ascii " bowls", 0
    .align 4

write_name_2:                   ; s1 = count, s2 = array, t6 = name
    move    t0,s1               ; places up to the last typed character
@@last:
    blez    t0,@@found
    addiu   t0,t0,-1
    sll     v0,t0,2
    addu    v0,v0,s2
    lw      v0,0(v0)
    li      t1,PAD
    beq     v0,t1,@@last
    nop
    beqz    v0,@@last
    nop
@@found:
    move    t5,t0
    li      t7,0
@@write:
    beq     t7,s1,@@done
    sll     v0,t7,2
    addu    v0,v0,s2
    lhu     a1,0(v0)
    li      t1,PAD
    bne     a1,t1,@@store
    slt     v0,t7,t5
    beqz    v0,@@store
    nop
    li      a1,CODE_SPACE       ; a gap inside a name is an ordinary space
@@store:
    sll     v0,t7,1
    addu    v0,v0,t6
    jal     place_cursor
    sh      a1,0(v0)
    b       @@write
    addiu   t7,t7,1
@@done:
    li      v0,0
    lw      ra,0x1C(sp)
    lw      s0,0x18(sp)
    lw      s1,0x14(sp)
    lw      s2,0x10(sp)
    jr      ra
    addiu   sp,sp,0x20

; t6 = name, t7 = place, a1 = its code: sets the cursor position of the next place. Uses v0, v1, t0, t1, t2.
; The table has room for 12 places. Game code follows it, so any other place is left alone.
place_cursor:
    sltiu   v0,t7,12
    beqz    v0,@@skip
    move    t2,ra
    li      t1,cursor
    li      v0,SHOP_NAME
    bne     t6,v0,@@next
    li      v0,RAMEN_X
    li      v0,SHOP_X
@@next:
    bnez    t7,@@advance
    nop
    sw      v0,0(t1)
@@advance:
    sll     v0,t7,3
    addu    t1,t1,v0
    andi    t0,a1,0xFF
    li      v0,0x85
    bne     t0,v0,@@set
    li      v0,12
    jal     advance_of
    nop
@@set:
    lw      v1,0(t1)
    nop
    addu    v1,v1,v0
    sw      v1,8(t1)
@@skip:
    jr      t2
    nop

; a1 = code -> a1 = the narrow letter for a full-width one, or the same code. Uses v0, v1, t0, t1.
narrow:
    andi    t0,a1,0xFF
    srl     t1,a1,8
    li      v0,0x82
    bne     t0,v0,@@symbol
    sltiu   v0,t1,0x4F
    bnez    v0,@@done
    sltiu   v0,t1,0x9B
    beqz    v0,@@done
    addiu   t1,t1,1             ; digits, capitals and small letters all sit one code apart
    b       @@latin
    nop
@@symbol:
    li      v0,0x81
    bne     t0,v0,@@done
    nop
    li      v1,symbols
@@search:
    lbu     v0,0(v1)
    nop
    beqz    v0,@@done
    nop
    bne     v0,t1,@@search
    addiu   v1,v1,2
    lbu     t1,-1(v1)
@@latin:
    nop
    sll     t1,t1,8
    ori     a1,t1,0x85
@@done:
    jr      ra
    nop
symbols:
    .incbin "signs.bin", 95
    .align 4
.if org() > 0x176B30
    .error "the name code does not fit in the old bowl counter"
.endif
.org 0x176B30                   ; CURSOR in tools/entry.py
cursor:                         ; x, y of each place; the entry screens' own tables point here (tools/entry.py)
    .word RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34
    .word RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34, RAMEN_X,34

; ---- big shop sign: letters take their own width (a multiple of 4 pixels), centred on the 24-pixel places
SIGN_X          equ 970         ; the sign's texture, 48 halfwords wide
SIGN_ROWS       equ 23

; VM native 0xF0: glyph number of character i of the shop's name, -1 at its end
.org 0x177368
sign_glyph:
    addiu   sp,sp,-0x28
    sw      ra,0x24(sp)
    sw      s0,0x20(sp)
    sw      s1,0x1C(sp)
    sw      s2,0x18(sp)
    jal     POP
    move    s0,a0
    move    s1,v0
    jal     POP
    move    a0,s0
    bnez    s1,@@one
    move    s2,v0
    li      t0,0                ; the whole name: width and places
    li      t1,0
    move    t2,s2
@@sum:
    lhu     a1,0(t2)
    addiu   t2,t2,2
    beqz    a1,@@total
    slti    v0,t1,8
    beqz    v0,@@total
    nop
    jal     sign_advance
    addiu   t1,t1,1
    b       @@sum
    addu    t0,t0,v0
@@total:
    sll     v0,t1,1
    addu    v0,v0,t1
    sll     v0,v0,3
    subu    v0,v0,t0
    srl     v0,v0,3
    sll     v0,v0,2             ; half of what is left over, in steps of 4 pixels
    lui     t3,hi(sign_pen)
    sw      v0,lo(sign_pen)(t3)
    li      a0,sign_area
    li      a1,0
    li      a2,0
    jal     CLEARIMAGE
    li      a3,0
    lui     t3,hi(sign_width)
    sw      r0,lo(sign_width)(t3)
@@one:
    sll     v0,s1,1
    addu    v0,v0,s2
    lhu     a1,0(v0)
    nop
    beqz    a1,@@push
    li      v1,-1
    jal     sign_advance
    nop
    lui     t3,hi(sign_pen)
    lw      t0,lo(sign_pen)(t3)
    lui     t4,hi(sign_width)
    lw      t1,lo(sign_width)(t4)
    sw      v0,lo(sign_width)(t4)
    addu    t0,t0,t1
    sw      t0,lo(sign_pen)(t3)
    andi    t0,a1,0xFF
    srl     t1,a1,8
    sltiu   v0,t0,0xE0
    bnez    v0,@@row
    addiu   t0,t0,-0x81
    addiu   t0,t0,-0x40
@@row:
    li      v0,188
    mult    t0,v0
    mflo    v1
    addu    v1,v1,t1
    sltiu   v0,t1,0x7F
    bnez    v0,@@push
    addiu   v1,v1,-0x40
    addiu   v1,v1,-1
@@push:
    move    a0,s0
    jal     PUSH
    move    a1,v1
    li      v0,0
    lw      ra,0x24(sp)
    lw      s0,0x20(sp)
    lw      s1,0x1C(sp)
    lw      s2,0x18(sp)
    jr      ra
    addiu   sp,sp,0x28

; a1 = code -> v0 = width on the sign. Uses t3.
sign_advance:
    andi    t3,a1,0xFF
    li      v0,0x85
    bne     t3,v0,@@wide
    srl     t3,a1,8
    sltiu   v0,t3,0x7F
    bnez    v0,@@index
    addiu   t3,t3,-0x40
    addiu   t3,t3,-1
@@index:
    li      v0,sign_widths
    addu    v0,v0,t3
    lbu     v0,0(v0)
    jr      ra
    nop
@@wide:
    jr      ra
    li      v0,24
.if org() > 0x177534
    .error "sign_glyph is too long"
.endif

; VM native 0xF1: put that glyph into the sign
.org 0x177534
sign_put:
    addiu   sp,sp,-0x28
    sw      ra,0x24(sp)
    sw      s0,0x20(sp)
    sw      s1,0x1C(sp)
    jal     POP
    move    s0,a0
    move    s1,v0
    li      t1,12*SIGN_ROWS
@@swap:                         ; the file has the left pixel in the high half
    lbu     t0,0(v0)
    addiu   t1,t1,-1
    srl     t2,t0,4
    sll     t0,t0,4
    or      t0,t0,t2
    sb      t0,0(v0)
    bnez    t1,@@swap
    addiu   v0,v0,1
    jal     POP
    move    a0,s0
    sh      v0,0x12(sp)
    jal     POP
    move    a0,s0
    lui     t0,hi(sign_pen)
    lw      t0,lo(sign_pen)(t0)
    lui     t1,hi(sign_width)
    lw      t1,lo(sign_width)(t1)
    srl     t0,t0,2
    addiu   t0,t0,SIGN_X
    sh      t0,0x10(sp)
    srl     t1,t1,2
    sh      t1,0x14(sp)
    li      t0,SIGN_ROWS
    sh      t0,0x16(sp)
    addiu   a0,sp,0x10
    jal     LOADIMAGE
    move    a1,s1
    li      v0,0
    lw      ra,0x24(sp)
    lw      s0,0x20(sp)
    lw      s1,0x1C(sp)
    jr      ra
    addiu   sp,sp,0x28
sign_area:
    .halfword SIGN_X,488,48,SIGN_ROWS
sign_pen:
    .word 0
sign_width:
    .word 0
sign_widths:
    .incbin "signs.bin", 0, 95
    .align 4
.if org() > 0x17765C
    .error "sign_put is too long"
.endif

; ---- texts in the EXE
.org 0x15EDE0
    lui     a1,hi(default_shop)
    addiu   a1,a1,lo(default_shop)
.org 0x176B9C
default_shop:
    .incbin "names.bin", 0, 18
.org 0x19E094
    .incbin "names.bin", 18, 26
.org 0x150508
    .incbin "names.bin", 44

; ---- "Japan's best" sequence: brush titles (tools/gfx.py) and the counter, "000,000 bowls" instead of "00man0000 bowls"
.org 0x19E3C8
    .incbin "titles.bin"
.org 0x16BC10                   ; three digits from the right at x 99, 87, 75, the comma, then three from x 57
    slti    v1,v0,3
.org 0x16BCB0
    addiu   v0,v0,0x2BA8        ; place of the fourth digit
.org 0x16BCC8
    slti    v1,v0,3
.org 0x16BCFC
    li      a0,57
.org 0x16BD64
    lui     v0,69
.org 0x171B58                   ; where the comma and "bowls" are in their picture, and the width of "bowls"
    lui     a0,0x1F
    li      v1,0x30
    sb      v1,0x26FE(a0)
    li      v1,0xF0
    sb      v1,0x26FF(a0)
    sb      v1,0x2723(a0)
    li      v1,0x3C
    sb      v1,0x2722(a0)
    li      v1,31
    sh      v1,0x271C(a0)
    nop
    nop
.if org() != 0x171B88
    .error "the counter pictures must keep their length"
.endif

.close
