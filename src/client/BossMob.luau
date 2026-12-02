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
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local BoxMob = require(script.Parent.BoxMob)

local player = Players.LocalPlayer
local CLAW_TIP = Vector3.new(7.0, 0, -10.0) -- Clamjaw: the big claw's tip in the Stuck pose (model space, scale 1; measured in Studio)

-- loops that pin the weak spot in place (Clamjaw's claw, the Matriarch's drooped lure): a hit
-- doesn't play the Hurt flinch over them, and other one-shots wait until they end
local HOLD = { Stuck = true, Stunned = true, Dizzy = true }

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
			if type(name) == "string" and loop ~= "Defeat" then
				if not holding then
					mob:playOnce(name, loop)
				elseif name ~= "Hurt" then
					pending = name -- e.g. phase 2's Rage/Crack while she's stunned: play it after
				end
			end
		end
		if cracks then
			cracks.LocalTransparencyModifier = if body:GetAttribute("Phase") == 2 then 0 else 1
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
		mob:step(dt, base)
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
			Ambient = if deep then Color3.fromRGB(25, 25, 45) else Color3.fromRGB(45, 45, 75),
			OutdoorAmbient = if deep then Color3.fromRGB(30, 30, 55) else Color3.fromRGB(55, 55, 90),
			EnvironmentDiffuseScale = if deep then 0.1 else 0.3,
		}):Play()
		TweenService:Create(darkFx, info, { Brightness = if deep then -0.18 else -0.08, Contrast = 0.15, TintColor = Color3.fromRGB(170, 185, 255) }):Play()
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

return {}
