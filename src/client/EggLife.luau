-- The eggs in the hatcheries are alive. This runs on the client only; the server does not know.
--   * waiting: they breathe and now and then turn to look at something
--   * nearly there: they kick, harder and more often, and light leaks out of the seams
--   * READY: an excited hop until somebody opens them
-- The moves are the World clips of shared/HatchClips.luau (keyed in assets/blender/make_egg_hatch.py).
-- Cheap: only the nearest few eggs near the camera move, breathing runs at a low rate, and everything
-- goes through one BulkMoveTo per frame. Parts only change size around a hop, never while breathing.
-- The rings and moons of the pixel eggs ("Orbit" parts) turn all the while, see EggFx.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Config)
local ClamBuilder = require(Shared.ClamBuilder)
local Clips: any = require(Shared.HatchClips)
local Look = require(Shared.Look)
local EggFx = require(script.Parent.EggFx)
local Store = require(script.Parent.Store)
local Roll = require(script.Parent.Roll)

local player = Players.LocalPlayer
local plots = workspace:WaitForChild("Map"):WaitForChild("Plots")

local EggLife = {}

local LOW = Look.isLowEnd()
local NEAR = if LOW then 45 else 75 -- studs from the camera
local MOST = if LOW then 3 else 8 -- eggs moving at the same time
local LEAKS = if LOW then 3 else 6 -- glowing slits per egg
local BREATH_RATE = if LOW then 1 / 12 else 1 / 24
local ACT_RATE = if LOW then 1 / 24 else 0
local SHAPE_STEP = if LOW then 0.1 else 0.05 -- how far the shape may drift before parts are resized
local GLASS_ROOM = 5.7 -- how high an egg may reach inside the glass (at tank size 1)
local GLASS_SIDE = 3.5 -- and how far to the side
local LID_TOP = 6.35 -- the lid hides what is inside it; nothing may come out on top (at tank size 1)

local WORLD = Clips.World

type Spot = { pos: Vector3, rot: CFrame, size: Vector3 } -- a part's own place in the egg
type Piece = { part: BasePart, pos: Vector3, rot: CFrame, size: Vector3, orbit: boolean? }
type Egg = {
	model: Model,
	root: BasePart,
	tank: Instance,
	plot: Instance,
	n: string,
	turn: number, -- the clock of its orbit parts
	home: CFrame,
	pieces: { Piece },
	leaks: { Piece },
	size: Vector3,
	reach: number, -- how far it sticks out from its axis
	light: PointLight?,
	bright: number,
	range: number,
	puff: ParticleEmitter?,
	clip: any,
	t: number,
	land: number, -- the next landing of the clip
	due: number, -- when the next kick or glance starts
	power: number, -- how strong this kick is
	pace: number, -- every egg is a bit faster or slower than the next
	heat: number, -- 0 = just placed, 1 = about to hatch
	ready: boolean,
	glow: number,
	shown: number, -- the glow the slits show now (-1 = hidden)
	tall: number, -- the shape its parts are sized for
	wide: number,
	wait: number,
	on: boolean,
	stale: boolean,
	conns: { RBXScriptConnection },
}

local eggs: { [Model]: Egg } = {}
local active: { Egg } = {}
-- where each part belongs, so it is not measured again in the middle of a hop
local known: { [BasePart]: Spot } = setmetatable({}, { __mode = "k" }) :: any

local calmNow = EggFx.calm

---------------------------------------------------------------------------
-- Taking an egg over
---------------------------------------------------------------------------
-- puts one part back where the server built it
local function settle(p: BasePart, home: CFrame)
	local spot = known[p]
	if spot then
		p.Size = spot.size
		p.CFrame = home * CFrame.new(spot.pos) * spot.rot
	end
end

