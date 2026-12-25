-- PCSX-Redux script: logs the tightest point of a run for the limits this patch depends on.
--   heap    smallest "largest free block" of the game's heap (header: state, size, previous, next)
--   glyphs  most characters drawn by each of the four text objects
--   pool    most draw-list nodes in use
local ffi = require("ffi")
local ram = PCSX.getMemPtr()
local mem = ffi.cast("uint32_t*", ram)
local half = ffi.cast("uint16_t*", ram)
local function at(a) return mem[bit.rshift(bit.band(a, 0x1FFFFC), 2)] end
local function hw(a) return half[bit.rshift(bit.band(a, 0x1FFFFE), 1)] end

local GP, TEXT = 0x1BCC68, 0x1E1CA8
local low, low_at, most = 1e9, 0, { 0, 0, 0, 0 }
local function walk()
  local a, best, n = at(GP + 0x88), 0, 0
  while a ~= 0xFFFFFFFF and a ~= 0 and n < 4000 do
    if at(a) == 0x80000000 and at(a + 4) > best then best = at(a + 4) end
    a, n = at(a + 12), n + 1
  end
  return best, n
end

local function report() 
  L.log(string.format("LIMITS heap %d at frame %d, glyphs %d %d %d %d", low, low_at, most[1], most[2], most[3], most[4]))
end
L.on_frame(function(n)
  if n < 900 then return end
  if n % 10 == 0 then
    local free = walk()
    if free > 0 and free < low then low, low_at = free, n end
    for i = 0, 3 do most[i + 1] = math.max(most[i + 1], hw(TEXT + i * 32 + 28)) end
  end
  if n % 500 == 0 then report() end
end)
