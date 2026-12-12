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

---------------------------------------------------------------------------
-- Menu kit (2026-12 restyle): windows with a header banner, icon tabs, item cards with a
-- rarity glow, price chips, 3D thumbnails and picture empty states. Windows are laid out at
-- a fixed design size and a UIScale fits them to the screen, so phones get the same layout.
---------------------------------------------------------------------------
Ui.T.CASH = rgb(96, 214, 110)
Ui.T.SHELL = rgb(255, 150, 140) -- Seashells
Ui.T.GREY = rgb(112, 118, 138)
Ui.T.RED = rgb(232, 78, 74)
Ui.T.SKY = rgb(70, 175, 255)
Ui.T.ORANGE = rgb(255, 164, 60)
Ui.T.PURPLE = rgb(160, 115, 255)
Ui.SHELL = "🐚"

local function glossy(color: Color3): ColorSequence
	local h, s, v = color:ToHSV()
	return ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromHSV(h, s * 0.55, math.min(v * 1.25, 1))),
		ColorSequenceKeypoint.new(0.45, Color3.fromHSV(h, s * 0.85, math.min(v * 1.05, 1))),
		ColorSequenceKeypoint.new(1, Color3.fromHSV(h, s, v * 0.75)),
	})
end

-- Recolour a Ui.button (or anything with a glossy UIGradient). Greyed buttons stay clickable
-- unless `enabled` is false.
function Ui.tint(b: GuiObject, color: Color3)
	local g = b:FindFirstChildOfClass("UIGradient")
	if g then
		g.Color = glossy(color)
	end
end

-- An emoji / glyph icon that fills its box.
function Ui.icon(props: { [string]: any }, glyph: string): TextLabel
	local d = { Text = glyph, StrokeThickness = 0, TextColor3 = Color3.new(1, 1, 1) }
	for k, v in props do
		d[k] = v
	end
	local l = Ui.label(d)
	l.Font = Enum.Font.GothamBold -- emoji render the same in any font; glyphs read cleaner here
	return l
end

-- A soft round "spotlight" behind a thumbnail: three stacked discs fake a radial glow.
function Ui.glow(parent: Instance, color: Color3, zIndex: number?): Frame
	local holder = Ui.new("Frame", { Name = "Glow", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = zIndex or 1, Parent = parent })
	for i, t in { { 1.0, 0.82 }, { 0.72, 0.7 }, { 0.44, 0.55 } } do
		local disc = Ui.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.52),
			Size = UDim2.fromScale(t[1], t[1]),
			BackgroundColor3 = color:Lerp(Color3.new(1, 1, 1), 0.15 * i),
			BackgroundTransparency = t[2],
			BorderSizePixel = 0,
			ZIndex = zIndex or 1,
			Parent = holder,
		})
		Ui.new("UIAspectRatioConstraint", { AspectRatio = 1, Parent = disc })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = disc })
	end
	return holder
end

-- A 3D thumbnail of a model. opts: yaw, pitch (degrees), zoom (bigger = further), silhouette.
function Ui.viewport(props: { [string]: any }, model: Model, opts: { [string]: any }?): ViewportFrame
	local o = opts or {}
	local d = {
		BackgroundTransparency = 1,
		Ambient = rgb(215, 210, 205),
		LightColor = rgb(255, 244, 228),
		LightDirection = Vector3.new(-0.6, -1, -0.8),
		ImageColor3 = if o.silhouette then rgb(18, 40, 58) else Color3.new(1, 1, 1),
	}
	for k, v in props do
		d[k] = v
	end
	local vp = Ui.new("ViewportFrame", d)
	local cam = Ui.new("Camera", { FieldOfView = 30, Parent = vp })
	vp.CurrentCamera = cam
	model:PivotTo(CFrame.Angles(math.rad(o.pitch or 0), math.rad(o.yaw or 0), 0))
	model.Parent = vp
	local cf, size = model:GetBoundingBox()
	local dist = math.max(size.X, size.Y, size.Z) * (o.zoom or 1.9) + 0.5
	local lift = o.lift or 0.25
	cam.CFrame = CFrame.lookAt(cf.Position + Vector3.new(0, dist * lift, -dist), cf.Position)
	return vp
end

