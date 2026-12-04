--!strict
-- Eclipse Egg client: puts the imported egg on its stand, runs pet followers, plays the hatch.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local Assets = require(Shared:WaitForChild("Assets"))
local Version = require(Shared:WaitForChild("Version"))
local HatchCinematic = require(script.Parent:WaitForChild("HatchCinematic"))
local PetFollow = require(script.Parent:WaitForChild("PetFollow"))
local Diag = require(script.Parent:WaitForChild("Diag"))

local player = Players.LocalPlayer
local remotes = ReplicatedStorage:WaitForChild("EclipseEggRemotes")
local hatchResult = remotes:WaitForChild("HatchResult") :: RemoteEvent
local hatchFailed = remotes:WaitForChild("HatchFailed") :: RemoteEvent

print(`[EclipseEgg] client {Version.Version}`)
Diag.set("Version", Version.Version)

PetFollow.start()

local displayEgg: Model? = nil
local standBase: CFrame? = nil

-- Egg on the stand: gently floating, cracks pulsing.
local function showDisplayEgg()
	local stand = Workspace:WaitForChild("EclipseEggStandModel")
	local anchor = stand:WaitForChild("EggAnchor") :: BasePart
	local base = anchor.CFrame * CFrame.new(0, -anchor.Size.Y / 2, 0)
	standBase = base
	local template = Assets.get(Config.Egg.Model, 15)
	if template then
		Diag.set("Egg model", "found, " .. Diag.describe(template))
	else
		Diag.set("Egg model", "NOT FOUND in ReplicatedStorage.EclipseEggAssets. Import assets/models/EclipseEgg.fbx (File > Import 3D).", true)
		template = Assets.placeholder(Config.Egg.Model)
		-- Say so in the world too.
		local notice = Instance.new("BillboardGui")
		notice.Name = "ImportNotice"
		notice.Size = UDim2.fromScale(16, 3.2)
		notice.StudsOffsetWorldSpace = Vector3.new(0, 9.5, 0)
		notice.LightInfluence = 0
		notice.MaxDistance = 120
		local text = Instance.new("TextLabel")
		text.Size = UDim2.fromScale(1, 1)
		text.BackgroundColor3 = Color3.fromRGB(60, 10, 10)
		text.BackgroundTransparency = 0.2
		text.Font = Enum.Font.GothamBold
		text.TextScaled = true
		text.TextColor3 = Color3.fromRGB(255, 220, 120)
		text.Text = "PLACEHOLDER: models not imported yet.\nStop, then File > Import 3D:\nassets/models/EclipseEgg.fbx and EclipseRequiemDragon.fbx"
		text.Parent = notice
		notice.Parent = anchor
	end
	assert(template)
	local egg = template:Clone()
	Assets.setHeight(egg, Config.Egg.StandHeight)
	egg.Name = "EclipseDisplayEgg"
	egg:PivotTo(base)
	egg.Parent = stand
	displayEgg = egg
	local glow: { BasePart } = {}
	local visible = 0
	for _, d in egg:GetDescendants() do
		if d:IsA("BasePart") then
			if d:GetAttribute("EclipseGlow") then
				table.insert(glow, d)
			end
			if d.Transparency < 1 then
				visible += 1
			end
		end
	end
	local bbCF, bbSize = egg:GetBoundingBox()
	local offset = bbCF.Position - base.Position
	Diag.set(
		"Egg on stand",
		string.format(
			"%d visible parts, size %.1f x %.1f x %.1f, centre is %.1f studs from the stand top",
			visible, bbSize.X, bbSize.Y, bbSize.Z, offset.Magnitude
		),
		visible == 0 or bbSize.Y < 1 or bbSize.Y > 30 or offset.Magnitude > 20
	)
	RunService.RenderStepped:Connect(function()
		if egg.Parent == nil then
			return -- hidden while the hatch plays
		end
		local t = os.clock()
		egg:PivotTo(base * CFrame.new(0, 0.15 + math.sin(t * 1.6) * 0.12, 0) * CFrame.Angles(0, math.sin(t * 0.4) * 0.25, 0))
		local pulse = (math.sin(t * 3) + 1) / 2
		for _, g in glow do
			g.Color = Color3.fromRGB(255, 110, 20):Lerp(Color3.fromRGB(255, 210, 120), pulse)
		end
	end)
end
task.spawn(function()
	local ok, err = pcall(showDisplayEgg :: any)
	if not ok then
		Diag.set("Egg on stand", "ERROR " .. tostring(err), true)
	end
end)

-- Preload the dragon so the first hatch starts instantly.
task.spawn(function()
	for id, pet in Config.Pets do
		local name = (pet :: any).Model
		local ok, result = pcall(Assets.get, name, 15)
		if not ok then
			Diag.set("Pet model", "ERROR " .. tostring(result), true)
		elseif result then
			Diag.set("Pet model", "found, " .. Diag.describe(result))
		else
			Diag.set("Pet model", `NOT FOUND. Import assets/models/{name}.fbx (File > Import 3D).`, true)
		end
	end
end)

local function toast(message: string)
	local gui = Instance.new("ScreenGui")
	gui.Name = "EclipseEggToast"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 40
	local label = Instance.new("TextLabel")
	label.AnchorPoint = Vector2.new(0.5, 0)
	label.Position = UDim2.fromScale(0.5, 0.12)
	label.Size = UDim2.fromScale(0.42, 0.06)
	label.BackgroundColor3 = Color3.fromRGB(40, 12, 20)
	label.BackgroundTransparency = 0.15
	label.Font = Enum.Font.FredokaOne
	label.TextScaled = true
	label.TextColor3 = Color3.fromRGB(255, 140, 140)
	label.Text = message
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.3, 0)
	corner.Parent = label
	local pad = Instance.new("UIPadding")
	pad.PaddingTop = UDim.new(0.15, 0)
	pad.PaddingBottom = UDim.new(0.15, 0)
	pad.Parent = label
	label.Parent = gui
	gui.Parent = player:WaitForChild("PlayerGui")
	task.delay(2, function()
		local tween = TweenService:Create(label, TweenInfo.new(0.4), { TextTransparency = 1, BackgroundTransparency = 1 })
		tween:Play()
		tween.Completed:Wait()
		gui:Destroy()
	end)
end

hatchFailed.OnClientEvent:Connect(function(message: string)
	toast(message)
end)

hatchResult.OnClientEvent:Connect(function(result)
	local base = standBase
	if not base then
		local stand = Workspace:FindFirstChild("EclipseEggStandModel")
		local anchor = stand and stand:FindFirstChild("EggAnchor") :: BasePart?
		base = if anchor then anchor.CFrame * CFrame.new(0, -anchor.Size.Y / 2, 0) else CFrame.new()
	end
	local ok, err = pcall(function()
		HatchCinematic.play(result, { base = base :: CFrame, displayEgg = displayEgg })
	end)
	if not ok then
		Diag.set("Hatch", "ERROR " .. tostring(err), true)
		HatchCinematic.reset()
		if displayEgg and displayEgg.Parent == nil then
			displayEgg.Parent = Workspace:FindFirstChild("EclipseEggStandModel")
		end
	end
end)
