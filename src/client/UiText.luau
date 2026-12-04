--!strict
-- Chunky outlined labels for the hatch UI.
-- The outline is a separate label drawn *behind* the fill (thick UIStroke + dark text), so the stroke can
-- never cover the letters, whatever UIStroke rendering mode the client uses. A drop shadow sits behind both.

local UiText = {}

export type Label = {
	frame: Frame,
	fill: TextLabel,
	outline: TextLabel,
	shadow: TextLabel,
	scale: UIScale,
	setText: (self: Label, text: string) -> (),
	setAlpha: (self: Label, transparency: number) -> (),
	setColor: (self: Label, color: Color3) -> (),
}

local DARK = Color3.fromRGB(20, 6, 0)

local Label = {}
Label.__index = Label

function Label:setText(text: string)
	self.fill.Text = text
	self.outline.Text = text
	self.shadow.Text = text
end

function Label:setAlpha(t: number)
	self.fill.TextTransparency = t
	self.outline.TextTransparency = t
	self.shadow.TextTransparency = math.min(1, t + 0.35)
	local stroke = self.outline:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Transparency = t
	end
	self.frame.Visible = t < 1
end

function Label:setColor(c: Color3)
	self.fill.TextColor3 = c
end

type Options = {
	Text: string,
	Font: Enum.Font,
	Color: Color3?,
	Position: UDim2,
	Size: UDim2,
	Outline: number?, -- pixels
	ZIndex: number?,
	Gradient: { Color3 }?,
	Parent: Instance,
}

local function base(o: Options, z: number, name: string): TextLabel
	local l = Instance.new("TextLabel")
	l.Name = name
	l.BackgroundTransparency = 1
	l.Size = UDim2.fromScale(1, 1)
	l.Font = o.Font
	l.TextScaled = true
	l.Text = o.Text
	l.ZIndex = z
	l.TextStrokeTransparency = 1
	return l
end

function UiText.new(o: Options): Label
	local z = o.ZIndex or 10
	local frame = Instance.new("Frame")
	frame.Name = "Label_" .. string.sub(o.Text, 1, 12)
	frame.BackgroundTransparency = 1
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = o.Position
	frame.Size = o.Size
	frame.ZIndex = z
	local scale = Instance.new("UIScale")
	scale.Parent = frame

	local shadow = base(o, z, "Shadow")
	shadow.TextColor3 = Color3.new(0, 0, 0)
	shadow.Position = UDim2.new(0, 0, 0.07, 0)
	shadow.TextTransparency = 0.35
	shadow.Parent = frame

	local outline = base(o, z + 1, "Outline")
	outline.TextColor3 = DARK
	local stroke = Instance.new("UIStroke")
	stroke.Color = DARK
	stroke.Thickness = o.Outline or 4
	stroke.LineJoinMode = Enum.LineJoinMode.Round
	stroke.Parent = outline
	outline.Parent = frame

	local fill = base(o, z + 2, "Fill")
	fill.TextColor3 = if o.Gradient then Color3.new(1, 1, 1) else (o.Color or Color3.new(1, 1, 1))
	if o.Gradient then
		local keys = {}
		for i, c in o.Gradient do
			table.insert(keys, ColorSequenceKeypoint.new((i - 1) / math.max(1, #o.Gradient - 1), c))
		end
		local g = Instance.new("UIGradient")
		g.Rotation = 90
		g.Color = ColorSequence.new(keys)
		g.Parent = fill
	end
	fill.Parent = frame
	frame.Parent = o.Parent

	local self = setmetatable({ frame = frame, fill = fill, outline = outline, shadow = shadow, scale = scale }, Label)
	return (self :: any) :: Label
end

return UiText
