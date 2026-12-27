-- The Lost Dimension's living air (client): fireflies on Dragonbone Beach, golden spores, snow, gold dust,
-- ghost wisps, sparks, embers and star dust, one kind for each zone, plus lightning in Thunder Reef, and the
-- strange planets in its sky (LostSeaFx.sky lets a cutscene show them elsewhere). It also keeps the
-- portal on the home beach up to date: how many zones you still need, then "ENTER".
-- One particle cloud follows the camera and only runs while the camera is in this ocean. Phones get
-- fewer particles; calm mode turns the lightning flash into a soft glow without a bolt.
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Impact = require(script.Parent.Impact)
local SeaFx = require(script.Parent.SeaFx)

local LostSeaFx = {}

local WORLD = 4
local world = Config.Worlds[WORLD]
local rgb = Color3.fromRGB
local V = Vector3.new

local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local DOT = "rbxasset://textures/whiteCircle.png"
local GLOW = "rbxasset://textures/particles/explosion01_implosion_main.dds" -- a soft round glow

---------------------------------------------------------------------------
-- What drifts where
---------------------------------------------------------------------------
type Air = { texture: string, color: { Color3 }, size: { number }, rate: number, life: { number }, speed: { number }, push: Vector3, light: number, fade: number, box: Vector3 }
local AIR: { [string]: Air } = {
	Beach = { texture = GLOW, color = { rgb(255, 190, 70), rgb(255, 140, 30) }, size = { 0.35, 0.6 }, rate = 9, life = { 4, 7 }, speed = { 0.4, 1.2 }, push = V(0, 0.12, 0), light = 1, fade = 0.15, box = V(110, 26, 110) },
	["Starship Graveyard"] = { texture = GLOW, color = { rgb(150, 255, 60), rgb(230, 70, 200) }, size = { 0.2, 0.5 }, rate = 26, life = { 4, 7 }, speed = { 0.4, 1.4 }, push = V(0, 0.35, 0), light = 1, fade = 0.35, box = V(80, 26, 80) },
	["Galaxy's Edge"] = { texture = SPARKLE, color = { rgb(120, 230, 255), rgb(255, 130, 230) }, size = { 0.25, 0.75 }, rate = 60, life = { 4, 8 }, speed = { 0.2, 0.9 }, push = V(0, 0.08, 0), light = 1, fade = 0.15, box = V(100, 40, 100) },
	["Fossil Lagoon"] = { texture = GLOW, color = { rgb(255, 196, 80), rgb(190, 220, 90) }, size = { 0.3, 0.55 }, rate = 22, life = { 5, 8 }, speed = { 0.3, 1 }, push = V(0.1, 0.18, 0), light = 0.9, fade = 0.25, box = V(80, 28, 80) },
	["Frostbite Bay"] = { texture = DOT, color = { rgb(255, 255, 255), rgb(214, 238, 255) }, size = { 0.1, 0.24 }, rate = 120, life = { 5, 8 }, speed = { 0.2, 0.9 }, push = V(0.35, -0.75, 0.1), light = 0.45, fade = 0.12, box = V(80, 34, 80) },
	["Sunken City"] = { texture = SPARKLE, color = { rgb(255, 214, 100), rgb(255, 240, 190) }, size = { 0.3, 0.6 }, rate = 20, life = { 3, 6 }, speed = { 0.2, 0.7 }, push = V(0, 0.1, 0), light = 1, fade = 0.2, box = V(80, 28, 80) },
	["Ghost Harbor"] = { texture = GLOW, color = { rgb(60, 235, 140), rgb(40, 170, 120) }, size = { 1.6, 3.4 }, rate = 6, life = { 6, 9 }, speed = { 0.6, 1.8 }, push = V(0, 0.22, 0), light = 1, fade = 0.55, box = V(90, 24, 90) },
	["Thunder Reef"] = { texture = SPARKLE, color = { rgb(255, 226, 60), rgb(90, 170, 255) }, size = { 0.25, 0.7 }, rate = 26, life = { 0.6, 1.6 }, speed = { 2, 7 }, push = V(0, 0, 0), light = 1, fade = 0.05, box = V(80, 28, 80) },
	["Dragon's Deep"] = { texture = GLOW, color = { rgb(255, 130, 30), rgb(255, 60, 16) }, size = { 0.3, 0.65 }, rate = 42, life = { 3, 6 }, speed = { 0.8, 2.4 }, push = V(0.2, 0.9, 0), light = 1, fade = 0.1, box = V(80, 26, 80) },
}

local LOW = Look.isLowEnd()
local cloud = Ui.new("Part", { Name = "LostSeaAir", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Transparency = 1, Size = V(80, 28, 80) })
local emitter = Ui.new("ParticleEmitter", {
	Rate = 0,
	LightInfluence = 0,
	SpreadAngle = Vector2.new(180, 180),
	Rotation = NumberRange.new(0, 360),
	RotSpeed = NumberRange.new(-20, 20),
	Shape = Enum.ParticleEmitterShape.Box,
	ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume,
	Parent = cloud,
})

