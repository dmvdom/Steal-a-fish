-- Decorate mode: place, rotate, move and store decor on your deck and in your Big Tank.
-- Shows a see-through preview that snaps to a 1-stud grid (green = OK, red = not allowed);
-- the server checks every change again (shared/Decor.luau holds the rules for both).
--   Mouse: move to aim, click to place, R to rotate, Q / Esc to cancel.
--   Touch: tap to aim, then press Place.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Decor = require(ReplicatedStorage.Shared.Decor)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer
local DecorClient = {}

local GREEN, RED = Color3.fromRGB(90, 255, 120), Color3.fromRGB(255, 80, 80)

-- the preview lives in the world (not under the camera) so its green/red Highlight draws
local previewFolder = Instance.new("Folder")
previewFolder.Name = "DecorPreview"
previewFolder.Parent = workspace

local gui = Ui.new("ScreenGui", { Name = "Decorate", ResetOnSpawn = false, DisplayOrder = 4, Parent = player:WaitForChild("PlayerGui") })

local active = false
type Placing = { id: string, rot: number, moveKey: number?, preview: Model, highlight: Highlight, entry: any?, ok: boolean }
local placing: Placing? = nil
local selectedKey: number? = nil
local selectHighlight: Highlight? = nil
local pointer = Vector2.new(0, 0)

local function myPlot(): Model?
	local map = workspace:FindFirstChild("Map")
	local plots = map and map:FindFirstChild("Plots")
	if not plots then
		return nil
	end
	for _, p in plots:GetChildren() do
		if p:GetAttribute("Owner") == player.UserId then
			return p
		end
	end
	return nil
end

local function placedList()
	return (Store.state and Store.state.decor) or {}
end

local function entryByKey(k: number?)
	for _, e in placedList() do
		if e.k == k then
			return e
		end
	end
	return nil
end

local function leftOf(id: string): number
	local owned = (Store.state and Store.state.decorOwned and Store.state.decorOwned[id]) or 0
	return owned - Decor.placedCount(placedList(), id)
end

---------------------------------------------------------------------------
-- UI
---------------------------------------------------------------------------
local toggleMode: () -> ()
local openButton = Ui.button({
	Name = "DecorateButton",
	-- sits just above the panel, so "Done" is never hidden behind it
	AnchorPoint = Vector2.new(1, 1),
	Position = UDim2.new(1, -12, 0.5, -158),
	Size = UDim2.fromOffset(150, 50),
	Text = "Decorate",
	Visible = false,
	Parent = gui,
}, Color3.fromRGB(255, 150, 60), function()
	toggleMode()
end)

local panel = Ui.panel({
	Name = "DecorPanel",
	AnchorPoint = Vector2.new(1, 0.5),
	Position = UDim2.new(1, -12, 0.5, 40),
	Size = UDim2.fromOffset(290, 380),
	Visible = false,
	Parent = gui,
}, Color3.fromRGB(120, 70, 30))
Ui.label({ Position = UDim2.new(0, 12, 0, 6), Size = UDim2.new(1, -24, 0, 30), Text = "Decorate", TextXAlignment = Enum.TextXAlignment.Left, Parent = panel })
local hint = Ui.label({ Position = UDim2.new(0, 12, 0, 36), Size = UDim2.new(1, -24, 0, 34), Text = "", TextColor3 = Color3.fromRGB(255, 235, 200), TextXAlignment = Enum.TextXAlignment.Left, Parent = panel })
local list = Ui.new("ScrollingFrame", {
	Position = UDim2.new(0, 10, 0, 74),
	Size = UDim2.new(1, -20, 1, -186),
	BackgroundTransparency = 1,
	BorderSizePixel = 0,
	ScrollBarThickness = 6,
	AutomaticCanvasSize = Enum.AutomaticSize.Y,
	CanvasSize = UDim2.new(),
	Parent = panel,
})
Ui.new("UIListLayout", { Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = list })

