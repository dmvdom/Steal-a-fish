-- The moving parts of Shell Square's boards (Map/Boards) and the VIP Cabana (Map/VipCabana), all on this
-- client and only near the camera: chasing show bulbs, turning models on top, the lit dance floor, the hot
-- tub's bubbles and the aquarium's fish. Also opens the VIP gate for owners of the VIP pass.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local Look = require(Shared.Look)
local Animator = require(script.Parent.Animator)

local player = Players.LocalPlayer
local low = Look.isLowEnd()
local NEAR = 170 -- studs from the camera to a piece
local TANK_FISH = { { "Clownfish", 1.7 }, { "Blue Tang", 1.9 }, { "Angelfish", 1.8 }, { "Pufferfish", 1.7 }, { "Moonbeam Jelly", 1.7 }, { "Butterflyfish", 1.6 } }

local BULB_ON, BULB_OFF = Color3.fromRGB(255, 240, 180), Color3.fromRGB(150, 96, 40)

type Piece = { root: Model, pos: Vector3, bulbs: { BasePart }, topper: Model?, topAt: CFrame?, tiles: { BasePart }, bubbles: { { part: BasePart, at: CFrame } } }
local pieces: { [Model]: Piece } = {}

local function collect(m: Model): Piece
	local p: Piece = { root = m, pos = m:GetBoundingBox().Position, bulbs = {}, tiles = {}, bubbles = {} }
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			if d.Name == "ShowBulb" then
				table.insert(p.bulbs, d)
			elseif d.Name == "DanceTile" then
				table.insert(p.tiles, d)
			elseif d.Name == "TubBubble" then
				table.insert(p.bubbles, { part = d, at = d.CFrame })
			end
		elseif d:IsA("Model") and d.Name == "Topper" then
			p.topper, p.topAt = d, d:GetPivot()
		end
	end
	return p
end

---------------------------------------------------------------------------
-- the VIP gate
---------------------------------------------------------------------------
local function gate(cabana: Instance)
	local vip = player:GetAttribute("Pass_VIP") == true
	for _, d in cabana:GetDescendants() do
		if d.Name == "VipGate" and d:IsA("BasePart") then
			d.CanCollide = not vip
			d.Transparency = if vip then 1 else 0.2
		elseif (d.Name == "VipPlate" or d.Name == "VipPlateEdge") and d:IsA("BasePart") then
			d.Transparency = if vip then 1 else 0
			local gui = d:FindFirstChildOfClass("SurfaceGui")
			if gui then
				gui.Enabled = not vip
			end
		elseif d.Name == "VipPrompt" and d:IsA("ProximityPrompt") then
			d.Enabled = not vip
		end
	end
end

---------------------------------------------------------------------------
-- the aquarium
---------------------------------------------------------------------------
type Swimmer = { model: Model, poser: any, phase: number, speed: number, y: number, z: number }
local swimmers: { Swimmer } = {}
local tank: BasePart? = nil
local tankFolder: Folder? = nil
local filling = false

local function emptyTank()
	for _, s in swimmers do
		s.model:Destroy()
	end
	table.clear(swimmers)
	if tankFolder then
		tankFolder:Destroy()
		tankFolder = nil
	end
end

local function fillTank(water: BasePart)
	filling = true
	emptyTank()
	local folder = Instance.new("Folder")
	folder.Name = "VipTankFish"
	folder.Parent = workspace
	tankFolder = folder
	for i, f in TANK_FISH do
		if (low and i > 3) or not Config.FishByName[f[1]] then
			continue
		end
		local ok, model = pcall(FishBuilder.build, f[1], "Normal")
		if ok and model and model.PrimaryPart then
			local size = FishBuilder.extents(model)
			model:ScaleTo(model:GetScale() * f[2] / math.max(size.X, size.Y, size.Z, 0.1))
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") then
					d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch, d.CastShadow = true, false, false, false, false
				end
			end
			model:PivotTo(water.CFrame)
			model.Parent = folder
			table.insert(swimmers, { model = model, poser = Animator.poser(model), phase = i * 1.37, speed = 0.26 + (i % 3) * 0.07, y = -1.6 + (i * 1.9) % 4.4, z = 0.25 })
		end
		task.wait() -- one fish a frame
	end
	tank = water
	filling = false
