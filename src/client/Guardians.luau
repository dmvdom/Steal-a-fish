-- Draws every guardian mob locally and animates it from the server's GuardianRoot parts:
--   Sleep  - lying by its nest, slow breathing bob, eyes closed, floating "Z z z"
--   Alert  - startled awake: jumps up, shakes, big red "!"
--   Chase  - swims after the thief with a fast tail wiggle and glowing red eyes
--   Return - swims calmly back home, then falls asleep again
-- Species with a Blender box-mob (client/BoxMob.luau, e.g. the turtles) play Blender clips instead:
-- Sleep -> "Sleep", Alert -> "Wake" then "Idle", Chase -> "Chase", Return -> "Swim", and "Attack"
-- when the server bumps the guardian's "Attacks" counter (it caught someone). Others use the voxel sprite.
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local FishBuilder = require(Shared.FishBuilder)
local Mobs = require(Shared.Mobs)
local Animator = require(script.Parent.Animator)
local BoxMob = require(script.Parent.BoxMob)

local Guardians = {}

local folder = Instance.new("Folder")
folder.Name = "LocalGuardians"
folder.Parent = workspace

type Visual = {
	model: Model,
	species: string,
	state: string,
	since: number,
	cf: CFrame,
	phase: number,
	half: number,
	eyes: { { part: BasePart, color: Color3 } },
	pupils: { { part: BasePart, color: Color3 } },
	body: Color3,
	zzz: BillboardGui,
	zs: { TextLabel },
	alert: BillboardGui,
	mob: any?, -- box-mob clip player, when this species has one
	attacks: number,
	parked: CFrame?, -- the root pose a far, sleeping model was last snapped to
}
local visuals: { [BasePart]: Visual } = {}

local function label(parent: Instance, text: string, color: Color3): TextLabel
	local t = Instance.new("TextLabel")
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.Text = text
	t.TextColor3 = color
	t.TextStrokeTransparency = 0
	t.Parent = parent
	return t
end

local function setEyes(v: Visual, state: string)
	local closed = state == "Sleep"
	local angry = state == "Chase" or state == "Alert"
	for _, e in v.eyes do
		e.part.Color = if closed then v.body:Lerp(Color3.new(0, 0, 0), 0.25) else e.color
	end
	for _, p in v.pupils do
		p.part.Transparency = if closed then 1 else 0
		p.part.Color = if angry then Color3.fromRGB(255, 40, 40) else p.color
		p.part.Material = if angry then Enum.Material.Neon else Enum.Material.SmoothPlastic
	end
end

local function destroyVisual(part: BasePart)
	local v = visuals[part]
	if v then
		v.model:Destroy()
		visuals[part] = nil
	end
end

