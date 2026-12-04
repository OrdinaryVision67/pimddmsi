--!strict
-- Coins + owned pets per player, shown as leaderstats and saved to a DataStore.

local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage:WaitForChild("EclipseEgg"):WaitForChild("Config"))

export type Data = {
	Coins: number,
	Pets: { string },
	Equipped: string?,
	Hatches: number,
}

local PlayerData = {}

local sessions: { [Player]: Data } = {}
local loaded = Instance.new("BindableEvent")
local isStudio = RunService:IsStudio()
local saving = not isStudio or Config.Data.SaveInStudio

local store: DataStore? = nil
if saving then
	local ok, result = pcall(DataStoreService.GetDataStore, DataStoreService, Config.Data.DataStoreName)
	if ok then
		store = result
	else
		warn("[EclipseEgg] DataStore unavailable, progress will not save:", result)
	end
end

local function key(player: Player): string
	return "player_" .. player.UserId
end

local function load(player: Player): Data
	local starting = if isStudio then Config.Data.StudioStartingCoins else Config.Data.StartingCoins
	local data: Data = { Coins = starting, Pets = {}, Equipped = nil, Hatches = 0 }
	if store then
		local ok, saved = pcall(store.GetAsync, store, key(player))
		if ok and type(saved) == "table" then
			data.Coins = tonumber(saved.Coins) or data.Coins
			data.Pets = if type(saved.Pets) == "table" then saved.Pets else {}
			data.Equipped = if type(saved.Equipped) == "string" then saved.Equipped else nil
			data.Hatches = tonumber(saved.Hatches) or 0
		elseif not ok then
			warn("[EclipseEgg] Failed to load data for", player.Name, saved)
		end
	end
	return data
end

local function save(player: Player)
	local data = sessions[player]
	if not (store and data) then
		return
	end
	local ok, err = pcall(store.SetAsync, store, key(player), data)
	if not ok then
		warn("[EclipseEgg] Failed to save data for", player.Name, err)
	end
end

local function setupLeaderstats(player: Player, data: Data)
	local stats: Instance = player:FindFirstChild("leaderstats") or Instance.new("Folder")
	stats.Name = "leaderstats"
	local coins = (stats:FindFirstChild("Coins") or Instance.new("IntValue")) :: IntValue
	coins.Name = "Coins"
	coins.Value = data.Coins
	coins.Parent = stats
	stats.Parent = player
end

local function onPlayerAdded(player: Player)
	local data = load(player)
	if not player.Parent then
		return
	end
	sessions[player] = data
	setupLeaderstats(player, data)
	if data.Equipped then
		player:SetAttribute("EquippedPet", data.Equipped)
	end
	loaded:Fire(player)
end

function PlayerData.get(player: Player): Data?
	return sessions[player]
end

-- Waits up to `timeout` seconds for a player's data to finish loading.
function PlayerData.waitFor(player: Player, timeout: number?): Data?
	local deadline = os.clock() + (timeout or 10)
	while not sessions[player] and player.Parent and os.clock() < deadline do
		task.wait(0.1)
	end
	return sessions[player]
end

function PlayerData.addCoins(player: Player, amount: number)
	local data = sessions[player]
	if not data then
		return
	end
	data.Coins += amount
	local stats = player:FindFirstChild("leaderstats")
	local coins = stats and stats:FindFirstChild("Coins") :: IntValue?
	if coins then
		coins.Value = data.Coins
	end
end

function PlayerData.addPet(player: Player, petId: string)
	local data = sessions[player]
	if data then
		table.insert(data.Pets, petId)
		data.Hatches += 1
	end
end

function PlayerData.equip(player: Player, petId: string?)
	local data = sessions[player]
	if data then
		data.Equipped = petId
	end
	player:SetAttribute("EquippedPet", petId)
end

function PlayerData.start()
	Players.PlayerAdded:Connect(onPlayerAdded)
	for _, player in Players:GetPlayers() do
		task.spawn(onPlayerAdded, player)
	end
	Players.PlayerRemoving:Connect(function(player)
		save(player)
		sessions[player] = nil
	end)
	game:BindToClose(function()
		for _, player in Players:GetPlayers() do
			task.spawn(save, player)
		end
		task.wait(2)
	end)
	task.spawn(function()
		while true do
			task.wait(120)
			for _, player in Players:GetPlayers() do
				task.spawn(save, player)
			end
		end
	end)
end

return PlayerData
