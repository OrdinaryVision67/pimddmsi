--!strict
-- Studio-only status panel (bottom-left). Shows what the egg system found and any errors, so a
-- screenshot is enough to debug a setup problem. Never shown to players in live servers.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Diag = {}

local enabled = RunService:IsStudio()
local order: { string } = {}
local lines: { [string]: { text: string, bad: boolean } } = {}
local label: TextLabel? = nil

local function render()
	if not enabled then
		return
	end
	if not label then
		local gui = Instance.new("ScreenGui")
		gui.Name = "EclipseEggDiag"
		gui.ResetOnSpawn = false
		gui.DisplayOrder = 100
		local l = Instance.new("TextLabel")
		l.AnchorPoint = Vector2.new(0, 1)
		l.Position = UDim2.new(0, 8, 1, -8)
		l.Size = UDim2.new(0, 560, 0, 0)
		l.AutomaticSize = Enum.AutomaticSize.Y
		l.BackgroundColor3 = Color3.fromRGB(12, 12, 20)
		l.BackgroundTransparency = 0.25
		l.Font = Enum.Font.Code
		l.TextSize = 14
		l.RichText = true
		l.TextWrapped = true
		l.TextXAlignment = Enum.TextXAlignment.Left
		l.TextYAlignment = Enum.TextYAlignment.Top
		l.TextColor3 = Color3.fromRGB(210, 255, 210)
		local pad = Instance.new("UIPadding")
		pad.PaddingLeft = UDim.new(0, 6)
		pad.PaddingRight = UDim.new(0, 6)
		pad.PaddingTop = UDim.new(0, 4)
		pad.PaddingBottom = UDim.new(0, 4)
		pad.Parent = l
		l.Parent = gui
		gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
		label = l
	end
	local out = { "<b>Eclipse Egg status (Studio only)</b>" }
	for _, key in order do
		local line = lines[key]
		local text = string.gsub(string.gsub(line.text, "&", "&amp;"), "<", "&lt;")
		table.insert(out, if line.bad then `<font color="#ff7070">{key}: {text}</font>` else `{key}: {text}`)
	end
	(label :: TextLabel).Text = table.concat(out, "\n")
end

function Diag.set(key: string, text: string, bad: boolean?)
	if not lines[key] then
		table.insert(order, key)
	end
	lines[key] = { text = text, bad = bad == true }
	if bad then
		warn(`[EclipseEgg] {key}: {text}`)
	end
	task.spawn(render)
end

-- One-line summary of an imported model: parts, bones, textures, size.
function Diag.describe(model: Model): string
	local parts, bones, textured, meshes = 0, 0, 0, 0
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") then
			bones += 1
		elseif d:IsA("BasePart") and d.Name ~= "Root" then
			parts += 1
			if d:IsA("MeshPart") then
				meshes += 1
				if d.TextureID ~= "" or d:FindFirstChildOfClass("SurfaceAppearance") then
					textured += 1
				end
			end
		end
	end
	local _, size = model:GetBoundingBox()
	return string.format(
		"%d parts (%d meshes, %d textured), %d bones, size %.1f x %.1f x %.1f, scale %.3f",
		parts, meshes, textured, bones, size.X, size.Y, size.Z, model:GetScale()
	)
end

return Diag