local shown: string? = nil
local function setAir(name: string?)
	if name == shown then
		return
	end
	shown = name
	local a = name and AIR[name]
	if not a then
		emitter.Rate = 0
		cloud.Parent = nil
		return
	end
	emitter:Clear()
	emitter.Texture = a.texture
	emitter.Color = ColorSequence.new(a.color[1], a.color[2])
	emitter.LightEmission = a.light
	emitter.Lifetime = NumberRange.new(a.life[1], a.life[2])
	emitter.Speed = NumberRange.new(a.speed[1], a.speed[2])
	emitter.Acceleration = a.push
	local mid = (a.size[1] + a.size[2]) / 2
	emitter.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, mid * 0.6), NumberSequenceKeypoint.new(0.4, mid, (a.size[2] - a.size[1]) / 2), NumberSequenceKeypoint.new(1, mid * 0.5) })
	emitter.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.2, a.fade), NumberSequenceKeypoint.new(0.75, a.fade), NumberSequenceKeypoint.new(1, 1) })
	emitter.Rate = a.rate * (if LOW then 0.4 else 1)
	cloud.Size = a.box
	cloud.Parent = workspace
end

---------------------------------------------------------------------------
-- Lightning in Thunder Reef: one jagged bolt from the surface to the sea floor, a single soft flash
-- (never more than one every few seconds) and thunder a moment later
---------------------------------------------------------------------------
local flash = Ui.new("ColorCorrectionEffect", { Name = "LostSeaFlash", Enabled = false, Parent = Lighting })
local bolt: { BasePart } = {}
local boltLight: PointLight? = nil
local boltFolder = Instance.new("Folder")
boltFolder.Name = "LostSeaBolt"

local function buildBolt()
	for k = 1, 9 do
		bolt[k] = Ui.new("Part", { Name = "Bolt", Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, CastShadow = false, Material = Enum.Material.Neon, Color = if k % 3 == 0 then rgb(120, 190, 255) else rgb(255, 240, 130), Parent = boltFolder })
	end
	boltLight = Ui.new("PointLight", { Color = rgb(170, 200, 255), Range = 60, Brightness = 0, Parent = bolt[5] })
end

local function strike(cam: CFrame, floorY: number)
	local calm = Impact.calm()
	if not calm then
		if #bolt == 0 then
			buildBolt()
		end
		local flat = V(cam.LookVector.X, 0, cam.LookVector.Z)
		local ahead = if flat.Magnitude > 0.05 then flat.Unit else V(0, 0, -1)
		local side = V(-ahead.Z, 0, ahead.X)
		local foot = cam.Position + ahead * (70 + math.random() * 60) + side * (math.random() * 110 - 55)
		local top = Config.WATER_Y - 1
		local from = V(foot.X, top, foot.Z)
		local at = from
		-- 7 pieces down, 2 for a side branch
		for k = 1, 9 do
			local p = bolt[k]
			local start = if k == 8 then bolt[3].Position elseif k == 9 then bolt[8].Position else at
			local drop = (top - floorY) / 7
			local to = if k == 7 then V(foot.X, floorY, foot.Z)
				elseif k >= 8 then start + side * (9 + math.random() * 5) - V(0, drop * 0.7, 0)
				else V(foot.X + math.random() * 16 - 8, top - drop * k, foot.Z + math.random() * 16 - 8)
			local w = if k >= 8 then 0.35 else 0.8 - k * 0.05
			p.Size = V(w, w, (to - start).Magnitude)
			p.CFrame = CFrame.lookAt((start + to) / 2, to)
			if k <= 7 then
				at = to
			end
		end
		boltFolder.Parent = workspace
		if boltLight then
			boltLight.Brightness = 6
			TweenService:Create(boltLight, TweenInfo.new(0.35), { Brightness = 0 }):Play()
		end
		for _, p in bolt do
			p.Transparency = 0
			TweenService:Create(p, TweenInfo.new(0.42, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Transparency = 1 }):Play()
		end
		task.delay(0.5, function()
			boltFolder.Parent = nil
		end)
	end
	flash.Enabled = true
	flash.Brightness = if calm then 0.03 else 0.13
	flash.TintColor = rgb(225, 235, 255)
	local fade = TweenService:Create(flash, TweenInfo.new(if calm then 1.4 else 0.55), { Brightness = 0, TintColor = Color3.new(1, 1, 1) })
	fade:Play()
	fade.Completed:Once(function()
		flash.Enabled = false
	end)
	task.delay(0.25 + math.random() * 0.5, function()
		SeaFx.sound("thunder", { volume = if calm then 0.4 else 1 })
	end)
end

---------------------------------------------------------------------------
-- The planets in the sky. They keep their distance to the camera, like real ones, and only show above
-- the water. Templates: ReplicatedStorage.LostSky (made by assets/blender/make_lostsea_d.py).
---------------------------------------------------------------------------
type Planet = { name: string, dir: Vector3, dist: number, wide: number, spin: number, model: Model? }
local PLANETS: { Planet } = {
	{ name = "SkyPlanet", dir = V(-0.55, 0.4, -1).Unit, dist = 1500, wide = 640, spin = 0.01 },
	{ name = "SkyMoon", dir = V(0.62, 0.5, -1).Unit, dist = 1350, wide = 170, spin = 0.03 },
}
local skyFolder = Instance.new("Folder")
skyFolder.Name = "LostSky"
type Show = { dir: Vector3?, rise: number?, seconds: number?, t0: number? }
local forced: Show? = nil