local function build(part: BasePart)
	destroyVisual(part)
	local species = part:GetAttribute("Species")
	if not species then
		return
	end
	local spec = Mobs.Specs[species]
	local model, mob
	if BoxMob.has(species) then
		local ok, m, player = pcall(BoxMob.build, species, if spec then spec.scale else 1)
		if ok then
			model, mob = m, player
		else
			warn("[Guardians] box-mob failed for", species, m)
		end
	end
	if not model then
		model = FishBuilder.buildSpec(Mobs.spec(species), "Normal")
	end
	model.Name = species
	local _, size = model:GetBoundingBox()
	local root = model.PrimaryPart :: BasePart
	local eyes, pupils = {}, {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			if d.Name == "Eye" then
				table.insert(eyes, { part = d, color = d.Color })
			elseif d.Name == "Pupil" then
				table.insert(pupils, { part = d, color = d.Color })
			end
		end
	end

	local zzz = Instance.new("BillboardGui")
	zzz.Name = "Zzz"
	zzz.Size = UDim2.fromScale(5, 5)
	zzz.StudsOffsetWorldSpace = Vector3.new(0, size.Y / 2 + 2.5, 0)
	zzz.MaxDistance = 140
	zzz.LightInfluence = 0
	local zs = {}
	for k = 1, 3 do
		local z = label(zzz, "Z", Color3.fromRGB(200, 230, 255))
		z.Size = UDim2.fromScale(0.3, 0.3)
		table.insert(zs, z)
	end
	zzz.Parent = root

	local alert = Instance.new("BillboardGui")
	alert.Name = "Alert"
	alert.Size = UDim2.fromScale(4, 5)
	alert.StudsOffsetWorldSpace = Vector3.new(0, size.Y / 2 + 3, 0)
	alert.MaxDistance = 300
	alert.LightInfluence = 0
	alert.AlwaysOnTop = true
	alert.Enabled = false
	label(alert, "!", Color3.fromRGB(255, 60, 60)).Size = UDim2.fromScale(1, 1)
	alert.Parent = root

	model.Parent = folder
	if mob then
		mob:play("Sleep")
		mob:step(0, part.CFrame * CFrame.new(0, -size.Y / 2, 0))
	else
		model:PivotTo(part.CFrame)
		Animator.register(model)
	end
	local v: Visual = {
		model = model,
		species = species,
		state = "",
		since = os.clock(),
		cf = part.CFrame,
		phase = math.random() * 10,
		half = size.Y / 2,
		eyes = eyes,
		pupils = pupils,
		body = if spec then spec.c1 else Color3.new(0.5, 0.5, 0.5),
		zzz = zzz,
		zs = zs,
		alert = alert,
		mob = mob,
		attacks = part:GetAttribute("Attacks") or 0,
	}
	visuals[part] = v
end

local function watch(part: Instance)
	if not part:IsA("BasePart") then
		return
	end
	local p = part :: BasePart
	build(p)
	p:GetAttributeChangedSignal("Species"):Connect(function()
		build(p)
	end)
end

task.spawn(function()
	-- a Persistent model, so it can arrive a few seconds after join (the timeout just silences the warning)
	local guardians = workspace:WaitForChild("Guardians", math.huge)
	guardians.ChildAdded:Connect(watch)
	guardians.ChildRemoved:Connect(function(p)
		destroyVisual(p :: BasePart)
	end)
	for _, p in guardians:GetChildren() do
		watch(p)
	end
end)

RunService.RenderStepped:Connect(function(dt)
	local t = os.clock()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for part, v in visuals do
		if not part.Parent or not v.model.Parent then
			continue
		end
		local state = part:GetAttribute("State") or "Sleep"
		if state ~= v.state then
			v.state = state
			v.since = t
			setEyes(v, state)
			v.zzz.Enabled = state == "Sleep"
			v.alert.Enabled = state == "Alert"
			-- tail beats: lazy while asleep, frantic while chasing
			v.model:SetAttribute("SwimSpeed", if state == "Sleep" then 1.1 elseif state == "Chase" then 7.5 elseif state == "Alert" then 5 else 3.5)
			if v.mob then
				if state == "Sleep" then
					v.mob:play("Sleep")
				elseif state == "Alert" then
					v.mob:playOnce("Wake", "Idle")
				elseif state == "Chase" then
					v.mob:play("Chase")
				else
					v.mob:play("Swim")
				end
			end
		end
		local attacks = part:GetAttribute("Attacks") or 0
		if attacks ~= v.attacks then
			v.attacks = attacks
			if v.mob then
				v.mob:playOnce("Attack", if state == "Chase" then "Chase" else nil)
			end
		end
		local target = part.CFrame
		local far = (target.Position - camPos).Magnitude > 260
		if far and state == "Sleep" then
			-- far away and asleep: skip the animation, but first make sure the model is really at its
			-- nest. Without this, a guardian that fell asleep while its model lagged behind (window in
			-- the background, low frame rate) stayed drawn by the dock forever.
			if v.parked ~= target then
				v.parked = target
				v.cf = target
				if v.mob then
					v.mob:step(0, target * CFrame.new(0, -v.half, 0))
				else
					v.model:PivotTo(target)
				end
			end
			continue
		end
		v.parked = nil
		local age = t - v.since
		local offset = CFrame.new()
		if state == "Sleep" then
			v.cf = target
			local breathe = math.sin(t * 1.3 + v.phase)
			offset = CFrame.new(0, breathe * 0.25 - 0.2, 0) * CFrame.Angles(0, 0, breathe * 0.05)
			if not far then
				for k, z in v.zs do
					local cycle = (t * 0.45 + k / 3 + v.phase) % 1
					z.Position = UDim2.fromScale(0.25 + cycle * 0.45 + math.sin(cycle * 6) * 0.05, 0.75 - cycle * 0.75)
					z.Size = UDim2.fromScale(0.2 + cycle * 0.25, 0.2 + cycle * 0.25)
					z.TextTransparency = cycle ^ 2
					z.TextStrokeTransparency = cycle ^ 2
				end
			end
		elseif state == "Alert" then
			v.cf = target
			-- startled: leap up, then hover and shake while it wakes up
			local jump = math.max(0, math.sin(math.min(age / 0.45, 1) * math.pi)) * 4
			local shake = if age < 1.4 then (math.random() - 0.5) * 0.5 else 0
			offset = CFrame.new(shake, jump + math.min(age, 0.6) * 2, 0) * CFrame.Angles(0, 0, shake * 0.3)
		else
			v.cf = v.cf:Lerp(target, math.min(1, dt * 12))
			local wiggleSpeed = if state == "Chase" then 11 else 5
			local wiggle = if state == "Chase" then 0.16 else 0.08
			offset = CFrame.new(0, math.sin(t * 3 + v.phase) * 0.3, 0) * CFrame.Angles(0, math.sin(t * wiggleSpeed) * wiggle, 0)
		end
		if v.mob then
			-- the clips do all the moving; the pivot sits under the belly, the server part at the middle
			if state == "Alert" then
				v.cf = target
			end
			v.mob:step(dt, v.cf * CFrame.new(0, -v.half, 0))
		else
			v.model:PivotTo(v.cf * offset)
		end
	end
end)

return Guardians
