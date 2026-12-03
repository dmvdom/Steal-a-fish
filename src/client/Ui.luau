-- Small helpers for building the UI in code, in the Sunset Lagoon "shell and sea glass" style:
-- frosted teal glass panels with coral trim, warm cream text, deep plum outlines.
local TweenService = game:GetService("TweenService")

local Ui = {}

Ui.FONT = Enum.Font.DenkOne -- a chunky, friendly font that isn't the usual simulator one

local rgb = Color3.fromRGB
Ui.T = {
	GLASS = rgb(34, 118, 130), -- frosted teal glass
	GLASS_DEEP = rgb(18, 66, 92),
	CORAL = rgb(255, 132, 112), -- panel trim
	CREAM = rgb(255, 242, 220), -- text
	SAND = rgb(250, 214, 160),
	INK = rgb(72, 32, 58), -- outlines (deep plum, not black)
	GOLD = rgb(255, 205, 95),
	GREEN = rgb(110, 225, 140), -- still means owned / ready
}

function Ui.new(className: string, props: { [string]: any }, children: { Instance }?): any
	local inst = Instance.new(className)
	for k, v in props do
		if k ~= "Parent" then
			(inst :: any)[k] = v
		end
	end
	if children then
		for _, c in children do
			c.Parent = inst
		end
	end
	if props.Parent then
		inst.Parent = props.Parent
	end
	return inst
end

function Ui.corner(radius: number?): UICorner
	return Ui.new("UICorner", { CornerRadius = UDim.new(0, radius or 12) })
end

function Ui.stroke(thickness: number?, color: Color3?): UIStroke
	return Ui.new("UIStroke", {
		Thickness = thickness or 3,
		Color = color or Ui.T.INK,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
	})
end

function Ui.textStroke(thickness: number?): UIStroke
	return Ui.new("UIStroke", { Thickness = thickness or 2, Color = Ui.T.INK })
end

function Ui.gradient(top: Color3, bottom: Color3): UIGradient
	return Ui.new("UIGradient", {
		Color = ColorSequence.new(top, bottom),
		Rotation = 90,
	})
end

function Ui.label(props: { [string]: any }): TextLabel
	local defaults = {
		BackgroundTransparency = 1,
		Font = Ui.FONT,
		TextColor3 = Ui.T.CREAM,
		TextScaled = true,
		Text = "",
	}
	for k, v in props do
		if k ~= "StrokeThickness" then
			defaults[k] = v
		end
	end
	local l = Ui.new("TextLabel", defaults)
	Ui.textStroke(props.StrokeThickness).Parent = l
	return l
end

-- A chunky rounded button with a colour gradient and a press animation.
function Ui.button(props: { [string]: any }, color: Color3, onClick: (() -> ())?): TextButton
	local defaults = {
		AutoButtonColor = false,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Font = Ui.FONT,
		TextColor3 = Ui.T.CREAM,
		TextScaled = true,
		Text = "",
	}
	for k, v in props do
		defaults[k] = v
	end
	local b = Ui.new("TextButton", defaults)
	Ui.corner(10).Parent = b
	Ui.stroke(3).Parent = b
	-- sunset warmth: a soft glossy top (like sea glass) over the button's own colour
	local h, s, v = color:ToHSV()
	Ui.new("UIGradient", {
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromHSV(h, s * 0.55, math.min(v * 1.25, 1))),
			ColorSequenceKeypoint.new(0.45, Color3.fromHSV(h, s * 0.85, math.min(v * 1.05, 1))),
			ColorSequenceKeypoint.new(1, Color3.fromHSV(h, s, v * 0.75)),
		}),
		Rotation = 90,
		Parent = b,
	})
	local pad = Ui.new("UIPadding", {
		PaddingTop = UDim.new(0.15, 0),
		PaddingBottom = UDim.new(0.15, 0),
		PaddingLeft = UDim.new(0.06, 0),
		PaddingRight = UDim.new(0.06, 0),
	})
	pad.Parent = b
	b.TextStrokeTransparency = 0
	b.TextStrokeColor3 = Ui.T.INK
	local scale = Ui.new("UIScale", { Scale = 1 })
	scale.Parent = b
	b.MouseEnter:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.05 }):Play()
	end)
	b.MouseLeave:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1 }):Play()
	end)
	b.MouseButton1Down:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.06), { Scale = 0.94 }):Play()
	end)
	b.MouseButton1Up:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.05 }):Play()
	end)
	if onClick then
		b.Activated:Connect(onClick)
	end
	return b
