--!nocheck
-- Offline check of the exported mesh data, run with the standalone Luau CLI:
--   luau tools/tests/mesh_data_test.luau
-- Verifies decode sizes, index bounds, bounding boxes and that triangle winding agrees with the
-- stored normals (CCW = front face in Roblox), i.e. the Blender->Roblox axis conversion is correct.


local decode = require("../../src/shared/Base64")
local failures = 0

local function check(cond, msg)
	if not cond then
		failures += 1
		print("FAIL: " .. msg)
	end
end

-- Known-answer test for the decoder, including both padding cases.
local kat = { ["TWFu"] = "Man", ["TWE="] = "Ma", ["TQ=="] = "M", ["aGVsbG8gd29ybGQ="] = "hello world" }
for input, expected in kat do
	check(buffer.tostring(decode(input)) == expected, "base64 " .. input)
end

for _, meshName in { "EclipseEgg", "EclipseRequiemDragon" } do
	local parts = require("../../src/shared/Meshes/" .. meshName)
	for _, def in parts do
		local data = decode(def.Data)
		local nv, nt = def.VertexCount, def.TriangleCount
		local label = meshName .. "." .. def.Name
		check(buffer.len(data) == nv * 16 + nt * 6, label .. " byte length")

		local px, py, pz, nx, ny, nz = {}, {}, {}, {}, {}, {}
		local half = { def.Size[1] / 2 + 1e-3, def.Size[2] / 2 + 1e-3, def.Size[3] / 2 + 1e-3 }
		local outOfBox = 0
		for i = 0, nv - 1 do
			local o = i * 16
			px[i], py[i], pz[i] = buffer.readf32(data, o), buffer.readf32(data, o + 4), buffer.readf32(data, o + 8)
			nx[i], ny[i], nz[i] = buffer.readi8(data, o + 12), buffer.readi8(data, o + 13), buffer.readi8(data, o + 14)
			if math.abs(px[i]) > half[1] or math.abs(py[i]) > half[2] or math.abs(pz[i]) > half[3] then
				outOfBox += 1
			end
		end
		check(outOfBox == 0, label .. " vertices outside Size: " .. outOfBox)

		local agree, disagree, badIndex = 0, 0, 0
		local base = nv * 16
		for t = 0, nt - 1 do
			local o = base + t * 6
			local a, b, c = buffer.readu16(data, o), buffer.readu16(data, o + 2), buffer.readu16(data, o + 4)
			if a >= nv or b >= nv or c >= nv then
				badIndex += 1
			else
				local ux, uy, uz = px[b] - px[a], py[b] - py[a], pz[b] - pz[a]
				local vx, vy, vz = px[c] - px[a], py[c] - py[a], pz[c] - pz[a]
				local gx, gy, gz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
				local sx, sy, sz = nx[a] + nx[b] + nx[c], ny[a] + ny[b] + ny[c], nz[a] + nz[b] + nz[c]
				local dot = gx * sx + gy * sy + gz * sz
				if dot > 0 then
					agree += 1
				elseif dot < 0 then
					disagree += 1
				end
			end
		end
		check(badIndex == 0, label .. " out-of-range indices: " .. badIndex)
		local ratio = agree / math.max(1, agree + disagree)
		check(ratio > 0.95, string.format("%s winding agrees with normals only %.1f%%", label, ratio * 100))
		print(string.format("%-34s v=%5d t=%5d winding-ok=%5.1f%%", label, nv, nt, ratio * 100))
	end
end

print(if failures == 0 then "ALL MESH CHECKS PASSED" else failures .. " FAILURE(S)")
if failures > 0 then
	error("mesh data test failed")
end
