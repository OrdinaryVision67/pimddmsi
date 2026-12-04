--!strict
-- The Requiem hatch (~15 s), built from the storyboard in assets/storyboard/storyboard.png.
--   1-2  In the world: the camera swoops onto the egg on its stand; it shakes harder with every
--        heartbeat while the odds climb to "1 IN ???????" (ECLIPSE LUCK!!!).
--   3    Hard cut to black; the lore types out.
--   4    The Eclipse Realm (private stage high above the map): crimson haze, ash, two eyes open.
--   5    The eclipse rises behind it: a black silhouette against the burning corona.
--   6    A gold outline traces the silhouette while energy is pulled in.
--   7-8  White flash -> full-colour reveal, god rays, shockwave, ROAR, then the title stack.
-- Beat times live in src/shared/HatchTimeline.json (shared with the soundtrack mix).

local ContentProvider = game:GetService("ContentProvider")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local StarterGui = game:GetService("StarterGui")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local Assets = require(Shared:WaitForChild("Assets"))
local Rig = require(Shared:WaitForChild("Rig"))
local T = require(Shared:WaitForChild("HatchTimeline")) :: any
local UiText = require(script.Parent:WaitForChild("UiText"))
local Diag = require(script.Parent:WaitForChild("Diag"))

local player = Players.LocalPlayer

local STAGE = CFrame.new(0, 2600, 0)
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local TEX_SPARK = "rbxasset://textures/particles/sparkles_main.dds"
local TEX_FIRE = "rbxasset://textures/particles/fire_main.dds"
local TEX_SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local RENDER_STEP = "EclipseHatch"

export type HatchResult = { Pet: string, Chance: number, Egg: string }
export type Stand = { base: CFrame, displayEgg: Model? }

---------------------------------------------------------------------------------------------- helpers
local function clamp01(x: number): number
	return math.clamp(x, 0, 1)
end
local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end
local function span(t: number, a: number, b: number): number
	return clamp01((t - a) / (b - a))
end
local function easeOut(x: number): number
	return 1 - (1 - x) ^ 3
end
local function easeInOut(x: number): number
	return if x < 0.5 then 4 * x ^ 3 else 1 - (-2 * x + 2) ^ 3 / 2
end
local function easeOutBack(x: number): number
	return 1 + 2.7 * (x - 1) ^ 3 + 1.7 * (x - 1) ^ 2
end

local function formatOdds(chance: number): string
	local n = 1 / math.max(chance, 1e-12)
	local function short(v: number, suffix: string): string
		local s = if v < 10 then string.format("%.1f", v) else tostring(math.floor(v + 0.5))
		return (string.gsub(s, "%.0$", "")) .. suffix
	end
	if n >= 1e9 then
		return "1 IN " .. short(n / 1e9, "B")
	elseif n >= 1e6 then
		return "1 IN " .. short(n / 1e6, "M")
	elseif n >= 1e3 then
		return "1 IN " .. short(n / 1e3, "K")
	end
	return "1 IN " .. tostring(math.floor(n + 0.5))
end

local function new(className: string, props: { [string]: any }): any
	local inst = Instance.new(className)
	local parent = props.Parent
	for k, v in props do
		if k ~= "Parent" then
			(inst :: any)[k] = v
		end
	end
	inst.Parent = parent
	return inst
end

local function fxPart(props: { [string]: any }): Part
	props.Anchored = true
	props.CanCollide = false
	props.CanQuery = false
	props.CanTouch = false
	props.CastShadow = false
	if props.Material == nil then
		props.Material = Enum.Material.Neon
	end
	if props.TopSurface == nil then
		props.TopSurface = Enum.SurfaceType.Smooth
		props.BottomSurface = Enum.SurfaceType.Smooth
	end
	return new("Part", props)
end

local function seq(...: number): NumberSequence
	local v = { ... }
	local keys = {}
	for i = 1, #v, 2 do
		table.insert(keys, NumberSequenceKeypoint.new(v[i], v[i + 1]))
	end
	return NumberSequence.new(keys)
end

local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
	props.Parent = parent
	props.Rate = props.Rate or 0
	props.LightEmission = props.LightEmission or 1
	return new("ParticleEmitter", props)
end

-- Glow parts of a styled model (eyes, cracks, core...), keyed by a name fragment.
local function glowParts(model: Model, fragment: string?): { BasePart }
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d:GetAttribute("EclipseGlow") then
			local n = d:GetAttribute("EclipsePart")
			if not fragment or (type(n) == "string" and string.find(n, fragment, 1, true)) then
				table.insert(out, d)
			end
		end
	end
	return out
end

local function setTransparency(parts: { BasePart }, t: number)
	for _, p in parts do
		p.Transparency = t
	end
end

-- Paints every non-glow part flat black (silhouette) and back. Parts stay in place: reparenting
-- skinned MeshParts away from their Bones would break the skinning.
type Saved = { part: BasePart, color: Color3, material: Enum.Material, texture: string?, sa: SurfaceAppearance? }
local function silhouette(model: Model): () -> ()
	local saved: { Saved } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d ~= model.PrimaryPart and not d:GetAttribute("EclipseGlow") then
			local s: Saved = { part = d, color = d.Color, material = d.Material }
			if d:IsA("MeshPart") then
				s.texture = d.TextureID
				d.TextureID = ""
			end
			local sa = d:FindFirstChildOfClass("SurfaceAppearance")
			if sa then
				s.sa = sa
				sa.Parent = nil
			end
			d.Color = Color3.new(0, 0, 0)
			d.Material = Enum.Material.SmoothPlastic
			table.insert(saved, s)
		end
	end
	return function()
		for _, s in saved do
			s.part.Color = s.color
			s.part.Material = s.material
			if s.texture and s.part:IsA("MeshPart") then
				s.part.TextureID = s.texture
			end
			if s.sa then
				s.sa.Parent = s.part
			end
		end
	end
