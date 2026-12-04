--!strict
-- Base64 -> buffer decoder (Roblox has no built-in for strings). Pure Luau; unit-tested by tools/tests.

local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local LUT: { [number]: number } = {}
for i = 1, #B64 do
	LUT[string.byte(B64, i)] = i - 1
end
LUT[string.byte("=")] = 0

return function(s: string): buffer
	local n = #s
	local pad = 0
	if string.sub(s, -2) == "==" then
		pad = 2
	elseif string.sub(s, -1) == "=" then
		pad = 1
	end
	local size = n // 4 * 3 - pad
	local out = buffer.create(size)
	local o = 0
	for i = 1, n, 4 do
		local a, b, c, d = string.byte(s, i, i + 3)
		local v = LUT[a] * 262144 + LUT[b] * 4096 + LUT[c] * 64 + LUT[d]
		buffer.writeu8(out, o, v // 65536)
		if o + 1 < size then
			buffer.writeu8(out, o + 1, (v // 256) % 256)
		end
		if o + 2 < size then
			buffer.writeu8(out, o + 2, v % 256)
		end
		o += 3
	end
	return out
end
