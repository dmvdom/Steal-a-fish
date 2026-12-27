-- The look of Shell Square's boards: a dressed-up frame (lit bulbs, pearls, lanterns, coral, a big
-- model on top) and a screen with player pictures, medals and values.
--   Boards.dress / Boards.screen build them (called by Map/Plaza)
--   Boards.fill / Boards.cards write them (called by LobbyService)
-- Every model used here is already in the place; a missing one is just left out.
local Util = require(script.Parent.Util)
local P, D, model = Util.P, Util.D, Util.prop
local rgb = Color3.fromRGB
local WHITE = Color3.new(1, 1, 1)
local INK = rgb(28, 16, 40)
local GOLD = rgb(230, 164, 48)

local Boards = {}

export type Entry = { id: number?, name: string, value: string }

local PPS = 100 -- screen pixels per stud: the lists are 700 x 900, What's On is 800 x 600

-- name -> title, line under it, icon, colour, model on top { folder, name, width in studs, lift }
Boards.SPECS = {
	LeaderThieves = { title = "TOP THIEVES", sub = "Eggs stolen from the sea", icon = "🥚", color = rgb(255, 112, 76), top = { "MiniModels", "Boss Crown", 3 } },
	LeaderRich = { title = "RICHEST", sub = "Cash earned every second", icon = "💰", color = rgb(70, 200, 105), top = { "MiniModels", "Treasure Chest", 3.4 } },
	LeaderFast = { title = "FASTEST", sub = "Who has the most Speed", icon = "⚡", color = rgb(255, 176, 40), top = { "BoatKit", "Speedboat", 4.6 } },
	LeaderTank = { title = "FANCIEST TANK", sub = "The shiniest tank skins", icon = "🐠", color = rgb(172, 112, 255), top = { "MiniModels", "Giant Pearl", 2.4 } },
	WhatsOn = { title = "WHAT'S ON", sub = "Happening right now", icon = "📣", color = rgb(64, 160, 255), top = { "MiniModels", "Victory Horn", 2.6 } },
}

---------------------------------------------------------------------------
-- screen helpers
---------------------------------------------------------------------------
local function new(class: string, props: { [string]: any }, parent: Instance?): any
	local i = Instance.new(class)
	for k, v in props do
		(i :: any)[k] = v
	end
	i.Parent = parent
	return i
end

local function box(parent: Instance, x: number, y: number, w: number, h: number, color: Color3, round: number, props: { [string]: any }?): Frame
	local f = new("Frame", { Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), BackgroundColor3 = color, BorderSizePixel = 0 })
	for k, v in props or {} do
		f[k] = v
	end
	new("UICorner", { CornerRadius = UDim.new(0, round) }, f)
	f.Parent = parent
	return f
end

local function shade(f: Instance, bottom: number)
	new("UIGradient", { Rotation = 90, Color = ColorSequence.new(WHITE, Color3.new(bottom, bottom, bottom)) }, f)
end

local function stroke(f: Instance, color: Color3, thick: number)
	new("UIStroke", { Color = color, Thickness = thick, ApplyStrokeMode = Enum.ApplyStrokeMode.Border }, f)
end

local function text(parent: Instance, name: string, x: number, y: number, w: number, h: number, s: string, color: Color3, align: Enum.TextXAlignment?): TextLabel
	local t = new("TextLabel", {
		Name = name,
		BackgroundTransparency = 1,
		Position = UDim2.fromOffset(x, y),
		Size = UDim2.fromOffset(w, h),
		Font = Enum.Font.DenkOne,
		TextScaled = true,
		TextColor3 = color,
		TextXAlignment = align or Enum.TextXAlignment.Left,
		Text = s,
	}, parent)
	new("UIStroke", { Color = INK, Thickness = math.clamp(h / 14, 2, 6) }, t)
	return t
end

local MEDAL = { rgb(255, 200, 50), rgb(196, 208, 224), rgb(222, 138, 78) }