-- Measures the parts, then unwelds and anchors them (locally) so each can be moved. False = not all
-- there yet: right after it is placed, welded parts need a physics step to catch up with the root.
local function measure(egg: Egg): boolean
	local home = egg.root.CFrame
	local fresh: { [BasePart]: Spot } = {}
	for _, p in egg.model:GetChildren() do
		if p:IsA("BasePart") and p ~= egg.root and p.Name ~= "Leak" and not known[p] then
			local rel = home:ToObjectSpace(p.CFrame)
			if rel.Position.Magnitude > 14 then
				return false
			end
			fresh[p] = { pos = rel.Position, rot = rel.Rotation, size = p.Size }
		end
	end
	for p, spot in fresh do
		known[p] = spot
	end
	table.clear(egg.pieces)
	local low, high, reach = Vector3.zero, Vector3.zero, 0
	for _, p in egg.model:GetChildren() do
		local spot = if p:IsA("BasePart") then known[p] else nil
		if spot then
			for _, d in p:GetChildren() do
				if d:IsA("WeldConstraint") or d:IsA("JointInstance") then
					d:Destroy()
				end
			end
			p.Anchored = true
			settle(p, home)
			table.insert(egg.pieces, { part = p, pos = spot.pos, rot = spot.rot, size = spot.size, orbit = p.Name == "Orbit" })
			low, high = low:Min(spot.pos - spot.size / 2), high:Max(spot.pos + spot.size / 2)
			reach = math.max(reach, math.abs(spot.pos.X) + spot.size.X / 2, math.abs(spot.pos.Z) + spot.size.Z / 2)
		end
	end
	if #egg.pieces == 0 then
		return false
	end
	egg.home = home
	egg.size = high - low
	egg.reach = reach
	egg.tall, egg.wide = 0, 0
	egg.stale = false
	return true
end

-- Glowing slits in the seams of the shell, for the light that leaks out near the end. They go on the
-- outermost parts all around, on the lip where the shell steps back, so they show from every side.
local SIDES = { Vector3.xAxis, Vector3.zAxis, -Vector3.xAxis, -Vector3.zAxis }
-- A pixel egg is a few whole meshes: the tool that made it wrote down where its seams are (ClamBuilder.leaks).
local function makeSlit(egg: Egg, color: Color3, pos: Vector3, size: Vector3)
	local slit = Instance.new("Part")
	slit.Name = "Leak"
	slit.Material = Enum.Material.Neon
	slit.Color = color
	slit.Transparency = 1
	slit.Anchored = true
	slit.CanCollide, slit.CanQuery, slit.CanTouch, slit.CastShadow = false, false, false, false
	slit.Size = size
	slit.CFrame = egg.home * CFrame.new(pos)
	slit.Parent = egg.model -- goes away together with the egg
	table.insert(egg.leaks, { part = slit, pos = pos, rot = CFrame.identity, size = size })
end