local function toolButton(text: string, x: number, y: number, color: Color3, fn: () -> ()): TextButton
	return Ui.button({ Position = UDim2.new(x, 6, 1, y), Size = UDim2.new(0.5, -12, 0, 44), Text = text, Parent = panel }, color, fn)
end

local cancelPlacing, startPlacing, select, confirm
local function rotate()
	if placing then
		placing.rot = (placing.rot + 90) % 360
	elseif selectedKey then
		local e = entryByKey(selectedKey)
		if e then
			Store.request("Decor", "move", e.k, e.x, e.z, (e.rot + 90) % 360)
		end
	end
end
local rotateButton = toolButton("Rotate", 0, -104, Color3.fromRGB(60, 170, 255), rotate)
local placeButton = toolButton("Place", 0.5, -104, Color3.fromRGB(80, 200, 90), function()
	confirm()
end)
local moveButton = toolButton("Move", 0, -54, Color3.fromRGB(255, 170, 50), function()
	local e = entryByKey(selectedKey)
	if e then
		startPlacing(e.id, e.rot, e.k)
	end
end)
local storeButton = toolButton("Store", 0.5, -54, Color3.fromRGB(230, 90, 70), function()
	if placing then
		cancelPlacing()
	elseif selectedKey then
		Store.request("Decor", "store", selectedKey)
		select(nil)
	end
end)

local function refreshButtons()
	placeButton.Visible = placing ~= nil
	moveButton.Visible = placing == nil and selectedKey ~= nil
	storeButton.Visible = placing ~= nil or selectedKey ~= nil
	storeButton.Text = if placing then "Cancel" else "Store"
	rotateButton.Visible = placing ~= nil or selectedKey ~= nil
	if placing then
		hint.Text = if UserInputService.TouchEnabled then "Tap a spot, then Place" else "Click to place  -  R rotate  -  Q cancel"
	elseif selectedKey then
		hint.Text = "Move, rotate or store it"
	else
		hint.Text = "Pick an item, or click one you placed"
	end
end

local function refreshList()
	for _, c in list:GetChildren() do
		if not c:IsA("UIListLayout") then
			c:Destroy()
		end
	end
	local any = false
	for order, id in Decor.Order do
		local item = Decor.Items[id]
		local owned = (Store.state and Store.state.decorOwned and Store.state.decorOwned[id]) or 0
		if owned > 0 then
			any = true
			local left = leftOf(id)
			local row = Ui.panel({ LayoutOrder = order, Size = UDim2.new(1, -8, 0, 46), Parent = list }, Color3.fromRGB(80, 45, 20))
			Ui.label({ Position = UDim2.new(0, 10, 0, 4), Size = UDim2.new(1, -110, 0, 22), Text = item.name, TextXAlignment = Enum.TextXAlignment.Left, Parent = row })
			Ui.label({ Position = UDim2.new(0, 10, 0, 24), Size = UDim2.new(1, -110, 0, 18), Text = string.format("%s  -  %d left", if item.zone == "tank" then "Big Tank" else "Deck", left), TextColor3 = Color3.fromRGB(230, 210, 180), TextXAlignment = Enum.TextXAlignment.Left, Parent = row })
			Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -6, 0.5, 0), Size = UDim2.fromOffset(90, 36), Text = if left > 0 then "Place" else "All out" }, if left > 0 then Color3.fromRGB(80, 200, 90) else Color3.fromRGB(110, 110, 120), function()
				if leftOf(id) > 0 then
					startPlacing(id, 0, nil)
				end
			end).Parent = row
		end
	end
	if not any then
		Ui.label({ Size = UDim2.new(1, -8, 0, 40), Text = "No decor yet - buy some at the Decor Shop (Shop > Decor, or the stand by your entrance)", TextWrapped = true, Parent = list })
	end
end

