-- Motion and light for the world dressing (server/Map/Dressing.luau builds it, this makes it live):
--   * flags and bunting flutter, hammocks swing, rowboats and giant jellyfish bob
--   * the giant lighthouse sweeps two beams over the sea at night
--   * the campfire flickers, bulbs and lanterns light up at dusk
--   * string-light bulbs and the dance floor breathe very softly with the music
-- Everything is found by its CollectionService tag, so parts may stream in and out freely, and rest
-- positions / colours come from attributes the server set, never from what we did to them.
-- One Heartbeat loop; only things near the camera move. Calm mode: slow drift, no flicker, no pulse.
-- Lights' Brightness at night is client/Sky's job (all but the campfire's).
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")

local Look = require(ReplicatedStorage.Shared.Look)
local Store = require(script.Parent.Store)

local low = Look.isLowEnd()
local NEAR = if low then 110 else 190 -- studs from the camera
local STEP = if low then 1 / 15 else 1 / 30
local WHITE, INK = Color3.new(1, 1, 1), Color3.fromRGB(52, 44, 66)

---------------------------------------------------------------------------
-- What we listen to. Sky and Music are optional: without them there is still a day and a quiet beach.
---------------------------------------------------------------------------
local Sky: any, Music: any = nil, nil
local function optional(name: string): any
	local m = script.Parent:FindFirstChild(name)
	if m and m:IsA("ModuleScript") then
		local ok, result = pcall(require, m)
		return if ok and type(result) == "table" then result else nil
	end
	return nil
end
task.spawn(function()
	Sky = optional("Sky")
	Music = optional("Music")
end)

local function nightNow(): number
	if Sky and Sky.night then
		local ok, n = pcall(Sky.night)
		if ok and type(n) == "number" and n == n then
			return math.clamp(n, 0, 1)
		end
	end
	local h = Lighting.ClockTime
	return if h < 5.5 or h > 19 then 1 elseif h < 6.5 then 6.5 - h elseif h > 18 then h - 18 else 0
end

local function musicNow(): number
	if Music and Music.level then
		local ok, n = pcall(Music.level)
		if ok and type(n) == "number" and n == n then
			return math.clamp(n, 0, 1)
		end
	end
	return 0
end

local function calmNow(): boolean
	local settings = Store.state and Store.state.settings
	return GuiService.ReducedMotionEnabled or (type(settings) == "table" and settings.calm == true)
end

---------------------------------------------------------------------------
-- Tagged things
---------------------------------------------------------------------------
type Item = { inst: any, home: CFrame, pos: Vector3, amp: number, phase: number, top: boolean, color: Color3, near: boolean, light: PointLight?, base: number }
type Set = { [Instance]: Item }

local function track(tag: string, added: ((Item) -> ())?, removed: ((Item) -> ())?): Set
	local set: Set = {}
	local function add(inst: Instance)
		if set[inst] or not inst:IsDescendantOf(workspace) then
			return
		end
		local home = inst:GetAttribute("Home")
		if typeof(home) ~= "CFrame" then
			home = if inst:IsA("PVInstance") then inst:GetPivot() else CFrame.new()
		end
		local pos = home.Position
		if inst:IsA("ParticleEmitter") then
			local p = inst.Parent
			pos = if p and p:IsA("BasePart") then p.Position else pos
		end
		local amp, phase = inst:GetAttribute("Amp"), inst:GetAttribute("Phase")
		local glow = inst:GetAttribute("GlowColor")
		local item: Item = {
			inst = inst,
			home = home,
			pos = pos,
			amp = if type(amp) == "number" then amp else 1,
			phase = if type(phase) == "number" then phase else (pos.X * 0.37 + pos.Z * 0.21) % 6.28,
			top = inst:GetAttribute("Hinge") == "top",
			color = if typeof(glow) == "Color3" then glow elseif inst:IsA("BasePart") then inst.Color else WHITE,
			near = false,
			light = nil,
			base = 0,
		}
		set[inst] = item
		if added then
			added(item)
		end
	end
	CollectionService:GetInstanceAddedSignal(tag):Connect(add)
	CollectionService:GetInstanceRemovedSignal(tag):Connect(function(inst)
		local item = set[inst]
		set[inst] = nil
		if item and removed then
			removed(item)
		end
	end)
	for _, inst in CollectionService:GetTagged(tag) do
		task.spawn(add, inst)
	end
	return set
end

local fresh = true -- something new needs its night colour
local flags = track("DressFlag")
local sways = track("DressSway")
local bobs = track("DressBob")
local fires = track("DressFire")
local tiles = track("DressTile")
local bulbs = track("DressBulb")
local glows = track("NightGlow", function()
	fresh = true
end)
local emitters = track("DressEmitter", function(item)
	local rate = item.inst:GetAttribute("BaseRate")
	item.base = if type(rate) == "number" then rate else item.inst.Rate
	item.inst:SetAttribute("BaseRate", item.base) -- so streaming out and in never halves it twice
	item.inst.Enabled = false -- the slow pass turns on the ones near you
end)

---------------------------------------------------------------------------
-- The lighthouse: two beams from its lamp, made here so they can turn smoothly
---------------------------------------------------------------------------
type Lamp = { hub: Attachment, beams: { Beam } }
local lamps: { [Instance]: Lamp } = {}
local REACH = 460

track("DressBeam", function(item)
	local lamp = item.inst :: BasePart
	local hub = Instance.new("Attachment")
	hub.Name = "BeamHub"
	hub.Parent = lamp
	local beams = {}
	for _, side in { 1, -1 } do
		local far = Instance.new("Attachment")
		far.Name = "BeamEnd"
		far.Parent = lamp
		local b = Instance.new("Beam")
		b.Name = "LightBeam"
		b.Attachment0, b.Attachment1 = hub, far
		b.FaceCamera = true
		b.Segments = 1
		b.Width0, b.Width1 = 7, 84
		b.LightEmission, b.LightInfluence = 1, 0
		b.Brightness = 1.6
		b.Color = ColorSequence.new(Color3.fromRGB(255, 240, 200), Color3.fromRGB(255, 206, 140))
		b.Enabled = false
		b.Parent = lamp
		far:SetAttribute("Side", side)
		table.insert(beams, b)
	end
	lamps[lamp] = { hub = hub, beams = beams }
end, function(item)
	local l = lamps[item.inst]
	lamps[item.inst] = nil
	if l then
		for _, b in l.beams do
			if b.Attachment1 then
				b.Attachment1:Destroy()
			end
			b:Destroy()
		end
		l.hub:Destroy()
	end
end)

local beamShown = -1
local function turnBeams(t: number, night: number, calm: boolean)
	local power = math.clamp((night - 0.25) / 0.5, 0, 1)
	local a = t * (if calm then 0.12 else 0.32)
	local repaint = math.abs(power - beamShown) > 0.02 or (power == 0) ~= (beamShown == 0)
	for _, l in lamps do
		for _, b in l.beams do
			if repaint or b.Enabled ~= (power > 0) then
				b.Enabled = power > 0
				b.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1 - 0.55 * power), NumberSequenceKeypoint.new(0.35, 1 - 0.24 * power), NumberSequenceKeypoint.new(1, 1) })
			end
			local far = b.Attachment1
			if power > 0 and far then
				local s = far:GetAttribute("Side")
				-- tipped down a little, so it sweeps the water and not only the sky
				far.Position = Vector3.new(math.cos(a) * s, -0.09, math.sin(a) * s) * REACH
			end
		end
	end
	if repaint then
		beamShown = power
	end
