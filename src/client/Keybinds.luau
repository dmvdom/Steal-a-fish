-- On-screen keybind list (bottom-left), with a small ⌨ button and the K key to show / hide it.
-- The choice is saved in the profile (Request "Keybinds"; state.keybinds). Hidden on touch.
-- client/Settings has a switch for it too (Keybinds.setShown).
-- Only binds that exist in the code are listed: Boats (E / Space / Q / Ctrl), Hud drop (F / Backspace),
-- MiniGames (G), DecorClient (R, Q / Esc), the treadmill's jump-off, and E on every ProximityPrompt.
local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")

local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer

local KEYBOARD = {
	{ "E", "Hold: claim / place / open  ·  Boat: GRAB" },
	{ "Space", "Boat: rise  ·  Jump off the treadmill" },
	{ "Q / Ctrl", "Boat: dive" },
	{ "F", "Drop the egg you're carrying" },
	{ "G", "Mini-Games" },
	{ "R", "Decorating: rotate" },
	{ "Q / Esc", "Decorating: cancel" },
	{ "K", "Show / hide this list" },
}
local GAMEPAD = {
	{ "X", "Hold: claim / place / open  ·  Boat: GRAB" },
	{ "R2", "Boat: rise" },
	{ "L2", "Boat: dive" },
	{ "Y", "Drop the egg you're carrying" },
}

local Keybinds = {}

local gui = Ui.new("ScreenGui", { Name = "Keybinds", ResetOnSpawn = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = player:WaitForChild("PlayerGui") })