end

---------------------------------------------------------------------------
-- finding the pieces (they may stream out and back in)
---------------------------------------------------------------------------
local function find()
	local map = workspace:FindFirstChild("Map")
	if not map then
		return
	end
	local found: { [Model]: boolean } = {}
	local cabana = map:FindFirstChild("VipCabana")
	local list = { cabana }
	local sq = map:FindFirstChild("ShellSquare")
	for _, c in if sq then sq:GetChildren() else {} do
		if c:GetAttribute("Board") then
			table.insert(list, c)
		end
	end
	for _, m in list do
		if m and m:IsA("Model") then
			found[m] = true
			local p = pieces[m]
			if not p or (m == cabana and #p.bulbs < 40) or #p.bulbs == 0 then
				pieces[m] = collect(m)
			end
		end
	end
	for m in pieces do
		if not found[m] then
			pieces[m] = nil
		end
	end
	if cabana then
		gate(cabana)
	end
	-- fish only while somebody is near enough to see them
	local water = cabana and cabana:FindFirstChild("VipTank") :: BasePart?
	local cam = workspace.CurrentCamera
	local near = water ~= nil and cam ~= nil and (cam.CFrame.Position - water.Position).Magnitude < 110
	if near and tank ~= water and not filling then
		fillTank(water :: BasePart)
	elseif not near and tank and not filling then
		tank = nil
		emptyTank()
	end
end
player:GetAttributeChangedSignal("Pass_VIP"):Connect(find)
task.spawn(function()
	while true do
		local ok, err = pcall(find)
		if not ok then
			warn("[ShowPieces]", err)
			filling = false
		end
		task.wait(2)
	end
end)

---------------------------------------------------------------------------
-- the loop: 30 Hz for models and fish, bulbs and tiles a few times a second
---------------------------------------------------------------------------
local acc, lastBeat = 0, -1
RunService.PreRender:Connect(function(dt)
	acc += dt
	if acc < 1 / 30 then
		return
	end
	local step = acc
	acc = 0
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local cp, t = cam.CFrame.Position, os.clock()
	local beat = math.floor(t * 4)
	local newBeat = beat ~= lastBeat
	lastBeat = beat
	for _, p in pieces do
		if (p.pos - cp).Magnitude > NEAR then
			continue
		end
		if p.topper and p.topAt then
			p.topper:PivotTo(p.topAt * CFrame.new(0, 0.18 + 0.18 * math.sin(t * 1.5 + p.pos.X), 0) * CFrame.Angles(0, t * 0.7 % (2 * math.pi), 0))
		end
		if newBeat then
			for i, b in p.bulbs do
				b.Color = if (i + beat) % 3 == 0 then BULB_OFF else BULB_ON
			end
			if beat % 2 == 0 then
				for i, tile in p.tiles do
					tile.Color = Color3.fromHSV(((i * 0.13 + i // 3 * 0.21 + beat * 0.045) % 1), 0.5, 0.75)
				end
			end
		end
		for i, b in p.bubbles do
			b.part.CFrame = b.at * CFrame.new(0, 0.18 * math.sin(t * (2 + i % 3) + i * 1.7), 0)
		end
	end
	if tank and tank.Parent then
		local half = tank.Size.X / 2 - 1.6
		for _, s in swimmers do
			local function at(k: number): Vector3
				return (tank :: BasePart).CFrame:PointToWorldSpace(Vector3.new(math.cos(k) * half, s.y + math.sin(k * 2.3) * 0.35, math.sin(k) * 0.45 - s.z))
			end
			local k = s.phase + t * s.speed
			s.poser:step(step, CFrame.lookAt(at(k), at(k + 0.05)))
		end
	end
end)

return {}
