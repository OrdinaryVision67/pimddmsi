--!strict
-- Code-driven posing for the imported dragon: rotates part groups (Head, Jaw, WingL, WingR, Halo)
-- about pivots exported from Blender (src/shared/Rigs/<Model>.luau). No Bones/Animations needed.

local Assets = require(script.Parent.Assets)

export type Pose = {
	Head: CFrame?,
	Jaw: CFrame?,
	WingL: CFrame?,
	WingR: CFrame?,
	Halo: number?, -- spin angle (radians) around the creature's forward axis
	Body: CFrame?, -- whole-creature offset (lunges, breathing) about the base
}

export type Rig = {
	model: Model,
	root: BasePart,
	h: number,
	parts: { { part: BasePart, group: string, rest: CFrame } },
	pivots: { [string]: Vector3 },
	pose: (self: Rig, pose: Pose, at: CFrame?) -> (),
	refresh: (self: Rig) -> (),
	point: (self: Rig, name: string) -> Vector3,
}

local Rig = {}
Rig.__index = Rig

local rigData: { [string]: any } = {}
local function dataFor(name: string): any
	if rigData[name] == nil then
		local module = script.Parent:FindFirstChild("Rigs") and script.Parent.Rigs:FindFirstChild(name)
		rigData[name] = if module then (require :: any)(module) else false
	end
	return rigData[name] or nil
end

local function groupOf(name: string): string
	local g = string.match(name, "^(%a+)_") or "Body"
	return g
end

-- `kind` is the template name (e.g. "EclipseRequiemDragon"); call after the model is scaled.
function Rig.new(model: Model, kind: string): Rig
	local self = setmetatable({}, Rig) :: any
	self.model = model
	self.kind = kind
	self.root = model.PrimaryPart
	self:refresh()
	return self :: Rig
end

-- Re-captures rest offsets and pivots (needed after ScaleTo).
function Rig:refresh()
	local root = self.root :: BasePart
	self.parts = {}
	for _, d in self.model:GetDescendants() do
		if d:IsA("BasePart") and d ~= root then
			local name = d:GetAttribute("EclipsePart")
			local group = groupOf(if type(name) == "string" then name else d.Name)
			table.insert(self.parts, { part = d, group = group, rest = root.CFrame:ToObjectSpace(d.CFrame) })
		end
	end
	local h = Assets.height(self.model)
	self.h = h
	self.pivots = {}
	local data = dataFor(self.kind)
	if data then
		for name, p in data.Pivots do
			-- creature frame (right, up, forward) -> Root object space (X right, Y up, -Z forward)
			self.pivots[name] = Vector3.new(p[1] * h, p[2] * h, -p[3] * h)
		end
	end
	-- Halo spins around its own centre; measure it from the geometry when present.
	for _, e in self.parts do
		if e.group == "Halo" and string.find(e.part.Name, "Ring", 1, true) then
			self.pivots.Halo = e.rest.Position
		end
	end
end

-- World position of a named pivot (e.g. "Eyes", "Core") at the current root CFrame.
function Rig:point(name: string): Vector3
	local p = self.pivots[name] or Vector3.zero
	return (self.root :: BasePart).CFrame:PointToWorldSpace(p)
end

local function about(pivot: Vector3?, cf: CFrame?): CFrame
	if not cf then
		return CFrame.identity
	end
	local p = pivot or Vector3.zero
	return CFrame.new(p) * cf * CFrame.new(-p)
end

-- Applies a pose. `at` moves the whole creature (Root CFrame) first.
function Rig:pose(pose: Pose, at: CFrame?)
	local root = self.root :: BasePart
	if at then
		root.CFrame = at
	end
	local body = pose.Body or CFrame.identity
	-- Body offsets are authored in creature heights so poses work at any size.
	local base = root.CFrame * CFrame.new(body.Position * self.h) * body.Rotation
	local P = self.pivots
	local head = about(P.Head, pose.Head)
	local groups = {
		Body = CFrame.identity,
		Head = head,
		Jaw = head * about(P.Jaw, pose.Jaw),
		WingL = about(P.WingL, pose.WingL),
		WingR = about(P.WingR, pose.WingR),
		Halo = about(P.Halo, if pose.Halo then CFrame.Angles(0, 0, pose.Halo) else nil),
	}
	for _, e in self.parts do
		e.part.CFrame = base * (groups[e.group] or CFrame.identity) * e.rest
	end
end

-- Convenience poses. `t` = time, `k` in 0..1 blends toward the roar.
function Rig.idle(t: number): Pose
	local flap = math.sin(t * 1.6) * 0.12
	return {
		Head = CFrame.Angles(math.sin(t * 1.1) * 0.04, math.sin(t * 0.7) * 0.06, 0),
		Jaw = CFrame.Angles(-0.05 - math.max(0, math.sin(t * 0.9)) * 0.06, 0, 0),
		WingL = CFrame.Angles(0, -flap * 0.5, -flap),
		WingR = CFrame.Angles(0, flap * 0.5, flap),
		Halo = t * 0.6,
		Body = CFrame.new(0, math.sin(t * 2) * 0.012, 0),
	}
end

function Rig.roar(t: number, k: number): Pose
	local shake = math.sin(t * 55) * 0.025 * k
	return {
		Head = CFrame.Angles(0.32 * k + shake, shake, shake * 0.5),
		Jaw = CFrame.Angles(-0.55 * k, 0, 0),
		WingL = CFrame.Angles(0, -0.25 * k, -0.42 * k),
		WingR = CFrame.Angles(0, 0.25 * k, 0.42 * k),
		Halo = t * 2.4,
		Body = CFrame.new(0, 0.01 * k, -0.04 * k) * CFrame.Angles(0.06 * k, 0, 0),
	}
end

function Rig.blend(a: Pose, b: Pose, k: number): Pose
	local out = {}
	for _, key in { "Head", "Jaw", "WingL", "WingR", "Body" } do
		local ca: CFrame = (a :: any)[key] or CFrame.identity
		local cb: CFrame = (b :: any)[key] or CFrame.identity
		;(out :: any)[key] = ca:Lerp(cb, k)
	end
	out.Halo = (a.Halo or 0) + ((b.Halo or 0) - (a.Halo or 0)) * k
	return out :: Pose
end

return Rig
