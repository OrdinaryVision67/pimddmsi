--!strict
-- Builds pet/egg Models from the Blender-exported mesh modules in ./Meshes using EditableMesh.
-- Client-only: EditableMesh content does not replicate, so each client builds its own copy once
-- and clones the cached template.

local AssetService = game:GetService("AssetService")

local Config = require(script.Parent.Config)
local decodeBase64 = require(script.Parent.Base64)
local Meshes = script.Parent:WaitForChild("Meshes")

type PartDef = {
	Name: string,
	Material: string,
	Center: { number },
	Size: { number },
	VertexCount: number,
	TriangleCount: number,
	Data: string,
}

local MeshBuilder = {}

local function fillMesh(em: EditableMesh, def: PartDef, data: buffer, batch: boolean)
	local nv, nt = def.VertexCount, def.TriangleCount
	local positions: { Vector3 } = table.create(nv)
	local normals: { Vector3 } = table.create(nv)
	for i = 0, nv - 1 do
		local o = i * 16
		positions[i + 1] =
			Vector3.new(buffer.readf32(data, o), buffer.readf32(data, o + 4), buffer.readf32(data, o + 8))
		local nrm = Vector3.new(buffer.readi8(data, o + 12), buffer.readi8(data, o + 13), buffer.readi8(data, o + 14))
		normals[i + 1] = if nrm.Magnitude > 0 then nrm.Unit else Vector3.yAxis
	end
	local base = nv * 16

	if batch then
		local vIds = em:BatchAdd(Enum.MeshAttribute.Vertex, positions)
		local nIds = em:BatchAdd(Enum.MeshAttribute.Normal, normals)
		local faces = table.create(nt)
		local faceNormals = table.create(nt)
		for t = 0, nt - 1 do
			local o = base + t * 6
			local a, b, c = buffer.readu16(data, o) + 1, buffer.readu16(data, o + 2) + 1, buffer.readu16(data, o + 4) + 1
			faces[t + 1] = { vIds[a], vIds[b], vIds[c] }
			faceNormals[t + 1] = { nIds[a], nIds[b], nIds[c] }
		end
		local fIds = em:BatchAdd(Enum.MeshAttribute.Face, faces)
		em:BatchSetFaceAttributes(fIds, faceNormals)
	else
		local vIds, nIds = table.create(nv), table.create(nv)
		for i = 1, nv do
			vIds[i] = em:AddVertex(positions[i])
			nIds[i] = em:AddNormal(normals[i])
		end
		for t = 0, nt - 1 do
			local o = base + t * 6
			local a, b, c = buffer.readu16(data, o) + 1, buffer.readu16(data, o + 2) + 1, buffer.readu16(data, o + 4) + 1
			local fid = em:AddTriangle(vIds[a], vIds[b], vIds[c])
			em:SetFaceNormals(fid, { nIds[a], nIds[b], nIds[c] })
		end
	end
end

local batchSupported = true

local function buildMeshPart(def: PartDef): MeshPart
	local data = decodeBase64(def.Data)
	local em = AssetService:CreateEditableMesh()
	local ok = false
	if batchSupported then
		ok = pcall(fillMesh, em, def, data, true)
		if not ok then
			batchSupported = false
			em:Destroy()
			em = AssetService:CreateEditableMesh()
		end
	end
	if not ok then
		fillMesh(em, def, data, false)
	end

	local options = { CollisionFidelity = Enum.CollisionFidelity.Box, RenderFidelity = Enum.RenderFidelity.Precise }
	local part = AssetService:CreateMeshPartAsync(Content.fromObject(em), options)
	-- Freeze into opaque content so the client's small EditableMesh budget is released.
	local frozen, result, content = pcall(function()
		return AssetService:CreateDataModelContentAsync(Content.fromObject(em))
	end)
	if frozen and result == Enum.CreateContentResult.Success then
		local opaquePart = AssetService:CreateMeshPartAsync(content, options)
		part:Destroy()
		part = opaquePart
		em:Destroy()
	end
	part.Size = Vector3.new(table.unpack(def.Size))
	return part
end

local function styleBasePart(part: BasePart, materialName: string)
	local style = Config.Materials[materialName] or Config.Materials.Obsidian
	part.Color = style.Color
	part.Material = style.Material
	part.Reflectance = style.Reflectance
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = style.Material ~= Enum.Material.Neon
end

-- Last resort when EditableMesh is unavailable: ellipsoids so the system still runs.
local function buildFallbackPart(def: PartDef): BasePart
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Ball
	part.Size = Vector3.new(table.unpack(def.Size))
	return part
end

local cache: { [string]: Model } = {}
local building: { [string]: boolean } = {}
local warned = false

local function build(meshName: string): Model
	local defs = require(Meshes:WaitForChild(meshName)) :: { PartDef }
	local model = Instance.new("Model")
	model.Name = meshName

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one * 0.2
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.CFrame = CFrame.identity
	root.Parent = model
	model.PrimaryPart = root

	for _, def in defs do
		local ok, partOrErr = pcall(buildMeshPart, def)
		local part: BasePart
		if ok then
			part = partOrErr :: MeshPart
		else
			if not warned then
				warned = true
				warn(
					"[EclipseEgg] EditableMesh failed, using placeholder shapes. Enable Game Settings > Security > "
						.. "'Allow Mesh / Image APIs'. Error: "
						.. tostring(partOrErr)
				)
			end
			part = buildFallbackPart(def)
		end
		part.Name = def.Name
		styleBasePart(part, def.Material)
		local center = Vector3.new(table.unpack(def.Center))
		part.CFrame = CFrame.new(center)
		-- Rest offset at scale 1, used to spin halo pieces around their own centre.
		part:SetAttribute("RestOffset", center)
		part.Parent = model
	end
	return model
end

-- Yields the first time a mesh is requested; later calls return the cached template immediately.
-- Clone the result; never parent or modify the template itself.
function MeshBuilder.getTemplate(meshName: string): Model
	while building[meshName] do
		task.wait()
	end
	local cached = cache[meshName]
	if cached then
		return cached
	end
	building[meshName] = true
	local ok, result = pcall(build, meshName)
	building[meshName] = nil
	if not ok then
		error(result)
	end
	cache[meshName] = result
	return result
end

-- Spins halo parts (HaloRing/HaloDisc) around their centre in the model's local XY plane.
function MeshBuilder.spinHalo(model: Model, angle: number)
	local root = model.PrimaryPart
	if not root then
		return
	end
	local scale = model:GetScale()
	for _, name in { "HaloRing", "HaloDisc" } do
		local part = model:FindFirstChild(name) :: BasePart?
		local offset = part and part:GetAttribute("RestOffset")
		if part and typeof(offset) == "Vector3" then
			local dir = if name == "HaloRing" then 1 else -0.5
			part.CFrame = root.CFrame * CFrame.new(offset * scale) * CFrame.Angles(0, 0, angle * dir)
		end
	end
end

return MeshBuilder
