--!strict
-- Finds the imported Blender models, normalises them and styles their parts.
--
-- Import assets/models/EclipseRequiemDragon.fbx and EclipseEgg.fbx with File > Import 3D.
-- The server moves them from Workspace into ReplicatedStorage.EclipseEggAssets automatically
-- (you can also put them there yourself). Each template is normalised so that:
--   * PrimaryPart "Root" sits at the bottom-centre, LookVector = the creature's front
--   * Assets.setHeight(model, studs) sizes it by total height
-- Part names come from Blender ("<Group>_<Part>"); styling is by keyword (see Config.PartStyles).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(script.Parent.Config)

local Assets = {}

export type Template = Model

local FOLDER_NAME = "EclipseEggAssets"

-- The server owns the folder; clients only wait for it (a client-made folder would hide the real one).
local function folder(timeout: number?): Folder?
	local f = ReplicatedStorage:FindFirstChild(FOLDER_NAME)
	if not f and RunService:IsServer() then
		f = Instance.new("Folder")
		f.Name = FOLDER_NAME
		f.Parent = ReplicatedStorage
	elseif not f then
		f = ReplicatedStorage:WaitForChild(FOLDER_NAME, timeout or 10)
	end
	return f :: Folder?
end
Assets.folder = folder

-- The Importer may append suffixes or nest glTF primitives; match by the Blender name prefix.
local function partName(part: BasePart, model: Model): string
	local name = part.Name
	local parent = part.Parent
	while (name == "" or string.find(name, "^Mesh") or string.find(name, "^Primitive")) and parent and parent ~= model do
		name = parent.Name
		parent = parent.Parent
	end
	return name
end
Assets.partName = partName

