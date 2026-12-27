-- Boss Lagoon bosses on this client (Games/Boss.luau keeps a greybox body tagged "BossBody"):
--   * draws the boss's Blender box-mob over the greybox (Captain Clamjaw, the Lantern Matriarch).
--     The server still moves the greybox Core and decides every warning and hit; this hides the
--     greybox parts here and poses the box-mob on the Core, playing the clip the server names:
--       Anim = loop (Idle, Walk/Swim, Stuck, Spin, Dizzy, Stunned, or Defeat to hold),
--       Once + OnceSeq = one-shot, ClawAt = where Clamjaw's claw lands (it lunges there),
--       Phase = 2 shows Clamjaw's cracked shell, MobScale = how big to draw it.
--     Without the template (ReplicatedStorage.MobModels.<name>) the greybox stays.
--   * the dark trench: a boss body with a Dark attribute (the Matriarch: 1, phase 2: 2) turns
--     night on for players in the fight; in phase 1 everyone glows a little, in phase 2 only
--     players near a lantern jelly (tagged "LanternJelly") do.
--   * a hit flashes and jolts the boss; from phase 2 on it glows and throws embers; with the Exit
--     attribute it sinks back into the lagoon.
--   * for the cutscenes (client/MiniActs/Boss):
--       BossMob.actor(species, scale) = a boss of our own to move and play clips on
--       BossMob.hold(seconds)         = hide the real one meanwhile (it comes back by itself)
--       BossMob.release()             = show it again now
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Look = require(ReplicatedStorage.Shared.Look)
local BoxMob = require(script.Parent.BoxMob)
local Impact = require(script.Parent.Impact)

local BossMob = {}
local heldUntil = 0 -- the real bosses are hidden until then

local player = Players.LocalPlayer
local CLAW_TIP = Vector3.new(7.0, 0, -10.0) -- Clamjaw: the big claw's tip in the Stuck pose (model space, scale 1; measured in Studio)

-- loops that pin the weak spot in place (Clamjaw's claw, the Matriarch's drooped lure): a hit
-- doesn't play the Hurt flinch over them, and other one-shots wait until they end
local HOLD = { Stuck = true, Stunned = true, Dizzy = true }

-- phase 2: how each boss glows
local RAGE: { [string]: { color: Color3, at: Vector3 } } = {
	["Captain Clamjaw"] = { color = Color3.fromRGB(255, 120, 50), at = Vector3.new(0, 10, 1) },
	["The Lantern Matriarch"] = { color = Color3.fromRGB(190, 90, 255), at = Vector3.new(0, 9, 0) },
	["Old Tidewyrm"] = { color = Color3.fromRGB(90, 200, 255), at = Vector3.new(0, 8, -7) },
}

-- glow, outline and embers; returns the part that carries them (place it with the model)
local function rageFx(species: string, scale: number, model: Model): (BasePart?, CFrame)
	local r = RAGE[species]
	if not r then
		return nil, CFrame.identity
	end
	local p = Instance.new("Part")
	p.Name = "RageFx"
	p.Size = Vector3.new(9, 6, 9) * scale
	p.Transparency = 1
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Parent = model
	local l = Instance.new("PointLight")
	l.Color = r.color
	l.Range = 34
	l.Brightness = 2.4
	l.Shadows = false
	l.Parent = p
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	e.Color = ColorSequence.new(r.color)
	e.LightEmission = 1
	e.Rate = if Look.isLowEnd() then 7 else 16
	e.Lifetime = NumberRange.new(0.9, 1.6)
	e.Speed = NumberRange.new(4, 9)
	e.SpreadAngle = Vector2.new(35, 35)
	e.Acceleration = Vector3.new(0, 5, 0)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9), NumberSequenceKeypoint.new(1, 0) })
	e.Parent = p
	local h = Instance.new("Highlight")
	h.Name = "RageLine"
	h.FillTransparency = 1
	h.OutlineColor = r.color
	h.OutlineTransparency = 0.25
	h.DepthMode = Enum.HighlightDepthMode.Occluded
	h.Adornee = model
	h.Parent = p
	return p, CFrame.new(r.at * scale)
end

local active: { [Model]: () -> () } = {}

