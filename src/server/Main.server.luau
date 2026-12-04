--!strict
-- Eclipse Egg server: builds the egg stand, sells hatches, rolls pets and tells the hatching
-- client to play the cinematic. The egg/pet meshes themselves are drawn by each client.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local Timeline = require(Shared:WaitForChild("HatchTimeline")) :: any
local Assets = require(Shared:WaitForChild("Assets"))
local PlayerData = require(script.Parent:WaitForChild("PlayerData"))

local remotes = Instance.new("Folder")
remotes.Name = "EclipseEggRemotes"
local hatchResult = Instance.new("RemoteEvent")
hatchResult.Name = "HatchResult"
hatchResult.Parent = remotes
local hatchFailed = Instance.new("RemoteEvent")
hatchFailed.Name = "HatchFailed"
hatchFailed.Parent = remotes
remotes.Parent = ReplicatedStorage

PlayerData.start()

-- Imported Blender models (File > Import 3D) land in Workspace; keep them as templates instead.
Assets.collectImported()
Workspace.ChildAdded:Connect(function(child)
	task.defer(Assets.collectImported, child)
end)

local function formatNumber(n: number): string
	local s = tostring(math.floor(n))
	return (string.reverse((string.gsub(string.reverse(s), "(%d%d%d)", "%1,")))):gsub("^,", "")
end

local function groundBelow(position: Vector3, ignore: { Instance }): Vector3
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	local hit = Workspace:Raycast(position + Vector3.new(0, 50, 0), Vector3.new(0, -500, 0), params)
	return if hit then hit.Position else position
end

-- Uses a part named "EclipseEggStand" in Workspace as the placement marker if there is one,
-- otherwise places the stand 18 studs in front of the first SpawnLocation.
local function standCFrame(): CFrame
	local marker = Workspace:FindFirstChild("EclipseEggStand")
	if marker and marker:IsA("BasePart") then
		marker.Transparency = 1
		marker.CanCollide = false
		marker.CanQuery = false
		local ground = groundBelow(marker.Position, { marker })
		return CFrame.new(ground) * marker.CFrame.Rotation
	end
	local spawn = Workspace:FindFirstChildWhichIsA("SpawnLocation", true)
	local base = if spawn then spawn.CFrame * CFrame.new(0, 0, -18) else CFrame.new(0, 0, -18)
	local ground = groundBelow(base.Position, if spawn then { spawn } else {})
	-- Face the spawn so the egg's front emblem greets new players.
	local look = if spawn then Vector3.new(spawn.Position.X, ground.Y, spawn.Position.Z) else ground + Vector3.zAxis
	return CFrame.lookAt(ground, look)
end

local function part(props: { [string]: any }): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for k, v in props do
		(p :: any)[k] = v
	end
	return p
end