local ROW = 26
local WIDTH = 372
local panel = Ui.new("Frame", {
	Name = "List",
	AnchorPoint = Vector2.new(0, 1),
	Size = UDim2.fromOffset(WIDTH, 38 + #KEYBOARD * ROW),
	BackgroundColor3 = Color3.new(1, 1, 1),
	BackgroundTransparency = 0.22,
	BorderSizePixel = 0,
	Parent = gui,
})
Ui.corner(16).Parent = panel
Ui.stroke(2.5).Parent = panel
Ui.gradient(Color3.fromRGB(30, 92, 116), Color3.fromRGB(12, 38, 66)).Parent = panel
Ui.shadow(panel, { Name = "Gloss", Inset = true, Color = Color3.new(1, 1, 1), Transparency = 0.75, Offset = UDim2.fromOffset(0, 2) })
local title = Ui.label({ Position = UDim2.fromOffset(14, 6), Size = UDim2.new(1, -28, 0, 21), Text = "KEYBINDS", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(255, 224, 110), Parent = panel })
local rows = Ui.new("Frame", { Name = "Rows", BackgroundTransparency = 1, Position = UDim2.fromOffset(12, 31), Size = UDim2.new(1, -24, 1, -36), Parent = panel })

-- the button sits in a holder: the holder fits the screen, the button keeps its own press spring
local toggleHolder = Ui.new("Frame", { Name = "Toggle", AnchorPoint = Vector2.new(0, 1), BackgroundTransparency = 1, Size = UDim2.fromOffset(46, 42), Parent = gui })
local toggle = Ui.button({ Size = UDim2.fromScale(1, 1), Text = "⌨", Parent = toggleHolder }, Color3.fromRGB(60, 110, 150))

local filled: any = nil -- the list on show, so it's only rebuilt when the input changes
local function fill(list)
	if filled == list then
		return
	end
	filled = list
	rows:ClearAllChildren()
	for i, kv in list do
		local y = (i - 1) * ROW
		-- a little cream key cap
		local cap = Ui.new("Frame", { Position = UDim2.fromOffset(0, y + 1), Size = UDim2.fromOffset(76, ROW - 6), BackgroundColor3 = Ui.T.CREAM, BorderSizePixel = 0, Parent = rows })
		Ui.corner(6).Parent = cap
		Ui.stroke(2).Parent = cap
		Ui.shadow(cap, { Name = "Lip", Color = Color3.fromRGB(170, 130, 110), Offset = UDim2.fromOffset(0, 3), Spread = UDim2.fromOffset(1, 1) })
		local key = Ui.label({ Size = UDim2.fromScale(1, 1), Text = kv[1], TextColor3 = Ui.T.INK, StrokeThickness = 0, ZIndex = 2, Parent = cap })
		key.TextScaled = false
		key.TextSize = 16
		local act = Ui.label({ Position = UDim2.fromOffset(86, y), Size = UDim2.new(1, -86, 0, ROW - 3), Text = kv[2], TextXAlignment = Enum.TextXAlignment.Left, StrokeThickness = 1.5, Parent = rows })
		act.TextScaled = false
		act.TextSize = 16
	end
	panel.Size = UDim2.fromOffset(WIDTH, 38 + #list * ROW)
end

-- shrink with the screen like the rest of the HUD (Hud.applyScale), and stay below the left menu
-- (Fish / Shop / ... / More), however tall that is
local fitPanel = Ui.new("UIScale", { Parent = panel })
local fitToggle = Ui.new("UIScale", { Parent = toggleHolder })
local function applyScale()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local s = math.clamp(cam.ViewportSize.Y / 760, 0.5, 1)
	fitToggle.Scale = s
	toggleHolder.Position = UDim2.new(0, 12, 1, -math.floor(14 * s))
	local bottomGap = math.floor(66 * s)
	panel.Position = UDim2.new(0, 12, 1, -bottomGap)
	local hud = player.PlayerGui:FindFirstChild("HUD")
	local menu = hud and hud:FindFirstChild("Menu") :: GuiObject?
	local free = if menu then gui.AbsoluteSize.Y - bottomGap - (menu.AbsolutePosition.Y + menu.AbsoluteSize.Y) - 18 else math.huge
	fitPanel.Scale = math.clamp(free / math.max(panel.Size.Y.Offset, 1), 0.3, s * 0.85)
end

local shown = true -- the saved choice (state.keybinds), default on
local listeners: { (boolean) -> () } = {}
local function refresh()
	local input = UserInputService.PreferredInput
	gui.Enabled = input ~= Enum.PreferredInput.Touch and not player:GetAttribute("InTitle") and player:GetAttribute("InMiniGame") == nil
	if input == Enum.PreferredInput.Gamepad then
		fill(GAMEPAD)
		title.Text = "CONTROLLER"
	else
		fill(KEYBOARD)
		title.Text = "KEYBINDS  (K to hide)"
	end
	panel.Visible = shown
	toggle.BackgroundTransparency = if shown then 0 else 0.35
	applyScale()
	for _, cb in listeners do
		task.spawn(cb, shown)
	end
end

local function setShown(on: boolean)
	if on == shown then
		return
	end
	shown = on
	refresh()
	Store.request("Keybinds", on)
end
Keybinds.setShown = setShown
function Keybinds.isShown(): boolean
	return shown
end
-- called with true / false whenever the list may have been shown or hidden
function Keybinds.onChanged(cb: (boolean) -> ())
	table.insert(listeners, cb)
end

toggle.Activated:Connect(function()
	setShown(not shown)
end)
UserInputService.InputBegan:Connect(function(input, processed)
	if not processed and input.KeyCode == Enum.KeyCode.K and not player:GetAttribute("InTitle") then
		setShown(not shown)
	end
end)
UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(refresh)
player:GetAttributeChangedSignal("InMiniGame"):Connect(refresh) -- the round panel stands there
player:GetAttributeChangedSignal("InTitle"):Connect(function()
	-- Title puts the other guis back in this same step; look again once it's done and laid out
	task.delay(0.1, refresh)
	task.delay(1.2, applyScale)
end)
-- the gui's own size changes with the window, and only once the new layout is known
gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
	task.defer(applyScale)
end)
task.delay(2, applyScale) -- once the HUD menu has laid out

local loaded = false
Store.onChanged(function(state)
	-- take the saved choice once; after that the local toggle is the truth (the server catches up)
	if not loaded and state.keybinds ~= nil then
		loaded = true
		shown = state.keybinds
		refresh()
	end
end)
refresh()

return Keybinds
