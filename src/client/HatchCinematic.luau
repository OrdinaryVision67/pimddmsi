--!strict
-- The Requiem hatch: a ~14 s cinematic played on a private stage high above the map.
-- Beats (src/shared/HatchTimeline.json, shared with the audio mix):
--   egg drops -> shakes while the odds climb -> the sun is eaten (cut to black, typed lore)
--   -> eyes open in the dark -> backlit silhouette -> gold outline + energy sucked in
--   -> BURST: full reveal, roar, god rays -> jackpot text, odds counter, coin rain.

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
local MeshBuilder = require(Shared:WaitForChild("MeshBuilder"))
local T = require(Shared:WaitForChild("HatchTimeline")) :: any

local player = Players.LocalPlayer

local STAGE = CFrame.new(0, 2500, 0)
local GOLD = Color3.fromRGB(255, 184, 56)
local EMBER = Color3.fromRGB(255, 110, 20)
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.new(0, 0, 0)
local TEX_SPARK = "rbxasset://textures/particles/sparkles_main.dds"
local TEX_FIRE = "rbxasset://textures/particles/fire_main.dds"
local TEX_SMOKE = "rbxasset://textures/particles/smoke_main.dds"

export type HatchResult = { Pet: string, Chance: number, Egg: string }

----------------------------------------------------------------------------------------------
-- small helpers

local function clamp01(x: number): number
	return math.clamp(x, 0, 1)
end

local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- 0..1 progress of t through [a, b]
local function span(t: number, a: number, b: number): number
	return clamp01((t - a) / (b - a))
end

local function easeOutCubic(x: number): number
	return 1 - (1 - x) ^ 3
end

local function easeOutBack(x: number): number
	local c1, c3 = 1.9, 2.9
	return 1 + c3 * (x - 1) ^ 3 + c1 * (x - 1) ^ 2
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

local function new(className: string, props: { [string]: any }, children: { Instance }?): any
	local inst = Instance.new(className)
	local parent = props.Parent
	for k, v in props do
		if k ~= "Parent" then
			(inst :: any)[k] = v
		end
	end
	if children then
		for _, c in children do
			c.Parent = inst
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
	return new("Part", props)
end

local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
	props.Parent = parent
	if props.Rate == nil then
		props.Rate = 0
	end
	props.LightEmission = props.LightEmission or 1
	return new("ParticleEmitter", props)
end

local function seq(...: number): NumberSequence
	local values = { ... }
	local keys = {}
	for i = 1, #values, 2 do
		table.insert(keys, NumberSequenceKeypoint.new(values[i], values[i + 1]))
	end
	return NumberSequence.new(keys)
end

local function textLabel(props: { [string]: any }, strokeThickness: number?): TextLabel
	props.BackgroundTransparency = 1
	props.TextScaled = true
	props.AnchorPoint = props.AnchorPoint or Vector2.new(0.5, 0.5)
	local label = new("TextLabel", props)
	new("UIStroke", { Thickness = strokeThickness or 3, Color = Color3.fromRGB(20, 6, 0), Parent = label })
	new("UIScale", { Parent = label })
	return label
end

local function setScale(gui: GuiObject, s: number)
	local scale = gui:FindFirstChildOfClass("UIScale")
	if scale then
		scale.Scale = s
	end
end

-- Fades a TextLabel and its stroke together.
local function setTextAlpha(label: TextLabel, transparency: number)
	label.TextTransparency = transparency
	local stroke = label:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Transparency = transparency
	end
end

----------------------------------------------------------------------------------------------

local HatchCinematic = {}
local playing = false

function HatchCinematic.isPlaying(): boolean
	return playing
end

-- Emergency restore if play() errors part-way: give the player their camera and HUD back.
function HatchCinematic.reset()
	pcall(RunService.UnbindFromRenderStep, RunService, "EclipseHatch")
	local camera = Workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Custom
	camera.FieldOfView = 70
	for _, name in { "EclipseHatchCC", "EclipseHatchBloom", "EclipseHatchBlur" } do
		local inst = Lighting:FindFirstChild(name)
		if inst then
			inst:Destroy()
		end
	end
	local stage = Workspace:FindFirstChild("EclipseHatchStage")
	if stage then
		stage:Destroy()
	end
	local gui = player:FindFirstChild("PlayerGui") and player.PlayerGui:FindFirstChild("EclipseHatchGui")
	if gui then
		gui:Destroy()
	end
	pcall(StarterGui.SetCoreGuiEnabled, StarterGui, Enum.CoreGuiType.All, true)
	pcall(function()
		local playerModule = require(player:WaitForChild("PlayerScripts"):WaitForChild("PlayerModule") :: ModuleScript) :: any
		playerModule:GetControls():Enable()
	end)
	playing = false
end

