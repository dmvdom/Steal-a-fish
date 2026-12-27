-- Small helpers for building the UI in code, in the Sunset Lagoon "shell and sea glass" style:
-- frosted teal glass panels with coral trim, warm cream text, deep plum outlines.
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Look = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Look"))

local Ui = {}

-- phones and low graphics skip the extra shadows on small things (there can be hundreds in a list)
local RICH = not Look.isLowEnd()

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

-- Sounds go through client/Sfx. It is looked up on first use (it may load after us), and a missing
-- module or name is just silent.
local sfx: any = nil
function Ui.sound(name: string, opts: { [string]: any }?)
	if sfx == nil then
		local m = script.Parent:FindFirstChild("Sfx")
		if not m then
			return
		end
		local ok, mod = pcall(require, m)
		sfx = if ok and type(mod) == "table" then mod else false
	end
	if sfx and sfx.play then
		pcall(sfx.play, name, opts or {})
	end
end

-- A UIShadow. Outside: a drop shadow or a solid "lip" under a button. With inset = true it is drawn
-- inside the parent, which makes a glossy highlight or an inner glow without any extra frames.
function Ui.shadow(parent: Instance, props: { [string]: any }): Instance?
	local ok, shadow = pcall(function()
		local sh = Instance.new("UIShadow")
		if not props.Inset then
			sh.ShowBehindParent = false -- glass panels are see-through
		end
		for k, v in props do
			(sh :: any)[k] = v
		end
		sh.Parent = parent
		return sh
	end)
	return if ok then shadow else nil
end

-- The dark side of a thing in this colour (what you see of it under the edge).
function Ui.shade(color: Color3): Color3
	local h, s, v = color:ToHSV()
	return Color3.fromHSV(h, math.min(s * 1.12, 1), v * 0.46)
end

-- Makes something look thick: `depth` pixels of side in its own colour under the edge, outlined.
-- `outline` = the thickness of its UIStroke. The side is the shadow "Lip", its outline "Rim".
function Ui.thick(g: Instance, color: Color3, depth: number, outline: number?)
	local line = outline or 3
	local down = UDim2.fromOffset(0, line + depth)
	Ui.shadow(g, { Name = "Rim", Color = Ui.T.INK, Offset = down, Spread = UDim2.fromOffset(line - 1, line - 1), ZIndex = -2 })
	Ui.shadow(g, { Name = "Lip", Color = Ui.shade(color), Offset = down, ZIndex = -1 })
end