local function attach(body: Instance)
	if not body:IsA("Model") or active[body] then
		return
	end
	local species = body:GetAttribute("BoxMob")
	if type(species) ~= "string" or not BoxMob.has(species) then
		return
	end
	local core = body.PrimaryPart or body:FindFirstChild("Core")
	if not core then
		return
	end
	local scale = tonumber(body:GetAttribute("MobScale")) or 1
	local clawTip = CLAW_TIP * scale
	local ok, model, mob = pcall(BoxMob.build, species, scale)
	if not ok then
		warn("[BossMob]", model)
		return
	end
	model.Parent = workspace
	local cracks = model:FindFirstChild("Cracks") :: BasePart?
	local lure = model:FindFirstChild("Lure") :: BasePart?
	if lure then -- the Matriarch's lure glows
		local l = Instance.new("PointLight")
		l.Color = Color3.fromRGB(150, 255, 240)
		l.Range = 24
		l.Brightness = 3
		l.Parent = lure
	end

	-- hide the greybox here (the server keeps it for clients without the template)
	local function hide(d: Instance)
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = 1
		end
	end
	for _, d in body:GetDescendants() do
		hide(d)
	end
	local conns = { body.DescendantAdded:Connect(hide) }

	local lastSeq = body:GetAttribute("OnceSeq")
	local lastAnim = nil
	local pending: string? = nil
	local shift = 0 -- 0..1: how far Clamjaw has lunged toward ClawAt
	local jolt = 0 -- 1 right after a hit, dies away
	local lastFlash = 0
	local sink = 0 -- studs it has sunk into the lagoon (Exit)
	local rage: BasePart?, rageAt = nil, CFrame.identity
	local flash: Highlight? = nil
	local function hurt()
		local now = os.clock()
		jolt = 1
		if not Impact.calm() and now - lastFlash > 0.4 then -- never more than 3 flashes a second
			lastFlash = now
			if flash then
				flash:Destroy()
			end
			local h = Instance.new("Highlight")
			h.Name = "HitFlash"
			h.FillColor = Color3.new(1, 1, 1)
			h.FillTransparency = 0.25
			h.OutlineTransparency = 1
			h.DepthMode = Enum.HighlightDepthMode.Occluded
			h.Adornee = model
			h.Parent = model
			flash = h
			TweenService:Create(h, TweenInfo.new(0.22), { FillTransparency = 1 }):Play()
			task.delay(0.25, function()
				h:Destroy()
				if flash == h then
					flash = nil
				end
			end)
		end
	end

	local function update(dt: number)
		if not body.Parent or not core.Parent then
			return
		end
		local loop = body:GetAttribute("Anim") or "Idle"
		local holding = HOLD[loop] == true
		if loop ~= lastAnim then
			lastAnim = loop
			mob:play(loop)
			if pending and not holding then -- a one-shot that waited for the hold to end
				mob:playOnce(pending, loop)
				pending = nil
			end
		end
		local seq = body:GetAttribute("OnceSeq")
		if seq ~= lastSeq then
			lastSeq = seq
			local name = body:GetAttribute("Once")
			if name == "Hurt" then
				hurt()
			end
			if type(name) == "string" and loop ~= "Defeat" then
				if not holding then
					mob:playOnce(name, loop)
				elseif name ~= "Hurt" then
					pending = name -- e.g. phase 2's Rage/Crack while she's stunned: play it after
				end
			end
		end
		local angry = body:GetAttribute("Phase") == 2
		if cracks then
			cracks.LocalTransparencyModifier = if angry then 0 else 1
		end
		if angry and not rage and loop ~= "Defeat" then
			rage, rageAt = rageFx(species, scale, model)
		elseif rage and loop == "Defeat" then
			rage:Destroy()
			rage = nil
		end
		local base = (core :: BasePart).CFrame
		local clawAt = body:GetAttribute("ClawAt")
		local cur = mob:current()
		local want = if typeof(clawAt) == "Vector3" and (cur == "Stuck" or cur == "Slam") then 1 else 0
		shift += (want - shift) * math.min(1, dt * 6)
		if shift > 0.001 and typeof(clawAt) == "Vector3" then
			local tip = base:PointToWorldSpace(clawTip)
			base += Vector3.new(clawAt.X - tip.X, 0, clawAt.Z - tip.Z) * shift
		end
		if jolt > 0 then
			-- knocked back and shaking for a moment (standing still in calm mode)
			jolt = math.max(0, jolt - dt * 4)
			if not Impact.calm() then
				local k = jolt * jolt
				base *= CFrame.new(math.sin(jolt * 38) * 0.5 * k, 0, 0.9 * k) * CFrame.Angles(0, 0, math.sin(jolt * 30) * 0.03 * k)
			end
		end
		if body:GetAttribute("Exit") then
			sink += dt * (6 + sink)
			base -= Vector3.new(0, sink, 0)
		end
		-- a cutscene shows its own boss: this one waits outside the world
		local home = if os.clock() < heldUntil or sink > 60 then nil else workspace
		if model.Parent ~= home then
			model.Parent = home
		end
		if home then
			mob:step(dt, base)
			if rage then
				rage.CFrame = base * rageAt
			end
		end
	end

	table.insert(conns, RunService.RenderStepped:Connect(update))
	active[body] = function()
		for _, c in conns do
			c:Disconnect()
		end
		model:Destroy()
		active[body] = nil
	end