end

-- A frosted sea-glass panel. Callers' colours still show (so rows keep their meaning), pulled
-- towards the teal glass. Big panels get coral trim; small rows and chips a thin plum outline.
function Ui.panel(props: { [string]: any }, color: Color3?): Frame
	local size = props.Size :: UDim2?
	local small = size == nil or (size.Y.Scale == 0 and size.Y.Offset <= 100) -- no Size = a grid card
	-- big panels are always teal glass; small rows keep a hint of their own colour
	local base = if color and small then color:Lerp(Ui.T.GLASS, 0.4) else Ui.T.GLASS
	local defaults = {
		BackgroundColor3 = base,
		BackgroundTransparency = if small then 0.06 else 0,
		BorderSizePixel = 0,
	}
	for k, v in props do
		defaults[k] = v
	end
	local f = Ui.new("Frame", defaults)
	Ui.corner(if small then 12 else 18).Parent = f
	if small then
		Ui.stroke(2).Parent = f
	else
		Ui.stroke(4, Ui.T.CORAL).Parent = f
	end
	-- frosted glass: lighter at the top, a touch deeper at the bottom
	Ui.new("UIGradient", {
		Color = ColorSequence.new(Color3.new(1, 1, 1), rgb(205, 215, 225)),
		Transparency = NumberSequence.new(0, if small then 0.05 else 0),
		Rotation = 90,
		Parent = f,
	})
	return f
end

-- A shell badge for a HUD stat: a ridged scallop-shell icon next to a cream pill.
-- Returns the value label (set its Text) and the badge frame.
function Ui.shellBadge(props: { [string]: any }, icon: string, shellColor: Color3): (TextLabel, Frame)
	local f = Ui.new("Frame", { BackgroundColor3 = Ui.T.CREAM, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(17).Parent = f
	Ui.stroke(3, Ui.T.CORAL).Parent = f
	Ui.gradient(Ui.T.CREAM, Ui.T.SAND).Parent = f
	-- the shell: a circle with ridged stripes, a little bigger than the pill
	local shell = Ui.new("Frame", {
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, -6, 0.5, 0),
		Size = UDim2.new(0, 42, 1, 10),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = f,
	})
	Ui.new("UIAspectRatioConstraint", { AspectRatio = 1, Parent = shell })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = shell })
	Ui.stroke(3).Parent = shell
	local light = shellColor:Lerp(Color3.new(1, 1, 1), 0.45)
	local ridges = {}
	for i = 0, 6 do
		local c = if i % 2 == 0 then light else shellColor
		table.insert(ridges, ColorSequenceKeypoint.new(i / 6, c))
	end
	Ui.new("UIGradient", { Color = ColorSequence.new(ridges), Rotation = 0, Parent = shell })
	Ui.label({ Size = UDim2.fromScale(1, 1), Text = icon, ZIndex = 3, Parent = shell })
	local value = Ui.label({
		Position = UDim2.new(0, 42, 0, 2),
		Size = UDim2.new(1, -52, 1, -4),
		TextXAlignment = Enum.TextXAlignment.Left,
		TextColor3 = Ui.T.INK,
		StrokeThickness = 0,
		ZIndex = 2,
		Parent = f,
	})
	return value, f
end

function Ui.pop(gui: GuiObject)
	local scale = gui:FindFirstChildOfClass("UIScale") or Ui.new("UIScale", { Parent = gui })
	scale.Scale = 0.6
	TweenService:Create(scale, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
end

return Ui