-- A bright sheen that sweeps across `g` once (new goal, window opening, banner).
function Ui.shine(g: GuiObject, radius: number?, seconds: number?, strength: number?)
	local f = Ui.new("Frame", { Name = "Shine", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = g.ZIndex + 1, Parent = g })
	Ui.corner(radius or 12).Parent = f
	local grad = Ui.new("UIGradient", {
		Rotation = 18,
		Offset = Vector2.new(-0.8, 0),
		Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.4, 1),
			NumberSequenceKeypoint.new(0.5, 1 - (strength or 0.5)),
			NumberSequenceKeypoint.new(0.6, 1),
			NumberSequenceKeypoint.new(1, 1),
		}),
		Parent = f,
	})
	local time = seconds or 0.6
	TweenService:Create(grad, TweenInfo.new(time, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { Offset = Vector2.new(0.8, 0) }):Play()
	task.delay(time, function()
		f:Destroy()
	end)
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

-- Soft glossy top (like sea glass) over a colour, darker at the bottom. The colour itself is the
-- background and the gradient only shades it: a UIGradient colours the button's text as well, so a
-- coloured one turned every label the colour of its button.
local GLOSS = ColorSequence.new({
	ColorSequenceKeypoint.new(0, Color3.new(1, 1, 1)),
	ColorSequenceKeypoint.new(0.48, Color3.new(0.95, 0.95, 0.95)),
	ColorSequenceKeypoint.new(0.52, Color3.new(0.87, 0.87, 0.88)),
	ColorSequenceKeypoint.new(1, Color3.new(0.74, 0.73, 0.78)),
})
local function paint(b: any, color: Color3)
	local h, s, v = color:ToHSV()
	b.BackgroundColor3 = Color3.fromHSV(h, s * 0.86, math.min(v * 1.16, 1))
	local g = b:FindFirstChildOfClass("UIGradient") or Ui.new("UIGradient", { Rotation = 90, Parent = b })
	g.Color = GLOSS
	local lip = b:FindFirstChild("Lip")
	if lip then
		lip.Color = Ui.shade(color)
	end
end

-- Springy hover / press for a button. `tilt` (degrees) leans it a little as well; only use that
-- outside scrolling lists, because turned objects are not clipped by them.
local HOVER = TweenInfo.new(0.22, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
local PRESS = TweenInfo.new(0.07, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
local RELEASE = TweenInfo.new(0.34, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
function Ui.spring(b: GuiButton, hover: number?, press: number?, tilt: number?)
	local up, down, lean = hover or 1.05, press or 0.92, tilt or 0
	local scale = b:FindFirstChildOfClass("UIScale") or Ui.new("UIScale", { Parent = b })
	local over = false
	-- a thick button goes down into its side when it is pressed
	local rest: UDim2? = nil
	local function to(info: TweenInfo, size: number, turn: number)
		TweenService:Create(scale, info, { Scale = size }):Play()
		-- (looked up here: the HUD tiles swap theirs after they are made)
		local lip, rim = b:FindFirstChild("Lip") :: any, b:FindFirstChild("Rim") :: any
		if lip and rim then
			rest = rest or lip.Offset
			local at = if size < 1 then UDim2.fromOffset(0, 3) else rest
			TweenService:Create(lip, info, { Offset = at }):Play()
			TweenService:Create(rim, info, { Offset = at }):Play()
		end
		if lean ~= 0 then
			TweenService:Create(b, info, { Rotation = turn }):Play()
		end
	end
	local function enter()
		-- a finger has no hover
		if UserInputService.PreferredInput ~= Enum.PreferredInput.Touch then
			over = true
			to(HOVER, up, -lean)
		end
	end
	local function leave()
		over = false
		to(HOVER, 1, 0)
	end
	b.MouseEnter:Connect(enter)
	b.MouseLeave:Connect(leave)
	b.SelectionGained:Connect(enter) -- gamepad
	b.SelectionLost:Connect(leave)
	b.MouseButton1Down:Connect(function()
		to(PRESS, down, lean)
	end)
	b.MouseButton1Up:Connect(function()
		to(RELEASE, if over then up else 1, if over then -lean else 0)
	end)
	-- (click and hover sounds: client/Sfx hooks every button itself)
end

-- A chunky rounded button: glossy colour, bright top edge, dark lip underneath, springy press.
-- `tilt` = degrees it leans on hover (menu tiles; not inside scrolling lists).
function Ui.button(props: { [string]: any }, color: Color3, onClick: (() -> ())?, tilt: number?): TextButton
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
	Ui.corner(11).Parent = b
	Ui.stroke(3).Parent = b
	paint(b, color)
	if RICH then
		local size = props.Size :: UDim2?
		local tall = if size and size.Y.Scale == 0 then size.Y.Offset else 50
		Ui.thick(b, color, if tall <= 34 then 3 elseif tall <= 48 then 4 else 6)
		Ui.shadow(b, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.45, Offset = UDim2.fromOffset(0, 3) })
	end
	local pad = Ui.new("UIPadding", {
		PaddingTop = UDim.new(0.15, 0),
		PaddingBottom = UDim.new(0.15, 0),
		PaddingLeft = UDim.new(0.06, 0),
		PaddingRight = UDim.new(0.06, 0),
	})
	pad.Parent = b
	b.TextStrokeTransparency = 0
	b.TextStrokeColor3 = Ui.T.INK
	Ui.new("UIScale", { Scale = 1, Parent = b })
	Ui.spring(b, nil, nil, tilt)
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
	if not small then
		Ui.shadow(f, { Name = "Drop", Color = rgb(20, 8, 30), Transparency = 0.45, BlurRadius = UDim.new(0, 26), Offset = UDim2.fromOffset(0, 18), ZIndex = -3 })
		Ui.thick(f, Ui.T.GLASS, 7, 4)
	elseif RICH then
		Ui.shadow(f, { Name = "Lip", Color = Ui.shade(base), Offset = UDim2.fromOffset(0, 5) })
	end
	if RICH then
		-- a bright rim along the top edge, like light catching glass
		Ui.shadow(f, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = if small then 0.8 else 0.7, Offset = UDim2.fromOffset(0, 2) })
	end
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

-- Recolour a Ui.button (or anything with a glossy UIGradient). Greyed buttons stay clickable
-- unless `enabled` is false.
function Ui.tint(b: GuiObject, color: Color3)
	paint(b, color)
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
	local f = Ui.new("Frame", { BackgroundColor3 = rgb(222, 226, 232), BorderSizePixel = 0 })
	for k, v in props do
		(f :: any)[k] = v
	end
	Ui.corner(14).Parent = f
	Ui.new("UIStroke", { Name = "Border", Thickness = 3, Color = accent, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = f })
	Ui.new("UIGradient", {
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, accent:Lerp(Ui.T.GLASS_DEEP, 0.36)),
			ColorSequenceKeypoint.new(0.55, accent:Lerp(Ui.T.GLASS_DEEP, 0.74)),
			ColorSequenceKeypoint.new(1, Ui.T.GLASS_DEEP:Lerp(Color3.new(0, 0, 0), 0.2)),
		}),
		Rotation = 90,
		Parent = f,
	})
	if RICH then
		-- the accent colour glows in from the edges
		Ui.shadow(f, { Name = "Lip", Color = Ui.shade(accent), Offset = UDim2.fromOffset(0, 8) })
		Ui.shadow(f, { Name = "Inner", Inset = true, Color = accent:Lerp(Color3.new(1, 1, 1), 0.35), Transparency = 0.6, BlurRadius = UDim.new(0, 14), Spread = UDim2.fromOffset(2, 2) })
	end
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
	Ui.spring(b, 1.04, 0.94)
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
		paint(b, color)
		Ui.thick(b, color, 5)
		Ui.shadow(b, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.6, Offset = UDim2.fromOffset(0, 3) })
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
-- Windows share the middle of the screen: opening one closes any other that is open.
local HEADER_H = 74
local EDGE_X, EDGE_Y = 48, 46 -- the banner, the medal and the thick side stick out this much in all
local windows: { any } = {}
function Ui.window(gui: Instance, opts: { [string]: any }): any
	local size: Vector2 = opts.size or Vector2.new(780, 520)
	local accent: Color3 = opts.accent or Ui.T.CORAL
	local win = {}
	-- the world dims a little behind an open window (a plain Frame, so taps still go through)
	local scrim = Ui.new("Frame", {
		Name = "Scrim",
		BackgroundColor3 = rgb(10, 20, 44),
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Position = UDim2.fromOffset(-120, -120),
		Size = UDim2.new(1, 240, 1, 240),
		ZIndex = 0,
		Visible = false,
		Parent = gui,
	})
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
	Ui.shadow(frame, { Name = "Drop", Color = rgb(14, 6, 28), Transparency = 0.3, BlurRadius = UDim.new(0, 48), Offset = UDim2.fromOffset(0, 26), ZIndex = -3 })
	Ui.thick(frame, accent, 9, 4)
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(46, 132, 160), rgb(14, 50, 88)), Rotation = 90, Parent = frame })
	-- light falling through the water: wide soft beams that sway while the window is open
	local beams = Ui.new("Frame", { Name = "Beams", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Position = UDim2.fromOffset(3, 3), Size = UDim2.new(1, -6, 1, -6), Parent = frame })
	Ui.corner(17).Parent = beams
	local bk = {}
	for i = 0, 14 do
		table.insert(bk, NumberSequenceKeypoint.new(i / 14, if i % 4 == 2 then 0.86 elseif i % 4 == 0 then 1 else 0.96))
	end
	local beamGrad = Ui.new("UIGradient", { Transparency = NumberSequence.new(bk), Rotation = 24, Offset = Vector2.new(-0.07, 0), Parent = beams })
	local sway = TweenService:Create(beamGrad, TweenInfo.new(4.5, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Offset = Vector2.new(0.07, 0) })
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

	-- header banner, a thick plate hanging over the window's edges: sunset strip with diagonal sheen stripes
	local h, s, v = accent:ToHSV()
	local bannerColor = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromHSV(h, s * 0.8, math.min(v * 1.15, 1))),
		ColorSequenceKeypoint.new(0.6, accent),
		ColorSequenceKeypoint.new(1, Color3.fromHSV((h + 0.04) % 1, s, v * 0.85)),
	})
	local header = Ui.new("Frame", { Name = "Header", Position = UDim2.fromOffset(-12, -12), Size = UDim2.new(1, 24, 0, HEADER_H + 6), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = frame })
	Ui.corner(20).Parent = header
	Ui.stroke(4, Ui.T.INK).Parent = header
	Ui.new("UIGradient", { Color = bannerColor, Parent = header })
	Ui.shadow(header, { Name = "Drop", Color = rgb(8, 10, 34), Transparency = 0.45, BlurRadius = UDim.new(0, 16), Offset = UDim2.fromOffset(0, 17), ZIndex = -3 })
	Ui.thick(header, accent, 6, 4)
	Ui.shadow(header, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.35, Offset = UDim2.fromOffset(0, 4) })
	-- the top half shines
	local sheen = Ui.new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = header })
	Ui.corner(20).Parent = sheen
	Ui.new("UIGradient", {
		Rotation = 90,
		Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.66),
			NumberSequenceKeypoint.new(0.47, 0.84),
			NumberSequenceKeypoint.new(0.5, 1),
			NumberSequenceKeypoint.new(1, 1),
		}),
		Parent = sheen,
	})
	local stripes = Ui.new("Frame", { Size = UDim2.fromScale(1, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = header })
	Ui.corner(20).Parent = stripes
	local tk = {}
	for i = 0, 18 do
		table.insert(tk, NumberSequenceKeypoint.new(i / 18, if i % 2 == 0 then 0.88 else 1))
	end
	Ui.new("UIGradient", { Transparency = NumberSequence.new(tk), Rotation = 25, Parent = stripes })

	-- icon medallion overlapping the banner's left end
	local medal = Ui.new("Frame", {
		Name = "Medal",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromOffset(32, HEADER_H * 0.5 - 8),
		Size = UDim2.fromOffset(98, 98),
		BackgroundColor3 = Ui.T.CREAM,
		BorderSizePixel = 0,
		ZIndex = 3,
		Parent = frame,
	})
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = medal })
	Ui.stroke(4, Ui.T.INK).Parent = medal
	Ui.new("UIGradient", { Color = ColorSequence.new(Ui.T.CREAM, accent:Lerp(Ui.T.SAND, 0.6)), Rotation = 90, Parent = medal })
	Ui.thick(medal, accent:Lerp(Ui.T.SAND, 0.4), 5, 4)
	Ui.shadow(medal, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.1, Offset = UDim2.fromOffset(0, 4) })
	local medalScale = Ui.new("UIScale", { Parent = medal })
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

	win.title = Ui.label({ Name = "Title", Position = UDim2.fromOffset(98, 0), Size = UDim2.new(1, -178, 0, 38), Text = opts.title or "", TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 3, ZIndex = 3, Parent = frame })
	-- the letters are thick too: the same word in plum, a little lower
	local deep = Ui.label({ Name = "TitleSide", Position = UDim2.fromOffset(98, 4), Size = UDim2.new(1, -178, 0, 38), Text = win.title.Text, TextColor3 = Ui.T.INK, TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 3, ZIndex = 2, Parent = frame })
	win.title:GetPropertyChangedSignal("Text"):Connect(function()
		deep.Text = win.title.Text
	end)
	win.subtitle = Ui.label({ Name = "Subtitle", Position = UDim2.fromOffset(100, 41), Size = UDim2.new(1, -180, 0, 20), Text = opts.subtitle or "", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Ui.T.CREAM, StrokeThickness = 2, ZIndex = 2, Parent = frame })

	local close = Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, 2, 0, HEADER_H * 0.5 - 11), Size = UDim2.fromOffset(56, 56), Text = "X", ZIndex = 3 }, Ui.T.RED, function()
		if opts.onClose then
			opts.onClose()
		else
			win.close()
		end
	end)
	close.Parent = frame
	close:FindFirstChildOfClass("UICorner").CornerRadius = UDim.new(0.5, 0)
	win.closeButton = close

	-- the window fades in and out through this sheet of glass laid over it
	local veil = Ui.new("Frame", { Name = "Veil", BackgroundColor3 = rgb(30, 104, 122), BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 60, Visible = false, Parent = frame })
	Ui.corner(20).Parent = veil
	local headVeil = Ui.new("Frame", { Name = "Veil", BackgroundColor3 = rgb(30, 104, 122), BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 60, Parent = header })
	Ui.corner(20).Parent = headVeil
	veil:GetPropertyChangedSignal("BackgroundTransparency"):Connect(function()
		headVeil.BackgroundTransparency = veil.BackgroundTransparency
	end)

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
		local sc = math.clamp(math.min((area.Y - EDGE_Y) / minH, (area.X - EDGE_X) / size.X, 1), 0.35, 1)
		frame.Size = UDim2.fromOffset(size.X, math.clamp(math.floor((area.Y - EDGE_Y) / sc), minH, size.Y))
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
	local live = false -- open, or opening (the frame stays visible for a moment while it closes)
	function win.open()
		for _, other in windows do
			if other ~= win and other.isOpen() then
				other.leave()
			end
		end
		token += 1
		local my = token
		if openTween then
			openTween:Cancel()
		end
		if not live then
			Ui.sound("open")
		end
		live = true
		local target = fitScale()
		frame.Visible = true
		fit.Scale = target * 0.72
		frame.Position = UDim2.fromScale(0.5, 0.56)
		scrim.Visible = true
		veil.Visible = true
		veil.BackgroundTransparency = 0
		openTween = TweenService:Create(fit, TweenInfo.new(0.38, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = target })
		openTween:Play()
		-- the medal swings in a moment later
		medalScale.Scale = 0.3
		medal.Rotation = -50
		TweenService:Create(medalScale, TweenInfo.new(0.5, Enum.EasingStyle.Back, Enum.EasingDirection.Out, 0, false, 0.1), { Scale = 1 }):Play()
		TweenService:Create(medal, TweenInfo.new(0.7, Enum.EasingStyle.Elastic, Enum.EasingDirection.Out, 0, false, 0.1), { Rotation = 0 }):Play()
		if not GuiService.ReducedMotionEnabled then
			sway:Play()
		end
		TweenService:Create(frame, TweenInfo.new(0.3, Enum.EasingStyle.Quint, Enum.EasingDirection.Out), { Position = UDim2.fromScale(0.5, 0.5) }):Play()
		TweenService:Create(scrim, TweenInfo.new(0.25), { BackgroundTransparency = 0.6 }):Play()
		TweenService:Create(veil, TweenInfo.new(0.24, Enum.EasingStyle.Sine), { BackgroundTransparency = 1 }):Play()
		task.delay(0.26, function()
			if my == token then
				veil.Visible = false
				Ui.shine(header, 20, 0.55, 0.45)
			end
		end)
	end
	function win.close()
		if not live then
			return
		end
		live = false
		token += 1
		local my = token
		if openTween then
			openTween:Cancel()
		end
		Ui.sound("close")
		veil.Visible = true
		local out = TweenInfo.new(0.14, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		TweenService:Create(veil, out, { BackgroundTransparency = 0.25 }):Play()
		TweenService:Create(scrim, out, { BackgroundTransparency = 1 }):Play()
		TweenService:Create(frame, out, { Position = UDim2.fromScale(0.5, 0.53) }):Play()
		TweenService:Create(fit, out, { Scale = fit.Scale * 0.8 }):Play()
		task.delay(0.15, function()
			if my == token then
				frame.Visible = false
				sway:Pause()
				scrim.Visible = false
				veil.Visible = false
			end
		end)
	end
	function win.isOpen(): boolean
		return live
	end
	-- another window is taking the screen
	function win.leave()
		if opts.onClose then
			opts.onClose() -- lets the owner tidy its own state
		end
		win.close()
	end
	table.insert(windows, win)
	return win
end

-- Key hints in a tip ("hold E ...") in the words of what the player is holding.
function Ui.keyText(text: string): string
	local input = UserInputService.PreferredInput
	if input == Enum.PreferredInput.Touch then
		text = text:gsub("([Hh])old E%f[%W]", "%1old the button"):gsub("press E%f[%W]", "tap the button")
	elseif input == Enum.PreferredInput.Gamepad then
		text = text:gsub("([Hh])old E%f[%W]", "%1old X"):gsub("press E%f[%W]", "press X")
	end
	return text
end

-- How far a full-screen gui (ScreenInsets None) reaches past the safe area on the left, right and
-- bottom: phones with a notch or a home bar. Keep buttons that far from its edges.
local safeProbe: ScreenGui? = nil
function Ui.safeGap(full: GuiObject): (number, number, number)
	local probe = safeProbe
	if not probe then
		probe = Ui.new("ScreenGui", { Name = "SafeProbe", ResetOnSpawn = false, ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets, Parent = game:GetService("Players").LocalPlayer:WaitForChild("PlayerGui") }) :: ScreenGui
		safeProbe = probe
	end
	local a, b = full.AbsolutePosition, (probe :: ScreenGui).AbsolutePosition
	local far, safeFar = a + full.AbsoluteSize, b + (probe :: ScreenGui).AbsoluteSize
	return math.clamp(b.X - a.X, 0, 120), math.clamp(far.X - safeFar.X, 0, 120), math.clamp(far.Y - safeFar.Y, 0, 60)
end

-- Closes every open Ui.window (for screens with a gui of their own, like the Daily Spin).
function Ui.closeWindows()
	for _, w in windows do
		if w.isOpen() then
			w.leave()
		end
	end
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
	-- sunk into the window: dark under its top edge, a bright line below it
	Ui.shadow(f, { Name = "Sunk", Inset = true, Color = rgb(4, 14, 34), Transparency = 0.35, BlurRadius = UDim.new(0, 12), Offset = UDim2.fromOffset(0, 7) })
	Ui.shadow(f, { Name = "Ledge", Color = rgb(130, 220, 235), Transparency = 0.72, Offset = UDim2.fromOffset(0, 4) })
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
	if RICH then
		Ui.shadow(f, { Name = "Lip", Color = Ui.shade(color), Offset = UDim2.fromOffset(0, 6) })
		Ui.shadow(f, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.4, Offset = UDim2.fromOffset(0, 3) })
	end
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
	if RICH then
		Ui.shadow(f, { Name = "Lip", Color = Ui.shade(color), Offset = UDim2.fromOffset(0, 5) })
		Ui.shadow(f, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.55, Offset = UDim2.fromOffset(0, 3) })
	end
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
	if RICH then
		Ui.shadow(back, { Name = "Sunk", Inset = true, Color = rgb(2, 8, 24), Transparency = 0.3, BlurRadius = UDim.new(0, 5), Offset = UDim2.fromOffset(0, 3) })
	end
	local fill = Ui.new("Frame", { Size = UDim2.fromScale(0, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Parent = back })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = fill })
	Ui.gradient(color:Lerp(Color3.new(1, 1, 1), 0.4), color).Parent = fill
	if RICH then
		Ui.shadow(fill, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.45, Offset = UDim2.fromOffset(0, 2) })
	end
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

