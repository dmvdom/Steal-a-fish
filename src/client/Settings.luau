-- Settings window: music and sound sliders, calm mode, the keybind list and the how-to-play tips.
-- Changes count at once on this device (they go into Store.state.settings, which Music, Sfx and
-- Impact read) and are saved with Store.request("Setting", name, value). The server drops requests
-- that come less than 0.15 s apart, so slider moves are sent at most every 0.3 s and sent again if
-- the saved value that comes back isn't ours.
-- Settings.get(name) gives "music" / "sfx" (0..1) or "calm" (true / false), with defaults.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)
local Keybinds = require(script.Parent.Keybinds)

local T = Ui.T
local rgb = Color3.fromRGB

local Settings = {}
local DEFAULTS: { [string]: any } = { music = 0.5, sfx = 0.8, calm = false }

local changed = Instance.new("BindableEvent")
Settings.Changed = changed.Event -- (name, value)

---------------------------------------------------------------------------
-- Values: what the player just chose here wins over a state that is still on its way
---------------------------------------------------------------------------
type Edit = { value: any, sentAt: number, tries: number, dirty: boolean }
local edits: { [string]: Edit } = {}

local function same(a: any, b: any): boolean
	if type(a) == "number" and type(b) == "number" then
		return math.abs(a - b) < 0.002
	end
	return a == b
end

function Settings.get(name: string): any
	if edits[name] then
		return edits[name].value
	end
	local state = Store.state
	local v = state and state.settings and state.settings[name]
	if v == nil then
		return DEFAULTS[name]
	end
	return v
end

local function writeLocal(name: string, value: any)
	local state = Store.state
	if state then
		state.settings = state.settings or {}
		state.settings[name] = value
	end
end

local SEND_GAP = 0.3
local lastSend = 0
local sending = false
local function pump()
	if sending then
		return
	end
	sending = true
	task.spawn(function()
		while true do
			local name: string? = nil
			local waiting = false
			for n, e in edits do
				waiting = true
				if e.dirty then
					name = n
					break
				elseif os.clock() - e.sentAt > 1.5 then
					-- no matching answer: the request was probably throttled away
					if e.tries >= 4 then
						edits[n] = nil
						break
					end
					e.dirty = true
					name = n
					break
				end
			end
			if name and os.clock() - lastSend >= SEND_GAP then
				local e = edits[name]
				e.dirty = false
				e.tries += 1
				e.sentAt = os.clock()
				lastSend = os.clock()
				Store.request("Setting", name, e.value)
			elseif not waiting then
				break
			end
			task.wait(0.1)
		end
		sending = false
	end)
end

function Settings.set(name: string, value: any)
	if DEFAULTS[name] == nil or same(Settings.get(name), value) then
		return
	end
	edits[name] = { value = value, sentAt = 0, tries = 0, dirty = true }
	writeLocal(name, value)
	changed:Fire(name, value)
	pump()
end

Store.onChanged(function(state)
	for name, e in edits do
		local saved = state.settings and state.settings[name]
		if not e.dirty and same(saved, e.value) then
			edits[name] = nil -- saved
		else
			writeLocal(name, e.value)
		end
	end
end)

---------------------------------------------------------------------------
-- Window
---------------------------------------------------------------------------
local gui = Ui.new("ScreenGui", { Name = "Settings", ResetOnSpawn = false, DisplayOrder = 6, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = Players.LocalPlayer:WaitForChild("PlayerGui") })
local ACCENT = rgb(110, 140, 215)
local win = Ui.window(gui, { name = "SettingsWindow", title = "Settings", subtitle = "Saved for next time", glyph = "⚙️", accent = ACCENT, size = Vector2.new(600, 472), minHeight = 472, onClose = function()
	Settings.close()
end })
local body = win.body