end

local function detach(body: Instance)
	local stop = active[body :: Model]
	if stop then
		stop()
	end
end

CollectionService:GetInstanceAddedSignal("BossBody"):Connect(attach)
CollectionService:GetInstanceRemovedSignal("BossBody"):Connect(detach)
for _, b in CollectionService:GetTagged("BossBody") do
	task.spawn(attach, b)
end

---------------------------------------------------------------------------
-- cutscenes: a boss of our own, and hiding the real one
---------------------------------------------------------------------------
-- a boss without a box-mob on this client shows its greybox: hide and show that instead
local function showGreyboxes(on: boolean)
	for _, b in CollectionService:GetTagged("BossBody") do
		if not active[b] then
			for _, d in b:GetDescendants() do
				if d:IsA("BasePart") then
					d.LocalTransparencyModifier = if on then 0 else 1
				end
			end
		end
	end
end

local holdSeq = 0
function BossMob.hold(seconds: number)
	heldUntil = os.clock() + seconds
	holdSeq += 1
	local mine = holdSeq
	showGreyboxes(false)
	task.delay(seconds, function()
		if holdSeq == mine then
			showGreyboxes(true)
		end
	end)
end

function BossMob.release()
	if heldUntil > 0 then
		heldUntil = 0
		holdSeq += 1
		showGreyboxes(true)
	end
end

export type Actor = {
	model: Model,
	rate: number, -- how fast its clips run (slow motion below 1)
	cf: CFrame,
	place: (CFrame) -> (),
	glide: (number, CFrame, string?) -> (), -- seconds, where to, "in" | "out" | "both" | "linear"
	play: (string) -> (),
	once: (string, string?) -> (),
	only: ({ string }?) -> (), -- show just these boxes (nil = all, {} = none)
	angry: (boolean) -> (),
	jolt: () -> (),
	destroy: () -> (),
}

