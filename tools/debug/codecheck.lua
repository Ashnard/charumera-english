-- PCSX-Redux script: reports any change to the program code after frame 900. "CODE ok" at the end means none.
-- Variables this patch keeps between its routines are left out. Set CHECK_EVERY (frames) to check more often.
local ffi = require("ffi")
local mem = ffi.cast("uint32_t*", PCSX.getMemPtr())
local FROM, TO = 0x158000, 0x193800
local OWN = { { 0x169CE0, 0x169CF0 }, { 0x176B30, 0x176B98 }, { 0x1775D8, 0x1775EC } }
local first, bad = nil, 0
local function own(a)
  for _, r in ipairs(OWN) do if a >= r[1] and a < r[2] then return true end end
  return false
end
L.on_frame(function(n)
  if n == (CHECK_FROM or 900) then
    first = ffi.new("uint32_t[?]", (TO - FROM) / 4)
    ffi.copy(first, mem + FROM / 4, TO - FROM)
  elseif first and n % (CHECK_EVERY or 30) == 0 then
    if bad < 20 then
      for i = 0, (TO - FROM) / 4 - 1 do
        local now = mem[FROM / 4 + i]
        if now ~= first[i] and not own(FROM + i * 4) then
          L.log(string.format("CODE changed at %x, frame %d: %08x -> %08x", FROM + i * 4, n, first[i], now))
          first[i], bad = now, bad + 1
        end
      end
    end
    L.log(bad == 0 and string.format("CODE ok at frame %d", n) or string.format("CODE bad: %d words", bad))
  end
end)