function Assets.findPart(model: Model, prefix: string): BasePart?
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and string.sub(partName(d, model), 1, #prefix) == prefix then
			return d
		end
	end
	return nil
end

local function styleFor(name: string)
	for _, rule in Config.PartStyles do
		for _, key in rule.Keys do
			if string.find(name, key, 1, true) then
				return rule
			end
		end
	end
	return Config.PartStyles[#Config.PartStyles]
end

local function stylePart(part: BasePart, name: string)
	local rule = styleFor(name)
	local sa = part:FindFirstChildOfClass("SurfaceAppearance")
	-- The Importer puts a baked colour map either in a SurfaceAppearance or in MeshPart.TextureID.
	local hasTexture = sa ~= nil or (part:IsA("MeshPart") and part.TextureID ~= "")
	if rule.Textured and hasTexture then
		part.Color = Color3.new(1, 1, 1)
	else
		if sa then
			sa:Destroy()
		end
		if part:IsA("MeshPart") then
			part.TextureID = ""
		end
		part.Color = rule.Color
		part.Material = rule.Material
	end
	part.Reflectance = rule.Reflectance or 0
	part.CastShadow = rule.Material ~= Enum.Material.Neon
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.Massless = true
	part:SetAttribute("EclipsePart", name)
	part:SetAttribute("EclipseGlow", rule.Glow == true)
end

local function horizontal(v: Vector3): Vector3
	-- Imported meshes are axis-aligned, so snap to the dominant axis (the curled tail skews part centres).
	if math.abs(v.X) > math.abs(v.Z) then
		return Vector3.new(math.sign(v.X), 0, 0)
	elseif math.abs(v.Z) > 1e-4 then
		return Vector3.new(0, 0, math.sign(v.Z))
	end
	return Vector3.new(0, 0, -1)
end

-- Turns a raw imported Model into a clean template (in place). Idempotent.
local function normalise(raw: Model, frontFrom: string, frontTo: string): Model
	if raw:GetAttribute("EclipseNormalised") then
		return raw
	end
	for _, d in raw:GetDescendants() do
		if d:IsA("BasePart") then
			stylePart(d, partName(d, raw))
		elseif d:IsA("Script") or d:IsA("LocalScript") or d:IsA("Animator") or d:IsA("AnimationController") then
			-- Bones are driven by Rig.luau; an Animator could overwrite Bone.Transform.
			d:Destroy()
		end
	end
	local forward = Vector3.new(0, 0, -1)
	local hips = raw:FindFirstChild("Hips", true)
	local headBone = raw:FindFirstChild("Head", true)
	if hips and hips:IsA("Bone") and headBone and headBone:IsA("Bone") then
		forward = horizontal(headBone.WorldPosition - hips.WorldPosition)
	else
		local a = Assets.findPart(raw, frontFrom)
		local b = Assets.findPart(raw, frontTo)
		if a and b then
			forward = horizontal(b.Position - a.Position)
		end
	end
	-- Bounds in the creature's own frame (matches tools/blender/eclipse_models.py frame_coords).
	-- GetBoundingBox follows the PrimaryPart's orientation when one is set, so clear it first.
	raw.PrimaryPart = nil
	local pivotPos = raw:GetBoundingBox().Position
	raw.WorldPivot = CFrame.lookAt(pivotPos, pivotPos + forward)
	local bbCF, bbSize = raw:GetBoundingBox()
	local bottom = bbCF * CFrame.new(0, -bbSize.Y / 2, 0)
	local root = raw:FindFirstChild("Root") :: BasePart?
	if not root then
		local r = Instance.new("Part")
		r.Name = "Root"
		r.Size = Vector3.one * 0.2
		r.Transparency = 1
		r.Anchored = true
		r.CanCollide = false
		r.CanQuery = false
		r.CanTouch = false
		r.Parent = raw
		root = r
	end
	assert(root)
	root.CFrame = CFrame.lookAt(bottom.Position, bottom.Position + forward)
	raw.PrimaryPart = root
	raw:PivotTo(CFrame.identity)
	raw:SetAttribute("EclipseNormalised", true)
	raw:SetAttribute("BaseHeight", bbSize.Y)
	raw:SetAttribute("BaseScale", raw:GetScale())
	return raw
end

local SPECS: { [string]: { From: string, To: string } } = {
	EclipseRequiemDragon = { From = "Body_Body", To = "Head_Skull" },
	EclipseEgg = { From = "Egg_Shell", To = "Egg_Emblem" },
}

-- Returns the normalised template (do not parent or edit it; Clone it). Waits up to `timeout`.
function Assets.get(name: string, timeout: number?): Model?
	local f = folder(timeout)
	if not f then
		return nil
	end
	local raw = f:FindFirstChild(name) :: Model?
	if not raw then
		raw = f:WaitForChild(name, timeout or 10) :: Model?
	end
	if not (raw and raw:IsA("Model")) then
		return nil
	end
	local spec = SPECS[name]
	return normalise(raw, spec and spec.From or "", spec and spec.To or "")
end

function Assets.setHeight(model: Model, studs: number)
	local base = model:GetAttribute("BaseHeight")
	local baseScale = model:GetAttribute("BaseScale")
	if type(base) == "number" and type(baseScale) == "number" and base > 0 then
		model:ScaleTo(baseScale * studs / base)
	end
end

function Assets.height(model: Model): number
	local base = model:GetAttribute("BaseHeight")
	local baseScale = model:GetAttribute("BaseScale")
	if type(base) == "number" and type(baseScale) == "number" and baseScale > 0 then
		return base * model:GetScale() / baseScale
	end
	return 1
end

-- Server only: move freshly imported models out of Workspace into the assets folder.
-- `scope` limits the search (e.g. to a newly added instance); defaults to the whole Workspace.
function Assets.collectImported(scope: Instance?)
	local f = folder() :: Folder
	local root: Instance = scope or workspace
	for name, spec in SPECS do
		if f:FindFirstChild(name) then
			continue
		end
		local found: Instance? = if root.Name == name then root else root:FindFirstChild(name, true)
		if not (found and found:IsA("Model")) then
			-- Renamed on import? Recognise the model by a part it must contain.
			found = nil
			for _, d in root:GetDescendants() do
				if d:IsA("BasePart") and string.sub(d.Name, 1, #spec.From) == spec.From then
					local model = d:FindFirstAncestorWhichIsA("Model")
					while model and model.Parent and model.Parent:IsA("Model") do
						model = model.Parent :: Model
					end
					found = model
					break
				end
			end
		end
		if found and found:IsA("Model") then
			found.Name = name
			found.Parent = f
			print(`[EclipseEgg] moved imported model "{name}" into ReplicatedStorage.EclipseEggAssets (copies are shown in game)`)
		end
	end
end

-- A crude stand-in so the flow still runs before the models are imported.
function Assets.placeholder(name: string): Model
	local m = Instance.new("Model")
	m.Name = name .. "_Placeholder"
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one * 0.2
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.Parent = m
	m.PrimaryPart = root
	local body = Instance.new("Part")
	body.Name = if name == "EclipseEgg" then "Egg_Shell" else "Body_Body"
	body.Shape = Enum.PartType.Ball
	body.Size = Vector3.new(2, 2.6, 2)
	body.CFrame = CFrame.new(0, 1.3, 0)
	body.Parent = m
	local glow = Instance.new("Part")
	glow.Name = if name == "EclipseEgg" then "Egg_Glow_Cracks" else "Head_Glow_Eyes"
	glow.Size = Vector3.new(0.9, 0.3, 0.2)
	glow.CFrame = CFrame.new(0, 1.9, -0.95)
	glow.Parent = m
	for _, p in m:GetChildren() do
		if p:IsA("BasePart") and p ~= root then
			stylePart(p, p.Name)
		end
	end
	m:SetAttribute("EclipseNormalised", true)
	m:SetAttribute("BaseHeight", 2.6)
	m:SetAttribute("BaseScale", 1)
	return m
end

return Assets
