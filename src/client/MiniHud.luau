-- The screen of a mini-game round: thick, layered plates with real models on them.
--   * Top: the game's badge and name, a big clock that empties, and your status.
--   * Current Run also gets a track: you, the checkpoints and the serpent creeping up behind you.
--   * Left: the ranking and what you are playing for.
--   * The 3-2-1-GO numbers and the goal ribbon.
-- client/MiniGames tells it what happens: start, state, hot, count, goal, stat, hide.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Ui = require(script.Parent.Ui)
local Layout = require(ReplicatedStorage.Shared.MGLayout)

local rgb = Color3.fromRGB
local WHITE, INK = Color3.new(1, 1, 1), Ui.T.INK
local player = Players.LocalPlayer
local race = Layout.race

-- colour, model on the badge (ReplicatedStorage.MiniModels; yaw 180 = its face to you), emoji if it is not there
local GAMES: { [string]: any } = {
	Dodge = { color = rgb(255, 92, 92), model = "Slam Shark", glyph = "🦈", yaw = -130 },
	Pearl = { color = rgb(255, 140, 205), model = "Giant Pearl", glyph = "⚪", yaw = 0 },
	Treasure = { color = rgb(255, 184, 56), model = "Treasure Chest", glyph = "💰", yaw = 205 },
	Tiles = { color = rgb(176, 104, 255), model = "Queen Jelly", glyph = "🎐", yaw = 200 },
	Race = { color = rgb(48, 178, 255), model = "Boost Ring", glyph = "🏁", yaw = 25 },
	Boss = { color = rgb(255, 122, 48), model = "Boss Crown", glyph = "👑", yaw = 180 },
}
local RANKS = { rgb(255, 208, 72), rgb(205, 220, 235), rgb(226, 146, 88) }
local ROWS = 6
local BEHIND = 60 -- studs of track before the start line (the serpent comes from there)

local MiniHud = {}

---------------------------------------------------------------------------
-- building blocks
---------------------------------------------------------------------------
-- A thick plate: a dark side under a glossy face. Returns the holder and the face.
local function plate(props: { [string]: any }, color: Color3, radius: number, depth: number): (Frame, Frame)
	local holder = Ui.new("Frame", { BackgroundTransparency = 1 })
	for k, v in props do
		(holder :: any)[k] = v
	end
	local side = Ui.new("Frame", { Name = "Side", BackgroundColor3 = color:Lerp(rgb(12, 14, 40), 0.62), BorderSizePixel = 0, Position = UDim2.fromOffset(0, depth), Size = UDim2.fromScale(1, 1), ZIndex = 1, Parent = holder })
	Ui.corner(radius).Parent = side
	Ui.stroke(3).Parent = side
	Ui.shadow(side, { Name = "Drop", Color = rgb(10, 6, 26), Transparency = 0.5, BlurRadius = UDim.new(0, 16), Offset = UDim2.fromOffset(0, 7) })
	local face = Ui.new("Frame", { Name = "Face", BackgroundColor3 = color, BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
	Ui.corner(radius).Parent = face
	Ui.stroke(3).Parent = face
	Ui.new("UIGradient", {
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, WHITE),
			ColorSequenceKeypoint.new(0.46, rgb(232, 232, 236)),
			ColorSequenceKeypoint.new(0.5, rgb(208, 208, 216)),
			ColorSequenceKeypoint.new(1, rgb(168, 166, 186)),
		}),
		Rotation = 90,
		Parent = face,
	})
	Ui.shadow(face, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.45, Offset = UDim2.fromOffset(0, 3) })
	return holder, face
end

local function recolor(holder: Frame, color: Color3)
	(holder :: any).Face.BackgroundColor3 = color;
	(holder :: any).Side.BackgroundColor3 = color:Lerp(rgb(12, 14, 40), 0.62)
end

local function set(l: TextLabel, text: string)
	text = string.gsub(text, "<3 ?", "❤️")
	if l.Text ~= text then
		l.Text = text
	end
end