-- A boss that belongs to one cutscene. It moves itself every frame, and goes away on destroy() or
-- after `life` seconds at the latest. Without the box-mob template it is a copy of the greybox (stiff),
-- without that an empty model: every call still works.
function BossMob.actor(species: string, scale: number?, life: number?): Actor
	local k = scale or 1
	local model: Model? = nil
	local mob: any = nil
	if BoxMob.has(species) then
		local ok, a, b = pcall(BoxMob.build, species, k)
		if ok then
			model, mob = a, b
		else
			warn("[BossMob]", a)
		end
	end
	local rels: { [BasePart]: CFrame } = {}
	if not model then
		local m = Instance.new("Model")
		m.Name = species
		for _, b in CollectionService:GetTagged("BossBody") do
			local core = b:IsA("Model") and b.PrimaryPart
			if core and b:GetAttribute("BoxMob") == species then
				for _, d in b:GetChildren() do
					if d:IsA("BasePart") and d ~= core then
						local c = d:Clone()
						c.LocalTransparencyModifier = 0
						c.Parent = m
						rels[c] = core.CFrame:ToObjectSpace(d.CFrame)
					end
				end
				break
			end
		end
		model = m
	end
	local body = model :: Model
	body.Name = "BossActor"
	local cracks = body:FindFirstChild("Cracks") :: BasePart?
	local lure = body:FindFirstChild("Lure") :: BasePart?
	if lure and mob then
		local l = Instance.new("PointLight")
		l.Color = Color3.fromRGB(150, 255, 240)
		l.Range = 24
		l.Brightness = 3
		l.Parent = lure
	end

	local self = { model = body, rate = 1, cf = CFrame.identity } :: any
	local from, to, t, dur, ease = CFrame.identity, CFrame.identity, 1, 0, "both"
	local jolt = 0
	local angry = false
	local rage: BasePart?, rageAt = nil, CFrame.identity
	local conn: RBXScriptConnection? = nil
	local dead = false

	local function pose(dt: number)
		if dur > 0 then
			t = math.min(1, t + dt / dur)
			local a = t
			if ease == "in" then
				a = t * t
			elseif ease == "out" then
				a = 1 - (1 - t) * (1 - t)
			elseif ease == "both" then
				a = t * t * (3 - 2 * t)
			end
			self.cf = from:Lerp(to, a)
			if t >= 1 then
				dur = 0
				self.cf = to
			end
		end
		local base = self.cf
		if jolt > 0 then
			jolt = math.max(0, jolt - dt * 3)
			base *= CFrame.new(math.sin(jolt * 36) * 0.6 * jolt, 0, 0.8 * jolt)
		end
		if mob then
			mob:step(dt * self.rate, base)
		else
			for p, rel in rels do
				p.CFrame = base * rel
			end
		end
		if rage then
			rage.CFrame = base * rageAt
		end
	end

	function self.place(cf: CFrame)
		dur = 0
		self.cf = cf
		if not dead then
			pose(0)
		end
	end
	function self.glide(seconds: number, cf: CFrame, how: string?)
		from, to, t, dur, ease = self.cf, cf, 0, math.max(seconds, 0.01), how or "both"
	end
	function self.play(name: string)
		if mob and not dead then
			mob:play(name)
		end
	end
	function self.once(name: string, loop: string?)
		if mob and not dead then
			mob:playOnce(name, loop or "Idle")
		end
	end
	function self.only(names: { string }?)
		if dead then
			return
		end
		for _, d in body:GetDescendants() do
			if d:IsA("BasePart") and d.Name ~= "RageFx" then
				local on = names == nil or table.find(names, d.Name) ~= nil
				if d == cracks and mob then
					on = on and angry
				end
				d.LocalTransparencyModifier = if on then 0 else 1
			end
		end
	end
	function self.angry(on: boolean)
		if dead then
			return
		end
		angry = on
		if cracks and mob then
			cracks.LocalTransparencyModifier = if on then 0 else 1
		end
		if on and not rage then
			rage, rageAt = rageFx(species, k, body)
			pose(0)
		elseif rage and not on then
			rage:Destroy()
			rage = nil
		end
	end
	function self.jolt()
		if not Impact.calm() then
			jolt = 1
		end
	end
	function self.destroy()
		if dead then
			return
		end
		dead = true
		if conn then
			conn:Disconnect()
		end
		body:Destroy()
	end

	self.only(nil) -- (hides the phase-2 cracks)
	body.Parent = workspace
	pose(0)
	conn = RunService.RenderStepped:Connect(function(dt)
		if body.Parent then
			pose(dt)
		else
			self.destroy() -- someone cleared the folder it was in
		end
	end)
	task.delay(life or 14, self.destroy)
	return self
end

---------------------------------------------------------------------------
-- the dark trench
---------------------------------------------------------------------------
local darkFx = Instance.new("ColorCorrectionEffect")
darkFx.Name = "BossDark"
darkFx.Enabled = false
darkFx.Parent = Lighting
local saved: { [string]: any }? = nil -- the Lighting values we change, put back after the fight
local level = 0
local GLOW = Color3.fromRGB(150, 255, 240)