local function makeLeaks(egg: Egg)
	local rarity = egg.model:GetAttribute("Rarity") or "Common"
	local color = Config.Rarities[rarity].color:Lerp(Color3.new(1, 1, 1), 0.45)
	if egg.model:GetAttribute("Pixel") then
		local high = 0
		for _, piece in egg.pieces do
			if piece.part.Name == "Shell" then
				high = math.max(high, piece.size.Y)
			end
		end
		local seams = ClamBuilder.leaks(rarity, egg.model:GetAttribute("World"), high)
		if seams then
			for i = 1, math.min(LEAKS, #seams) do
				makeSlit(egg, color, seams[i].pos, seams[i].size)
			end
			return
		end
	end
	for i = 1, LEAKS do
		local side = SIDES[(i - 1) % 4 + 1]
		local across = Vector3.new(side.Z, 0, side.X) -- along the shell
		local height = egg.size.Y * (0.32 + 0.4 * ((i * 0.382) % 1)) -- spread over the middle of the egg
		-- the part that sticks out furthest on this side at this height
		local best, out = nil :: Piece?, -math.huge
		for _, piece in egg.pieces do
			if piece.part.Name ~= "Glow" and math.abs(piece.pos.Y - height) <= piece.size.Y * 0.5 then
				local reach = piece.pos:Dot(side) + math.abs(piece.size:Dot(side)) / 2 - math.abs(piece.pos:Dot(across)) * 0.5
				if reach > out then
					best, out = piece, reach
				end
			end
		end
		if best then
			local vox = best.size.Y
			local long = math.abs(best.size:Dot(across))
			local wide = math.min(long * 0.9, vox * 2.4)
			local lip = if best.pos.Y > egg.size.Y / 2 then 0.5 else -0.5
			local size = Vector3.new(math.abs(across.X) * wide + math.abs(side.X) * 0.24, vox * 0.3, math.abs(across.Z) * wide + math.abs(side.Z) * 0.24)
			local spot = side * math.abs(best.size:Dot(side)) / 2 + across * (math.random() - 0.5) * (long * 0.9 - wide) + Vector3.new(0, vox * lip, 0)
			makeSlit(egg, color, best.pos + spot, size)
		end
	end
end

local function forget(egg: Egg)
	for _, c in egg.conns do
		c:Disconnect()
	end
	for _, piece in egg.leaks do
		piece.part:Destroy()
	end
	table.clear(egg.leaks)
	for _, piece in egg.pieces do
		settle(piece.part, egg.home) -- it may only have streamed out: then it is measured again later
	end
	eggs[egg.model] = nil
	local i = table.find(active, egg)
	if i then
		table.remove(active, i)
	end
end

local function adopt(model: Model, tank: Instance, plot: Instance): Egg?
	local root = model.PrimaryPart
	if not root then
		return nil
	end
	local light = root:FindFirstChildOfClass("PointLight")
	local egg: Egg = {
		model = model,
		root = root,
		tank = tank,
		plot = plot,
		n = (tank.Name:gsub("Tank", "")),
		turn = math.random() * 60,
		home = root.CFrame,
		pieces = {},
		leaks = {},
		size = Vector3.one,
		reach = 1,
		light = light,
		bright = if light then light.Brightness else 0,
		range = if light then light.Range else 0,
		clip = WORLD.Idle,
		t = math.random() * WORLD.Idle.Seconds, -- neighbours do not breathe in step
		land = 1,
		due = os.clock() + 1 + math.random() * 5,
		power = 1,
		pace = 0.92 + math.random() * 0.16,
		heat = 0,
		ready = false,
		glow = 0,
		shown = -1,
		tall = 0,
		wide = 0,
		wait = 0,
		on = false,
		stale = false,
		conns = {},
	}
	if not measure(egg) then
		return nil
	end
	if plot:GetAttribute("Owner") == player.UserId then
		ClamBuilder.preload(model:GetAttribute("Rarity") or "Common", model:GetAttribute("World")) -- you will see it break
	end
	-- streaming: parts can come and go while the egg stays
	table.insert(
		egg.conns,
		model.ChildAdded:Connect(function(d)
			if d:IsA("BasePart") and d.Name ~= "Leak" then
				egg.stale = true
			end
		end)
	)
	table.insert(
		egg.conns,
		model.ChildRemoved:Connect(function(d)
			if d:IsA("BasePart") and d.Name ~= "Leak" then
				egg.stale = true
				settle(d, egg.home)
			end
		end)
	)
	eggs[model] = egg
	return egg
end

---------------------------------------------------------------------------
-- How close to hatching?
---------------------------------------------------------------------------
-- Your own eggs: from your state. Someone else's: from the label the server writes above the tank.
local function timing(egg: Egg): (number, number)
	if egg.plot:GetAttribute("Owner") == player.UserId and Store.state then
		local e = Store.state.tankContent and Store.state.tankContent[egg.n]
		if e and e.kind == "clam" and e.hatchEnd then
			return e.hatchEnd - Store.serverNow(), e.hatchSecs or 60
		end
	end
	local anchor = egg.tank:FindFirstChild("Anchor")
	local gui = anchor and anchor:FindFirstChild("TankGui")
	local sub = gui and gui:FindFirstChild("Sub")
	local text = if sub and sub:IsA("TextLabel") then sub.Text else ""
	if text:find("READY", 1, true) then
		return 0, 60
	end
	local hours, minutes, seconds = text:match("(%d+):(%d+):(%d+)")
	if hours then
		return tonumber(hours) * 3600 + tonumber(minutes) * 60 + tonumber(seconds), 3600
	end
	minutes, seconds = text:match("(%d+):(%d+)")
	if minutes then
		return tonumber(minutes) * 60 + tonumber(seconds), 60
	end
	return math.huge, 60
end

local function start(egg: Egg, clip: any)
	egg.clip, egg.t, egg.land = clip, 0, 1
end

-- twice a second: how excited is it?
local function feel(egg: Egg)
	local left, total = timing(egg)
	-- the excitement builds over the last third of the wait, 45 seconds at most
	egg.heat = math.clamp(1 - left / math.clamp(total * 0.35, 2, 45), 0, 1)
	local ready = left <= 0
	if ready ~= egg.ready then
		egg.ready = ready
		start(egg, if ready then WORLD.Ready else WORLD.Idle)
		egg.t = -0.6 * math.random() -- (the end of the loop is a rest) so neighbours do not hop together
		egg.power = 1
	end
end

---------------------------------------------------------------------------
-- Moving
---------------------------------------------------------------------------
local moveParts: { BasePart }, moveTo: { CFrame }, moves = {}, {}, 0

local function put(pieces: { Piece }, at: CFrame, scale: Vector3, resize: boolean, turn: number?)
	for _, piece in pieces do
		moves += 1
		moveParts[moves] = piece.part
		if piece.orbit and turn then
			moveTo[moves] = at * EggFx.spin(piece.part, piece.pos * scale, piece.rot, piece.size * scale, turn)
		else
			moveTo[moves] = at * CFrame.new(piece.pos * scale) * piece.rot
		end
		if resize then
			piece.part.Size = piece.size * scale
		end
	end
end

local function flush()
	if moves == 0 then
		return
	end
	local ok = pcall(workspace.BulkMoveTo, workspace, moveParts, moveTo, Enum.BulkMoveMode.FireCFrameChanged)
	if not ok then
		for i, p in moveParts do
			p.CFrame = moveTo[i]
		end
	end
	table.clear(moveParts)
	table.clear(moveTo)
	moves = 0
end

-- the light: the lamp in the egg, and the slits (only touched when the change can be seen)
local function shine(egg: Egg, glow: number)
	local step = math.floor(math.clamp(glow, 0, 1) * 10 + 0.5) / 10
	if step == egg.shown then
		return
	end
	egg.shown = step
	if egg.light then
		egg.light.Brightness = egg.bright * (1 + step * 1.6)
		egg.light.Range = egg.range * (1 + step * 0.35)
	end
	if step > 0 and #egg.leaks == 0 then
		makeLeaks(egg)
	end
	for _, piece in egg.leaks do
		piece.part.Transparency = 1 - step * 0.95
	end
end

-- back to how the server built it: far away eggs cost nothing
local function rest(egg: Egg)
	put(egg.pieces, egg.home, Vector3.one, egg.tall ~= 0 or egg.wide ~= 0, egg.turn)
	put(egg.leaks, egg.home, Vector3.one, egg.tall ~= 0 or egg.wide ~= 0)
	egg.tall, egg.wide = 0, 0
	shine(egg, 0)
end

local function splash(egg: Egg, force: number)
	if LOW then
		return
	end
	local puff = egg.puff
	if not puff then
		puff = Instance.new("ParticleEmitter")
		puff.Name = "Puff"
		puff.Enabled = false
		puff.Texture = "rbxasset://textures/whiteCircle.png"
		puff.Color = ColorSequence.new(Color3.fromRGB(215, 245, 255))
		puff.LightEmission = 0.6
		puff.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.3), NumberSequenceKeypoint.new(1, 0.05) })
		puff.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
		puff.Lifetime = NumberRange.new(0.4, 0.8)
		puff.Speed = NumberRange.new(2, 4)
		puff.Acceleration = Vector3.new(0, 3, 0) -- bubbles go up
		puff.Drag = 2
		puff.SpreadAngle = Vector2.new(75, 75)
		puff.Parent = egg.root
		egg.puff = puff
	end
	puff:Emit(math.ceil(7 * force))
