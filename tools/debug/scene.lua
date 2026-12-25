-- PCSX-Redux script for testing: New Game opens the scene you name. Nothing on the disc changes.
--   SCENE=n   scene number 0-497, see python -X utf8 tools/debug/scenes.py
--   CRITIC=n  critic visit 0-4
--   KITCHEN=1 start in the kitchen instead of the first night in town
--   STALL=1   open the stall for customers (the street behind it is not loaded, so that part is noise)
--   CREDITS=1 start with the staff roll
-- The town script starts scenes from entries in event_prog: {14, scene, area, time} or {15, critic}. Every type 14
-- entry is redirected, so the scene comes back if the run goes on long enough to reach another event.
local mem = require("ffi").cast("uint32_t*", PCSX.getMemPtr())
local function at(a) return mem[bit.rshift(bit.band(a, 0x1FFFFC), 2)] end
local function put(a, v) mem[bit.rshift(bit.band(a, 0x1FFFFC), 2)] = v end

local MAIN_PROGRAMS, CHARUMERAMAIN, EVENT_PROG, WORDS = 85, 6, 49, 2885

-- a program of the loaded main script: a container whose pointers are already absolute
local function program(index)
  for a = 0x10000, 0x150000, 4 do
    if at(a) == 0x041A5052 and at(a + 4) == MAIN_PROGRAMS then
      local p = bit.band(at(a + 12 + index * 4), 0x1FFFFF)
      if p > a and at(p) == 0x041A4C50 and bit.band(at(p + 36), 0x1FFFFF) > p then return p end
    end
  end
end

local done = false
L.on_frame(function(n)
  if done or n % 30 ~= 0 then return end
  local p = program(EVENT_PROG)
  if not p then return end
  done = true
  if KITCHEN then
    local test = program(CHARUMERAMAIN) + 0x284  -- "if this is a new game": never true now
    if at(test) == 0x84001C01 then put(test, 0x84001C09) L.log("kitchen first") else L.log("KITCHEN: wrong code") end
    return
  end
  if CREDITS then
    local new_game, next_part = program(CHARUMERAMAIN) + 0x284, program(CHARUMERAMAIN) + 0x2A0
    if at(new_game) == 0x84001C01 and at(next_part) == 0x05FFE40B then
      put(new_game, 0x84001C09) put(next_part, 0x0402E40B) L.log("credits first")  -- part 2 is the staff roll
    else L.log("CREDITS: wrong code") end
    return
  end
  local t = at(p + 36)
  local count = 0
  for i = 1000, WORDS - 4 do
    local area, time = at(t + i * 4 + 8), at(t + i * 4 + 12)
    if at(t + i * 4) == 14 and at(t + i * 4 + 4) < 498 and (area == 0xFFFFFFFF or area < 32)
       and (time == 0xFFFFFFFF or time < 16) then
      put(t + i * 4, CRITIC and 15 or STALL and 4 or 14)
      put(t + i * 4 + 4, CRITIC or STALL and 0 or SCENE)
      count = count + 1
    end
  end
  L.log(string.format("event table %08x: %d entries redirected, frame %d", t, count, n))
end)