local ROW_H, ROW_GAP = 82, 11
local rowCount = 0
local function row(glyph: string, name: string, note: string, color: Color3): Frame
	local f = Ui.well({ Name = name, Position = UDim2.fromOffset(0, rowCount * (ROW_H + ROW_GAP)), Size = UDim2.new(1, 0, 0, ROW_H), Parent = body })
	rowCount += 1
	Ui.medal({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 14, 0.5, 0), Size = UDim2.fromOffset(54, 54), Parent = f }, glyph, color)
	Ui.label({ Name = "Title", Position = UDim2.fromOffset(82, 15), Size = UDim2.fromOffset(150, 30), Text = name, TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	Ui.label({ Name = "Note", Position = UDim2.fromOffset(82, 46), Size = UDim2.fromOffset(170, 18), Text = note, TextColor3 = T.SAND, StrokeThickness = 1.5, TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	return f
end

local refreshers: { () -> () } = {}
local firstKnob: GuiButton? = nil

-- a slider you can drag, tap, or move with the D-pad when it's selected
local function slider(parent: Frame, name: string, color: Color3, onRelease: (() -> ())?)
	local hit = Ui.new("TextButton", { Name = "Slider", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -78, 0.5, 0), Size = UDim2.fromOffset(222, 56), Parent = parent })
	local track = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.new(1, -30, 0, 18), BackgroundColor3 = rgb(10, 34, 54), BorderSizePixel = 0, Parent = hit })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = track })
	Ui.stroke(3).Parent = track
	local fill = Ui.new("Frame", { Size = UDim2.fromScale(0, 1), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, ZIndex = 2, Parent = track })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = fill })
	Ui.gradient(color:Lerp(Color3.new(1, 1, 1), 0.4), color).Parent = fill
	local knob = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), Size = UDim2.fromOffset(38, 38), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, ZIndex = 3, Parent = track })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = knob })
	Ui.stroke(3).Parent = knob
	Ui.gradient(T.CREAM, T.SAND).Parent = knob
	Ui.shadow(knob, { Name = "Lip", Color = rgb(44, 18, 40), Offset = UDim2.fromOffset(0, 3), Spread = UDim2.fromOffset(3, 3) })
	local pearl = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.42, 0.42), BackgroundColor3 = color, BorderSizePixel = 0, ZIndex = 4, Parent = knob })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = pearl })
	local knobScale = Ui.new("UIScale", { Parent = knob })
	local pct = Ui.label({ Name = "Percent", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -14, 0.5, 0), Size = UDim2.fromOffset(58, 26), TextXAlignment = Enum.TextXAlignment.Right, Parent = parent })

	local function paint()
		local v = math.clamp(Settings.get(name), 0, 1)
		fill.Size = UDim2.fromScale(v, 1)
		fill.Visible = v > 0.01
		knob.Position = UDim2.fromScale(v, 0.5)
		pct.Text = if v < 0.005 then "Off" else math.floor(v * 100 + 0.5) .. "%"
	end
	table.insert(refreshers, paint)

	local function choose(v: number)
		Settings.set(name, math.floor(math.clamp(v, 0, 1) * 100 + 0.5) / 100)
		paint()
	end

	local dragging: InputObject? = nil
	local conns: { RBXScriptConnection } = {}
	local function fromX(x: number)
		choose((x - track.AbsolutePosition.X) / math.max(track.AbsoluteSize.X, 1))
	end
	local function stop()
		if not dragging then
			return
		end
		dragging = nil
		for _, c in conns do
			c:Disconnect()
		end
		table.clear(conns)
		knobScale.Scale = 1
		if onRelease then
			onRelease()
		end
	end
	hit.InputBegan:Connect(function(input)
		local mouse = input.UserInputType == Enum.UserInputType.MouseButton1
		if dragging or not (mouse or input.UserInputType == Enum.UserInputType.Touch) then
			return
		end
		dragging = input
		knobScale.Scale = 1.15
		fromX(input.Position.X)
		table.insert(conns, UserInputService.InputChanged:Connect(function(move)
			if (mouse and move.UserInputType == Enum.UserInputType.MouseMovement) or move == input then
				fromX(move.Position.X)
			end
		end))
		table.insert(conns, UserInputService.InputEnded:Connect(function(ended)
			if ended == input or (mouse and ended.UserInputType == Enum.UserInputType.MouseButton1) then
				stop()
			end
		end))
		-- the window can close (or the game lose focus) in the middle of a drag
		table.insert(conns, UserInputService.WindowFocusReleased:Connect(stop))
		table.insert(conns, win.frame:GetPropertyChangedSignal("Visible"):Connect(stop))
	end)

	-- gamepad / arrow keys while selected. Left and right stay on the slider.
	hit.NextSelectionLeft = hit
	hit.NextSelectionRight = hit
	UserInputService.InputBegan:Connect(function(input)
		if GuiService.SelectedObject ~= hit then
			return
		end
		local step = if input.KeyCode == Enum.KeyCode.DPadRight or input.KeyCode == Enum.KeyCode.Right then 0.1 elseif input.KeyCode == Enum.KeyCode.DPadLeft or input.KeyCode == Enum.KeyCode.Left then -0.1 else 0
		if step ~= 0 then
			choose(Settings.get(name) + step)
			if onRelease then
				onRelease()
			end
		end
	end)
	firstKnob = firstKnob or hit
