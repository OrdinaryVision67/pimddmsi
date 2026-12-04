--!strict
-- Tuning for the Eclipse Egg. Server and client both read this.

local Config = {}

Config.Egg = {
	Id = "EclipseEgg",
	Model = "EclipseEgg", -- imported model name in ReplicatedStorage.EclipseEggAssets
	DisplayName = "Eclipse Egg",
	Price = 1000,
	-- Weighted pool. Add more pets here.
	Pets = {
		{ Pet = "EclipseRequiemDragon", Weight = 1 },
	},
	PromptDistance = 14,
	StandHeight = 5.2, -- egg height on its stand, studs
	-- Studio only: odds shown in the reveal while the egg has a single pet (real odds would read "1 IN 1").
	-- Ignored in live servers, where the real weighted odds are always shown.
	StudioDisplayChance = 1 / 10_000_000,
}

Config.Pets = {
	EclipseRequiemDragon = {
		DisplayName = "Eclipse Requiem Dragon",
		Epithet = "DEVOURER OF THE SUN",
		Realm = "ECLIPSE REALM",
		Rarity = "Requiem",
		Model = "EclipseRequiemDragon",
		FollowHeight = 4.6, -- studs, as a follower (wings up)
		HatchHeight = 11, -- studs, in the reveal
		Lore = { "BEFORE THE FIRST DAWN...", "SOMETHING DEVOURED THE SUN" },
	},
}

Config.Rarities = {
	Requiem = {
		Title = "REQUIEM!!",
		Luck = "ECLIPSE LUCK!!!",
		Glow = Color3.fromRGB(255, 150, 40),
		Outline = Color3.fromRGB(255, 196, 90),
		Fog = Color3.fromRGB(60, 6, 10),
		Gradient = { Color3.fromRGB(255, 250, 205), Color3.fromRGB(255, 184, 56), Color3.fromRGB(190, 40, 10) },
	},
}

-- How imported parts look, matched by keywords in the Blender part names (first match wins).
-- Textured = keep the SurfaceAppearance the Importer created from the baked textures.
export type PartStyle = { Keys: { string }, Color: Color3, Material: Enum.Material, Glow: boolean?, Textured: boolean?, Reflectance: number? }
Config.PartStyles = {
	{ Keys = { "Eyes" }, Color = Color3.fromRGB(80, 190, 255), Material = Enum.Material.Neon, Glow = true },
	{ Keys = { "Shine" }, Color = Color3.fromRGB(255, 255, 255), Material = Enum.Material.Neon },
	{ Keys = { "Pupil", "EyeRim" }, Color = Color3.fromRGB(14, 16, 40), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Gold", "Claw" }, Color = Color3.fromRGB(255, 188, 60), Material = Enum.Material.SmoothPlastic, Reflectance = 0.04 },
	{ Keys = { "Band", "Emblem" }, Color = Color3.fromRGB(12, 12, 30), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Glow" }, Color = Color3.fromRGB(255, 165, 45), Material = Enum.Material.Neon, Glow = true },
	{ Keys = { "Horns", "Spines" }, Color = Color3.fromRGB(45, 110, 240), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Teeth", "Bones" }, Color = Color3.fromRGB(246, 246, 252), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Base" }, Color = Color3.fromRGB(22, 22, 44), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Membrane" }, Textured = true, Color = Color3.fromRGB(60, 120, 230), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "Shell" }, Textured = true, Color = Color3.fromRGB(18, 20, 52), Material = Enum.Material.SmoothPlastic },
	{ Keys = { "" }, Textured = true, Color = Color3.fromRGB(238, 240, 250), Material = Enum.Material.SmoothPlastic },
} :: { PartStyle }

Config.Sounds = {
	-- Upload assets/audio/HatchRequiem.ogg (Studio > Asset Manager > Import) and paste its id here,
	-- e.g. "rbxassetid://1234567890". It is mixed to src/shared/HatchTimeline.json.
	HatchTrack = "",
	-- Used only while HatchTrack is empty: public APM library one-shots placed on the same cues.
	Fallback = {
		{ Cue = "Summon", Id = "rbxassetid://1837834536", Volume = 0.55, StopAt = "Eclipse" }, -- riser
		{ Cue = "Eclipse", Id = "rbxassetid://9043342495", Volume = 1 }, -- dark braam
		{ Cue = "Eyes", Id = "rbxassetid://9043338333", Volume = 0.7 }, -- fear hit
		{ Cue = "Silhouette", Id = "rbxassetid://1837831782", Volume = 0.8 }, -- resonant boom
		{ Cue = "Burst", Id = "rbxassetid://9043338036", Volume = 1 }, -- big impact hit
		{ Cue = "Roar", Id = "rbxassetid://9039690185", Volume = 0.9 }, -- magma braam
		{ Cue = "Title", Id = "rbxassetid://1844584698", Volume = 0.8 }, -- winner fanfare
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