-- one player's row; first place is a taller golden card
local function slot(gui: Instance, n: number, rank: number, x: number, y: number, w: number, h: number, accent: Color3, big: boolean, empty: string)
	local metal = MEDAL[rank]
	local card = box(gui, x, y, w, h, if big then rgb(150, 98, 24) else rgb(34, 52, 92), 22, { Name = "Slot" .. n })
	card:SetAttribute("Empty", empty)
	shade(card, 0.62)
	stroke(card, metal or rgb(70, 96, 150), if big then 6 else 4)
	local pad = h * 0.13
	local m = h - pad * 2
	-- medal
	local ms = math.min(m, 92)
	local medal = box(card, pad + 4, (h - ms) / 2, ms, ms, metal or rgb(66, 90, 140), 999, { Name = "Medal" })
	shade(medal, 0.72)
	stroke(medal, INK, 4)
	text(medal, "Rank", ms * 0.1, ms * 0.12, ms * 0.8, ms * 0.76, tostring(rank), WHITE, Enum.TextXAlignment.Center)
	-- picture
	local px = pad + 4 + ms + 16
	local pic = new("ImageLabel", {
		Name = "Pic",
		Position = UDim2.fromOffset(px, pad),
		Size = UDim2.fromOffset(m, m),
		BackgroundColor3 = accent:Lerp(WHITE, 0.45),
		BorderSizePixel = 0,
		Visible = false,
	}, card)
	new("UICorner", { CornerRadius = UDim.new(0, if big then 24 else 16) }, pic)
	stroke(pic, metal or WHITE, if big then 6 else 4)
	-- name + value: side by side on a row, stacked on the big card
	local tx = px + m + 20
	local right = w - 22
	if big then
		text(card, "Who", tx, h * 0.13, right - tx, h * 0.38, "", WHITE)
		text(card, "Value", tx, h * 0.54, right - tx, h * 0.34, "", rgb(255, 226, 120))
	else
		text(card, "Who", tx, h * 0.24, right - tx - 200, h * 0.52, "", WHITE)
		text(card, "Value", right - 190, h * 0.25, 190, h * 0.5, "", accent:Lerp(WHITE, 0.45), Enum.TextXAlignment.Right)
	end
	-- nobody in this place yet
	text(card, "Open", px, h * 0.29, right - px, h * 0.42, empty, rgb(150, 172, 214))
end

---------------------------------------------------------------------------
-- the screen
---------------------------------------------------------------------------
function Boards.screen(part: BasePart, name: string)
	local spec = Boards.SPECS[name]
	local accent: Color3 = spec.color
	local W, H = part.Size.X * PPS, part.Size.Y * PPS
	part.Color = rgb(14, 20, 40)
	local gui = new("SurfaceGui", {
		Name = "Gui",
		Face = Enum.NormalId.Front,
		SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud,
		PixelsPerStud = PPS,
		LightInfluence = 0,
		MaxDistance = 220,
	})
	-- back: deep sea blue with a glow of the board's colour and a few bubbles
	local back = new("Frame", { Name = "Back", Size = UDim2.fromScale(1, 1), BackgroundColor3 = WHITE, BorderSizePixel = 0, ZIndex = 0, ClipsDescendants = true }, gui)
	new("UIGradient", { Rotation = 90, Color = ColorSequence.new(accent:Lerp(rgb(16, 26, 58), 0.6), rgb(10, 16, 36)) }, back)
	for i, b in { { 0.08, 0.95, 90 }, { 0.93, 0.6, 130 }, { 0.6, 0.98, 60 }, { 0.02, 0.45, 70 }, { 0.8, 0.88, 44 } } do
		local bubble = box(back, W * b[1] - b[3] / 2, H * b[2] - b[3] / 2, b[3], b[3], WHITE, 999, { Name = "Bubble" .. i, BackgroundTransparency = 0.95 })
		new("UIStroke", { Color = WHITE, Thickness = 3, Transparency = 0.82 }, bubble)
	end
	-- banner
	local head = box(gui, 14, 14, W - 28, 118, accent, 26, { Name = "Banner" })
	shade(head, 0.68)
	stroke(head, INK, 6)
	box(head, 14, 9, W - 56, 12, WHITE, 6, { Name = "Shine", BackgroundTransparency = 0.6 })
	local badge = box(head, 14, 14, 90, 90, rgb(255, 246, 220), 999, { Name = "Badge" })
	stroke(badge, INK, 5)
	new("TextLabel", { Name = "Icon", BackgroundTransparency = 1, Position = UDim2.fromScale(0.14, 0.14), Size = UDim2.fromScale(0.72, 0.72), Font = Enum.Font.GothamBold, TextScaled = true, Text = spec.icon, TextColor3 = INK }, badge)
	text(head, "Title", 122, 10, W - 28 - 140, 66, spec.title, WHITE)
	text(head, "Sub", 124, 76, W - 28 - 144, 30, spec.sub, rgb(255, 244, 214))

	if name == "WhatsOn" then
		for i = 1, 3 do
			local y = 146 + (i - 1) * 126
			local c = box(gui, 20, y, W - 40, 114, rgb(34, 52, 92), 22, { Name = "Card" .. i })
			shade(c, 0.62)
			stroke(c, accent:Lerp(WHITE, 0.25), 4)
			local b = box(c, 14, 14, 86, 86, rgb(255, 246, 220), 24, { Name = "Badge" })
			stroke(b, INK, 4)
			new("TextLabel", { Name = "Icon", BackgroundTransparency = 1, Position = UDim2.fromScale(0.14, 0.14), Size = UDim2.fromScale(0.72, 0.72), Font = Enum.Font.GothamBold, TextScaled = true, Text = "", TextColor3 = INK }, b)
			text(c, "Head", 120, 14, W - 180, 34, "", rgb(150, 210, 255))
			text(c, "Line", 120, 54, W - 180, 44, "", WHITE)
		end
		local foot = box(gui, 20, 526, W - 40, 58, rgb(255, 120, 170), 29, { Name = "Foot" })
		shade(foot, 0.75)
		stroke(foot, INK, 4)
		text(foot, "Text", 20, 10, W - 80, 38, "Press G or Mini-Games to play!", WHITE, Enum.TextXAlignment.Center)
	elseif name == "LeaderThieves" then
		-- two lists of three: this server, then all time
		for part2, label in { "THIS SERVER", "ALL TIME" } do
			local y = 146 + (part2 - 1) * 376
			local tag = box(gui, 20, y, W - 40, 40, accent:Lerp(INK, 0.45), 14, { Name = "Tag" .. part2 })
			text(tag, "Text", 18, 4, W - 76, 32, label, WHITE)
			local first = (part2 - 1) * 3
			local empty = if part2 == 1 then "Steal an egg to get here!" else "Be the first legend!"
			slot(gui, first + 1, 1, 20, y + 50, W - 40, 122, accent, true, empty)
			slot(gui, first + 2, 2, 20, y + 184, W - 40, 82, accent, false, empty)
			slot(gui, first + 3, 3, 20, y + 276, W - 40, 82, accent, false, empty)
		end
	else
		-- a server holds six players: one big card and five rows
		slot(gui, 1, 1, 20, 150, W - 40, 170, accent, true, "This could be you!")
		for i = 2, 6 do
			slot(gui, i, i, 20, 336 + (i - 2) * 110, W - 40, 98, accent, false, "This could be you!")
		end
	end
	gui.Parent = part