-- Turns a text menu button into a big icon with a chunky caption over its bottom edge.
-- art is an rbxassetid image or an emoji glyph (for buttons the pack has no icon for).
-- Everything is sized by scale, so tiles can be any size.
function Ui.menuIcon(b: TextButton, art: string, caption: string?)
	caption = caption or b.Text
	b.Text = ""
	local pad = b:FindFirstChildOfClass("UIPadding")
	if pad then
		pad:Destroy()
	end
	local place = {
		Name = "MenuIcon",
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.37), -- it stands out over the top of the tile
		ZIndex = 2,
		Parent = b,
	}
	if string.sub(art, 1, 13) == "rbxassetid://" then
		place.Image = art
		place.ScaleType = Enum.ScaleType.Fit
		place.Size = UDim2.fromScale(0.82, 0.82)
		local icon = Ui.new("ImageLabel", place)
		local under = icon:Clone()
		under.Name = "IconShadow"
		under.ImageColor3 = Ui.shade(b.BackgroundColor3)
		under.ImageTransparency = 0.35
		under.Position = UDim2.new(0.5, 0, 0.37, 5)
		under.ZIndex = 1
		under.Parent = b
	else
		place.Text = art
		place.TextScaled = true
		place.TextColor3 = Color3.new(1, 1, 1)
		place.Size = UDim2.fromScale(0.72, 0.72)
		Ui.new("TextLabel", place)
	end
	Ui.label({
		Name = "Caption",
		Text = caption,
		TextColor3 = Color3.new(1, 1, 1),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.86),
		Size = UDim2.fromScale(1.08, 0.29),
		StrokeThickness = 2.5,
		ZIndex = 3,
		Parent = b,
	})
	return b
end

return Ui
