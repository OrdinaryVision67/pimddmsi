--!strict
-- Draws equipped pets for every player: the imported dragon floating behind the right shoulder,
-- wings beating, tail swishing and halo turning (Rig "Idle" clip from PetMotion.json).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("EclipseEgg")
local Config = require(Shared:WaitForChild("Config"))
local Assets = require(Shared:WaitForChild("Assets"))
local Rig = require(Shared:WaitForChild("Rig"))
local Diag = require(script.Parent:WaitForChild("Diag"))

type Follower = { model: Model, petId: string, rig: any, cf: CFrame?, t: number, warned: boolean? }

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
	local rig = Rig.new(model, pet.Model)
	followers[player] = { model = model, petId = petId :: string, rig = rig, cf = nil, t = math.random() * 10 }
	if player == Players.LocalPlayer then
		Diag.set("Follower", (if rig:hasBones() then "animated with bones, " else "NO BONES (rigid fallback), ") .. Diag.describe(model), not rig:hasBones())
	end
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
		for player, f in followers do
			local character = player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root then
				local target = root.CFrame * CFrame.new(4, -1.2, 4.5)
				local current = f.cf or target
				local nextCF = current:Lerp(target, 1 - math.exp(-dt * 6))
				local speed = (nextCF.Position - current.Position).Magnitude / math.max(dt, 1e-3)
				f.cf = nextCF
				-- Beat the wings faster and lean into the flight while following a moving player.
				local effort = math.clamp(speed / 24, 0, 1)
				f.t += dt * (1 + effort * 0.9)
				local lean = CFrame.Angles(-0.22 * effort, 0, 0)
				local ok, err = pcall(function()
					f.rig:apply(Rig.sample("Idle", f.t), nextCF * lean, dt)
				end)
				if not ok then
					if not f.warned then
						f.warned = true
						Diag.set("Pet animation", "ERROR " .. tostring(err), true)
					end
					f.model:PivotTo(nextCF)
				end
			end
		end
	end)
end

return PetFollow
