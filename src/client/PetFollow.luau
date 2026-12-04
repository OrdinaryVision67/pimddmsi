--!strict
-- Draws equipped pets for every player: the imported dragon floating behind the right shoulder,
-- wings beating slowly and its halo turning (Rig idle pose).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local Assets = require(Shared:WaitForChild("Assets"))
local Rig = require(Shared:WaitForChild("Rig"))

type Follower = { model: Model, petId: string, rig: any, cf: CFrame? }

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
	local pet = if type(petId) == "string" then Config.Pets[petId] else nil
	if not pet then
		return
	end
	local template = Assets.get(pet.Model, 15) or Assets.placeholder(pet.Model)
	if player:GetAttribute("EquippedPet") ~= petId or not player.Parent then
		return
	end
	local model = template:Clone()
	Assets.setHeight(model, pet.FollowHeight)
	model.Name = player.Name .. "_" .. (petId :: string)
	local light = Instance.new("PointLight")
	light.Color = Config.Rarities[pet.Rarity].Glow
	light.Range = 9
	light.Brightness = 1.2
	light.Parent = model.PrimaryPart
	model.Parent = folder
	followers[player] = { model = model, petId = petId :: string, rig = Rig.new(model, pet.Model), cf = nil }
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
				local phase = t + (player.UserId % 7)
				local target = root.CFrame * CFrame.new(3.4, -1.6 + math.sin(phase * 2.2) * 0.3, 3.2)
				local current = f.cf or target
				current = current:Lerp(target, 1 - math.exp(-dt * 7))
				f.cf = current
				local ok = pcall(function()
					f.rig:pose(Rig.idle(phase), current)
				end)
				if not ok then
					f.model:PivotTo(current)
				end
			end
		end
	end)
end

return PetFollow