-- A pill showing a price or stat: icon + text. Returns the frame and its text label.
function Ui.chip(props: { [string]: any }, glyph: string, text: string, color: Color3?): (Frame, TextLabel)
	local f = Ui.new("Frame", { BackgroundColor3 = rgb(28, 30, 52), BackgroundTransparency = 0.15, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	Ui.stroke(2, (color or Ui.T.CREAM):Lerp(Ui.T.INK, 0.35)).Parent = f
	Ui.icon({ Name = "Icon", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 3, 0.5, 0), Size = UDim2.new(1, 0, 0.82, 0), SizeConstraint = Enum.SizeConstraint.RelativeYY, Parent = f }, glyph)
	local l = Ui.label({
		Name = "Text",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0.0, 0, 0.5, 0),
		Size = UDim2.new(1, -8, 0.74, 0),
		Text = text,
		TextColor3 = color or Ui.T.CREAM,
		TextXAlignment = Enum.TextXAlignment.Left,
		StrokeThickness = 1.5,
		Parent = f,
	})
	-- leave room for the icon (it is as wide as the chip is tall)
	local function place()
		local h = f.AbsoluteSize.Y
		l.Position = UDim2.new(0, math.floor(h * 1.08), 0.5, 0)
		l.Size = UDim2.new(1, -math.floor(h * 1.08) - 8, 0.74, 0)
	end
	f:GetPropertyChangedSignal("AbsoluteSize"):Connect(place)
	task.defer(place)
	return f, l
end

-- Set a chip-style price on a button: "🐚 40" or "$400" with the right currency look.
function Ui.price(currency: string, amount: number, format: (number) -> string): string
	if currency == "gems" then
		return Ui.SHELL .. " " .. format(amount)
	end
	return format(amount)
end

-- A card for a grid: dark glass with a coloured border and a glow along its top half.
function Ui.card(props: { [string]: any }, accent: Color3): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = Ui.T.GLASS_DEEP, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(14).Parent = f
	Ui.new("UIStroke", { Name = "Border", Thickness = 3, Color = accent, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = f })
	Ui.new("UIGradient", {
		Color = ColorSequence.new(accent:Lerp(Ui.T.GLASS_DEEP, 0.45), Ui.T.GLASS_DEEP:Lerp(Color3.new(0, 0, 0), 0.15)),
		Rotation = 90,
		Parent = f,
	})
	return f
end

-- A small coloured tag in a card corner ("RARE", "x2", "★").
function Ui.tag(props: { [string]: any }, text: string, color: Color3): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = color, BorderSizePixel = 0, ZIndex = 4 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(8).Parent = f
	Ui.stroke(2).Parent = f
	Ui.gradient(color:Lerp(Color3.new(1, 1, 1), 0.3), color).Parent = f
	Ui.label({ Position = UDim2.fromScale(0.08, 0.1), Size = UDim2.fromScale(0.84, 0.8), Text = text, ZIndex = 5, StrokeThickness = 1.5, Parent = f })
	return f
end

-- Picture + one short line, centred in `parent` (e.g. an empty grid).
function Ui.empty(parent: Instance, art: GuiObject | string, text: string, sub: string?): Frame
	local f = Ui.new("Frame", { Name = "Empty", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(360, 210), Parent = parent })
	local pic = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(0.5, 0), Size = UDim2.fromOffset(120, 120), BackgroundTransparency = 1, Parent = f })
	Ui.glow(pic, Ui.T.SKY)
	if typeof(art) == "string" then
		Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromScale(0.6, 0.6), ZIndex = 2, Parent = pic }, art)
	else
		(art :: GuiObject).Size = UDim2.fromScale(1, 1);
		(art :: GuiObject).ZIndex = 2;
		(art :: GuiObject).Parent = pic
	end
	Ui.label({ Position = UDim2.fromOffset(0, 126), Size = UDim2.new(1, 0, 0, 34), Text = text, Parent = f })
	if sub then
		Ui.label({ Position = UDim2.fromOffset(0, 162), Size = UDim2.new(1, 0, 0, 22), Text = sub, TextColor3 = Ui.T.SAND, StrokeThickness = 1.5, Parent = f })
	end
	return f
end

-- Hover lift + press squash for any button (Ui.button already has it).
function Ui.feedback(b: GuiButton)
	local scale = b:FindFirstChildOfClass("UIScale") or Ui.new("UIScale", { Parent = b })
	b.MouseEnter:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.04 }):Play()
	end)
	b.MouseLeave:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1 }):Play()
	end)
	b.MouseButton1Down:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.06), { Scale = 0.94 }):Play()
	end)
	b.MouseButton1Up:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.04 }):Play()
	end)