---------------------------------------------------------------------------
-- Placing and selecting
---------------------------------------------------------------------------
function cancelPlacing()
	if placing then
		placing.preview:Destroy()
		placing.highlight:Destroy()
		placing = nil
	end
	refreshButtons()
end

function select(k: number?)
	selectedKey = k
	if selectHighlight then
		selectHighlight:Destroy()
		selectHighlight = nil
	end
	local plot = myPlot()
	local folder = plot and plot:FindFirstChild("PlacedDecor")
	local m = k and folder and folder:FindFirstChild("Decor" .. k)
	if m then
		local h = Instance.new("Highlight")
		h.FillTransparency = 0.7
		h.FillColor = Color3.fromRGB(255, 220, 90)
		h.OutlineColor = Color3.fromRGB(255, 220, 90)
		h.Adornee = m
		h.Parent = m -- Highlights only draw from inside the 3D world, not from PlayerGui
		selectHighlight = h
	end
	refreshButtons()
end

function startPlacing(id: string, rot: number, moveKey: number?)
	cancelPlacing()
	select(nil)
	local preview = Decor.build(id)
	for _, d in preview:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
			d.Transparency = 1 - (1 - d.Transparency) * 0.5
		elseif d:IsA("Light") then
			d.Enabled = false
		end
	end
	preview.Parent = previewFolder
	local h = Instance.new("Highlight")
	h.FillTransparency = 0.6
	h.OutlineTransparency = 0
	h.Adornee = preview
	h.Parent = preview
	-- glowing plate showing the exact grid footprint: green = allowed, red = not
	local w, d = Decor.footprint(id, 0)
	local plate = Instance.new("Part")
	plate.Name = "Footprint"
	plate.Size = Vector3.new(w, 0.12, d)
	plate.CFrame = CFrame.new(0, 0.08, 0)
	plate.Material = Enum.Material.Neon
	plate.Transparency = 0.45
	plate.Anchored = true
	plate.CanCollide = false
	plate.CanQuery = false
	plate.CanTouch = false
	plate.CastShadow = false
	plate.Parent = preview
	placing = { id = id, rot = rot, moveKey = moveKey, preview = preview, highlight = h, entry = nil, ok = false }
	refreshButtons()
end

local function rayFromPointer(include: { Instance }): RaycastResult?
	local cam = workspace.CurrentCamera
	if not cam then
		return nil
	end
	-- pointer is in GUI space (below the top bar), which is what ScreenPointToRay expects
	local ray = cam:ScreenPointToRay(pointer.X, pointer.Y)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = include
	return workspace:Raycast(ray.Origin, ray.Direction * 400, params)
end

local function updatePreview()
	local p = placing
	if not p then
		return
	end
	local plot = myPlot()
	local floor = plot and plot:FindFirstChild("Floor") :: BasePart?
	local big = plot and plot:FindFirstChild("BigTank")
	local sand = big and big:FindFirstChild("Sand")
	if not floor then
		return
	end
	local include = { floor }
	if sand then
		table.insert(include, sand)
	end
	local hit = rayFromPointer(include)
	if not hit then
		p.preview.Parent = nil
		p.ok = false
		return
	end
	p.preview.Parent = previewFolder
	local zone = if hit.Instance == floor then "deck" else "tank"
	local rel = hit.Position - floor.Position
	local entry = { id = p.id, zone = zone, x = math.floor(rel.X + 0.5), z = math.floor(rel.Z + 0.5), rot = p.rot }
	local ok = Decor.check(placedList(), entry, p.moveKey, Decor.blockedOf(plot))
	p.entry = entry
	p.ok = ok
	p.preview:PivotTo(Decor.cframe(floor, entry))
	p.highlight.FillColor = if ok then GREEN else RED
	p.highlight.OutlineColor = if ok then GREEN else RED
	local plate = p.preview:FindFirstChild("Footprint") :: BasePart?
	if plate then
		plate.Color = if ok then GREEN else RED
	end