end

---------------------------------------------------------------------------
-- the frame's dressing; base = the foot of the board, front = -Z
---------------------------------------------------------------------------
function Boards.dress(m: Model, name: string, base: CFrame, screen: BasePart, top: number)
	local spec = Boards.SPECS[name]
	local accent: Color3 = spec.color
	local sc = base:ToObjectSpace(screen.CFrame).Position
	local hw, hh = screen.Size.X / 2, screen.Size.Y / 2
	local z = sc.Z - 0.12

	-- a lit edge round the screen, with gold corners
	for _, s in { -1, 1 } do
		D({ Name = "ScreenEdge", Size = Vector3.new(0.16, hh * 2 + 0.3, 0.16), CFrame = base * CFrame.new(s * (hw + 0.08), sc.Y, z), Color = accent:Lerp(INK, 0.25), Material = Enum.Material.Neon, Parent = m })
		D({ Name = "ScreenEdge", Size = Vector3.new(hw * 2 + 0.3, 0.16, 0.16), CFrame = base * CFrame.new(0, sc.Y + s * (hh + 0.08), z), Color = accent, Material = Enum.Material.Neon, Parent = m })
		for _, v in { -1, 1 } do
			D({ Name = "Corner", Size = Vector3.new(0.7, 0.7, 0.3), CFrame = base * CFrame.new(s * (hw + 0.08), sc.Y + v * (hh + 0.08), z) * CFrame.Angles(0, 0, math.rad(45)), Color = GOLD, Parent = m })
			D({ Name = "CornerPearl", Shape = Enum.PartType.Ball, Size = Vector3.one * 0.42, CFrame = base * CFrame.new(s * (hw + 0.08), sc.Y + v * (hh + 0.08), z - 0.16), Color = rgb(255, 244, 236), Reflectance = 0.15, Parent = m })
		end
	end

	-- show bulbs along the coloured bar (the client makes them chase)
	local barY = top - 1.48
	for i = 1, 11 do
		D({ Name = "ShowBulb", Shape = Enum.PartType.Ball, Size = Vector3.one * 0.36, CFrame = base * CFrame.new(-4.75 + (i - 1) * 0.95, barY, -0.92), Color = rgb(255, 236, 170), Material = Enum.Material.Neon, Parent = m })
	end

	-- a lantern on each post
	for _, s in { -1, 1 } do
		local lamp = base * CFrame.new(s * 4.55, sc.Y + 1.4, -1.05)
		P({ Name = "LanternArm", Size = Vector3.new(0.18, 0.18, 1), CFrame = lamp * CFrame.new(0, 0.95, 0.35), Color = rgb(70, 56, 50), Material = Enum.Material.Metal, CanCollide = false, Parent = m })
		D({ Name = "LanternCap", Size = Vector3.new(0.75, 0.2, 0.75), CFrame = lamp * CFrame.new(0, 0.6, 0), Color = GOLD, Parent = m })
		local glass = D({ Name = "Lamp", Size = Vector3.new(0.5, 0.95, 0.5), CFrame = lamp, Color = rgb(255, 214, 130), Material = Enum.Material.Neon, Parent = m })
		D({ Name = "LanternFoot", Size = Vector3.new(0.65, 0.16, 0.65), CFrame = lamp * CFrame.new(0, -0.55, 0), Color = GOLD, Parent = m })
		new("PointLight", { Color = rgb(255, 206, 130), Range = 10, Brightness = 0.7 }, glass)
	end

	-- coral, shells and a starfish round the feet
	model("ReefKit", "ReefTubeCoral", 1.7, base * CFrame.new(-4.5, 0, -1.3) * CFrame.Angles(0, 0.6, 0), m)
	model("ReefKit", "ReefBranchCoral", 1.6, base * CFrame.new(4.5, 0, -1.3) * CFrame.Angles(0, -0.8, 0), m)
	model("BlenderModels", "Conch", 1.1, base * CFrame.new(-3, 0.05, -1.4) * CFrame.Angles(0, 2.2, 0), m)
	model("ReefKit", "ReefBrainCoral", 1.1, base * CFrame.new(3.2, 0, -1.35), m)
	model("ReefKit", "ReefStarfish", 1, base * CFrame.new(3.9, sc.Y - hh + 0.4, -0.95) * CFrame.Angles(math.rad(-90), 0, 0), m)

	-- the big model on a gold stand
	P({ Name = "TopStand", Size = Vector3.new(3, 0.5, 1.3), CFrame = base * CFrame.new(0, top + 0.1, 0), Color = GOLD, Parent = m })
	P({ Name = "TopStand", Size = Vector3.new(2.3, 0.35, 1.1), CFrame = base * CFrame.new(0, top + 0.5, 0), Color = accent, Parent = m })
	local t = spec.top
	local topper = model(t[1], t[2], t[3], base, m, "Topper")
	if topper then
		-- stand it on its lowest point, whatever its pivot is; the client turns it slowly
		local cf, size = topper:GetBoundingBox()
		topper.WorldPivot = CFrame.new(cf.Position) * base.Rotation
		topper:PivotTo(base * CFrame.new(0, top + 0.85 + size.Y / 2, 0))
		local body = topper:FindFirstChildWhichIsA("BasePart", true)
		if body then
			new("ParticleEmitter", {
				Texture = "rbxasset://textures/particles/sparkles_main.dds",
				Color = ColorSequence.new(WHITE, accent:Lerp(WHITE, 0.4)),
				LightEmission = 1,
				Rate = 4,
				Lifetime = NumberRange.new(0.6, 1.1),
				Speed = NumberRange.new(0.3, 0.9),
				SpreadAngle = Vector2.new(180, 180),
				Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.4, 0.4), NumberSequenceKeypoint.new(1, 0) }),
			}, body)
		end
	end