-- a real mini-game model in a little window (or an emoji)
local function picture(parent: Instance, name: string, glyph: string, yaw: number, only: ((BasePart) -> boolean)?, zoom: number?)
	local folder = ReplicatedStorage:FindFirstChild("MiniModels")
	local source = folder and folder:FindFirstChild(name)
	if source and source:IsA("Model") then
		local m = source:Clone()
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				d.Anchored = true
				if only and not only(d) then
					d:Destroy()
				end
			end
		end
		local ok = pcall(Ui.viewport, { Name = "Picture", Size = UDim2.fromScale(1, 1), ZIndex = 6, Parent = parent }, m, { yaw = yaw, zoom = zoom or 1.95, lift = 0.2 })
		if ok then
			return
		end
		m:Destroy()
	end
	Ui.icon({ Name = "Picture", Size = UDim2.fromScale(1, 1), Text = glyph, ZIndex = 6, Parent = parent }, glyph)
end

local function fit(frame: GuiObject): UIScale
	local scale = Ui.new("UIScale", { Name = "Fit", Parent = frame })
	local function update()
		local cam = workspace.CurrentCamera
		local v = if cam then cam.ViewportSize else Vector2.new(1300, 760)
		scale.Scale = math.clamp(math.min(v.Y / 760, v.X / 900), 0.6, 1.15)
	end
	update()
	workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(update)
	return scale
end