end

-- A row of tabs with icons. defs = { { id, glyph, text, color } }. Returns a controller:
-- ctl.set(id) highlights one, ctl.text(id, s) relabels one, ctl.buttons[id].
function Ui.tabs(parent: Instance, props: { [string]: any }, defs: { any }, onSelect: (string) -> ()): any
	local bar = Ui.new("Frame", { Name = "Tabs", BackgroundTransparency = 1 })
	for k, v in props do
		(bar :: any)[k] = v
	end
	bar.Parent = parent
	Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = bar })
	local ctl = { buttons = {}, labels = {}, colors = {} }
	local n = #defs
	for i, def in defs do
		local id, glyph, text, color = def[1], def[2], def[3], def[4]
		local b = Ui.new("TextButton", {
			Name = id,
			LayoutOrder = i,
			AutoButtonColor = false,
			Text = "",
			Size = UDim2.new(1 / n, -math.ceil(8 * (n - 1) / n), 1, 0),
			BackgroundColor3 = Color3.new(1, 1, 1),
			BorderSizePixel = 0,
			Parent = bar,
		})
		Ui.corner(12).Parent = b
		Ui.new("UIStroke", { Name = "Border", Thickness = 3, Color = Ui.T.INK, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = b })
		Ui.new("UIGradient", { Color = glossy(color), Rotation = 90, Parent = b })
		Ui.icon({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 8, 0.5, 0), Size = UDim2.new(0.7, 0, 0.7, 0), SizeConstraint = Enum.SizeConstraint.RelativeYY, Parent = b }, glyph)
		local l = Ui.label({ Position = UDim2.new(0, 46, 0.18, 0), Size = UDim2.new(1, -54, 0.64, 0), Text = text, TextXAlignment = Enum.TextXAlignment.Left, Parent = b })
		Ui.feedback(b)
		b.Activated:Connect(function()
			onSelect(id)
		end)
		ctl.buttons[id], ctl.labels[id], ctl.colors[id] = b, l, color
	end
	function ctl.set(active: string)
		for id, b in ctl.buttons do
			local on = id == active
			Ui.tint(b, if on then ctl.colors[id] else ctl.colors[id]:Lerp(Ui.T.GLASS_DEEP, 0.72))
			b.Border.Color = if on then Ui.T.CREAM else Ui.T.INK
			b.Border.Thickness = if on then 3 else 2
			ctl.labels[id].TextColor3 = if on then Ui.T.CREAM else ctl.colors[id]:Lerp(Ui.T.CREAM, 0.55)
		end
	end
	function ctl.text(id: string, s: string)
		ctl.labels[id].Text = s
	end
	return ctl
end

