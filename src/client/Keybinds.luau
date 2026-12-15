-- On-screen keybind list (bottom-left), with a small ⌨ button and the K key to show / hide it.
-- The choice is saved in the profile (Request "Keybinds"; state.keybinds). Hidden on touch.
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

local gui = Ui.new("ScreenGui", { Name = "Keybinds", ResetOnSpawn = false, Parent = player:WaitForChild("PlayerGui") })

local ROW = 24
local panel = Ui.panel({
	AnchorPoint = Vector2.new(0, 1),
	Position = UDim2.new(0, 12, 1, -56),
	Size = UDim2.fromOffset(360, 30 + #KEYBOARD * ROW),
	BackgroundTransparency = 0.25,
	Parent = gui,
}, Color3.fromRGB(20, 35, 60))
local title = Ui.label({ Position = UDim2.fromOffset(10, 4), Size = UDim2.new(1, -20, 0, 20), Text = "KEYBINDS", TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(255, 220, 90), Parent = panel })
local rows = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.fromOffset(10, 26), Size = UDim2.new(1, -20, 1, -30), Parent = panel })

local toggle = Ui.button({
	AnchorPoint = Vector2.new(0, 1),
	Position = UDim2.new(0, 12, 1, -12),
	Size = UDim2.fromOffset(40, 36),
	Text = "⌨",
	Parent = gui,
}, Color3.fromRGB(60, 90, 140), function() end)

local function fill(list)
	for _, c in rows:GetChildren() do
		c:Destroy()
	end
	for i, kv in list do
		local y = (i - 1) * ROW
		local key = Ui.label({ Position = UDim2.fromOffset(0, y), Size = UDim2.fromOffset(80, ROW - 2), Text = kv[1], TextColor3 = Color3.fromRGB(120, 220, 255), TextXAlignment = Enum.TextXAlignment.Left, Parent = rows })
		key.TextScaled = false
		key.TextSize = 19
		local act = Ui.label({ Position = UDim2.fromOffset(82, y), Size = UDim2.new(1, -82, 0, ROW - 2), Text = kv[2], TextXAlignment = Enum.TextXAlignment.Left, Parent = rows })
		act.TextScaled = false
		act.TextSize = 16
	end
	panel.Size = UDim2.fromOffset(360, 30 + #list * ROW)
end

local applyScale: (() -> ())? = nil -- set below; refits the panel after the list changes
local shown = true -- the saved choice (state.keybinds), default on
local function refresh()
	local input = UserInputService.PreferredInput
	local touch = input == Enum.PreferredInput.Touch
	gui.Enabled = not touch
	if input == Enum.PreferredInput.Gamepad then
		fill(GAMEPAD)
		title.Text = "CONTROLLER"
	else
		fill(KEYBOARD)
		title.Text = "KEYBINDS  (K to hide)"
	end
	panel.Visible = shown
	toggle.BackgroundTransparency = if shown then 0 else 0.4
	if applyScale then
		applyScale()
	end
end

local function setShown(on: boolean)
	shown = on
	refresh()
	Store.request("Keybinds", on)
end

toggle.Activated:Connect(function()
	setShown(not shown)
end)
UserInputService.InputBegan:Connect(function(input, processed)
	if not processed and input.KeyCode == Enum.KeyCode.K then
		setShown(not shown)
	end
end)
UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(refresh)

-- shrink with the screen like the rest of the HUD (Hud.applyScale), so it never runs into the menu
local scale = Ui.new("UIScale", { Parent = panel })
local btnScale = Ui.new("UIScale", { Parent = toggle })
function applyScale()
	local vpY = workspace.CurrentCamera.ViewportSize.Y
	local s = math.clamp(vpY / 760, 0.5, 1)
	btnScale.Scale = s
	toggle.Position = UDim2.new(0, 12, 1, -math.floor(12 * s))
	local bottomGap = math.floor(56 * s)
	panel.Position = UDim2.new(0, 12, 1, -bottomGap)
	-- also keep it below the left menu (Fish / Shop / ... / Daily Chest), however tall that is
	local hud = player.PlayerGui:FindFirstChild("HUD")
	local menu = hud and hud:FindFirstChild("Menu") :: GuiObject?
	local free = if menu then gui.AbsoluteSize.Y - bottomGap - (menu.AbsolutePosition.Y + menu.AbsoluteSize.Y) - 8 else math.huge
	scale.Scale = math.min(s * 0.85, free / math.max(panel.Size.Y.Offset, 1))
end
applyScale()
workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(applyScale)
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

return {}
