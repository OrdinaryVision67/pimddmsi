--!strict
-- Code-driven animation for the imported dragon.
--
-- Bones mode (normal): the FBX is imported with its skeleton, so each MeshPart is skinned to Bones.
-- Every frame we write Bone.Transform from the clips in PetMotion.json (shared with the Blender
-- preview tools/blender/anim_preview.py, so what you see there is what plays in game).
-- Rigid mode (fallback, model imported without bones): head/jaw/wings/halo part groups are rotated
-- about the pivots in Rigs/<Model>.luau.
--
-- Rotations are authored in the creature's frame: X right, Y up, Z back (the Root part's axes).

local Assets = require(script.Parent.Assets)
local Motion = require(script.Parent.PetMotion) :: any

export type Pose = {
	Bones: { [string]: { number } }, -- Euler angles {x, y, z}, applied like CFrame.Angles
	Spin: { [string]: number }, -- radians per second added around Z (integrated per rig)
	Body: { number }, -- whole-creature offset, in creature heights
}

local Rig = {}
Rig.__index = Rig

export type Rig = typeof(setmetatable(
	{} :: {
		model: Model,
		root: BasePart,
		kind: string,
		h: number,
		bones: { [string]: Bone },
		rest: { [string]: CFrame },
		spin: { [string]: number },
		parts: { { part: BasePart, group: string, rest: CFrame } },
		pivots: { [string]: Vector3 },
	},
	Rig
))

local rigData: { [string]: any } = {}
local function dataFor(name: string): any
	if rigData[name] == nil then
		local folder = script.Parent:FindFirstChild("Rigs")
		local module = folder and folder:FindFirstChild(name)
		rigData[name] = if module then (require :: any)(module) else false
	end
	return rigData[name] or nil
end

-- Rigid fallback: which part group a bone drives.
local RIGID_GROUP = { Head = "Head", Jaw = "Jaw", WingArm_L = "WingL", WingArm_R = "WingR", Halo = "Halo" }

local function groupOf(name: string): string
	return string.match(name, "^(%a+)_") or "Body"
end

function Rig.new(model: Model, kind: string): Rig
	local self = setmetatable({}, Rig) :: any
	self.model = model
	self.kind = kind
	self.root = model.PrimaryPart
	self.spin = {}
	self:refresh()
	return self :: Rig
end

-- Re-captures rest data (call after ScaleTo).
function Rig.refresh(self: Rig)
	local root = self.root
	self.h = Assets.height(self.model)
	self.bones, self.rest, self.parts = {}, {}, {}
	for _, d in self.model:GetDescendants() do
		if d:IsA("Bone") then
			self.bones[d.Name] = d
			d.Transform = CFrame.identity
		end
	end
	for name, bone in self.bones do
		-- WorldCFrame is the un-animated rest pose; keep only its rotation relative to the Root.
		self.rest[name] = root.CFrame:ToObjectSpace(bone.WorldCFrame).Rotation
	end
	for _, d in self.model:GetDescendants() do
		if d:IsA("BasePart") and d ~= root then
			local n = d:GetAttribute("EclipsePart")
			table.insert(self.parts, { part = d, group = groupOf(if type(n) == "string" then n else d.Name), rest = root.CFrame:ToObjectSpace(d.CFrame) })
		end
	end
	self.pivots = {}
	local data = dataFor(self.kind)
	if data then
		for name, p in data.Pivots do
			-- creature frame (right, up, forward) -> Root space (X right, Y up, Z back)
			self.pivots[name] = Vector3.new(p[1] * self.h, p[2] * self.h, -p[3] * self.h)
		end
	end
end

function Rig.hasBones(self: Rig): boolean
	return next(self.bones) ~= nil
end

-- World position of a named pivot ("Eyes", "Core", "Head"...) at the current Root CFrame.
function Rig.point(self: Rig, name: string): Vector3
	return self.root.CFrame:PointToWorldSpace(self.pivots[name] or Vector3.zero)
end