end

---------------------------------------------------------------------------------------------- module
local HatchCinematic = {}
local playing = false

function HatchCinematic.isPlaying(): boolean
	return playing
end

-- Emergency restore if play() errors: camera, HUD, controls back to normal.
function HatchCinematic.reset()
	pcall(RunService.UnbindFromRenderStep, RunService, RENDER_STEP)
	local camera = Workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Custom
	camera.FieldOfView = 70
	for _, name in { "EclipseHatchCC", "EclipseHatchBloom", "EclipseHatchBlur" } do
		local inst = Lighting:FindFirstChild(name)
		if inst then
			inst:Destroy()
		end
	end
	for _, name in { "EclipseHatchStage", "EclipseHatchEgg" } do
		local inst = Workspace:FindFirstChild(name)
		if inst then
			inst:Destroy()
		end
	end
	local pg = player:FindFirstChild("PlayerGui")
	local gui = pg and pg:FindFirstChild("EclipseHatchGui")
	if gui then
		gui:Destroy()
	end
	pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.All, true)
	pcall(function()
		local pm = require(player:WaitForChild("PlayerScripts"):WaitForChild("PlayerModule") :: ModuleScript) :: any
		pm:GetControls():Enable()
	end)
	playing = false
end

function HatchCinematic.play(result: HatchResult, stand: Stand)
	if playing then
		return
	end
	playing = true

	local pet = Config.Pets[result.Pet]
	assert(pet, "unknown pet " .. tostring(result.Pet))
	local rarity = Config.Rarities[pet.Rarity] or Config.Rarities.Requiem
	local displayChance = result.Chance
	if RunService:IsStudio() and Config.Egg.StudioDisplayChance and result.Chance >= 0.5 then
		displayChance = Config.Egg.StudioDisplayChance
	end

	local eggTemplate = Assets.get(Config.Egg.Model, 5) or Assets.placeholder(Config.Egg.Model)
	local petTemplate = Assets.get(pet.Model, 5) or Assets.placeholder(pet.Model)
	local camera = Workspace.CurrentCamera

	local cleanup: { Instance } = {}
	local function own<X>(inst: X): X
		table.insert(cleanup, inst :: any)
		return inst
	end

	---------------------------------------------------------------- world: hatch egg on the stand
	local eggH = Config.Egg.StandHeight
	local egg = own(eggTemplate:Clone())
	egg.Name = "EclipseHatchEgg"
	Assets.setHeight(egg, eggH)
	egg:PivotTo(stand.base)
	egg.Parent = Workspace
	local eggGlow = glowParts(egg)
	local eggLightPart = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = stand.base * CFrame.new(0, eggH * 0.55, -eggH * 0.6), Parent = egg })
	local eggLight = new("PointLight", { Color = rarity.Glow, Range = 22, Brightness = 0, Parent = eggLightPart })
	local eggCore = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = stand.base * CFrame.new(0, eggH * 0.5, 0), Parent = egg })
	local eggSparks = emitter(eggCore, {
		Texture = TEX_SPARK,
		Color = ColorSequence.new(Color3.fromRGB(255, 235, 170), rarity.Glow),
		Size = seq(0, 0.5, 1, 0),
		Speed = NumberRange.new(8, 20),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(0.4, 0.9),
		Drag = 3,
		Acceleration = Vector3.new(0, -10, 0),
	})
	local displayParent = stand.displayEgg and stand.displayEgg.Parent
	if stand.displayEgg then
		stand.displayEgg.Parent = nil
	end

	---------------------------------------------------------------- stage: the Eclipse Realm
	local stage = own(new("Folder", { Name = "EclipseHatchStage", Parent = Workspace }))
	local petH = pet.HatchHeight
	local R = petH * 9
	for _, cf in
		{
			CFrame.new(0, 0, -R),
			CFrame.new(0, 0, R),
			CFrame.new(-R, 0, 0) * CFrame.Angles(0, math.rad(90), 0),
			CFrame.new(R, 0, 0) * CFrame.Angles(0, math.rad(90), 0),
			CFrame.new(0, -R * 0.15, 0) * CFrame.Angles(math.rad(90), 0, 0),
			CFrame.new(0, R, 0) * CFrame.Angles(math.rad(90), 0, 0),
		}
	do
		fxPart({ Size = Vector3.new(R * 2, R * 2, 2), CFrame = STAGE * cf, Color = Color3.fromRGB(6, 1, 3), Material = Enum.Material.SmoothPlastic, Parent = stage })
	end
	-- glossy obsidian floor right under the dragon
	fxPart({ Size = Vector3.new(petH * 10, 1, petH * 10), CFrame = STAGE * CFrame.new(0, -0.5, 0), Color = Color3.fromRGB(10, 6, 14), Material = Enum.Material.Glass, Reflectance = 0.25, Parent = stage })

	local dragon = petTemplate:Clone()
	Assets.setHeight(dragon, petH)
	dragon:PivotTo(STAGE)
	dragon.Parent = stage
	local rig = Rig.new(dragon, pet.Model)
	rig:apply(Rig.sample("Idle", 0), STAGE, 0)
	local restoreColours = silhouette(dragon)
	local eyes = glowParts(dragon, "Eyes")
	local eyeColours: { [BasePart]: Color3 } = {}
	for _, e in eyes do
		eyeColours[e] = e.Color
	end
	local otherGlow = {}
	for _, p in glowParts(dragon) do
		if not table.find(eyes, p) then
			table.insert(otherGlow, p)
		end
	end
	setTransparency(eyes, 1)
	setTransparency(otherGlow, 1)
	-- Outline only (no fill), so the glowing eyes stay visible on the black silhouette.
	local highlight = new("Highlight", {
		Adornee = dragon,
		DepthMode = Enum.HighlightDepthMode.Occluded,
		FillTransparency = 1,
		OutlineColor = rarity.Outline,
		OutlineTransparency = 1,
		Parent = dragon,
	})
	local eyesTarget = rig:point("Eyes")
	local forwardDir = STAGE.LookVector

	-- eclipse: black sun + burning corona + soft glow + god rays, behind the dragon
	local sunCF = STAGE * CFrame.new(0, petH * 0.62, petH * 2.4)
	local sunR = petH * 1.05
	local sun = fxPart({ Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.5, 0, 0), CFrame = sunCF * CFrame.Angles(0, math.rad(90), 0), Color = BLACK, Material = Enum.Material.SmoothPlastic, Parent = stage })
	local corona = fxPart({ Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.3, 0, 0), CFrame = sunCF * CFrame.new(0, 0, 0.4) * CFrame.Angles(0, math.rad(90), 0), Color = rarity.Glow, Parent = stage })
	local glowDisc = fxPart({ Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.2, 0, 0), CFrame = sunCF * CFrame.new(0, 0, 0.8) * CFrame.Angles(0, math.rad(90), 0), Color = Color3.fromRGB(255, 90, 20), Transparency = 0.6, Parent = stage })
	local rayHub = fxPart({ Size = Vector3.one * 0.2, Transparency = 1, CFrame = sunCF * CFrame.new(0, 0, 1), Parent = stage })
	local hub = new("Attachment", { Parent = rayHub })
	local rays: { Beam } = {}
	for i = 1, 22 do
		local a = i / 22 * math.pi * 2
		local tip = new("Attachment", { Position = Vector3.new(math.cos(a), math.sin(a), 0) * petH * 8, Parent = rayHub })
		table.insert(rays, new("Beam", {
			Attachment0 = hub,
			Attachment1 = tip,
			Width0 = petH * 0.15,
			Width1 = petH * (if i % 2 == 0 then 2.6 else 1.4),
			FaceCamera = true,
			LightEmission = 1,
			LightInfluence = 0,
			Color = ColorSequence.new(Color3.fromRGB(255, 225, 160), Color3.fromRGB(255, 120, 40)),
			Transparency = seq(0, 0.35, 1, 1),
			Brightness = 2,
			Segments = 1,
			Enabled = false,
			Parent = rayHub,
		}))
	end
	local rimPart = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = CFrame.lookAt((sunCF * CFrame.new(0, 0, -2)).Position, (STAGE * CFrame.new(0, petH * 0.5, 0)).Position), Parent = stage })
	local rimLight = new("SpotLight", { Color = rarity.Glow, Range = petH * 4, Angle = 70, Brightness = 0, Parent = rimPart })
	local keyPart = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = STAGE * CFrame.new(petH * 0.6, petH * 0.9, -petH * 1.4), Parent = stage })
	local keyLight = new("PointLight", { Color = Color3.fromRGB(255, 205, 150), Range = petH * 3.5, Brightness = 0, Parent = keyPart })

	-- particles
	local core = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = CFrame.new(rig:point("Core")), Parent = stage })
	local sparks = emitter(core, {
		Texture = TEX_SPARK,
		Color = ColorSequence.new(Color3.fromRGB(255, 235, 170), rarity.Glow),
		Size = seq(0, petH * 0.07, 1, 0),
		Speed = NumberRange.new(petH * 2, petH * 5),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(0.5, 1.3),
		Drag = 3,
		Acceleration = Vector3.new(0, -petH, 0),
	})
	local fire = emitter(core, {
		Texture = TEX_FIRE,
		Color = ColorSequence.new(Color3.fromRGB(255, 205, 100), Color3.fromRGB(200, 30, 10)),
		Size = seq(0, petH * 0.3, 1, petH * 0.9),
		Transparency = seq(0, 0.1, 1, 1),
		Speed = NumberRange.new(petH * 1.5, petH * 3),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(0.5, 0.9),
		Drag = 4,
		RotSpeed = NumberRange.new(-90, 90),
	})
	local shell = fxPart({ Shape = Enum.PartType.Ball, Size = Vector3.one * petH * 3, Transparency = 1, CFrame = core.CFrame, Parent = stage })
	local suction = emitter(shell, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Sphere,
		ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface,
		ShapeInOut = Enum.ParticleEmitterShapeInOut.Inward,
		Color = ColorSequence.new(WHITE, rarity.Outline),
		Size = seq(0, petH * 0.015, 0.5, petH * 0.045, 1, 0),
		Speed = NumberRange.new(petH * 3, petH * 3.4),
		Lifetime = NumberRange.new(0.42, 0.48),
		Orientation = Enum.ParticleOrientation.VelocityParallel,
		Squash = seq(0, -1.5, 1, -1.5),
	})
	local air = fxPart({ Size = Vector3.new(petH * 4, petH * 1.6, petH * 1.6), Transparency = 1, CFrame = STAGE * CFrame.new(0, petH * 0.6, -petH * 0.4), Parent = stage })
	local haze = emitter(air, {
		Texture = TEX_SMOKE,
		Shape = Enum.ParticleEmitterShape.Box,
		Color = ColorSequence.new(rarity.Fog),
		LightEmission = 0.15,
		Size = seq(0, petH * 1.2, 1, petH * 2.2),
		Transparency = seq(0, 1, 0.3, 0.72, 0.7, 0.72, 1, 1),
		Speed = NumberRange.new(0.5, 2),
		Lifetime = NumberRange.new(5, 7),
		RotSpeed = NumberRange.new(-10, 10),
		Rate = 0,
	})
	local ash = emitter(air, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Box,
		Color = ColorSequence.new(Color3.fromRGB(255, 150, 80)),
		Size = seq(0, 0, 0.2, petH * 0.02, 0.8, petH * 0.02, 1, 0),
		Speed = NumberRange.new(0.5, 2),
		Acceleration = Vector3.new(petH * 0.3, -0.3, 0),
		Lifetime = NumberRange.new(3, 5),
		LightEmission = 0.7,
	})
	local embers = emitter(air, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Box,
		Color = ColorSequence.new(Color3.fromRGB(255, 225, 130), rarity.Glow),
		Size = seq(0, 0, 0.2, petH * 0.035, 1, 0),
		Speed = NumberRange.new(1, 4),
		Acceleration = Vector3.new(0, petH * 0.35, 0),
		Lifetime = NumberRange.new(2, 3.5),
	})

	---------------------------------------------------------------- post-processing
	local cc = own(new("ColorCorrectionEffect", { Name = "EclipseHatchCC", Parent = Lighting }))
	local bloom = own(new("BloomEffect", { Name = "EclipseHatchBloom", Intensity = 0.6, Size = 40, Threshold = 1.1, Parent = Lighting }))
	local blur = own(new("BlurEffect", { Name = "EclipseHatchBlur", Size = 0, Parent = Lighting }))

	---------------------------------------------------------------- GUI
	local playerGui = player:WaitForChild("PlayerGui")
	local gui = own(new("ScreenGui", {
		Name = "EclipseHatchGui",
		IgnoreGuiInset = true,
		ResetOnSpawn = false,
		DisplayOrder = 50,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		Parent = playerGui,
	}))
	local function full(color: Color3, z: number, alpha: number): Frame
		return new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, BackgroundTransparency = alpha, BorderSizePixel = 0, ZIndex = z, Parent = gui })
	end
	-- vignette from four gradient strips (no image assets)
	local vignette = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 1, Parent = gui })
	local strips: { Frame } = {}
	for i, rot in { 90, 270, 0, 180 } do
		local vertical = i <= 2
		local strip = new("Frame", {
			Size = if vertical then UDim2.fromScale(1, 0.3) else UDim2.fromScale(0.25, 1),
			Position = if i == 1 then UDim2.fromScale(0, 0) elseif i == 2 then UDim2.fromScale(0, 0.7) elseif i == 3 then UDim2.fromScale(0, 0) else UDim2.fromScale(0.75, 0),
			BackgroundColor3 = BLACK,
			BackgroundTransparency = 1,
			BorderSizePixel = 0,
			ZIndex = 1,
			Parent = vignette,
		})
		new("UIGradient", { Rotation = rot, Transparency = seq(0, 0, 1, 1), Parent = strip })
		table.insert(strips, strip)
	end
	local blackout = full(BLACK, 30, 1)
	local flash = full(WHITE, 40, 1)
	local fade = full(BLACK, 45, 1)

	local luck = UiText.new({ Text = rarity.Luck, Font = Enum.Font.LuckiestGuy, Position = UDim2.fromScale(0.5, 0.1), Size = UDim2.fromScale(0.5, 0.075), Outline = 4, Gradient = { Color3.fromRGB(255, 90, 80), Color3.fromRGB(255, 215, 90), Color3.fromRGB(255, 120, 40) }, ZIndex = 10, Parent = gui })
	luck:setAlpha(1)
	local odds = UiText.new({ Text = "", Font = Enum.Font.LuckiestGuy, Color = WHITE, Position = UDim2.fromScale(0.5, 0.19), Size = UDim2.fromScale(0.4, 0.07), Outline = 4, ZIndex = 10, Parent = gui })
	local oddsGhosts = {
		UiText.new({ Text = "", Font = Enum.Font.LuckiestGuy, Color = Color3.fromRGB(255, 30, 60), Position = UDim2.fromScale(0.5, 0.19), Size = UDim2.fromScale(0.4, 0.07), Outline = 0, ZIndex = 9, Parent = gui }),
		UiText.new({ Text = "", Font = Enum.Font.LuckiestGuy, Color = Color3.fromRGB(40, 140, 255), Position = UDim2.fromScale(0.5, 0.19), Size = UDim2.fromScale(0.4, 0.07), Outline = 0, ZIndex = 9, Parent = gui }),
	}
	for _, g in oddsGhosts do
		g:setAlpha(1)
	end
	local loreLines: { TextLabel } = {}
	for i = 1, 2 do
		local l = new("TextLabel", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.46 + (i - 1) * 0.07),
			Size = UDim2.fromScale(0.8, 0.042),
			BackgroundTransparency = 1,
			Font = Enum.Font.GothamBlack,
			TextScaled = true,
			Text = "",
			TextColor3 = if i == 1 then Color3.fromRGB(255, 190, 110) else WHITE,
			ZIndex = 35,
			Parent = gui,
		})
		table.insert(loreLines, l)
	end

	-- HUD ring with ticks around the creature (reference: reveal frame)
	local ring = new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.36), Size = UDim2.fromScale(0.62, 0.62), BackgroundTransparency = 1, Visible = false, ZIndex = 2, Parent = gui })
	new("UIAspectRatioConstraint", { Parent = ring })
	local ringScale = new("UIScale", { Parent = ring })
	local ringCircle = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 2, Parent = ring })
	new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = ringCircle })
	new("UIStroke", { Color = rarity.Outline, Thickness = 2, Transparency = 0.35, Parent = ringCircle })
	local ticks = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 2, Parent = ring })
	for i = 1, 96 do
		local a = i / 96 * math.pi * 2
		local long = i % 8 == 0
		new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5 + math.cos(a) * 0.535, 0.5 + math.sin(a) * 0.535),
			Size = UDim2.new(0, 2, if long then 0.05 else 0.022, 0),
			Rotation = math.deg(a) + 90,
			BackgroundColor3 = if long then rarity.Outline else Color3.fromRGB(255, 150, 70),
			BackgroundTransparency = if long then 0 else 0.3,
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = ticks,
		})
	end

	-- speed lines rushing inward during the outline beat
	local speedLines: { Frame } = {}
	local lineAngles: { number } = {}
	for i = 1, 40 do
		lineAngles[i] = math.random() * math.pi * 2
		speedLines[i] = new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), BackgroundColor3 = Color3.fromRGB(255, 236, 200), BorderSizePixel = 0, Visible = false, ZIndex = 3, Parent = gui })
	end

	local epithet = UiText.new({ Text = pet.Epithet, Font = Enum.Font.FredokaOne, Color = Color3.fromRGB(255, 220, 140), Position = UDim2.fromScale(0.5, 0.6), Size = UDim2.fromScale(0.42, 0.036), Outline = 2, ZIndex = 12, Parent = gui })
	local realm = UiText.new({ Text = pet.Realm, Font = Enum.Font.FredokaOne, Color = Color3.fromRGB(255, 70, 90), Position = UDim2.fromScale(0.5, 0.645), Size = UDim2.fromScale(0.3, 0.032), Outline = 2, ZIndex = 12, Parent = gui })
	local title = UiText.new({ Text = rarity.Title, Font = Enum.Font.LuckiestGuy, Position = UDim2.fromScale(0.5, 0.735), Size = UDim2.fromScale(0.6, 0.13), Outline = 6, Gradient = rarity.Gradient, ZIndex = 12, Parent = gui })
	local shineGradient = new("UIGradient", { Rotation = 20, Transparency = seq(0, 1, 0.42, 1, 0.5, 0.15, 0.58, 1, 1, 1), Offset = Vector2.new(-1, 0) })
	local shine = new("TextLabel", { Name = "Shine", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Font = Enum.Font.LuckiestGuy, TextScaled = true, Text = rarity.Title, TextColor3 = WHITE, ZIndex = 15, Parent = title.frame })
	shineGradient.Parent = shine
	local oddsFinal = UiText.new({ Text = "", Font = Enum.Font.LuckiestGuy, Color = Color3.fromRGB(255, 70, 110), Position = UDim2.fromScale(0.5, 0.828), Size = UDim2.fromScale(0.32, 0.06), Outline = 4, ZIndex = 12, Parent = gui })
	local nameLabel = UiText.new({ Text = string.upper(pet.DisplayName), Font = Enum.Font.FredokaOne, Color = WHITE, Position = UDim2.fromScale(0.5, 0.9), Size = UDim2.fromScale(0.62, 0.06), Outline = 4, ZIndex = 12, Parent = gui })
	local continueLabel = UiText.new({ Text = if UserInputService.TouchEnabled then "TAP TO CONTINUE" else "CLICK TO CONTINUE", Font = Enum.Font.FredokaOne, Color = Color3.fromRGB(235, 225, 255), Position = UDim2.fromScale(0.5, 0.965), Size = UDim2.fromScale(0.24, 0.028), Outline = 2, ZIndex = 12, Parent = gui })
	for _, l in { epithet, realm, title, oddsFinal, nameLabel, continueLabel } do
		l:setAlpha(1)
	end
	shine.TextTransparency = 1

	---------------------------------------------------------------- sound
	local sounds: { Sound } = {}
	local track: Sound? = nil
	if Config.Sounds.HatchTrack ~= "" then
		track = own(new("Sound", { SoundId = Config.Sounds.HatchTrack, Volume = Config.Sounds.Volume, Parent = SoundService }))
		table.insert(sounds, track :: Sound)
	else
		for _, f in Config.Sounds.Fallback do
			table.insert(sounds, own(new("Sound", { SoundId = f.Id, Volume = f.Volume * Config.Sounds.Volume, Parent = SoundService })))
		end
	end
	local preloaded = false
	task.spawn(function()
		pcall(ContentProvider.PreloadAsync, ContentProvider, sounds)
		preloaded = true
	end)
	local waitStart = os.clock()
	while not preloaded and os.clock() - waitStart < 1.5 do
		task.wait()
	end

	---------------------------------------------------------------- HUD + controls off
	local coreTypes = { Enum.CoreGuiType.PlayerList, Enum.CoreGuiType.Backpack, Enum.CoreGuiType.Chat, Enum.CoreGuiType.Health, Enum.CoreGuiType.EmotesMenu }
	local coreState: { [Enum.CoreGuiType]: boolean } = {}
	for _, ct in coreTypes do
		coreState[ct] = StarterGui:GetCoreGuiEnabled(ct)
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, ct, false)
	end
	local controls: any = nil
	pcall(function()
		local pm = require(player:WaitForChild("PlayerScripts"):WaitForChild("PlayerModule") :: ModuleScript) :: any
		controls = pm:GetControls()
		controls:Disable()
	end)
	local hiddenGuis: { ScreenGui } = {}
	for _, g in playerGui:GetChildren() do
		if g:IsA("ScreenGui") and g ~= gui and g.Enabled then
			g.Enabled = false
			table.insert(hiddenGuis, g)
		end
	end
	local savedCameraType = camera.CameraType
	local savedFov = camera.FieldOfView
	local startCam = camera.CFrame

	---------------------------------------------------------------- timeline
	local shake = 0
	local fovPunch = 0
	local eggPulse = 0
	local beat = 0
	local roarAt = math.huge
	local finished = false
	local canSkip = false
	local inRealm = false
	local shockwaves: { { part: Part, born: number, life: number, size: number, flat: boolean } } = {}

	local function shockwave(size: number, life: number, material: Enum.Material, color: Color3, flat: boolean)
		local cf = core.CFrame
		if flat then
			cf = CFrame.new(STAGE.Position + Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, 0, math.rad(90))
		end
		local p = fxPart({ Shape = if flat then Enum.PartType.Cylinder else Enum.PartType.Ball, Size = Vector3.one, CFrame = cf, Color = color, Material = material, Parent = stage })
		table.insert(shockwaves, { part = p, born = os.clock(), life = life, size = size, flat = flat })
	end

	local events: { { At: number, Fn: () -> () } } = {}
	local function at(time: number, fn: () -> ())
		table.insert(events, { At = time, Fn = fn })
	end

	if track then
		at(0, function()
			(track :: Sound):Play()
		end)
	else
		for i, f in Config.Sounds.Fallback do
			at(T[f.Cue] or 0, function()
				sounds[i]:Play()
			end)
			if f.StopAt then
				at(T[f.StopAt], function()
					sounds[i]:Stop()
				end)
			end
		end
	end

	at(T.Land, function()
		shake = math.max(shake, 0.5)
		eggPulse = 1
		eggSparks:Emit(20)
	end)
	for i, b in T.Heartbeats do
		at(b, function()
			beat = i
			eggPulse = 1
			shake = math.max(shake, 0.2 + i * 0.09)
			fovPunch = -2 - i * 0.6
			eggSparks:Emit(6 + i * 5)
			odds:setText(T.OddsSteps[i] or "")
			odds.scale.Scale = 1.7
			odds:setColor(WHITE:Lerp(Color3.fromRGB(255, 60, 90), (i - 1) / (#T.Heartbeats - 1)))
			if i >= 4 then
				luck:setAlpha(0)
				luck.scale.Scale = 1.35
			end
		end)
	end

	-- hard cut to black; move everything to the realm behind it
	at(T.Eclipse, function()
		blackout.BackgroundTransparency = 0
		odds:setAlpha(1)
		luck:setAlpha(1)
		for _, g in oddsGhosts do
			g:setAlpha(1)
		end
		egg.Parent = nil
		inRealm = true
		haze.Rate = 3
		haze:Emit(14)
		ash.Rate = 14
		cc.TintColor = WHITE
		cc.Brightness = 0
		cc.Contrast = 0.2
		cc.Saturation = -0.1
	end)

	for li, line in T.Lore do
		local text: string = pet.Lore and pet.Lore[li] or line.Text
		for c = 1, #text do
			at(line.At + (c - 1) * T.TypeInterval, function()
				loreLines[li].Text = string.sub(text, 1, c)
			end)
		end
	end

	at(T.Eyes, function()
		for _, l in loreLines do
			l.Text = ""
		end
	end)
	at(T.Silhouette, function()
		for _, b in rays do
			b.Enabled = true
		end
		rimLight.Brightness = 8
		shake = math.max(shake, 0.6)
		fovPunch = -5
		embers.Rate = 10
	end)
	at(T.Outline, function()
		suction.Rate = 260
		for _, l in speedLines do
			l.Visible = true
		end
	end)
	at(T.Burst, function()
		highlight.Enabled = false
		restoreColours()
		setTransparency(otherGlow, 0)
		suction.Rate = 0
		for _, l in speedLines do
			l.Visible = false
		end
		flash.BackgroundTransparency = 0
		blur.Size = 30
		shake = math.max(shake, 2.4)
		fovPunch = 18
		sparks:Emit(170)
		fire:Emit(46)
		embers.Rate = 34
		ash.Rate = 0
		haze.Rate = 1
		keyLight.Brightness = 3.5
		rimLight.Brightness = 4
		bloom.Intensity = 1.8
		shockwave(petH * 7, 0.7, Enum.Material.ForceField, rarity.Outline, false)
		shockwave(petH * 9, 0.9, Enum.Material.Neon, Color3.fromRGB(255, 200, 120), true)
		shockwave(petH * 2.4, 0.35, Enum.Material.Neon, WHITE, false)
		cc.Saturation = 0.25
		cc.Contrast = 0.15
	end)
	at(T.Roar, function()
		roarAt = os.clock()
		shake = math.max(shake, 1.8)
		fovPunch = 7
		fire:Emit(24)
	end)
	at(T.Title, function()
		title:setAlpha(0)
		shine.TextTransparency = 0
		title.scale.Scale = 3
		epithet:setAlpha(0)
		realm:setAlpha(0)
		ring.Visible = true
		ringScale.Scale = 1.6
		shake = math.max(shake, 0.9)
		sparks:Emit(90)
	end)
	at(T.Name, function()
		nameLabel:setAlpha(0)
		nameLabel.scale.Scale = 1.5
		oddsFinal:setAlpha(0)
	end)
	at(T.CanSkip, function()
		canSkip = true
	end)
	at(T.Duration, function()
		finished = true
	end)
	table.sort(events, function(a, b)
		return a.At < b.At
	end)

	local inputConn = UserInputService.InputBegan:Connect(function(input)
		if canSkip and (input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch or input.KeyCode == Enum.KeyCode.ButtonA or input.KeyCode == Enum.KeyCode.Space) then
			finished = true
		end
	end)

	---------------------------------------------------------------- per frame
	local start = os.clock()
	local nextEvent = 1
	local seed = math.random() * 100
	local finalOddsText = formatOdds(displayChance)
	local finalOddsValue = 1 / math.max(displayChance, 1e-12)
	local warned: { [string]: boolean } = {}
	local function safe(label: string, fn: (...any) -> (), ...: any)
		local ok, err = pcall(fn :: any, ...)
		if not ok and not warned[label] then
			warned[label] = true
			Diag.set("Hatch " .. label, "ERROR " .. tostring(err), true)
		end
	end

	-- egg framing: front of the stand, low angle, egg filling most of the screen (reference beat 1)
	local eggFront = stand.base.LookVector
	local eggCenter = stand.base.Position + Vector3.new(0, eggH * 0.5, 0)
	local eggCam = CFrame.lookAt(eggCenter + eggFront * eggH * 1.75 + Vector3.new(0, eggH * 0.08, 0), eggCenter + Vector3.new(0, eggH * 0.06, 0))

	local function cameraUpdate(t: number, dt: number)
		camera.CameraType = Enum.CameraType.Scriptable
		local cf: CFrame
		local fov: number
		if not inRealm then
			local swoop = easeInOut(span(t, 0, T.Land))
			local push = span(t, T.Land, T.Eclipse)
			cf = startCam:Lerp(eggCam * CFrame.new(0, 0, -push * eggH * 0.35), swoop)
			fov = lerp(savedFov, 55, swoop) - push * 6
		else
			-- realm: start tight on the eyes, pull back for the silhouette, slam in on the reveal
			local eyesCF = CFrame.lookAt(eyesTarget + forwardDir * petH * 0.75 + Vector3.new(0, petH * 0.04, 0), eyesTarget)
			local wideCF = CFrame.lookAt(STAGE.Position + forwardDir * petH * 2.5 + Vector3.new(0, petH * 0.45, 0), STAGE.Position + Vector3.new(0, petH * 0.48, 0))
			local pull = easeInOut(span(t, T.Silhouette - 0.3, T.Silhouette + 0.9))
			local drift = span(t, T.Eyes, T.Silhouette) * petH * 0.12
			cf = (eyesCF * CFrame.new(0, 0, -drift)):Lerp(wideCF, pull)
			if t >= T.Burst then
				local settle = easeOut(span(t, T.Burst, T.Burst + 2.5))
				cf = cf * CFrame.new(0, 0, petH * 0.25 * (1 - settle))
			end
			fov = if t < T.Outline then 50 elseif t < T.Burst then lerp(50, 42, span(t, T.Outline, T.Burst)) else 52
		end
		shake = math.max(0, shake - dt * 1.8 * math.max(shake, 0.4))
		local n = t * 22
		local scale = if inRealm then petH * 0.05 else eggH * 0.05
		local offset = Vector3.new(math.noise(n, seed, 0), math.noise(seed, n, 0), 0) * shake * scale
		local roll = math.noise(n * 0.7, 0, seed) * shake * 0.04
		camera.CFrame = cf * CFrame.new(offset) * CFrame.Angles(0, 0, roll)
		fovPunch = lerp(fovPunch, 0, 1 - math.exp(-dt * 8))
		camera.FieldOfView = math.clamp(fov + fovPunch, 20, 100)
	end

	local function eggUpdate(t: number, dt: number)
		if not egg.Parent then
			return
		end
		local p = span(t, T.Land, T.Eclipse)
		local amp = math.rad(lerp(2, 16, p * p))
		local freq = lerp(8, 30, p)
		local wobble = CFrame.Angles(math.sin(t * freq) * amp, 0, math.cos(t * freq * 1.31) * amp * 0.7)
		eggPulse = math.max(0, eggPulse - dt * 5)
		local hop = eggPulse * eggH * 0.04
		egg:PivotTo(stand.base * CFrame.new(0, hop, 0) * wobble)
		local heat = clamp01(p * 0.8 + eggPulse * 0.4)
		for _, g in eggGlow do
			g.Color = rarity.Glow:Lerp(Color3.fromRGB(255, 248, 225), heat)
		end
		eggLight.Brightness = lerp(0.5, 6, heat)
		cc.Brightness = -0.12 * span(t, 0, T.Land)
		cc.TintColor = WHITE:Lerp(Color3.fromRGB(255, 200, 175), p)
		cc.Saturation = 0.15 * p
	end

	local function uiUpdate(t: number, dt: number)
		local k = 1 - math.exp(-dt * 12)
		odds.scale.Scale = lerp(odds.scale.Scale, 1, k)
		luck.scale.Scale = lerp(luck.scale.Scale, 1 + math.sin(t * 14) * 0.04, k)
		-- "1 IN ???????": chromatic glitch
		if beat == #T.Heartbeats and not inRealm then
			local j = 0.006
			odds.frame.Position = UDim2.fromScale(0.5 + (math.random() - 0.5) * j, 0.19 + (math.random() - 0.5) * j)
			for gi, g in oddsGhosts do
				g:setText(odds.fill.Text)
				g:setAlpha(0.35)
				g.frame.Position = UDim2.fromScale(0.5 + (if gi == 1 then -1 else 1) * (0.004 + math.random() * 0.006), 0.19)
			end
			odds:setColor(if math.random() < 0.5 then Color3.fromRGB(255, 50, 80) else Color3.fromRGB(255, 225, 225))
		end
		flash.BackgroundTransparency = math.min(1, flash.BackgroundTransparency + dt * 2)
		blur.Size = math.max(0, blur.Size - dt * 60)
		bloom.Intensity = lerp(bloom.Intensity, 0.9, k * 0.25)
		if inRealm and t < T.Eyes + 0.6 then
			blackout.BackgroundTransparency = if t < T.Eyes then 0 else span(t, T.Eyes, T.Eyes + 0.6)
		end
		local vig = if not inRealm then lerp(1, 0.35, span(t, 0, T.Eclipse)) elseif t < T.Burst then 0.1 else 0.3
		for _, s in strips do
			s.BackgroundTransparency = vig
			s.BackgroundColor3 = if t >= T.Burst then Color3.fromRGB(70, 20, 0) else BLACK
		end
		if t >= T.Outline and t < T.Burst then
			for i, l in speedLines do
				local phase = (t * 2.4 + i * 0.137) % 1
				local a = lineAngles[i]
				local r = lerp(0.8, 0.16, phase)
				l.Position = UDim2.fromScale(0.5 + math.cos(a) * r, 0.42 + math.sin(a) * r * 1.5)
				l.Size = UDim2.fromOffset(lerp(180, 30, phase), 2)
				l.Rotation = math.deg(a)
				l.BackgroundTransparency = lerp(0.9, 0.15, phase)
			end
		end
		if t >= T.Title then
			title.scale.Scale = lerp(title.scale.Scale, 1 + math.sin(t * 5) * 0.025, k * 1.2)
			shineGradient.Offset = Vector2.new(((t - T.Title) * 0.9 % 2) - 1, 0)
			ringScale.Scale = lerp(ringScale.Scale, 1, k)
			ticks.Rotation = t * 8
			ringCircle.Rotation = -t * 4
		end
		if t >= T.Name then
			local r = easeOut(span(t, T.Name, T.Name + 1))
			oddsFinal:setText(if r < 1 then formatOdds(1 / math.max(1, finalOddsValue ^ r)) else finalOddsText)
			nameLabel.scale.Scale = lerp(nameLabel.scale.Scale, 1, k)
		end
		if canSkip then
			continueLabel:setAlpha(0.2 + 0.3 * (1 + math.sin(t * 4)))
		end
	end

	local function realmUpdate(t: number, dt: number)
		if not inRealm then
			return
		end
		-- eyes open in the dark
		if t < T.Burst then
			local open = easeOut(span(t, T.Eyes + 0.2, T.Eyes + 1.0))
			local blink = if t > T.Eyes + 1.6 and t < T.Eyes + 1.75 then 1 else 0
			setTransparency(eyes, 1 - open * (1 - blink))
		end
		-- eclipse rises behind for the silhouette, flares at the burst
		local grow = easeOutBack(span(t, T.Silhouette, T.Silhouette + 0.7))
		local flare = if t >= T.Burst then 1 + 0.2 * math.exp(-(t - T.Burst) * 3) else 1
		local d = sunR * 2 * grow
		sun.Size = Vector3.new(0.5, d, d)
		local cd = (sunR * 2 + petH * 0.16) * grow * flare + math.sin(t * 9) * 0.2 * grow
		corona.Size = Vector3.new(0.3, cd, cd)
		local gd = (sunR * 2 + petH * 0.9) * grow * flare
		glowDisc.Size = Vector3.new(0.2, gd, gd)
		glowDisc.Transparency = lerp(0.85, 0.55, grow)
		rayHub.CFrame = sunCF * CFrame.new(0, 0, -1) * CFrame.Angles(0, 0, t * 0.1)
		local rayAlpha = if t < T.Burst then lerp(1, 0.6, span(t, T.Silhouette, T.Outline)) else lerp(0.15, 0.45, span(t, T.Burst, T.Burst + 2.5))
		for _, b in rays do
			b.Transparency = seq(0, rayAlpha, 1, 1)
		end
		-- gold outline traces in over the black silhouette
		if highlight.Enabled then
			highlight.OutlineTransparency = 1 - span(t, T.Outline, T.Outline + 0.45)
		end
		-- creature motion: still in the dark, tremble before the burst, roar, then menacing idle
		local idle = Rig.sample("Idle", t)
		local pose = idle
		if os.clock() >= roarAt then
			local rt = os.clock() - roarAt
			local k = easeOut(clamp01(rt / 0.25)) * (1 - easeInOut(span(rt, 1.6, 2.6)) * 0.8)
			pose = Rig.blend(idle, Rig.sample("Roar", t), k)
		elseif t >= T.Outline then
			local tremble = span(t, T.Outline, T.Burst) * 0.006
			pose.Body[1] += (math.random() - 0.5) * tremble
		end
		rig:apply(pose, STAGE, dt)
		-- shockwaves
		local now = os.clock()
		for i = #shockwaves, 1, -1 do
			local w = shockwaves[i]
			local p = span(now - w.born, 0, w.life)
			local s = 1 + (w.size - 1) * easeOut(p)
			w.part.Size = if w.flat then Vector3.new(0.3, s, s) else Vector3.one * s
			w.part.Transparency = p
			if p >= 1 then
				w.part:Destroy()
				table.remove(shockwaves, i)
			end
		end
		if t >= T.Burst then
			cc.Brightness = 0.3 * math.exp(-(t - T.Burst) * 4)
			cc.TintColor = Color3.fromRGB(255, 238, 218)
			for _, e in eyes do
				e.Color = (eyeColours[e] or WHITE):Lerp(WHITE, 0.25 + 0.3 * math.sin(t * 6))
			end
		end
	end

	local function step(dt: number)
		local t = os.clock() - start
		safe("camera", cameraUpdate, t, dt) -- first, so nothing else can leave the camera behind
		while events[nextEvent] and t >= events[nextEvent].At do
			local ev = events[nextEvent]
			nextEvent += 1
			safe("event@" .. ev.At, ev.Fn)
		end
		safe("egg", eggUpdate, t, dt)
		safe("ui", uiUpdate, t, dt)
		safe("realm", realmUpdate, t, dt)
	end

	-- Last priority: runs after the default camera and any custom camera scripts in the place.
	RunService:BindToRenderStep(RENDER_STEP, Enum.RenderPriority.Last.Value, step)
	while not finished and os.clock() - start < T.Duration + 15 do
		task.wait()
	end

	---------------------------------------------------------------- outro
	inputConn:Disconnect()
	local outStart = os.clock()
	while os.clock() - outStart < 0.35 do
		fade.BackgroundTransparency = 1 - (os.clock() - outStart) / 0.35
		task.wait()
	end
	fade.BackgroundTransparency = 0
	RunService:UnbindFromRenderStep(RENDER_STEP)
	for _, s in sounds do
		s:Stop()
	end
	camera.CameraType = savedCameraType
	camera.FieldOfView = savedFov
	for _, ct in coreTypes do
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, ct, coreState[ct])
	end
	for _, g in hiddenGuis do
		g.Enabled = true
	end
	if controls then
		pcall(function()
			controls:Enable()
		end)
	end
	if stand.displayEgg then
		stand.displayEgg.Parent = displayParent
	end
	dragon:Destroy()
	for _, inst in cleanup do
		if inst ~= gui then
			inst:Destroy()
		end
	end
	for _, child in gui:GetChildren() do
		if child ~= fade then
			child:Destroy()
		end
	end
	local inStart = os.clock()
	while os.clock() - inStart < 0.4 do
		fade.BackgroundTransparency = (os.clock() - inStart) / 0.4
		task.wait()
	end
	gui:Destroy()
	playing = false
end

return HatchCinematic
