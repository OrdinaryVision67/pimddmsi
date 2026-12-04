--!strict
-- Draws equipped pets for every player: a small floating follower behind the right shoulder.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local MeshBuilder = require(Shared:WaitForChild("MeshBuilder"))

type Follower = { model: Model, petId: string, cf: CFrame? }

local PetFollow = {}

local folder = Instance.new("Folder")
folder.Name = "EclipsePets"
folder.Parent = Workspace

local followers: { [Player]: Follower } = {}

local function despawn(player: Player)
	local f = followers[player]
	if f then
		f.model:Destroy()
		followers[player] = nil
	end
end

local function refresh(player: Player)
	local petId = player:GetAttribute("EquippedPet")
	local current = followers[player]
	if current and current.petId == petId then
		return
	end
	despawn(player)
	local pet = type(petId) == "string" and Config.Pets[petId]
	if not pet then
		return
	end
	local model = MeshBuilder.getTemplate(pet.Mesh):Clone()
	-- Attribute may have changed while the mesh was building.
	if player:GetAttribute("EquippedPet") ~= petId or not player.Parent then
		model:Destroy()
		return
	end
	model:ScaleTo(pet.FollowScale)
	model.Name = player.Name .. "_" .. (petId :: string)
	local light = Instance.new("PointLight")
	light.Color = Config.Rarities[pet.Rarity].Glow
	light.Range = 8
	light.Brightness = 1.2
	light.Parent = model.PrimaryPart
	model.Parent = folder
	followers[player] = { model = model, petId = petId :: string, cf = nil }
end

local function watch(player: Player)
	player:GetAttributeChangedSignal("EquippedPet"):Connect(function()
		task.spawn(refresh, player)
	end)
	task.spawn(refresh, player)
end

function PetFollow.start()
	for _, player in Players:GetPlayers() do
		watch(player)
	end
	Players.PlayerAdded:Connect(watch)
	Players.PlayerRemoving:Connect(despawn)

	RunService.RenderStepped:Connect(function(dt)
		local t = os.clock()
		for player, f in followers do
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root then
				local bob = math.sin(t * 2.4 + player.UserId % 7) * 0.35
				local target = root.CFrame * CFrame.new(3.2, 0.4 + bob, 3.6)
				-- Exponential smoothing keeps it floaty without overshoot.
				local current = f.cf or target
				current = current:Lerp(target, 1 - math.exp(-dt * 7))
				f.cf = current
				f.model:PivotTo(current)
				MeshBuilder.spinHalo(f.model, t * 1.2)
			end
		end
	end)
end

return PetFollow