local function planetModel(p: Planet): Model?
	if p.model then
		return p.model
	end
	local kit = ReplicatedStorage:FindFirstChild("LostSky")
	local t = kit and kit:FindFirstChild(p.name)
	if not t or not t:IsA("Model") then
		return nil
	end
	local m = t:Clone()
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
		end
	end
	m:ScaleTo(m:GetScale() * p.wide / m:GetExtentsSize().X)
	m.Parent = skyFolder
	p.model = m
	return m
end

-- nil = normal; {} = show them now; { dir = , rise = , seconds = } = the big one climbs up over there
function LostSeaFx.sky(show: Show?)
	forced = show
	if show then
		show.t0 = os.clock()
	end
end

local function stepSky(cam: CFrame)
	local at = cam.Position
	local want = forced ~= nil or (Config.worldAtZ(at.Z) == WORLD and at.Y > Config.WATER_Y and at.Y < 300)
	if not want or at.Y > 1000 then
		skyFolder.Parent = nil
		return
	end
	skyFolder.Parent = workspace
	for i, p in PLANETS do
		local m = planetModel(p)
		if m then
			local dir = p.dir
			local f = forced
			if f and f.dir then
				-- only the big one, coming up from behind the horizon
				local k = math.clamp((os.clock() - (f.t0 or 0)) / (f.seconds or 2), 0, 1)
				local e = 1 - (1 - k) ^ 3
				dir = if i == 1 then (f.dir.Unit + V(0, -0.35 + ((f.rise or 0.4) + 0.35) * e, 0)).Unit else V(0, -1, 0)
			end
			m:PivotTo(CFrame.lookAt(at + dir * p.dist, at) * CFrame.Angles(math.rad(12), os.clock() * p.spin, math.rad(9)))
		end
	end
end

---------------------------------------------------------------------------
-- The portal on the home beach
---------------------------------------------------------------------------
local lastSign = ""
local function portalText(): (string, boolean)
	local state = Store.state
	if not state then
		return string.upper(world.name), false
	end
	if Config.worldUnlocked(state, WORLD) then
		return string.upper(world.name) .. "\nENTER!", true
	end
	local done, all = Config.zonesDone(state, world.needs)
	local parts = {}
	if done < all then
		table.insert(parts, string.format("%d of %d zones", done, all))
	else
		table.insert(parts, "All zones done!")
	end
	if (state.rebirths or 0) < world.rebirths then
		table.insert(parts, world.rebirths .. " Rebirth")
	end
	return string.upper(world.name) .. "\n" .. table.concat(parts, " + "), false
end

local function refreshPortal()
	local map = workspace:FindFirstChild("Map")
	local portals = map and map:FindFirstChild("Portals")
	local portal = portals and portals:FindFirstChild("Portal" .. WORLD)
	local core = portal and portal:FindFirstChild("PortalCore")
	local sign = portal and portal:FindFirstChild("PortalSign")
	if not core or not sign then
		lastSign = "" -- streamed out: write it again when it comes back
		return
	end
	local text, open = portalText()
	if text == lastSign then
		return
	end
	lastSign = text
	for _, t in sign:GetDescendants() do
		if t:IsA("TextLabel") then
			t.Text = text
		end
	end
	if core:IsA("BasePart") and not portal:GetAttribute("GateScale") then -- (client/MysticPortal lights the dragon gate)
		core.Color = if open then world.color else rgb(92, 84, 76)
		core.Transparency = if open then 0.2 else 0.45
		local swirl = core:FindFirstChildOfClass("ParticleEmitter")
		if swirl then
			swirl.Enabled = open
		end
	end
end
Store.onChanged(refreshPortal)

---------------------------------------------------------------------------
-- Loop
---------------------------------------------------------------------------
local nextStrike = 0
local slow = 0
RunService.Heartbeat:Connect(function(dt)
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	stepSky(cam.CFrame)
	if shown then
		cloud.Position = cam.CFrame.Position + cam.CFrame.LookVector * 22
	end
	slow += dt
	if slow < 0.5 then
		return
	end
	slow = 0
	refreshPortal()
	local pos = cam.CFrame.Position
	if Config.worldAtZ(pos.Z) ~= WORLD or pos.Y > 200 then
		setAir(nil)
		return
	end
	local index = Config.biomeAtZ(pos.Z)
	local b = index and Config.Biomes[index]
	setAir(if b then b.name else "Beach")
	if b and b.name == "Thunder Reef" then
		local now = os.clock()
		if nextStrike == 0 then
			nextStrike = now + 2.5
		elseif now >= nextStrike then
			nextStrike = now + 6 + math.random() * 7
			strike(cam.CFrame, b.floorY)
		end
	else
		nextStrike = 0
	end
end)

return LostSeaFx