local function setDark(want: number)
	if want == level then
		return
	end
	level = want
	local info = TweenInfo.new(1.2)
	if want > 0 then
		if not saved then
			saved = { ClockTime = Lighting.ClockTime, Ambient = Lighting.Ambient, OutdoorAmbient = Lighting.OutdoorAmbient, EnvironmentDiffuseScale = Lighting.EnvironmentDiffuseScale }
		end
		darkFx.Enabled = true
		local deep = want >= 2
		TweenService:Create(Lighting, info, {
			ClockTime = 0,
			Ambient = if deep then Color3.fromRGB(52, 54, 86) else Color3.fromRGB(112, 118, 158),
			OutdoorAmbient = if deep then Color3.fromRGB(60, 62, 98) else Color3.fromRGB(132, 138, 180),
			EnvironmentDiffuseScale = if deep then 0.2 else 0.6,
		}):Play()
		TweenService:Create(darkFx, info, { Brightness = if deep then -0.08 else -0.01, Contrast = 0.06, TintColor = if deep then Color3.fromRGB(180, 195, 255) else Color3.fromRGB(205, 215, 255) }):Play()
	else
		if saved then
			TweenService:Create(Lighting, info, saved):Play()
			saved = nil
		end
		local t = TweenService:Create(darkFx, info, { Brightness = 0, Contrast = 0, TintColor = Color3.new(1, 1, 1) })
		t:Play()
		t.Completed:Once(function()
			if level == 0 then
				darkFx.Enabled = false
			end
		end)
	end
end

local rainPart = Instance.new("Part")
rainPart.Name = "BossRain"
rainPart.Anchored = true
rainPart.CanCollide = false
rainPart.CanQuery = false
rainPart.CanTouch = false
rainPart.Transparency = 1
rainPart.Size = Vector3.new(90, 1, 90)
rainPart.Parent = workspace
local rain = Instance.new("ParticleEmitter")
rain.Enabled = false
rain.Rate = 500
rain.Lifetime = NumberRange.new(0.9, 1.1)
rain.Speed = NumberRange.new(55, 65)
rain.EmissionDirection = Enum.NormalId.Bottom
rain.SpreadAngle = Vector2.new(4, 4)
rain.Orientation = Enum.ParticleOrientation.FacingCameraWorldUp
rain.Size = NumberSequence.new(0.12)
rain.Squash = NumberSequence.new(3)
rain.Color = ColorSequence.new(Color3.fromRGB(190, 210, 240))
rain.Transparency = NumberSequence.new(0.45)
rain.Parent = rainPart

local function glowOf(char: Model, on: boolean)
	local hrp = char:FindFirstChild("HumanoidRootPart")
	if not hrp then
		return
	end
	local l = hrp:FindFirstChild("BossGlow") :: PointLight?
	if not l and on then
		l = Instance.new("PointLight")
		l.Name = "BossGlow"
		l.Color = GLOW
		l.Range = 14
		l.Brightness = 1.6
		l.Parent = hrp
	end
	if l then
		l.Enabled = on
	end
end

task.spawn(function()
	while true do
		task.wait(0.25)
		local want, darkBody = 0, nil
		local myRoot = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if player:GetAttribute("InMiniGame") and myRoot then
			for _, b in CollectionService:GetTagged("BossBody") do
				local d = b:GetAttribute("Dark")
				local core = b:IsA("Model") and b.PrimaryPart
				if type(d) == "number" and core and (core.Position - myRoot.Position).Magnitude < 250 then
					want, darkBody = d, b
				end
			end
		end
		setDark(want)
		-- the Tidewyrm's storm: rain round the camera
		local storm = darkBody ~= nil and darkBody:GetAttribute("Storm") == true
		rain.Enabled = storm
		local cam = workspace.CurrentCamera
		if storm and cam then
			rainPart.CFrame = CFrame.new(cam.CFrame.Position + Vector3.new(0, 25, 0))
		end
		-- glows: everyone near the fight in phase 1; only near a jelly in phase 2
		local jellies = CollectionService:GetTagged("LanternJelly")
		for _, p in Players:GetPlayers() do
			local char = p.Character
			local hrp = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
			if char and hrp then
				local on = false
				if darkBody then
					if want < 2 then
						on = true
					else
						for _, j in jellies do
							if j:IsA("BasePart") and j.Transparency < 1 and (j.Position - hrp.Position).Magnitude < 14 then
								on = true
								break
							end
						end
					end
				end
				glowOf(char, on)
			end
		end
	end
end)

return BossMob