end

local function move(egg: Egg, dt: number, now: number, calm: boolean)
	egg.t += dt * egg.pace
	local clip = egg.clip
	if clip.Loop then
		if egg.t >= clip.Seconds then
			egg.t %= clip.Seconds
			egg.land = 1
		end
	elseif egg.t >= clip.Seconds then
		start(egg, WORLD.Idle)
		clip = egg.clip
		-- calm at first, then the kicks come faster and faster
		egg.due = now + (if egg.heat > 0 then 4.5 - 3.6 * egg.heat else 4) + math.random() * (3 - 2.4 * egg.heat)
	end
	if clip == WORLD.Idle and now >= egg.due then
		if egg.heat > 0.02 then
			egg.power = 0.45 + 0.65 * egg.heat
			start(egg, WORLD.Shake)
		else
			egg.power = 1
			start(egg, WORLD.Glance)
		end
		clip = egg.clip
	end

	local x, h, tall, wide, pitch, yaw, roll, glow = Clips.egg(clip, egg.t)
	local k = if clip == WORLD.Idle then (if calm then 1 else 1.7) else egg.power * (if calm then 0.45 else 1)
	local high = egg.size.Y
	local tank = egg.tank:GetAttribute("ScaleV") or 1
	local lid = LID_TOP * tank
	-- wide eggs (the ones with rings) have less room to lean and turn between the glass
	local room = GLASS_SIDE * (egg.tank:GetAttribute("ScaleH") or 1) - egg.reach
	local lean = k * math.clamp(room, 0, 1)
	tall, wide = tall * k, wide * lean
	-- stretch and hop together stay under the lid
	tall = math.min(tall, math.max(0, lid / high - 1))
	h = math.clamp(h * k * high, 0, math.max(0, math.min(math.max(0.4, GLASS_ROOM * tank - high), lid - high * (1 + tall))))
	local at = egg.home * CFrame.new(x * lean * high, h, 0) * CFrame.Angles(pitch * lean, yaw * lean, roll * lean)

	-- parts are only resized when the shape has really changed; in between they slide a little
	local resize = math.abs(tall - egg.tall) > SHAPE_STEP or math.abs(wide - egg.wide) > SHAPE_STEP
	if clip ~= WORLD.Ready and clip ~= WORLD.Shake then
		resize = (egg.tall ~= 0 or egg.wide ~= 0) and math.abs(tall) < 0.04
		if resize then
			tall, wide = 0, 0
		end
	end
	if resize then
		egg.tall, egg.wide = tall, wide
	end
	local scale = Vector3.new(1 + wide, 1 + tall, 1 + wide)
	egg.turn += dt * (if calm then 0.35 else 1)
	put(egg.pieces, at, scale, resize, egg.turn)
	put(egg.leaks, at, scale, resize)

	-- light leaks out: a bit all the time near the end, more on every kick
	local goal = if egg.ready then glow elseif egg.heat > 0.02 then egg.heat * (0.3 + 0.7 * (if clip == WORLD.Shake then glow else 0)) else 0
	egg.glow += (goal - egg.glow) * math.min(1, dt * (if calm then 2 else 14))
	shine(egg, egg.glow)

	local landing = clip.Lands and clip.Lands[egg.land]
	if landing and egg.t >= landing[1] then
		egg.land += 1
		splash(egg, landing[2] * k)
	end
