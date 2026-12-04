--!strict
-- Tuning for the Eclipse Egg. Server and client both read this.

local Config = {}

Config.Egg = {
	Id = "EclipseEgg",
	DisplayName = "Eclipse Egg",
	Price = 1000,
	-- Weighted pool. Add more pets here; anything not "Requiem" rarity still plays the full cinematic for now.
	Pets = {
		{ Pet = "EclipseRequiemDragon", Weight = 1 },
	},
	PromptDistance = 12,
	EggScale = 1.4, -- size of the egg on its stand
	-- Studio only: odds shown in the reveal while the egg has a single pet (real odds would read "1 IN 1").
	-- Ignored in live servers, where the real weighted odds are always shown.
	StudioDisplayChance = 1 / 10_000_000,
}

Config.Pets = {
	EclipseRequiemDragon = {
		DisplayName = "Eclipse Requiem Dragon",
		Epithet = "DEVOURER OF THE SUN",
		Rarity = "Requiem",
		Mesh = "EclipseRequiemDragon",
		FollowScale = 0.6,
		HatchScale = 2.1,
	},
}

Config.Rarities = {
	Requiem = {
		Title = "REQUIEM",
		Color = Color3.fromRGB(255, 176, 40),
		Glow = Color3.fromRGB(255, 110, 20),
	},
}

-- Blender material name -> Roblox look. Neon parts glow under Bloom.
Config.Materials = {
	Obsidian = { Color = Color3.fromRGB(24, 18, 34), Material = Enum.Material.SmoothPlastic, Reflectance = 0.06 },
	Gold = { Color = Color3.fromRGB(255, 178, 46), Material = Enum.Material.Foil, Reflectance = 0.15 },
	Membrane = { Color = Color3.fromRGB(48, 10, 58), Material = Enum.Material.SmoothPlastic, Reflectance = 0 },
	EyeGlow = { Color = Color3.fromRGB(255, 140, 20), Material = Enum.Material.Neon, Reflectance = 0 },
	Corona = { Color = Color3.fromRGB(255, 190, 70), Material = Enum.Material.Neon, Reflectance = 0 },
	CrackGlow = { Color = Color3.fromRGB(255, 110, 15), Material = Enum.Material.Neon, Reflectance = 0 },
	Bone = { Color = Color3.fromRGB(236, 222, 196), Material = Enum.Material.SmoothPlastic, Reflectance = 0 },
	Void = { Color = Color3.fromRGB(0, 0, 0), Material = Enum.Material.Neon, Reflectance = 0 },
}

Config.Sounds = {
	-- Upload assets/audio/HatchRequiem.ogg (Studio > Asset Manager > Import) and paste its id here,
	-- e.g. "rbxassetid://1234567890". It is mixed to src/shared/HatchTimeline.json.
	HatchTrack = "",
	-- Used only while HatchTrack is empty: public APM library one-shots placed on the same cues.
	Fallback = {
		{ Cue = "BuildStart", Id = "rbxassetid://1837834536", Volume = 0.6, StopAt = "Eclipse" }, -- riser
		{ Cue = "Eclipse", Id = "rbxassetid://9043342495", Volume = 1 }, -- dark braam
		{ Cue = "Silhouette", Id = "rbxassetid://1837831782", Volume = 0.8 }, -- resonant boom
		{ Cue = "Burst", Id = "rbxassetid://9043338036", Volume = 1 }, -- big impact hit
		{ Cue = "Roar", Id = "rbxassetid://9039690185", Volume = 0.9 }, -- magma braam
		{ Cue = "Jackpot", Id = "rbxassetid://1844584698", Volume = 0.8 }, -- winner fanfare
	} :: { { Cue: string, Id: string, Volume: number, StopAt: string? } },
	Volume = 1,
}

Config.Data = {
	StartingCoins = 5000,
	StudioStartingCoins = 1000000,
	DataStoreName = "EclipseEgg_v1",
	-- Studio shares the live DataStore; keep test coins out of real saves.
	SaveInStudio = false,
}

return Config