end

-- an on / off switch with a knob that slides across
local function switch(parent: Frame, isOn: () -> boolean, set: (boolean) -> ())
	local b = Ui.button({ Name = "Switch", Text = "", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -16, 0.5, 0), Size = UDim2.fromOffset(104, 46), Parent = parent }, T.GREY)
	local pad = b:FindFirstChildOfClass("UIPadding")
	if pad then
		pad:Destroy()
	end
	local corner = b:FindFirstChildOfClass("UICorner")
	if corner then
		corner.CornerRadius = UDim.new(0.5, 0)
	end
	local word = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(46, 24), Parent = b })
	local knob = Ui.new("Frame", { AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(36, 36), BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, ZIndex = 3, Parent = b })
	Ui.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = knob })
	Ui.stroke(3).Parent = knob
	Ui.gradient(T.CREAM, T.SAND).Parent = knob
	local function paint()
		local on = isOn()
		Ui.tint(b, if on then T.GREEN else T.GREY)
		word.Text = if on then "ON" else "OFF"
		word.Position = UDim2.fromScale(if on then 0.33 else 0.66, 0.5)
		local goal = UDim2.fromScale(if on then 0.78 else 0.22, 0.5)
		if win.isOpen() then
			TweenService:Create(knob, TweenInfo.new(0.25, Enum.EasingStyle.Back), { Position = goal }):Play()
		else
			knob.Position = goal
		end
	end
	table.insert(refreshers, paint)
	b.Activated:Connect(function()
		set(not isOn())
		paint()
	end)
end

slider(row("🎵", "Music", "Changes with the sea", T.PURPLE), "music", T.PURPLE)
slider(row("🔊", "Sounds", "Splashes, coins, chomps", T.SKY), "sfx", T.SKY, function()
	Ui.sound("coin") -- hear how loud it is now
end)
switch(row("🐢", "Calm mode", "Less flash and shake", T.GREEN), function()
	return Settings.get("calm") == true
end, function(on)
	Settings.set("calm", on)
end)

-- last row: the keybind list (not on touch, it's never shown there) and the tips
local last = row("❔", "Help", "How to play", T.GOLD)
local function helpButton(x: number, text: string, color: Color3, onClick: () -> ()): TextButton
	return Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, x, 0.5, 0), Size = UDim2.fromOffset(148, 48), Text = text, Parent = last }, color, onClick)
end
helpButton(-16, "Show tips", T.ORANGE, function()
	win.close()
	Hud.replayTips()
	Store.request("ShopTour") -- and the walk round the shops
end)
local keysButton = helpButton(-176, "Keys: On", T.SKY, function()
	Keybinds.setShown(not Keybinds.isShown())
end)
local function paintKeys()
	local on = Keybinds.isShown()
	keysButton.Visible = UserInputService.PreferredInput ~= Enum.PreferredInput.Touch
	keysButton.Text = if on then "Keys: On" else "Keys: Off"
	Ui.tint(keysButton, if on then T.SKY else T.GREY)
end
table.insert(refreshers, paintKeys)
Keybinds.onChanged(paintKeys)

local function refresh()
	for _, paint in refreshers do
		paint()
	end
end

---------------------------------------------------------------------------
-- Open / close
---------------------------------------------------------------------------
function Settings.open()
	refresh()
	win.open()
	if UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
		GuiService.SelectedObject = firstKnob
	end
end

function Settings.close()
	local selected = GuiService.SelectedObject
	if selected and selected:IsDescendantOf(gui) then
		GuiService.SelectedObject = nil
	end
	win.close()
end

function Settings.toggle()
	if win.isOpen() then
		Settings.close()
	else
		Settings.open()
	end
end

Store.onChanged(function()
	if win.isOpen() then
		refresh()
	end
end)

Ui.menuIcon(Hud.addMenuButton("Settings", "Settings", ACCENT, Settings.toggle), "⚙️")

return Settings