-- A menu window. opts: name, title, subtitle, glyph (header icon), accent (banner colour),
-- size (design size, Vector2), onClose. Returns a window table:
--   frame, body (content area below the header), title, subtitle, medal (icon holder: put a
--   viewport in it with win.setArt), open(), close(), isOpen().
local HEADER_H = 74
function Ui.window(gui: Instance, opts: { [string]: any }): any
	local size: Vector2 = opts.size or Vector2.new(780, 520)
	local accent: Color3 = opts.accent or Ui.T.CORAL
	local win = {}
	local frame = Ui.new("Frame", {
		Name = opts.name,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(size.X, size.Y),
		BackgroundColor3 = Ui.T.GLASS,
		BorderSizePixel = 0,
		Visible = false,
		Parent = gui,
	})
	win.frame = frame
	Ui.corner(20).Parent = frame
	Ui.stroke(4, Ui.T.INK).Parent = frame
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(46, 132, 140), rgb(20, 70, 96)), Rotation = 90, Parent = frame })
	-- inner coral trim, inset from the plum outline
	local trim = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), Parent = frame })
	Ui.corner(17).Parent = trim
	Ui.stroke(3, accent:Lerp(Ui.T.CORAL, 0.4)).Parent = trim
	-- faint bubbles in the glass (underwater feel)
	for _, b in { { 0.06, 0.88, 46 }, { 0.12, 0.74, 20 }, { 0.93, 0.82, 34 }, { 0.86, 0.95, 16 }, { 0.5, 0.97, 24 }, { 0.97, 0.42, 14 } } do
		local bubble = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(b[1], b[2]), Size = UDim2.fromOffset(b[3], b[3]), BackgroundTransparency = 1, Parent = frame })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = bubble })
		Ui.new("UIStroke", { Thickness = 2, Color = Ui.T.CREAM, Transparency = 0.82, Parent = bubble })
	end

	-- scalloped shell trim peeking out under the banner (made first so the banner covers its top half)
	local scallops = Ui.new("Frame", { Position = UDim2.new(0, 8, 0, HEADER_H - 11), Size = UDim2.new(1, -16, 0, 22), BackgroundTransparency = 1, Parent = frame })
	Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, Padding = UDim.new(0, 0), Parent = scallops })
	local trimColor = accent:Lerp(Ui.T.INK, 0.3)
	for _ = 1, math.floor((size.X - 16) / 24) do
		local sc = Ui.new("Frame", { Size = UDim2.fromOffset(24, 22), BackgroundColor3 = trimColor, BorderSizePixel = 0, Parent = scallops })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = sc })
	end

	-- header banner: sunset strip with diagonal sheen stripes
	local h, s, v = accent:ToHSV()
	local bannerColor = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromHSV(h, s * 0.8, math.min(v * 1.15, 1))),
		ColorSequenceKeypoint.new(0.6, accent),
		ColorSequenceKeypoint.new(1, Color3.fromHSV((h + 0.04) % 1, s, v * 0.85)),
	})
	local header = Ui.new("Frame", { Name = "Header", Size = UDim2.new(1, 0, 0, HEADER_H), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = frame })
	Ui.corner(20).Parent = header
	Ui.new("UIGradient", { Color = bannerColor, Parent = header })
	-- square off the banner's bottom corners
	local edge = Ui.new("Frame", { Position = UDim2.new(0, 0, 1, -20), Size = UDim2.new(1, 0, 0, 20), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = header })
	Ui.new("UIGradient", { Color = bannerColor, Parent = edge })
	local stripes = Ui.new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = header })
	Ui.corner(20).Parent = stripes
	local tk = {}
	for i = 0, 18 do
		table.insert(tk, NumberSequenceKeypoint.new(i / 18, if i % 2 == 0 then 0.88 else 1))
	end
	Ui.new("UIGradient", { Transparency = NumberSequence.new(tk), Rotation = 25, Parent = stripes })
	-- a thin plum line under the banner
	Ui.new("Frame", { Position = UDim2.new(0, 0, 1, -2), Size = UDim2.new(1, 0, 0, 3), BackgroundColor3 = Ui.T.INK, BorderSizePixel = 0, Parent = header })

	-- icon medallion overlapping the banner's left end
	local medal = Ui.new("Frame", {
		Name = "Medal",
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 14, 0, HEADER_H * 0.5 - 2),
		Size = UDim2.fromOffset(78, 78),
		BackgroundColor3 = Ui.T.CREAM,
		BorderSizePixel = 0,
		ZIndex = 3,
		Parent = frame,
	})
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = medal })
	Ui.stroke(4, Ui.T.INK).Parent = medal
	Ui.new("UIGradient", { Color = ColorSequence.new(Ui.T.CREAM, accent:Lerp(Ui.T.SAND, 0.6)), Rotation = 90, Parent = medal })
	local ring = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -10, 1, -10), BackgroundTransparency = 1, ZIndex = 3, Parent = medal })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = ring })
	Ui.new("UIStroke", { Thickness = 2, Color = accent, Transparency = 0.2, Parent = ring })
	local art = Ui.new("Frame", { Name = "Art", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.86, 0.86), ZIndex = 4, Parent = medal })
	win.medal = art
	local glyphLabel = Ui.icon({ Size = UDim2.fromScale(0.78, 0.78), AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), ZIndex = 4, Parent = art }, opts.glyph or "")
	function win.setArt(gui2: GuiObject?)
		for _, c in art:GetChildren() do
			if c ~= glyphLabel then
				c:Destroy()
			end
		end
		glyphLabel.Visible = gui2 == nil
		if gui2 then
			gui2.Size = UDim2.fromScale(1, 1)
			gui2.ZIndex = 4
			gui2.Parent = art
		end
	end

	win.title = Ui.label({ Name = "Title", Position = UDim2.fromOffset(104, 8), Size = UDim2.new(1, -190, 0, 38), Text = opts.title or "", TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 3, ZIndex = 2, Parent = frame })
	win.subtitle = Ui.label({ Name = "Subtitle", Position = UDim2.fromOffset(106, 44), Size = UDim2.new(1, -190, 0, 20), Text = opts.subtitle or "", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Ui.T.CREAM, StrokeThickness = 2, ZIndex = 2, Parent = frame })

	local close = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -14, 0, HEADER_H * 0.5 - 4), Size = UDim2.fromOffset(52, 52), Text = "X", ZIndex = 3 }, Ui.T.RED, function()
		if opts.onClose then
			opts.onClose()
		else
			win.close()
		end
	end)
	close.Parent = frame
	close:FindFirstChildOfClass("UICorner").CornerRadius = UDim.new(0.5, 0)
	win.closeButton = close

	win.body = Ui.new("Frame", { Name = "Body", BackgroundTransparency = 1, Position = UDim2.fromOffset(16, HEADER_H + 14), Size = UDim2.new(1, -32, 1, -HEADER_H - 28), Parent = frame })

	-- fit to the screen: design size, scaled down for phones (never up past 1)
	local fit = Ui.new("UIScale", { Name = "Fit", Parent = frame })
	local function fitScale(): number
		-- the ScreenGui's own area (it already leaves out Roblox's top bar)
		local area = (gui :: any).AbsoluteSize
		if not area or area.Y < 10 then
			return 1
		end
		-- short (phone) screens: let the window get shorter, down to minH, instead of shrinking
		-- everything; the scrolling content takes up the difference
		local minH = math.min(opts.minHeight or 440, size.Y)
		local sc = math.clamp(math.min((area.Y - 16) / minH, (area.X - 16) / size.X, 1), 0.35, 1)
		frame.Size = UDim2.fromOffset(size.X, math.clamp(math.floor((area.Y - 16) / sc), minH, size.Y))
		return sc
	end
	local function refit()
		if frame.Visible then
			fit.Scale = fitScale()
		end
	end
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(refit)

	local openTween: Tween? = nil
	local token = 0
	function win.open()
		token += 1
		if openTween then
			openTween:Cancel()
		end
		local target = fitScale()
		frame.Visible = true
		fit.Scale = target * 0.82
		frame.Position = UDim2.fromScale(0.5, 0.53)
		openTween = TweenService:Create(fit, TweenInfo.new(0.32, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = target })
		openTween:Play()
		TweenService:Create(frame, TweenInfo.new(0.25, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Position = UDim2.fromScale(0.5, 0.5) }):Play()
	end
	function win.close()
		if not frame.Visible then
			return
		end
		token += 1
		local my = token
		if openTween then
			openTween:Cancel()
		end
		local t = TweenService:Create(fit, TweenInfo.new(0.12, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Scale = fit.Scale * 0.85 })
		t:Play()
		t.Completed:Connect(function()
			if my == token then
				frame.Visible = false
			end
		end)
	end
	function win.isOpen(): boolean
		return frame.Visible
	end
	return win