function HatchCinematic.play(result: HatchResult)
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

	-- Build meshes first (yields once per session) so the timeline never stalls mid-cinematic.
	local eggTemplate = MeshBuilder.getTemplate("EclipseEgg")
	local petTemplate = MeshBuilder.getTemplate(pet.Mesh)

	local camera = Workspace.CurrentCamera
	local cleanup: { Instance } = {}
	local function own<X>(inst: X): X
		table.insert(cleanup, inst :: any)
		return inst
	end

	------------------------------------------------------------------ world: stage
	local stage = own(new("Folder", { Name = "EclipseHatchStage", Parent = Workspace }))

	-- Black box around the stage: invisible until the sun is eaten.
	local voidSlabs: { BasePart } = {}
	local R = 110
	for _, cf in
		{
			CFrame.new(0, 0, -R),
			CFrame.new(0, 0, R),
			CFrame.new(-R, 0, 0) * CFrame.Angles(0, math.rad(90), 0),
			CFrame.new(R, 0, 0) * CFrame.Angles(0, math.rad(90), 0),
			CFrame.new(0, -R, 0) * CFrame.Angles(math.rad(90), 0, 0),
			CFrame.new(0, R, 0) * CFrame.Angles(math.rad(90), 0, 0),
		}
	do
		table.insert(
			voidSlabs,
			fxPart({
				Size = Vector3.new(R * 2, R * 2, 1),
				CFrame = STAGE * cf,
				Color = BLACK,
				Transparency = 1,
				Parent = stage,
			})
		)
	end

	local egg = eggTemplate:Clone()
	local eggScale = 1.6
	egg:ScaleTo(eggScale)
	egg:PivotTo(STAGE * CFrame.new(0, 14, 0))
	egg.Parent = stage
	local eggCracks = egg:FindFirstChild("Cracks") :: BasePart?

	local dragon = petTemplate:Clone()
	local petScale = pet.HatchScale
	dragon:ScaleTo(petScale)
	local dragonBase = STAGE * CFrame.Angles(0, math.pi, 0) -- face the camera
	dragon:PivotTo(dragonBase)
	local dragonParts: { BasePart } = {}
	local originalStyle: { [BasePart]: { Color: Color3, Material: Enum.Material } } = {}
	for _, d in dragon:GetDescendants() do
		if d:IsA("BasePart") and d ~= dragon.PrimaryPart then
			table.insert(dragonParts, d)
			originalStyle[d] = { Color = d.Color, Material = d.Material }
			d.Transparency = 1
		end
	end
	local dragonEyes = dragon:FindFirstChild("Eyes") :: BasePart?
	dragon.Parent = stage
	local highlight = new("Highlight", {
		Adornee = dragon,
		DepthMode = Enum.HighlightDepthMode.Occluded,
		FillColor = GOLD,
		FillTransparency = 1,
		OutlineColor = GOLD,
		OutlineTransparency = 1,
		Enabled = false,
		Parent = dragon,
	})

	-- The eclipse: black sun, burning corona and god rays behind the dragon.
	local sunCF = STAGE * CFrame.new(0, 9, -34)
	local sun = fxPart({ Shape = Enum.PartType.Ball, Size = Vector3.zero, CFrame = sunCF, Color = BLACK, Parent = stage })
	local corona = fxPart({
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(0.2, 0, 0),
		CFrame = sunCF * CFrame.new(0, 0, -0.6) * CFrame.Angles(0, math.rad(90), 0),
		Color = GOLD,
		Parent = stage,
	})
	local rayHub = fxPart({ Size = Vector3.one * 0.2, Transparency = 1, CFrame = sunCF * CFrame.new(0, 0, -1), Parent = stage })
	local hubAttachment = new("Attachment", { Parent = rayHub })
	local rays: { Beam } = {}
	for i = 1, 18 do
		local a = i / 18 * math.pi * 2
		local tip = new("Attachment", { Position = Vector3.new(math.cos(a) * 95, math.sin(a) * 95, 0), Parent = rayHub })
		table.insert(
			rays,
			new("Beam", {
				Attachment0 = hubAttachment,
				Attachment1 = tip,
				Width0 = 2,
				Width1 = if i % 2 == 0 then 26 else 14,
				FaceCamera = true,
				LightEmission = 1,
				LightInfluence = 0,
				Color = ColorSequence.new(Color3.fromRGB(255, 220, 140), EMBER),
				Transparency = seq(0, 0.25, 1, 1),
				Brightness = 2,
				Segments = 1,
				Enabled = false,
				Parent = rayHub,
			})
		)
	end

	-- Lights: warm key in front, hot rim from the sun for the silhouette.
	local keyLightPart = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = STAGE * CFrame.new(0, 7, 10), Parent = stage })
	local keyLight = new("PointLight", { Color = Color3.fromRGB(255, 190, 120), Range = 28, Brightness = 0, Parent = keyLightPart })
	local rimPart = fxPart({
		Size = Vector3.one,
		Transparency = 1,
		CFrame = CFrame.lookAt((STAGE * CFrame.new(0, 10, -12)).Position, (STAGE * CFrame.new(0, 3, 0)).Position),
		Parent = stage,
	})
	local rimLight = new("SpotLight", { Color = EMBER, Range = 40, Angle = 80, Brightness = 0, Face = Enum.NormalId.Front, Parent = rimPart })

	-- Particle sources.
	local core = fxPart({ Size = Vector3.one, Transparency = 1, CFrame = STAGE * CFrame.new(0, 2.4, 0), Parent = stage })
	local sparks = emitter(core, {
		Texture = TEX_SPARK,
		Color = ColorSequence.new(Color3.fromRGB(255, 230, 150), EMBER),
		Size = seq(0, 0.7, 1, 0),
		Speed = NumberRange.new(18, 46),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(0.5, 1.3),
		Drag = 3,
		Acceleration = Vector3.new(0, -12, 0),
	})
	local fire = emitter(core, {
		Texture = TEX_FIRE,
		Color = ColorSequence.new(Color3.fromRGB(255, 200, 90), Color3.fromRGB(200, 30, 10)),
		Size = seq(0, 3, 1, 9),
		Transparency = seq(0, 0.1, 1, 1),
		Speed = NumberRange.new(14, 30),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(0.5, 0.9),
		Drag = 4,
		RotSpeed = NumberRange.new(-90, 90),
	})
	local smoke = emitter(core, {
		Texture = TEX_SMOKE,
		LightEmission = 0,
		Color = ColorSequence.new(Color3.fromRGB(60, 30, 70)),
		Size = seq(0, 5, 1, 14),
		Transparency = seq(0, 0.35, 1, 1),
		Speed = NumberRange.new(6, 14),
		SpreadAngle = Vector2.new(180, 180),
		Lifetime = NumberRange.new(1.4, 2.4),
		Drag = 2,
		RotSpeed = NumberRange.new(-30, 30),
	})
	-- Energy pulled inward from a big shell before the burst.
	local shell = fxPart({ Shape = Enum.PartType.Ball, Size = Vector3.one * 30, Transparency = 1, CFrame = core.CFrame, Parent = stage })
	local suction = emitter(shell, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Sphere,
		ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface,
		ShapeInOut = Enum.ParticleEmitterShapeInOut.Inward,
		Color = ColorSequence.new(WHITE, GOLD),
		Size = seq(0, 0.15, 0.5, 0.45, 1, 0),
		Speed = NumberRange.new(28, 34),
		Lifetime = NumberRange.new(0.45, 0.5),
		Orientation = Enum.ParticleOrientation.VelocityParallel,
		Squash = seq(0, -1.5, 1, -1.5),
	})
	-- Ash drifting through the dark, embers rising after the reveal.
	local air = fxPart({ Size = Vector3.new(36, 18, 14), Transparency = 1, CFrame = STAGE * CFrame.new(0, 6, 2), Parent = stage })
	local ash = emitter(air, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Box,
		Color = ColorSequence.new(Color3.fromRGB(255, 160, 90)),
		Size = seq(0, 0, 0.2, 0.18, 0.8, 0.18, 1, 0),
		Speed = NumberRange.new(1, 3),
		Acceleration = Vector3.new(4, -1, 0),
		Lifetime = NumberRange.new(2.5, 4),
		LightEmission = 0.6,
	})
	local embers = emitter(air, {
		Texture = TEX_SPARK,
		Shape = Enum.ParticleEmitterShape.Box,
		Color = ColorSequence.new(Color3.fromRGB(255, 220, 120), EMBER),
		Size = seq(0, 0, 0.2, 0.35, 1, 0),
		Speed = NumberRange.new(1, 4),
		Acceleration = Vector3.new(0, 4, 0),
		Lifetime = NumberRange.new(2, 3.5),
	})

	------------------------------------------------------------------ post-processing
	local cc = own(new("ColorCorrectionEffect", { Name = "EclipseHatchCC", Parent = Lighting }))
	local bloom = own(new("BloomEffect", { Name = "EclipseHatchBloom", Intensity = 0.6, Size = 36, Threshold = 1.2, Parent = Lighting }))
	local blur = own(new("BlurEffect", { Name = "EclipseHatchBlur", Size = 0, Parent = Lighting }))

	------------------------------------------------------------------ GUI
	local playerGui = player:WaitForChild("PlayerGui")
	local gui = own(new("ScreenGui", {
		Name = "EclipseHatchGui",
		IgnoreGuiInset = true,
		ResetOnSpawn = false,
		DisplayOrder = 50,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		Parent = playerGui,
	}))
	local function fullFrame(color: Color3, z: number): Frame
		return new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = color, BackgroundTransparency = 1, BorderSizePixel = 0, ZIndex = z, Parent = gui })
	end
	-- Edge vignette from four gradient strips (no image assets needed).
	local vignette = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = gui })
	for i, rot in { 90, 270, 0, 180 } do
		local vertical = i <= 2
		local strip = new("Frame", {
			Size = if vertical then UDim2.fromScale(1, 0.35) else UDim2.fromScale(0.3, 1),
			Position = if i == 1 then UDim2.fromScale(0, 0) elseif i == 2 then UDim2.fromScale(0, 0.65) elseif i == 3 then UDim2.fromScale(0, 0) else UDim2.fromScale(0.7, 0),
			BackgroundColor3 = BLACK,
			BorderSizePixel = 0,
			Parent = vignette,
		})
		new("UIGradient", { Rotation = rot, Transparency = seq(0, 0, 1, 1), Parent = strip })
	end
	local vignetteStrips = vignette:GetChildren() :: { Frame }

	local flash = fullFrame(WHITE, 40)
	local fade = fullFrame(BLACK, 45)

	local oddsLuck = textLabel({
		Text = "ECLIPSE LUCK!!!",
		Font = Enum.Font.LuckiestGuy,
		TextColor3 = WHITE,
		Position = UDim2.fromScale(0.5, 0.13),
		Size = UDim2.fromScale(0.5, 0.06),
		TextTransparency = 1,
		ZIndex = 10,
		Parent = gui,
	})
	new("UIGradient", {
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 80, 80)),
			ColorSequenceKeypoint.new(0.5, Color3.fromRGB(255, 220, 80)),
			ColorSequenceKeypoint.new(1, Color3.fromRGB(255, 120, 40)),
		}),
		Parent = oddsLuck,
	})
	local oddsLabel = textLabel({
		Text = "",
		Font = Enum.Font.LuckiestGuy,
		TextColor3 = WHITE,
		Position = UDim2.fromScale(0.5, 0.21),
		Size = UDim2.fromScale(0.4, 0.075),
		ZIndex = 10,
		Parent = gui,
	}, 4)
	local loreLabel = textLabel({
		Text = "",
		Font = Enum.Font.GothamBlack,
		TextColor3 = Color3.fromRGB(255, 214, 160),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.7, 0.045),
		ZIndex = 10,
		Parent = gui,
	}, 0)

	-- Reveal HUD ring with ticks (reference: circular frame around the creature).
	local ring = new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.45),
		Size = UDim2.fromScale(0.8, 0.8),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 2,
		Parent = gui,
	}, {
		new("UIAspectRatioConstraint", {}),
		new("UIScale", {}),
	})
	local ringCircle = new("Frame", {
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = ring,
	}, {
		new("UICorner", { CornerRadius = UDim.new(0.5, 0) }),
		new("UIStroke", { Color = GOLD, Thickness = 2, Transparency = 0.3 }),
	})
	local ticks = new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 2, Parent = ring })
	for i = 1, 72 do
		local a = i / 72 * math.pi * 2
		local long = i % 6 == 0
		new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5 + math.cos(a) * 0.54, 0.5 + math.sin(a) * 0.54),
			Size = UDim2.new(0, 3, if long then 0.05 else 0.025, 0),
			Rotation = math.deg(a) + 90,
			BackgroundColor3 = if long then GOLD else Color3.fromRGB(255, 140, 60),
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = ticks,
		})
	end

	-- Speed lines rushing inward while energy is pulled into the dragon.
	local speedLines: { Frame } = {}
	local lineAngles: { number } = {}
	for i = 1, 36 do
		lineAngles[i] = math.random() * math.pi * 2
		speedLines[i] = new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			BackgroundColor3 = Color3.fromRGB(255, 236, 200),
			BorderSizePixel = 0,
			Visible = false,
			ZIndex = 3,
			Parent = gui,
		})
	end

	local epithet = textLabel({
		Text = pet.Epithet or "",
		Font = Enum.Font.FredokaOne,
		TextColor3 = Color3.fromRGB(255, 214, 120),
		Position = UDim2.fromScale(0.5, 0.6),
		Size = UDim2.fromScale(0.5, 0.04),
		TextTransparency = 1,
		ZIndex = 12,
		Parent = gui,
	}, 2)
	local title = textLabel({
		Text = rarity.Title .. "!!",
		Font = Enum.Font.LuckiestGuy,
		TextColor3 = WHITE,
		Position = UDim2.fromScale(0.5, 0.68),
		Size = UDim2.fromScale(0.62, 0.13),
		TextTransparency = 1,
		ZIndex = 12,
		Parent = gui,
	}, 5)
	local titleGradient = new("UIGradient", {
		Rotation = 90,
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 250, 200)),
			ColorSequenceKeypoint.new(0.45, GOLD),
			ColorSequenceKeypoint.new(0.55, Color3.fromRGB(255, 120, 30)),
			ColorSequenceKeypoint.new(1, Color3.fromRGB(150, 20, 10)),
		}),
		Parent = title,
	})
	local shine = new("UIGradient", {
		Rotation = 20,
		Transparency = seq(0, 1, 0.45, 1, 0.5, 0.2, 0.55, 1, 1, 1),
		Offset = Vector2.new(-1, 0),
		Parent = textLabel({
			Text = title.Text,
			Font = title.Font,
			TextColor3 = WHITE,
			Position = title.Position,
			Size = title.Size,
			TextTransparency = 1,
			ZIndex = 13,
			Name = "TitleShine",
			Parent = gui,
		}, 0),
	})
	local titleShine = shine.Parent :: TextLabel
	local oddsFinal = textLabel({
		Text = "",
		Font = Enum.Font.LuckiestGuy,
		TextColor3 = Color3.fromRGB(255, 70, 110),
		Position = UDim2.fromScale(0.5, 0.775),
		Size = UDim2.fromScale(0.36, 0.055),
		TextTransparency = 1,
		ZIndex = 12,
		Parent = gui,
	}, 3)
	local nameLabel = textLabel({
		Text = string.upper(pet.DisplayName),
		Font = Enum.Font.FredokaOne,
		TextColor3 = WHITE,
		Position = UDim2.fromScale(0.5, 0.85),
		Size = UDim2.fromScale(0.7, 0.065),
		TextTransparency = 1,
		ZIndex = 12,
		Parent = gui,
	}, 4)
	local continueLabel = textLabel({
		Text = if UserInputService.TouchEnabled then "TAP TO CONTINUE" else "CLICK TO CONTINUE",
		Font = Enum.Font.FredokaOne,
		TextColor3 = Color3.fromRGB(230, 220, 255),
		Position = UDim2.fromScale(0.5, 0.94),
		Size = UDim2.fromScale(0.3, 0.03),
		TextTransparency = 1,
		ZIndex = 12,
		Parent = gui,
	}, 2)

	------------------------------------------------------------------ sound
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

	------------------------------------------------------------------ hide HUD, lock controls
	local coreTypes = { Enum.CoreGuiType.PlayerList, Enum.CoreGuiType.Backpack, Enum.CoreGuiType.Chat, Enum.CoreGuiType.Health, Enum.CoreGuiType.EmotesMenu }
	local coreState: { [Enum.CoreGuiType]: boolean } = {}
	for _, ct in coreTypes do
		coreState[ct] = StarterGui:GetCoreGuiEnabled(ct)
		pcall(StarterGui.SetCoreGuiEnabled, StarterGui, ct, false)
	end
	local controls: any = nil
	pcall(function()
		local playerModule = require(player:WaitForChild("PlayerScripts"):WaitForChild("PlayerModule") :: ModuleScript) :: any
		controls = playerModule:GetControls()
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
	camera.CameraType = Enum.CameraType.Scriptable

	------------------------------------------------------------------ timeline state
	local shake = 0
	local fovPunch = 0
	local eggPulse = 0
	local beatIndex = 0
	local dragonLunge = 0
	local finished = false
	local canSkip = false
	local shards: { { part: Part, vel: Vector3, spin: Vector3, born: number } } = {}
	local coins: { { part: Part, vel: Vector3, spin: Vector3, born: number } } = {}
	local shockwaves: { { part: Part, born: number, life: number, from: number, to: number } } = {}

	local function setDragonVisible(visibleEyesOnly: boolean)
		for _, p in dragonParts do
			p.Transparency = if visibleEyesOnly and p ~= dragonEyes then 1 else 0
		end
	end
	local function setSilhouette(on: boolean)
		for _, p in dragonParts do
			if p ~= dragonEyes then
				local o = originalStyle[p]
				p.Color = if on then BLACK else o.Color
				p.Material = if on then Enum.Material.SmoothPlastic else o.Material
			end
		end
	end

	local function shockwave(size: number, life: number, material: Enum.Material, color: Color3, shape: Enum.PartType)
		local cf = core.CFrame
		if shape == Enum.PartType.Cylinder then
			cf = cf * CFrame.Angles(0, 0, math.rad(90)) -- flat disc lying in the ground plane
		end
		local p = fxPart({ Shape = shape, Size = Vector3.one, CFrame = cf, Color = color, Material = material, Parent = stage })
		table.insert(shockwaves, { part = p, born = os.clock(), life = life, from = 1, to = size })
	end

	local events: { { At: number, Fn: () -> () } } = {}
	local function at(time: number, fn: () -> ())
		table.insert(events, { At = time, Fn = fn })
	end

	-- Sound cues
	if track then
		at(0, function()
			(track :: Sound):Play()
		end)
	else
		for i, f in Config.Sounds.Fallback do
			at(T[f.Cue], function()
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
		shake = math.max(shake, 0.6)
		fovPunch = -6
		eggPulse = 1
		sparks:Emit(25)
		keyLight.Brightness = 1.5
	end)

	for i, beat in T.Heartbeats do
		at(beat, function()
			beatIndex = i
			eggPulse = 1
			shake = math.max(shake, 0.25 + i * 0.08)
			fovPunch = -2.5 - i * 0.5
			sparks:Emit(6 + i * 4)
			oddsLabel.Text = T.OddsSteps[i] or ""
			setScale(oddsLabel, 1.7)
			local steps = #T.Heartbeats
			oddsLabel.TextColor3 = WHITE:Lerp(Color3.fromRGB(255, 60, 60), (i - 1) / (steps - 1))
			if i >= 4 then
				oddsLuck.TextTransparency = 0
				setScale(oddsLuck, 1.4)
			end
		end)
	end

	-- The sun is eaten: hard cut to black, egg shatters into glowing shards.
	at(T.Eclipse, function()
		for _, s in voidSlabs do
			s.Transparency = 0
		end
		flash.BackgroundTransparency = 0.1
		shake = math.max(shake, 1.2)
		fovPunch = 8
		oddsLabel.Visible = false
		oddsLuck.Visible = false
		keyLight.Brightness = 0
		local center = egg:GetPivot().Position + Vector3.new(0, 2, 0)
		for i = 1, 18 do
			local dir = Vector3.new(math.random() - 0.5, math.random() * 0.8, math.random() - 0.5).Unit
			local p = fxPart({
				Size = Vector3.new(0.5 + math.random() * 0.8, 0.12, 0.4 + math.random() * 0.7),
				CFrame = CFrame.new(center + dir * 1.2) * CFrame.Angles(math.random() * 6, math.random() * 6, 0),
				Color = if i % 3 == 0 then GOLD else EMBER,
				Parent = stage,
			})
			table.insert(shards, { part = p, vel = dir * (10 + math.random() * 14), spin = Vector3.new(math.random() * 8, math.random() * 8, 0), born = os.clock() })
		end
		egg:Destroy()
		ash.Rate = 18
		cc.Contrast = 0.25
		cc.Saturation = -0.15
		camera.CFrame = CFrame.lookAt((STAGE * CFrame.new(0, 4.2, 19)).Position, (STAGE * CFrame.new(0, 3.6, 0)).Position)
	end)

	-- Typed lore lines.
	for li, line in T.Lore do
		local text: string = line.Text
		local nextAt = if T.Lore[li + 1] then T.Lore[li + 1].At else T.Eyes
		for c = 1, #text do
			at(line.At + (c - 1) * T.TypeInterval, function()
				loreLabel.Text = string.sub(text, 1, c)
				setTextAlpha(loreLabel, 0)
			end)
		end
		at(nextAt - 0.2, function()
			loreLabel.Text = ""
		end)
	end

	at(T.Eyes, function()
		setDragonVisible(true)
		if dragonEyes then
			dragonEyes.Transparency = 1
		end
	end)

	at(T.Silhouette, function()
		setSilhouette(true)
		setDragonVisible(false)
		for _, b in rays do
			b.Enabled = true
		end
		rimLight.Brightness = 6
		shake = math.max(shake, 0.5)
		fovPunch = -4
	end)

	at(T.Outline, function()
		highlight.Enabled = true
		suction.Rate = 220
		for _, l in speedLines do
			l.Visible = true
		end
	end)

	-- BURST: full-colour reveal.
	at(T.Burst, function()
		setSilhouette(false)
		suction.Rate = 0
		for _, l in speedLines do
			l.Visible = false
		end
		flash.BackgroundTransparency = 0
		blur.Size = 28
		shake = math.max(shake, 2.2)
		fovPunch = 16
		sparks:Emit(160)
		fire:Emit(40)
		smoke:Emit(26)
		embers.Rate = 30
		ash.Rate = 0
		keyLight.Brightness = 3.5
		rimLight.Brightness = 3
		bloom.Intensity = 1.6
		shockwave(70, 0.7, Enum.Material.ForceField, GOLD, Enum.PartType.Ball)
		shockwave(90, 0.9, Enum.Material.Neon, Color3.fromRGB(255, 200, 120), Enum.PartType.Cylinder)
		shockwave(24, 0.35, Enum.Material.Neon, WHITE, Enum.PartType.Ball)
		cc.Saturation = 0.2
		cc.Contrast = 0.15
	end)

	at(T.Roar, function()
		dragonLunge = 1
		shake = math.max(shake, 1.6)
		fovPunch = 6
		fire:Emit(20)
	end)

	at(T.Jackpot, function()
		title.TextTransparency = 0
		titleShine.TextTransparency = 0
		setScale(title, 3)
		epithet.TextTransparency = 0
		ring.Visible = true
		setScale(ring, 1.6)
		shake = math.max(shake, 0.8)
		sparks:Emit(80)
		-- Coin rain between camera and dragon.
		local cf = camera.CFrame
		for i = 1, 70 do
			local depth = 5 + math.random() * 10
			local x = (math.random() - 0.5) * depth * 1.4
			local p = fxPart({
				Shape = Enum.PartType.Cylinder,
				Material = Enum.Material.Foil,
				Size = Vector3.new(0.16, 1.1, 1.1),
				CFrame = cf * CFrame.new(x, depth * 0.55 + math.random() * 6, -depth) * CFrame.Angles(math.random() * 6, math.random() * 6, 0),
				Color = GOLD,
				Reflectance = 0.25,
				Parent = stage,
			})
			table.insert(coins, {
				part = p,
				vel = cf:VectorToWorldSpace(Vector3.new((math.random() - 0.5) * 3, -4 - math.random() * 6, 0)),
				spin = Vector3.new(math.random() * 10, math.random() * 6, 0),
				born = os.clock() + i * 0.012,
			})
		end
	end)

	at(T.Name, function()
		nameLabel.TextTransparency = 0
		setScale(nameLabel, 1.5)
		oddsFinal.TextTransparency = 0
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
		if
			canSkip
			and (
				input.UserInputType == Enum.UserInputType.MouseButton1
				or input.UserInputType == Enum.UserInputType.Touch
				or input.KeyCode == Enum.KeyCode.ButtonA
				or input.KeyCode == Enum.KeyCode.Space
			)
		then
			finished = true
		end
	end)

	------------------------------------------------------------------ per-frame
	local start = os.clock()
	local nextEvent = 1
	local noiseSeed = math.random() * 100
	local finalOddsText = formatOdds(displayChance)
	local finalOddsValue = 1 / math.max(displayChance, 1e-12)

	local function update(dt: number)
		local t = os.clock() - start
		while events[nextEvent] and t >= events[nextEvent].At do
			local ev = events[nextEvent]
			nextEvent += 1
			-- One broken beat must not stall the whole cinematic.
			local ok, err = pcall(function()
				ev.Fn()
			end)
			if not ok then
				warn("[EclipseEgg] hatch event failed:", err)
			end
		end
		local now = os.clock()
		local k = 1 - math.exp(-dt * 10)

		-- Egg: drop, wobble harder with every heartbeat.
		if egg.Parent then
			local drop = easeOutCubic(span(t, 0, T.Land))
			local y = lerp(14, 0, drop * drop)
			local p = span(t, T.BuildStart, T.Eclipse)
			local amp = math.rad(lerp(3, 24, p * p)) * if t >= T.BuildStart then 1 else 0.2
			local freq = lerp(7, 26, p)
			local wobble = CFrame.Angles(math.sin(t * freq) * amp, 0, math.cos(t * freq * 1.31) * amp * 0.7)
			egg:PivotTo(STAGE * CFrame.new(0, y, 0) * CFrame.Angles(0, t * 0.8, 0) * wobble)
			eggPulse = math.max(0, eggPulse - dt * 5)
			egg:ScaleTo(eggScale * (1 + eggPulse * 0.09 + p * 0.1))
			if eggCracks then
				local heat = clamp01(p + eggPulse * 0.5)
				eggCracks.Color = EMBER:Lerp(Color3.fromRGB(255, 245, 220), heat)
			end
		end

		-- Odds label pop + glitch on the final "???????" step.
		local oddsScale = oddsLabel:FindFirstChildOfClass("UIScale")
		if oddsScale then
			oddsScale.Scale = lerp(oddsScale.Scale, 1, k * 1.6)
		end
		local luckScale = oddsLuck:FindFirstChildOfClass("UIScale")
		if luckScale then
			luckScale.Scale = lerp(luckScale.Scale, 1 + math.sin(t * 14) * 0.04, k)
		end
		if beatIndex == #T.Heartbeats and oddsLabel.Visible then
			oddsLabel.Position = UDim2.fromScale(0.5 + (math.random() - 0.5) * 0.012, 0.21 + (math.random() - 0.5) * 0.01)
			oddsLabel.TextColor3 = if math.random() < 0.5 then Color3.fromRGB(255, 40, 60) else Color3.fromRGB(255, 220, 220)
		end

		-- Flash decay.
		flash.BackgroundTransparency = math.min(1, flash.BackgroundTransparency + dt * 2.2)
		blur.Size = math.max(0, blur.Size - dt * 60)
		bloom.Intensity = lerp(bloom.Intensity, 0.9, k * 0.3)

		-- Vignette: soft during build, heavy in the dark, warm-tinted after the reveal.
		local vig = if t < T.Eclipse then lerp(0.75, 0.35, span(t, T.BuildStart, T.Eclipse)) else 0.15
		for _, strip in vignetteStrips do
			strip.BackgroundTransparency = vig
			strip.BackgroundColor3 = if t >= T.Burst then Color3.fromRGB(60, 18, 0) else BLACK
		end

		-- Lore fades in/out softly.
		if t >= T.Eyes - 0.2 then
			setTextAlpha(loreLabel, 1)
		end

		-- Eyes open in the dark.
		if dragonEyes and t >= T.Eyes and t < T.Silhouette then
			dragonEyes.Transparency = 1 - easeOutCubic(span(t, T.Eyes, T.Eyes + 0.7))
		end

		-- Eclipse disc + corona grow in for the silhouette, flare at the burst.
		local sunGrow = easeOutBack(span(t, T.Silhouette, T.Silhouette + 0.6))
		local flare = if t >= T.Burst then 1 + 0.25 * math.exp(-(t - T.Burst) * 3) else 1
		sun.Size = Vector3.one * 30 * sunGrow
		local coronaSize = 33.5 * sunGrow * flare + math.sin(t * 9) * 0.3 * sunGrow
		corona.Size = Vector3.new(0.2, coronaSize, coronaSize)
		rayHub.CFrame = sunCF * CFrame.new(0, 0, -1) * CFrame.Angles(0, 0, t * 0.12)
		local rayAlpha = if t < T.Burst then lerp(1, 0.55, span(t, T.Silhouette, T.Outline)) else lerp(0.2, 0.45, span(t, T.Burst, T.Burst + 2))
		for _, b in rays do
			b.Transparency = seq(0, rayAlpha, 1, 1)
		end

		-- Gold outline traces in, then burns off after the burst.
		if highlight.Enabled then
			local o = if t < T.Burst then 1 - span(t, T.Outline, T.Outline + 0.4) else span(t, T.Burst, T.Burst + 1.2)
			highlight.OutlineTransparency = o
			highlight.FillTransparency = if t < T.Burst then 0.75 + 0.2 * math.sin(t * 30) else 1
		end

		-- Speed lines rushing inward.
		if t >= T.Outline and t < T.Burst then
			for i, l in speedLines do
				local phase = ((t * 2.2 + i * 0.137) % 1)
				local a = lineAngles[i]
				local r = lerp(0.75, 0.12, phase)
				l.Position = UDim2.fromScale(0.5 + math.cos(a) * r, 0.45 + math.sin(a) * r * 1.6)
				l.Size = UDim2.fromOffset(lerp(160, 30, phase), 2)
				l.Rotation = math.deg(a)
				l.BackgroundTransparency = lerp(0.9, 0.2, phase)
			end
			shake = math.max(shake, lerp(0.2, 0.9, span(t, T.Outline, T.Burst)))
		end

		-- Dragon: tremble before the burst, rear and lunge on the roar, then breathe.
		if t >= T.Eyes then
			dragonLunge = math.max(0, dragonLunge - dt * 1.1)
			local lungeCurve = math.sin(dragonLunge * math.pi) -- 0 -> 1 -> 0
			local tremble = if t < T.Burst then span(t, T.Outline, T.Burst) * 0.08 else 0
			local idle = if t >= T.Burst then math.sin(t * 2) * 0.12 else 0
			local cf = dragonBase
				* CFrame.new((math.random() - 0.5) * tremble, idle, -lungeCurve * 1.6)
				* CFrame.Angles(-lungeCurve * 0.18, 0, 0)
			dragon:PivotTo(cf)
			MeshBuilder.spinHalo(dragon, t * 1.4)
			if dragonEyes and t >= T.Burst then
				dragonEyes.Color = (rarity.Glow :: Color3):Lerp(WHITE, 0.4 + 0.4 * math.sin(t * 6))
			end
		end

		-- Shards, coins (simple ballistic), shockwaves.
		for i = #shards, 1, -1 do
			local s = shards[i]
			local age = now - s.born
			s.vel += Vector3.new(0, -30, 0) * dt
			s.part.CFrame = (s.part.CFrame + s.vel * dt) * CFrame.Angles(s.spin.X * dt, s.spin.Y * dt, 0)
			s.part.Transparency = span(age, 0.6, 1.4)
			if age > 1.4 then
				s.part:Destroy()
				table.remove(shards, i)
			end
		end
		for i = #coins, 1, -1 do
			local c = coins[i]
			local age = now - c.born
			if age >= 0 then
				c.vel += Vector3.new(0, -18, 0) * dt
				c.part.CFrame = (c.part.CFrame + c.vel * dt) * CFrame.Angles(c.spin.X * dt, c.spin.Y * dt, 0)
				if age > 3.5 then
					c.part:Destroy()
					table.remove(coins, i)
				end
			end
		end
		for i = #shockwaves, 1, -1 do
			local w = shockwaves[i]
			local p = span(now - w.born, 0, w.life)
			local size = lerp(w.from, w.to, easeOutCubic(p))
			w.part.Size = if w.part.Shape == Enum.PartType.Cylinder then Vector3.new(0.3, size, size) else Vector3.one * size
			w.part.Transparency = p
			if p >= 1 then
				w.part:Destroy()
				table.remove(shockwaves, i)
			end
		end

		-- Jackpot text: slam in, shimmer, odds roll up like a slot counter.
		if t >= T.Jackpot then
			local s = title:FindFirstChildOfClass("UIScale")
			if s then
				s.Scale = lerp(s.Scale, 1 + math.sin(t * 5) * 0.03, k * 1.4)
				setScale(titleShine, s.Scale)
			end
			titleGradient.Rotation = 90 + math.sin(t * 2) * 8
			shine.Offset = Vector2.new(((t - T.Jackpot) * 0.9 % 2) - 1, 0)
			local rs = ring:FindFirstChildOfClass("UIScale")
			if rs then
				rs.Scale = lerp(rs.Scale, 1, k)
			end
			ticks.Rotation = t * 8
			ringCircle.Rotation = -t * 4
		end
		if t >= T.Name then
			local roll = easeOutCubic(span(t, T.Name, T.Name + 1))
			oddsFinal.Text = if roll < 1 then formatOdds(1 / math.max(1, finalOddsValue ^ roll)) else finalOddsText
			local ns = nameLabel:FindFirstChildOfClass("UIScale")
			if ns then
				ns.Scale = lerp(ns.Scale, 1, k)
			end
		end
		if canSkip then
			setTextAlpha(continueLabel, 0.25 + 0.35 * (1 + math.sin(t * 4)))
		end

		-- Colour grade through the beats.
		if t < T.Eclipse then
			local p = span(t, T.BuildStart, T.Eclipse)
			cc.TintColor = WHITE:Lerp(Color3.fromRGB(255, 205, 170), p)
			cc.Saturation = lerp(0, 0.2, p)
			cc.Brightness = -0.05 * p
		elseif t >= T.Burst then
			cc.Brightness = 0.25 * math.exp(-(t - T.Burst) * 4)
			cc.TintColor = Color3.fromRGB(255, 236, 214)
		end

		-- Camera: egg framing until the eclipse, then the creature; shake and FOV punches on top.
		local camCF: CFrame
		if t < T.Eclipse then
			local push = span(t, T.BuildStart, T.Eclipse)
			camCF = CFrame.lookAt((STAGE * CFrame.new(0, 3.4, lerp(13, 10.5, push))).Position, (STAGE * CFrame.new(0, 2.4, 0)).Position)
		else
			local push = if t < T.Burst then span(t, T.Eyes, T.Burst) else 1 - span(t, T.Burst, T.Burst + 2) * 0.3
			camCF = CFrame.lookAt((STAGE * CFrame.new(0, 4.4, lerp(21, 17, push))).Position, (STAGE * CFrame.new(0, 4.2, 0)).Position)
		end
		shake = math.max(0, shake - dt * 1.8 * math.max(shake, 0.4))
		local n = t * 22
		local offset = Vector3.new(
			math.noise(n, noiseSeed, 0),
			math.noise(noiseSeed, n, 0),
			0
		) * shake * 0.6
		local roll = math.noise(n * 0.7, 0, noiseSeed) * shake * 0.05
		camera.CFrame = camCF * CFrame.new(offset) * CFrame.Angles(0, 0, roll)
		fovPunch = lerp(fovPunch, 0, k * 0.8)
		local baseFov = if t < T.Eclipse then 62 elseif t < T.Burst then lerp(60, 48, span(t, T.Outline, T.Burst)) else 58
		camera.FieldOfView = baseFov + fovPunch
	end

	RunService:BindToRenderStep("EclipseHatch", Enum.RenderPriority.Camera.Value + 1, update)
	while not finished and os.clock() - start < T.Duration + 15 do
		task.wait()
	end

	------------------------------------------------------------------ outro
	inputConn:Disconnect()
	local outStart = os.clock()
	while os.clock() - outStart < 0.35 do
		fade.BackgroundTransparency = 1 - (os.clock() - outStart) / 0.35
		task.wait()
	end
	fade.BackgroundTransparency = 0
	RunService:UnbindFromRenderStep("EclipseHatch")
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
	for _, inst in cleanup do
		if inst ~= gui then
			inst:Destroy()
		end
	end
	-- Fade back in over the restored view.
	local inStart = os.clock()
	for _, child in gui:GetChildren() do
		if child ~= fade then
			child:Destroy()
		end
	end
	while os.clock() - inStart < 0.4 do
		fade.BackgroundTransparency = (os.clock() - inStart) / 0.4
		task.wait()
	end
	gui:Destroy()
	playing = false
end

return HatchCinematic