local function buildStand(): (Model, BasePart)
	local cf = standCFrame()
	local stand = Instance.new("Model")
	stand.Name = "EclipseEggStandModel"

	local base = part({
		Name = "Base",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(1.2, 9, 9),
		CFrame = cf * CFrame.new(0, 0.6, 0) * CFrame.Angles(0, 0, math.rad(90)),
		Color = Color3.fromRGB(22, 16, 30),
		Material = Enum.Material.Slate,
		Parent = stand,
	})
	part({
		Name = "GoldRim",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(0.3, 9.6, 9.6),
		CFrame = cf * CFrame.new(0, 1.15, 0) * CFrame.Angles(0, 0, math.rad(90)),
		Color = Color3.fromRGB(255, 178, 46),
		Material = Enum.Material.Foil,
		Parent = stand,
	})
	part({
		Name = "GlowRing",
		Shape = Enum.PartType.Cylinder,
		Size = Vector3.new(0.35, 6.4, 6.4),
		CFrame = cf * CFrame.new(0, 1.22, 0) * CFrame.Angles(0, 0, math.rad(90)),
		Color = Color3.fromRGB(255, 110, 15),
		Material = Enum.Material.Neon,
		CanCollide = false,
		Parent = stand,
	})
	local anchor = part({
		Name = "EggAnchor",
		Size = Vector3.new(4, 5, 4),
		CFrame = cf * CFrame.new(0, 1.3 + 2.5, 0), -- bottom face = stand top, where the egg sits
		Transparency = 1,
		CanCollide = false,
		Parent = stand,
	})

	local light = Instance.new("PointLight")
	light.Color = Color3.fromRGB(255, 140, 40)
	light.Range = 16
	light.Brightness = 2
	light.Parent = anchor

	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "HatchPrompt"
	prompt.ActionText = "Hatch (" .. formatNumber(Config.Egg.Price) .. " Coins)"
	prompt.ObjectText = Config.Egg.DisplayName
	prompt.HoldDuration = 0.35
	prompt.MaxActivationDistance = Config.Egg.PromptDistance
	prompt.RequiresLineOfSight = false
	prompt.Parent = anchor

	local billboard = Instance.new("BillboardGui")
	billboard.Name = "Label"
	billboard.Size = UDim2.fromScale(7, 2.2)
	billboard.StudsOffsetWorldSpace = Vector3.new(0, 4.8, 0)
	billboard.LightInfluence = 0
	billboard.MaxDistance = 80
	billboard.Parent = anchor
	local title = Instance.new("TextLabel")
	title.BackgroundTransparency = 1
	title.Size = UDim2.fromScale(1, 0.6)
	title.Font = Enum.Font.FredokaOne
	title.TextScaled = true
	title.Text = Config.Egg.DisplayName
	title.TextColor3 = Color3.fromRGB(255, 200, 90)
	title.Parent = billboard
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 2
	stroke.Color = Color3.fromRGB(30, 10, 0)
	stroke.Parent = title
	local price = title:Clone()
	price.Position = UDim2.fromScale(0, 0.6)
	price.Size = UDim2.fromScale(1, 0.4)
	price.Text = formatNumber(Config.Egg.Price) .. " Coins"
	price.TextColor3 = Color3.new(1, 1, 1)
	price.Parent = billboard

	stand.PrimaryPart = base
	stand.Parent = Workspace
	return stand, anchor
end

local function roll(): (string, number)
	local total = 0
	for _, entry in Config.Egg.Pets do
		total += entry.Weight
	end
	local pick = Random.new():NextNumber() * total
	for _, entry in Config.Egg.Pets do
		pick -= entry.Weight
		if pick <= 0 then
			return entry.Pet, entry.Weight / total
		end
	end
	local last = Config.Egg.Pets[#Config.Egg.Pets]
	return last.Pet, last.Weight / total
end

local busy: { [Player]: boolean } = {}

local function hatch(player: Player, anchor: BasePart)
	if busy[player] then
		return
	end
	local data = PlayerData.waitFor(player, 5)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not (data and root) then
		return
	end
	if (root.Position - anchor.Position).Magnitude > Config.Egg.PromptDistance + 6 then
		return
	end
	if data.Coins < Config.Egg.Price then
		hatchFailed:FireClient(player, "Not enough Coins! You need " .. formatNumber(Config.Egg.Price) .. ".")
		return
	end

	busy[player] = true
	PlayerData.addCoins(player, -Config.Egg.Price)
	local petId, chance = roll()
	PlayerData.addPet(player, petId)
	hatchResult:FireClient(player, { Pet = petId, Chance = chance, Egg = Config.Egg.Id })

	-- Equip once the reveal is over so the follower doesn't spoil it.
	task.delay(Timeline.Duration, function()
		busy[player] = nil
		if player.Parent then
			PlayerData.equip(player, petId)
		end
	end)
end

local _, anchor = buildStand()
local prompt = anchor:FindFirstChild("HatchPrompt") :: ProximityPrompt
prompt.Triggered:Connect(function(player)
	hatch(player, anchor)
end)
Players.PlayerRemoving:Connect(function(player)
	busy[player] = nil
end)