end

---------------------------------------------------------------------------
-- writing
---------------------------------------------------------------------------
local function guiOf(name: string): Instance?
	local map = workspace:FindFirstChild("Map")
	local sq = map and map:FindFirstChild("ShellSquare")
	local b = sq and sq:FindFirstChild(name)
	local screen = b and b:FindFirstChild("Screen")
	return screen and screen:FindFirstChild("Gui")
end

-- rows from slot `first` on; slots past the end of the list show their "nobody yet" line, or `note`
function Boards.fill(name: string, list: { Entry }, first: number, count: number, note: string?)
	local gui = guiOf(name)
	if not gui then
		return
	end
	for i = 1, count do
		local card: any = gui:FindFirstChild("Slot" .. (first + i - 1))
		if card then
			local e = list[i]
			card.Pic.Visible = e ~= nil
			card.Open.Visible = e == nil
			card.Who.Text = if e then e.name else ""
			card.Value.Text = if e then e.value else ""
			if e then
				card.Pic.Image = if e.id and e.id > 0 then "rbxthumb://type=AvatarHeadShot&id=" .. e.id .. "&w=150&h=150" else ""
			else
				card.Open.Text = if note then (if i == 1 then note else "...") else card:GetAttribute("Empty")
			end
		end
	end
end

-- What's On: { icon, heading, line, line colour }
function Boards.cards(name: string, list: { { any } })
	local gui = guiOf(name)
	if not gui then
		return
	end
	for i, c in list do
		local card: any = gui:FindFirstChild("Card" .. i)
		if card then
			card.Badge.Icon.Text = c[1]
			card.Head.Text = c[2]
			card.Line.Text = c[3]
			card.Line.TextColor3 = c[4] or WHITE
		end
	end
end

return Boards