end

function confirm()
	local p = placing
	if not p or not p.entry then
		return
	end
	updatePreview()
	if not p.ok then
		local _, reason = Decor.check(placedList(), p.entry, p.moveKey, Decor.blockedOf(myPlot()))
		hint.Text = reason or "Can't place that there"
		return
	end
	local e = p.entry
	if p.moveKey then
		Store.request("Decor", "move", p.moveKey, e.x, e.z, e.rot)
		cancelPlacing()
	else
		Store.request("Decor", "place", e.id, e.zone, e.x, e.z, e.rot)
		-- keep placing the same item while you still have more of it
		if leftOf(e.id) - 1 <= 0 then
			cancelPlacing()
		end
	end
end

local function trySelect()
	local plot = myPlot()
	local folder = plot and plot:FindFirstChild("PlacedDecor")
	if not folder then
		return
	end
	local hit = rayFromPointer({ folder })
	local inst = hit and hit.Instance
	while inst and inst.Parent ~= folder do
		inst = inst.Parent
	end
	select(if inst then inst:GetAttribute("DecorKey") else nil)
end

---------------------------------------------------------------------------
-- Mode on/off, input, visibility
---------------------------------------------------------------------------
toggleMode = function()
	active = not active
	panel.Visible = active
	openButton.Text = if active then "Done" else "Decorate"
	if not active then
		cancelPlacing()
		select(nil)
	else
		refreshList()
		refreshButtons()
	end
end

UserInputService.InputChanged:Connect(function(input)
	if input.UserInputType == Enum.UserInputType.MouseMovement then
		pointer = Vector2.new(input.Position.X, input.Position.Y)
	end
end)

UserInputService.InputBegan:Connect(function(input, processed)
	if not active then
		return
	end
	if input.KeyCode == Enum.KeyCode.R and not processed then
		rotate()
		return
	end
	if (input.KeyCode == Enum.KeyCode.Q or input.KeyCode == Enum.KeyCode.Escape) and not processed then
		cancelPlacing()
		select(nil)
		return
	end
	if processed then
		return
	end
	-- a click on any button or panel must never also place/select in the world behind it
	-- (input positions are already in GUI space, the same as GetGuiObjectsAtPosition)
	for _, o in player.PlayerGui:GetGuiObjectsAtPosition(input.Position.X, input.Position.Y) do
		if o.Visible and (o:IsA("GuiButton") or o.BackgroundTransparency < 1) then
			return
		end
	end
	if input.UserInputType == Enum.UserInputType.Touch then
		pointer = Vector2.new(input.Position.X, input.Position.Y)
		if not placing then
			trySelect()
		end
	elseif input.UserInputType == Enum.UserInputType.MouseButton1 then
		pointer = Vector2.new(input.Position.X, input.Position.Y)
		if placing then
			confirm()
		else
			trySelect()
		end
	end
end)

Store.Changed:Connect(function()
	if active then
		refreshList()
		if selectedKey and not entryByKey(selectedKey) then
			select(nil)
		elseif selectedKey then
			select(selectedKey) -- re-adorn after a move/rotate rebuilt or moved the model
		end
	end
end)

local lastCheck = 0
RunService.RenderStepped:Connect(function()
	if placing then
		updatePreview()
	end
	local now = os.clock()
	if now - lastCheck < 0.4 then
		return
	end
	lastCheck = now
	-- the Decorate button only shows while you're in your own base
	local plot = myPlot()
	local floor = plot and plot:FindFirstChild("Floor") :: BasePart?
	local hrp = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local home = false
	if floor and hrp then
		local rel = hrp.Position - floor.Position
		home = math.abs(rel.X) < 50 and math.abs(rel.Z) < 50 and rel.Y < 40
	end
	openButton.Visible = home or active
	if active and not home then
		toggleMode()
	end
end)

return DecorClient