end

---------------------------------------------------------------------------
-- Slow pass (twice a second): what is near, emitters, night colours
---------------------------------------------------------------------------
local lastGlow = -1
local function slow(cam: Vector3, night: number)
	for _, set in { flags, sways, bobs, tiles, bulbs, fires } do
		for _, item in set do
			item.near = (item.pos - cam).Magnitude < NEAR
		end
	end
	for _, item in emitters do
		local near = (item.pos - cam).Magnitude < 170
		if near ~= item.near then
			item.near = near
			item.inst.Rate = item.base * (if low then 0.5 else 1)
			item.inst.Enabled = near
		end
	end
	if fresh or math.abs(night - lastGlow) > 0.03 then
		fresh, lastGlow = false, night
		for _, item in glows do
			-- parts without GlowColor belong to someone else (the plaza's lamps): leave their colour be
			if item.inst:GetAttribute("GlowColor") and not (bulbs[item.inst] and item.near) then
				item.inst.Color = item.color:Lerp(INK, 0.32 * (1 - night))
			end
		end
	end
end

---------------------------------------------------------------------------
-- The loop
---------------------------------------------------------------------------
local moveParts: { BasePart } = {}
local moveTo: { CFrame } = {}
local acc, slowAcc, pulseAcc, level = 0, 1, 0, 0

local function moveCloth(t: number, calm: boolean)
	table.clear(moveParts)
	table.clear(moveTo)
	local speed = if calm then 0.5 else 1
	for _, item in flags do
		if item.near then
			local size = item.inst.Size
			local w = t * speed
			if item.top then
				-- a pennant swings about its top corner
				local up = size.Y * 0.7
				local swing = math.sin(w * 2.6 + item.phase) * 0.28 + math.sin(w * 4.1 + item.phase * 2) * 0.08
				table.insert(moveTo, CFrame.new(item.home.Position + Vector3.new(0, up, 0)) * CFrame.Angles(swing, 0, 0) * CFrame.new(0, -up, 0) * item.home.Rotation)
			else
				-- a flag swings about the pole at its inner edge
				local half = CFrame.new(-size.X / 2, 0, 0)
				local swing = math.sin(w * 2.1 + item.phase) * 0.3 + math.sin(w * 5.3 + item.phase * 3) * 0.09
				table.insert(moveTo, item.home * half * CFrame.Angles(0, swing, math.sin(w * 3.2 + item.phase) * 0.04) * half:Inverse())
			end
			table.insert(moveParts, item.inst)
		end
	end
	if #moveParts > 0 then
		workspace:BulkMoveTo(moveParts, moveTo, Enum.BulkMoveMode.FireCFrameChanged)
	end
	for _, item in sways do
		if item.near then
			item.inst:PivotTo(item.home * CFrame.Angles(math.sin(t * speed * 0.9 + item.phase) * 0.13 * item.amp, 0, 0))
		end
	end
	for _, item in bobs do
		if item.near then
			local w = t * speed * 0.8 + item.phase
			item.inst:PivotTo(item.home * CFrame.new(0, math.sin(w) * 0.9 * item.amp, 0) * CFrame.Angles(math.sin(w * 0.7) * 0.05, 0, math.sin(w * 0.9 + 1) * 0.05))
		end
	end
end

-- bulbs, dance floor and fire: colour only, a few times a second
local function pulse(t: number, night: number, calm: boolean)
	-- only ask for the music level while something that shows it is near: asking keeps the analyzer working
	local watched = false
	if not calm then
		for _, set in { bulbs, tiles } do
			for _, item in set do
				if item.near then
					watched = true
					break
				end
			end
			if watched then
				break
			end
		end
	end
	local target = if watched then musicNow() else 0
	level += (target - level) * 0.35 -- smoothed, so it breathes and never flashes
	local i = 0
	for _, item in bulbs do
		i += 1
		if item.near then
			local c = item.color:Lerp(INK, 0.32 * (1 - night))
			item.inst.Color = c:Lerp(WHITE, math.clamp(level * (0.3 + 0.12 * math.sin(t * 1.7 + i)), 0, 0.45))
		end
	end
	for _, item in tiles do
		if item.near then
			local hue = (item.phase + t * (if calm then 0.012 else 0.045)) % 1
			item.inst.Color = Color3.fromHSV(hue, 0.62 - 0.2 * level, 0.72 + 0.28 * math.max(level, night * 0.6))
		end
	end
	for _, item in fires do
		if not item.light then
			item.light = item.inst:FindFirstChildOfClass("PointLight") -- may stream in after its part
		end
		local l = item.light
		if l and item.near then
			local wave = if calm then 0 else math.noise(t * 2.4, item.phase) * 0.9
			l.Brightness = (1.4 + 1.6 * night) * (1 + wave * 0.45)
		end
	end
end

RunService.Heartbeat:Connect(function(dt)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local t = os.clock()
	acc += dt
	slowAcc += dt
	pulseAcc += dt
	local night = nightNow()
	local calm = calmNow()
	turnBeams(t, night, calm)
	if slowAcc >= 0.5 then
		slowAcc = 0
		slow(camera.CFrame.Position, night)
	end
	if acc >= STEP then
		acc = 0
		moveCloth(t, calm)
	end
	if pulseAcc >= 0.1 then
		pulseAcc = 0
		pulse(t, night, calm)
	end
end)

return {}