end

---------------------------------------------------------------------------
-- The loop
---------------------------------------------------------------------------
local function isEgg(m: Instance): boolean
	return m:IsA("Model") and m:GetAttribute("Rarity") ~= nil and m.Name:sub(-3) == "Egg"
end

-- twice a second: which eggs are close enough to move?
local function scan()
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local eye = camera.CFrame.Position
	local close: { { egg: Egg, far: number } } = {}
	if not Roll.isOpen() then -- the egg show covers the screen
		for _, plot in plots:GetChildren() do
			local tanks = plot:FindFirstChild("Tanks")
			for _, tank in if tanks then tanks:GetChildren() else {} do
				local anchor = tank:FindFirstChild("Anchor")
				if anchor and anchor:IsA("BasePart") then
					local far = (anchor.Position - eye).Magnitude
					if far < NEAR then
						for _, m in tank:GetChildren() do
							if isEgg(m) then
								local egg = eggs[m :: Model] or adopt(m :: Model, tank, plot)
								if egg then
									table.insert(close, { egg = egg, far = far })
								end
							end
						end
					end
				end
			end
		end
	end
	table.sort(close, function(a, b)
		return a.far < b.far
	end)
	for _, egg in eggs do
		egg.on = false
	end
	for i = 1, math.min(MOST, #close) do
		close[i].egg.on = true
	end

	for model, egg in eggs do
		if not model:IsDescendantOf(workspace) or egg.root.Parent ~= model then
			forget(egg)
		elseif egg.on then
			if egg.stale then
				measure(egg)
			end
			feel(egg)
			if not table.find(active, egg) then
				table.insert(active, egg)
			end
		else
			local i = table.find(active, egg)
			local moved = egg.root.CFrame ~= egg.home
			if i or moved then
				egg.home = egg.root.CFrame
				rest(egg)
			end
			if i then
				table.remove(active, i)
			end
		end
	end
end

local sinceScan = math.random() * 0.5
RunService.Heartbeat:Connect(function(dt)
	sinceScan += dt
	if sinceScan >= 0.5 then
		sinceScan = 0
		scan()
	end
	if #active > 0 then
		local camera = workspace.CurrentCamera
		local now, calm = os.clock(), calmNow()
		for _, egg in active do
			egg.wait += dt
			if egg.wait >= (if egg.clip == WORLD.Idle then BREATH_RATE else ACT_RATE) and egg.root.Parent then
				egg.home = egg.root.CFrame -- the server may move or resize the tank
				-- behind you: time runs on, nothing moves
				local toEgg = egg.home.Position - camera.CFrame.Position
				if toEgg:Dot(camera.CFrame.LookVector) > -6 then
					move(egg, math.min(egg.wait, 0.25), now, calm)
				end
				egg.wait = 0
			end
		end
	end
	flush()
end)

return EggLife