---------------------------------------------------------------------------
-- the whole thing
---------------------------------------------------------------------------
function MiniHud.new(): any
	local hud: any = {}
	-- (its own screen: the plates are stacked inside each other, so ZIndex has to count per parent)
	local gui = Ui.new("ScreenGui", { Name = "MiniHud", ResetOnSpawn = false, DisplayOrder = 8, IgnoreGuiInset = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = player:WaitForChild("PlayerGui") })
	local look, id = GAMES.Race, "Race"
	local total = 60

	---- top ----
	local top = Ui.new("Frame", { Name = "RoundTop", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 8), Size = UDim2.fromOffset(620, 100), Visible = false, Parent = gui })
	fit(top)
	local left, leftFace = plate({ Name = "Name", Position = UDim2.fromOffset(18, 14), Size = UDim2.fromOffset(264, 46), Parent = top }, look.color, 16, 6)
	local right, rightFace = plate({ Name = "Status", Position = UDim2.fromOffset(338, 14), Size = UDim2.fromOffset(264, 46), Parent = top }, rgb(30, 74, 118), 16, 6)
	local name = Ui.label({ Position = UDim2.fromOffset(52, 8), Size = UDim2.new(1, -106, 1, -16), StrokeThickness = 3, ZIndex = 3, Parent = leftFace })
	local status = Ui.label({ Position = UDim2.fromOffset(50, 10), Size = UDim2.new(1, -62, 1, -20), StrokeThickness = 2.5, ZIndex = 3, Parent = rightFace })
	-- the badge hangs over the left end
	local badge, badgeFace = plate({ Name = "Badge", Position = UDim2.fromOffset(-6, 2), Size = UDim2.fromOffset(68, 68), ZIndex = 4, Parent = top }, rgb(255, 242, 220), 34, 5)
	-- the clock
	local clock, clockFace = plate({ Name = "Clock", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromOffset(310, 0), Size = UDim2.fromOffset(96, 74), ZIndex = 5, Parent = top }, rgb(255, 242, 220), 24, 7)
	local clockScale = Ui.new("UIScale", { Parent = clock })
	local digits = Ui.label({ Position = UDim2.fromOffset(6, 8), Size = UDim2.new(1, -12, 0, 42), TextColor3 = INK, StrokeThickness = 0, ZIndex = 6, Parent = clockFace })
	local bar = Ui.new("Frame", { BackgroundColor3 = rgb(94, 62, 88), BorderSizePixel = 0, Position = UDim2.new(0, 11, 1, -20), Size = UDim2.new(1, -22, 0, 11), ZIndex = 6, Parent = clockFace })
	Ui.corner(6).Parent = bar
	local fill = Ui.new("Frame", { BackgroundColor3 = rgb(120, 230, 130), BorderSizePixel = 0, Size = UDim2.fromScale(1, 1), ZIndex = 7, Parent = bar })
	Ui.corner(6).Parent = fill

	---- the race track ----
	local track = Ui.new("Frame", { Name = "Track", BackgroundTransparency = 1, Position = UDim2.fromOffset(40, 88), Size = UDim2.fromOffset(540, 34), Visible = false, Parent = top })
	local rail = Ui.new("Frame", { BackgroundColor3 = rgb(16, 52, 88), BorderSizePixel = 0, Position = UDim2.fromOffset(0, 12), Size = UDim2.new(1, 0, 0, 14), Parent = track })
	Ui.corner(7).Parent = rail
	Ui.stroke(3).Parent = rail
	Ui.shadow(rail, { Name = "Drop", Color = rgb(10, 6, 26), Transparency = 0.5, BlurRadius = UDim.new(0, 10), Offset = UDim2.fromOffset(0, 5) })
	local function along(d: number): number
		return math.clamp((d + BEHIND) / (race.finishD + BEHIND), 0, 1)
	end
	local water = Ui.new("Frame", { BackgroundColor3 = WHITE, BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), ZIndex = 2, Parent = rail })
	Ui.corner(7).Parent = water
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(70, 190, 255), rgb(150, 245, 255)), Parent = water })
	local danger = Ui.new("Frame", { BackgroundColor3 = WHITE, BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), ZIndex = 3, Parent = rail })
	Ui.corner(7).Parent = danger
	Ui.new("UIGradient", { Color = ColorSequence.new(rgb(130, 20, 50), rgb(255, 76, 76)), Parent = danger })
	local pips = {}
	for i = 1, #race.checkpoints do
		local pip = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(along(race.checkpoints[i][1]), 0.5), Size = UDim2.fromOffset(16, 16), Rotation = 45, BackgroundColor3 = rgb(96, 120, 146), BorderSizePixel = 0, ZIndex = 4, Parent = rail })
		Ui.corner(4).Parent = pip
		Ui.stroke(2.5).Parent = pip
		pips[i] = pip
	end
	Ui.icon({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(1, 6, 0.5, -5), Size = UDim2.fromOffset(30, 30), ZIndex = 5, Parent = rail }, "🏁")
	local snake = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.62, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.fromOffset(58, 58), ZIndex = 6, Parent = rail })
	local snakeScale = Ui.new("UIScale", { Parent = snake })
	picture(snake, "Current Serpent", "🐍", -118, function(p)
		return p.Name ~= "Tail" and string.sub(p.Name, 1, 3) ~= "Seg"
	end, 1.7)
	local me = Ui.new("ImageLabel", { BackgroundColor3 = rgb(255, 214, 90), BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.fromOffset(32, 32), Image = string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=60&h=60", math.max(player.UserId, 1)), ZIndex = 7, Parent = rail })
	Ui.corner(16).Parent = me
	Ui.stroke(3).Parent = me
	local gapText = Ui.label({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 33), Size = UDim2.fromOffset(330, 21), StrokeThickness = 2.5, Parent = track })

	---- left: the ranking ----
	local panel, panelFace = plate({ Name = "Ranking", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 16, 0.62, 0), Size = UDim2.fromOffset(250, 150), Visible = false, Parent = gui }, rgb(26, 74, 112), 18, 8)
	fit(panel)
	local ribbon, ribbonFace = plate({ Name = "Ribbon", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, -14), Size = UDim2.new(1, -44, 0, 34), ZIndex = 4, Parent = panel }, look.color, 12, 5)
	Ui.label({ Position = UDim2.fromOffset(8, 5), Size = UDim2.new(1, -16, 1, -10), Text = "🏆 RANKING", StrokeThickness = 2.5, ZIndex = 5, Parent = ribbonFace })
	type Row = { frame: Frame, border: UIStroke, rank: TextLabel, disc: Frame, name: TextLabel, value: TextLabel }
	local rows: { Row } = {}
	for i = 1, ROWS do
		local f = Ui.new("Frame", { BackgroundColor3 = rgb(12, 40, 66), BorderSizePixel = 0, Position = UDim2.fromOffset(10, 28 + (i - 1) * 34), Size = UDim2.new(1, -20, 0, 30), Visible = false, ZIndex = 3, Parent = panelFace })
		Ui.corner(9).Parent = f
		local border = Ui.stroke(2)
		border.Parent = f
		local disc = Ui.new("Frame", { BackgroundColor3 = RANKS[i] or rgb(96, 128, 158), BorderSizePixel = 0, Position = UDim2.fromOffset(-4, -1), Size = UDim2.fromOffset(32, 32), ZIndex = 4, Parent = f })
		Ui.corner(16).Parent = disc
		Ui.stroke(2.5).Parent = disc
		Ui.shadow(disc, { Name = "Gloss", Inset = true, Color = WHITE, Transparency = 0.3, Offset = UDim2.fromOffset(0, 3) })
		local rank = Ui.label({ Position = UDim2.fromOffset(4, 5), Size = UDim2.new(1, -8, 1, -10), Text = tostring(i), ZIndex = 5, Parent = disc })
		local who = Ui.label({ Position = UDim2.fromOffset(34, 5), Size = UDim2.new(1, -112, 1, -10), TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 4, Parent = f })
		local value = Ui.label({ AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 5), Size = UDim2.new(0, 66, 1, -10), TextXAlignment = Enum.TextXAlignment.Right, TextColor3 = rgb(150, 235, 255), ZIndex = 4, Parent = f })
		rows[i] = { frame = f, border = border, rank = rank, disc = disc, name = who, value = value }
	end
	local mine = Ui.label({ AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0, 12, 1, -8), Size = UDim2.new(1, -24, 0, 20), TextColor3 = rgb(255, 226, 130), ZIndex = 3, Parent = panelFace })
	local shown = -1
	local function setBoard(list: { any })
		local n = math.min(#list, ROWS)
		for i, row in rows do
			local r = list[i]
			row.frame.Visible = i <= n
			if r and i <= n then
				local own = r.name == player.DisplayName
				set(row.name, tostring(r.name))
				set(row.value, tostring(r.value))
				row.frame.BackgroundColor3 = if own then rgb(150, 98, 24) else rgb(12, 40, 66)
				row.border.Color = if own then rgb(255, 220, 110) else INK
			end
		end
		if n ~= shown then
			shown = n
			panel.Size = UDim2.fromOffset(250, 28 + math.max(n, 1) * 34 + 32)
		end
	end

	---- goal ribbon ----
	local goal, goalFace = plate({ Name = "Goal", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 158), Size = UDim2.fromOffset(560, 40), Visible = false, Parent = gui }, look.color, 14, 5)
	fit(goal)
	local goalText = Ui.label({ Position = UDim2.fromOffset(14, 7), Size = UDim2.new(1, -28, 1, -14), StrokeThickness = 2.5, ZIndex = 3, Parent = goalFace })

	---- 3 2 1 GO ----
	local count = Ui.new("Frame", { Name = "Count", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.42), Size = UDim2.fromOffset(460, 190), Visible = false, Parent = gui })
	local deep = {}
	for i = 1, 4 do -- the thick side of the number
		deep[i] = Ui.label({ Position = UDim2.fromOffset(0, 16 - i * 3), Size = UDim2.fromScale(1, 1), StrokeThickness = 7, ZIndex = i, Parent = count })
	end
	local face = Ui.label({ Size = UDim2.fromScale(1, 1), TextColor3 = WHITE, StrokeThickness = 6, ZIndex = 6, Parent = count })
	local faceTint = Ui.new("UIGradient", { Rotation = 90, Parent = face })

	---- what the round tells us ----
	local token = 0
	function hud.start(info: any)
		token += 1
		id = info.game
		look = GAMES[id] or GAMES.Race
		total = math.max(info.duration or 60, 1)
		recolor(left, look.color)
		recolor(ribbon, look.color)
		recolor(goal, look.color)
		name.Text = string.upper(info.name or "")
		set(status, "GET READY!")
		set(mine, "")
		setBoard({})
		for _, c in badgeFace:GetChildren() do
			if c.Name == "Picture" then
				c:Destroy()
			end
		end
		picture(badgeFace, look.model, look.glyph, look.yaw)
		track.Visible = id == "Race"
		for _, pip in pips do
			pip.BackgroundColor3 = rgb(96, 120, 146)
		end
		snake.Position, me.Position = UDim2.fromScale(0, 0.5), UDim2.fromScale(along(8), 0.5)
		water.Size, danger.Size = UDim2.fromScale(along(8), 1), UDim2.fromScale(0, 1)
		set(gapText, "")
		hud.time(total)
		-- in they come: the plates drop from the top, the ranking slides in from the side
		local y = if id == "Boss" then 72 else 8 -- (the boss bar is at the very top)
		top.Position = UDim2.new(0.5, 0, 0, -170)
		top.Visible = true
		TweenService:Create(top, TweenInfo.new(0.6, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Position = UDim2.new(0.5, 0, 0, y) }):Play()
		panel.Position = UDim2.new(0, -300, 0.62, 0)
		panel.Visible = true
		TweenService:Create(panel, TweenInfo.new(0.6, Enum.EasingStyle.Back, Enum.EasingDirection.Out, 0, false, 0.15), { Position = UDim2.new(0, 16, 0.62, 0) }):Play()
		task.delay(0.7, function()
			if top.Visible then
				Ui.shine(leftFace, 16)
				Ui.shine(rightFace, 16)
			end
		end)
	end

	function hud.time(seconds: number)
		local s = math.max(0, math.ceil(seconds))
		set(digits, if s >= 60 then string.format("%d:%02d", s // 60, s % 60) else tostring(s))
		local k = math.clamp(seconds / total, 0, 1)
		fill.Size = UDim2.fromScale(k, 1)
		fill.BackgroundColor3 = if k > 0.5 then rgb(255, 214, 80):Lerp(rgb(110, 226, 130), (k - 0.5) * 2) else rgb(255, 72, 72):Lerp(rgb(255, 214, 80), k * 2)
	end

	-- the last seconds: the clock itself turns red and beats
	function hud.hot(seconds: number?)
		if not seconds then
			digits.TextColor3 = INK
			recolor(clock, rgb(255, 242, 220))
			return
		end
		digits.TextColor3 = WHITE
		recolor(clock, if seconds <= 5 then rgb(255, 60, 66) else rgb(255, 150, 52))
		clockScale.Scale = if seconds <= 5 then 1.4 else 1.22
		TweenService:Create(clockScale, TweenInfo.new(0.45, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
	end

	function hud.stat(text: string)
		set(status, text)
	end

	function hud.state(info: any)
		hud.time(info.timeLeft or 0)
		set(status, info.stat or "")
		set(mine, info.mine or "")
		setBoard(info.board or {})
		if id ~= "Race" then
			return
		end
		local cp = info.cp or 0
		for i, pip in pips do
			local got = i <= cp
			if got and pip.BackgroundColor3 ~= rgb(255, 214, 80) then
				pip.BackgroundColor3 = rgb(255, 214, 80)
				Ui.pop(pip)
			end
		end
		if info.d then
			me.Position = UDim2.fromScale(along(info.d), 0.5)
			water.Size = UDim2.fromScale(along(info.d), 1)
		end
		if info.sd then
			local k = along(info.sd)
			snake.Position = UDim2.fromScale(k, 0.5)
			danger.Size = UDim2.fromScale(k, 1)
			local gap = info.gap
			if gap then
				local near = gap < 35 and not info.sdive
				set(gapText, if info.sdive then "The serpent dives..." else string.format(if near then "RUN! Serpent %d studs behind!" else "Serpent %d studs behind", math.max(0, math.floor(gap))))
				gapText.TextColor3 = if near then rgb(255, 96, 90) else Ui.T.CREAM
				snakeScale.Scale = if near then 1.12 + 0.12 * math.sin(os.clock() * 11) else 1
			else
				set(gapText, "")
			end
		end
	end

	-- the goal, for some seconds (nil text = away with it)
	local goalToken = 0
	function hud.goal(text: string?, seconds: number?)
		goalToken += 1
		local my = goalToken
		goal.Visible = text ~= nil
		if not text then
			return
		end
		goalText.Text = text
		if seconds then
			task.delay(seconds, function()
				if my == goalToken then
					goal.Visible = false
				end
			end)
		end
	end

	-- a big number with a ring flying off it (nil = done)
	function hud.count(text: string?, color: Color3?)
		count.Visible = text ~= nil
		if not text then
			return
		end
		local c = color or rgb(255, 224, 90)
		for i, l in deep do
			l.Text = text
			l.TextColor3 = c:Lerp(rgb(40, 14, 60), 0.75 - i * 0.08)
		end
		face.Text = text
		faceTint.Color = ColorSequence.new({ ColorSequenceKeypoint.new(0, WHITE), ColorSequenceKeypoint.new(0.42, c:Lerp(WHITE, 0.35)), ColorSequenceKeypoint.new(1, c) })
		Ui.pop(count)
		local ring = Ui.new("Frame", { BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = count.Position, Size = UDim2.fromOffset(120, 120), Parent = gui })
		Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = ring })
		local line = Ui.stroke(16, c)
		line.Parent = ring
		local info = TweenInfo.new(0.55, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		TweenService:Create(ring, info, { Size = UDim2.fromOffset(460, 460) }):Play()
		TweenService:Create(line, info, { Thickness = 0, Transparency = 1 }):Play()
		task.delay(0.6, function()
			ring:Destroy()
		end)
	end

	function hud.hide()
		token += 1
		top.Visible, panel.Visible = false, false
		hud.goal(nil)
		hud.count(nil)
		hud.hot(nil)
	end

	hud.panel = panel -- (the hearts stand on it)
	local _ = right, clockFace, badge, token
	return hud
end

return MiniHud