---------------------------------------------------------------- clips
local function evalAxis(spec: any, i: number, axis: string, t: number): number
	local v = if spec.Bias then spec.Bias[i] else 0
	local terms = spec[axis]
	if terms then
		for _, term in terms do
			v += term[1] * math.sin(term[2] * t + term[3])
		end
	end
	return v
end

function Rig.sample(clip: string, t: number): Pose
	local c = Motion[clip]
	local pose: Pose = { Bones = {}, Spin = {}, Body = { 0, 0, 0 } }
	for name, spec in c.Bones do
		pose.Bones[name] = { evalAxis(spec, 1, "X", t), evalAxis(spec, 2, "Y", t), evalAxis(spec, 3, "Z", t) }
		if spec.Spin then
			pose.Spin[name] = spec.Spin
		end
	end
	if c.Body then
		pose.Body = { evalAxis(c.Body, 1, "X", t), evalAxis(c.Body, 2, "Y", t), evalAxis(c.Body, 3, "Z", t) }
	end
	return pose
end

function Rig.blend(a: Pose, b: Pose, k: number): Pose
	local out: Pose = { Bones = {}, Spin = {}, Body = { 0, 0, 0 } }
	local zero = { 0, 0, 0 }
	for name, va in a.Bones do
		local vb = b.Bones[name] or zero
		out.Bones[name] = { va[1] + (vb[1] - va[1]) * k, va[2] + (vb[2] - va[2]) * k, va[3] + (vb[3] - va[3]) * k }
	end
	for name, vb in b.Bones do
		if not out.Bones[name] then
			out.Bones[name] = { vb[1] * k, vb[2] * k, vb[3] * k }
		end
	end
	for name, ra in a.Spin do
		out.Spin[name] = ra + ((b.Spin[name] or ra) - ra) * k
	end
	for i = 1, 3 do
		out.Body[i] = a.Body[i] + (b.Body[i] - a.Body[i]) * k
	end
	return out
end

---------------------------------------------------------------- apply
local function angles(pose: Pose, spin: { [string]: number }, name: string): CFrame?
	local a = pose.Bones[name]
	local s = spin[name]
	if not a and not s then
		return nil
	end
	local x, y, z = 0, 0, 0
	if a then
		x, y, z = a[1], a[2], a[3]
	end
	return CFrame.Angles(x, y, z + (s or 0))
end

-- Poses the creature. `at` = Root CFrame (creature position/facing); `dt` advances spinning parts.
function Rig.apply(self: Rig, pose: Pose, at: CFrame?, dt: number?)
	for name, rate in pose.Spin do
		self.spin[name] = ((self.spin[name] or 0) + rate * (dt or 0)) % (math.pi * 2)
	end
	local base = (at or self.root.CFrame) * CFrame.new(Vector3.new(pose.Body[1], pose.Body[2], pose.Body[3]) * self.h)

	if self:hasBones() then
		if at then
			self.model:PivotTo(base)
		end
		for name, bone in self.bones do
			local r = angles(pose, self.spin, name)
			local rest = self.rest[name]
			bone.Transform = if r then rest:Inverse() * r * rest else CFrame.identity
		end
		return
	end

	-- rigid fallback
	self.root.CFrame = base
	local P = self.pivots
	local function about(group: string, bone: string): CFrame
		local r = angles(pose, self.spin, bone)
		if not r then
			return CFrame.identity
		end
		local p = P[group] or Vector3.zero
		return CFrame.new(p) * r * CFrame.new(-p)
	end
	local head = about("Head", "Head")
	local groups = {
		Head = head,
		Jaw = head * about("Jaw", "Jaw"),
		WingL = about("WingL", "WingArm_L"),
		WingR = about("WingR", "WingArm_R"),
		Halo = about("Halo", "Halo"),
	}
	for _, e in self.parts do
		e.part.CFrame = base * (groups[e.group] or CFrame.identity) * e.rest
	end
end

Rig.RIGID_GROUP = RIGID_GROUP
return Rig