end

-- A themed scrolling area for card grids / lists.
function Ui.scroll(props: { [string]: any }): ScrollingFrame
	local d = {
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		ScrollBarThickness = 7,
		ScrollBarImageColor3 = Ui.T.CREAM,
		ScrollBarImageTransparency = 0.3,
		AutomaticCanvasSize = Enum.AutomaticSize.Y,
		CanvasSize = UDim2.new(),
		VerticalScrollBarInset = Enum.ScrollBarInset.ScrollBar,
	}
	for k, v in props do
		d[k] = v
	end
	local s = Ui.new("ScrollingFrame", d)
	Ui.new("UIPadding", { PaddingTop = UDim.new(0, 6), PaddingBottom = UDim.new(0, 8), PaddingLeft = UDim.new(0, 4), PaddingRight = UDim.new(0, 4), Parent = s })
	return s
end

-- An inset well (darker glass) that groups content inside a window.
function Ui.well(props: { [string]: any }): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = rgb(14, 48, 70), BackgroundTransparency = 0.35, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(14).Parent = f
	Ui.new("UIStroke", { Thickness = 2, Color = Ui.T.INK, Transparency = 0.3, Parent = f })
	return f
end

-- A round icon badge: a coloured disc with a glyph (emoji) in it.
function Ui.medal(props: { [string]: any }, glyph: string, color: Color3): Frame
	local f = Ui.new("Frame", { BackgroundColor3 = color, BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	Ui.stroke(3).Parent = f
	Ui.gradient(color:Lerp(Color3.new(1, 1, 1), 0.45), color:Lerp(Ui.T.INK, 0.15)).Parent = f
	Ui.icon({ Name = "Glyph", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.52), Size = UDim2.fromScale(0.66, 0.66), ZIndex = f.ZIndex + 1, Parent = f }, glyph)
	return f
end

-- A section ribbon for lists: icon + title on a coloured strip. Returns the strip and its label.
function Ui.section(props: { [string]: any }, glyph: string, text: string, color: Color3): (Frame, TextLabel)
	local f = Ui.new("Frame", { Size = UDim2.new(1, -8, 0, 36), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(10).Parent = f
	Ui.stroke(2).Parent = f
	Ui.new("UIGradient", { Color = ColorSequence.new(color, color:Lerp(Ui.T.GLASS_DEEP, 0.75)), Parent = f })
	Ui.icon({ Position = UDim2.fromOffset(8, 4), Size = UDim2.fromOffset(28, 28), Parent = f }, glyph)
	local l = Ui.label({ Position = UDim2.fromOffset(44, 5), Size = UDim2.new(1, -52, 1, -10), Text = text, TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	return f, l
end

-- A rounded progress bar. Returns the bar and a setter taking 0..1.
function Ui.progress(props: { [string]: any }, color: Color3): (Frame, (number) -> ())
	local back = Ui.new("Frame", { BackgroundColor3 = rgb(14, 40, 60), BorderSizePixel = 0 })
	for k, v in props do
		(back :: any)[k] = v
	end
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = back })
	Ui.stroke(2).Parent = back
	local fill = Ui.new("Frame", { Size = UDim2.fromScale(0, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = back })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = fill })
	Ui.gradient(color:Lerp(Color3.new(1, 1, 1), 0.4), color).Parent = fill
	return back, function(t: number)
		t = math.clamp(t, 0, 1)
		fill.Size = UDim2.fromScale(t, 1)
		fill.Visible = t > 0.01
	end
end

---------------------------------------------------------------------------
-- HUD menu icons: images from the free "Game UI Icon Pack" (Asprekt, Creator Store 120805418386773).
-- Only the image IDs are used; the pack's model and scripts are not in the place.
---------------------------------------------------------------------------
Ui.ICONS = {
	search = "rbxassetid://120404328667289",
	close = "rbxassetid://118819271276803",
	confirm = "rbxassetid://82777339225926",
	refresh = "rbxassetid://140278815612317",
	key = "rbxassetid://77808432154113",
	gift = "rbxassetid://134148132281884",
	energy = "rbxassetid://109772672051925",
	medal = "rbxassetid://97945893037460",
	star = "rbxassetid://71458718634620",
	hourglass = "rbxassetid://98198914956079",
	friends = "rbxassetid://89163886282456",
	mail = "rbxassetid://71078899575319",
	help = "rbxassetid://117498758517766",
	lock = "rbxassetid://81013156102384",
	unlock = "rbxassetid://102680752743153",
	sound = "rbxassetid://84020529846826",
}

-- Turns a text menu button into an icon on top with a small caption underneath.
-- art is an rbxassetid image or an emoji glyph (for buttons the pack has no icon for).
function Ui.menuIcon(b: TextButton, art: string, caption: string?)
	caption = caption or b.Text
	b.Text = ""
	if string.sub(art, 1, 13) == "rbxassetid://" then
		Ui.new("ImageLabel", {
			Name = "MenuIcon",
			BackgroundTransparency = 1,
			Image = art,
			ScaleType = Enum.ScaleType.Fit,
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, -2),
			Size = UDim2.fromOffset(34, 34),
			Parent = b,
		})
	else
		Ui.new("TextLabel", {
			Name = "MenuIcon",
			BackgroundTransparency = 1,
			Text = art,
			TextScaled = true,
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, -2),
			Size = UDim2.fromOffset(32, 32),
			Parent = b,
		})
	end
	local t = Ui.new("TextLabel", {
		Name = "Caption",
		BackgroundTransparency = 1,
		Text = caption,
		Font = Ui.FONT,
		TextColor3 = Color3.new(1, 1, 1),
		TextSize = 15,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, 4),
		Size = UDim2.new(1, 8, 0, 18),
		Parent = b,
	})
	Ui.new("UIStroke", { Thickness = 2, Color = Color3.fromRGB(30, 20, 40), Parent = t })
	return b
end

return Ui
