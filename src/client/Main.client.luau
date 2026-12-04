--!strict
-- Eclipse Egg client: draws the egg on its stand, runs pet followers and plays the hatch cinematic.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local MeshBuilder = require(Shared:WaitForChild("MeshBuilder"))
local HatchCinematic = require(script.Parent:WaitForChild("HatchCinematic"))
local PetFollow = require(script.Parent:WaitForChild("PetFollow"))

local player = Players.LocalPlayer
local remotes = ReplicatedStorage:WaitForChild("EclipseEggRemotes")
local hatchResult = remotes:WaitForChild("HatchResult") :: RemoteEvent
local hatchFailed = remotes:WaitForChild("HatchFailed") :: RemoteEvent

-- Build both meshes up front so the first hatch starts instantly.
task.spawn(function()
	local ok, err = pcall(function()
		MeshBuilder.getTemplate("EclipseEgg")
		for _, pet: any in Config.Pets do
			MeshBuilder.getTemplate(pet.Mesh)
		end
	end)
	if not ok then
		warn("[EclipseEgg] Mesh build failed:", err)
	end
end)

PetFollow.start()

-- Floating egg on the stand.
task.spawn(function()
	local stand = Workspace:WaitForChild("EclipseEggStandModel")
	local anchor = stand:WaitForChild("EggAnchor") :: BasePart
	local egg = MeshBuilder.getTemplate("EclipseEgg"):Clone()
	egg:ScaleTo(Config.Egg.EggScale)
	egg.Parent = stand
	local cracks = egg:FindFirstChild("Cracks") :: BasePart?
	local base = anchor.CFrame * CFrame.new(0, -anchor.Size.Y / 2 + 0.3, 0)

	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Color = ColorSequence.new(Color3.fromRGB(255, 210, 120), Color3.fromRGB(255, 110, 20))
	sparkle.LightEmission = 1
	sparkle.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.25), NumberSequenceKeypoint.new(1, 0) })
	sparkle.Rate = 8
	sparkle.Lifetime = NumberRange.new(1, 2)
	sparkle.Speed = NumberRange.new(0.5, 1.5)
	sparkle.SpreadAngle = Vector2.new(180, 180)
	sparkle.Acceleration = Vector3.new(0, 1.5, 0)
	sparkle.Parent = anchor

	RunService.RenderStepped:Connect(function()
		local t = os.clock()
		egg:PivotTo(base * CFrame.new(0, 0.6 + math.sin(t * 1.6) * 0.25, 0) * CFrame.Angles(0, t * 0.5, math.sin(t * 1.1) * 0.05))
		if cracks then
			local pulse = (math.sin(t * 3) + 1) / 2
			cracks.Color = Color3.fromRGB(255, 90, 10):Lerp(Color3.fromRGB(255, 200, 110), pulse)
		end
	end)
end)

-- Small toast for failed purchases.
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
	label.TextColor3 = Color3.fromRGB(255, 120, 120)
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
	local ok, err = pcall(function()
		HatchCinematic.play(result)
	end)
	if not ok then
		warn("[EclipseEgg] Hatch cinematic failed:", err)
		HatchCinematic.reset()
	end
end)
