-- Draws every guardian mob locally and animates it from the server's GuardianRoot parts:
--   Sleep  - lying by its nest, slow breathing bob, eyes shut, pixel "Z z Z" and bubbles drifting up
--   Alert  - startled awake: eyes pop open (with a blink), a big red "!" pops up, jumps and shakes
--   Chase  - swims after the thief with a fast tail wiggle and glowing red eyes
--   Return - swims calmly back home, then falls asleep again
-- Species with a Blender box-mob (client/BoxMob.luau, e.g. the turtles) play Blender clips instead:
-- Sleep -> "Sleep", Alert -> "Wake" then "Idle", Chase -> "Chase", Return -> "Swim", and "Attack"
-- when the server bumps the guardian's "Attacks" counter (it caught someone). Others use the voxel sprite.
-- Box-mob eyes are baked into their pixel textures, so they get thin eyelid blocks (LIDS) laid over
-- the eye pixels: skin-coloured with a dark line when shut, neon red with a slit pupil and a brow while chasing, hidden when open.
-- When a guardian catches YOU, client/MobAttack borrows its model for a second with Guardians.hold.
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local FishBuilder = require(Shared.FishBuilder)
local Mobs = require(Shared.Mobs)
local Config = require(Shared.Config)
local Animator = require(script.Parent.Animator)
local BoxMob = require(script.Parent.BoxMob)

local Guardians = {}

local folder = Instance.new("Folder")
folder.Name = "LocalGuardians"
folder.Parent = workspace

local rgb = Color3.fromRGB
local FX_RANGE = 140 -- zzz and bubbles only animate this close to the camera
local GLOW = rgb(255, 40, 40)
local PUPIL = rgb(28, 6, 12) -- the slit in a chasing guardian's red eye

-- sleep dug into the sand on purpose: not lifted onto it
local BURIED: { [string]: boolean } = { ["Stargazer Fish"] = true }

-- Where each box-mob's eyes are painted, read from its Blender script's paint() (3 pixels a stud).
-- z = from..to as fractions of the box's depth counted from the front (-Z), y = from..to as fractions
-- of its height counted from the top; both eyes sit on the box's left and right faces.
-- skin = the head colour around the eye (the lid), from the script's palette.
type LidSpec = { box: string, z: { number }, y: { number }, skin: Color3 }
local LIDS: { [string]: LidSpec } = {
	-- make_turtle.py: Head side face 8 x 6 px, eye columns 1-2 from the front, rows 1-2
	["Giant Sea Turtle"] = { box = "Head", z = { 1 / 8, 3 / 8 }, y = { 1 / 6, 3 / 6 }, skin = rgb(160, 180, 110) },
	["Astro Turtle"] = { box = "Head", z = { 1 / 8, 3 / 8 }, y = { 1 / 6, 3 / 6 }, skin = rgb(200, 180, 255) },
	-- make_sharks.py: Head side face 11 x 8 px, eye columns 3-4 (Megalodon 3-5), rows 2-3
	["Great White Shark"] = { box = "Head", z = { 3 / 11, 5 / 11 }, y = { 2 / 8, 4 / 8 }, skin = rgb(78, 96, 118) },
	["Megalodon"] = { box = "Head", z = { 3 / 11, 6 / 11 }, y = { 2 / 8, 4 / 8 }, skin = rgb(52, 60, 74) },
	-- make_nessie.py: Head side face 13 x 7 px, eye columns 1-3, rows 1-2
	["Loch Ness Monster"] = { box = "Head", z = { 1 / 13, 4 / 13 }, y = { 1 / 7, 3 / 7 }, skin = rgb(60, 125, 105) },
	-- make_crabs.py: the eyes are the Eyes stalk bar's end faces, 2 x 3 px, eye = the top two rows
	["Coconut Crab"] = { box = "Eyes", z = { 0, 1 }, y = { 0, 2 / 3 }, skin = rgb(120, 75, 165) },
	["Nebula Crab"] = { box = "Eyes", z = { 0, 1 }, y = { 0, 2 / 3 }, skin = rgb(200, 90, 255) },
	["Japanese Spider Crab"] = { box = "Eyes", z = { 0, 1 }, y = { 0, 2 / 3 }, skin = rgb(230, 110, 50) },
	["Sprinkle Crab"] = { box = "Eyes", z = { 0, 1 }, y = { 0, 2 / 3 }, skin = rgb(255, 160, 220) },
}

type Lid = { lid: BasePart, line: BasePart, pupil: BasePart, skin: Color3, box: BasePart, offLid: CFrame, offLine: CFrame, offPupil: CFrame, offBrow: CFrame? }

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
	bubbles: { Frame },
	alert: BillboardGui,
	bang: TextLabel,
	mob: any?, -- box-mob clip player, when this species has one
	head: BasePart?, -- the box the eyelids ride on
	lids: { Lid }?,
	lidParts: { BasePart },
	lidCfs: { CFrame },
	eyeMode: string,
	attacks: number,
	puff: ParticleEmitter,
	trail: ParticleEmitter,
	lean: number, -- roll into turns and speed while moving (smoothed)
	pace: number,
	owed: number, -- asleep: time since it was last posed, frames left to skip, and its size for the on-screen test
	skip: number,
	reach: number,
	parked: CFrame?, -- the root pose a far, sleeping model was last snapped to
	size: Vector3,
	held: boolean, -- borrowed by client/MobAttack: the loop below leaves it alone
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

local function flatPart(name: string, size: Vector3, color: Color3, parent: Instance): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.Color = color
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Parent = parent
	return p
end

-- Eyelids for the MobKit models, which list every eye as a rectangle on any face of any box.
local function buildKitLids(model: Model, eyes: { any }, k: number): (BasePart?, { Lid }?)
	local head: BasePart? = nil
	local lids = {}
	-- an eye that wraps round the front corner of a box is listed twice: on the side and on the front
	local function twin(e: any): any
		local side = e.face == "left" or e.face == "right"
		if side or e.face == "front" then
			for _, o in eyes do
				local other = if side then o.face == "front" else o.face == "left" or o.face == "right"
				if other and o.box == e.box and o.at[1] * e.at[1] > 0 then
					return o
				end
			end
		end
		return nil
	end
	for _, e in eyes do
		local box = model:FindFirstChild(e.box)
		if not (box and box:IsA("BasePart")) then
			continue
		end
		head = head or box
		local at = Vector3.new(e.at[1], e.at[2], e.at[3]) * k
		local size = Vector3.new(e.size[1], e.size[2], e.size[3]) * k
		local out = if e.face == "left"
			then -Vector3.xAxis
			elseif e.face == "right" then Vector3.xAxis
			elseif e.face == "top" then Vector3.yAxis
			elseif e.face == "bottom" then -Vector3.yAxis
			elseif e.face == "back" then Vector3.zAxis
			else -Vector3.zAxis
		local thin = Vector3.new(math.abs(out.X), math.abs(out.Y), math.abs(out.Z))
		local skin = rgb(e.skin[1], e.skin[2], e.skin[3])
		local lid = flatPart("Eyelid", size * 1.06 + thin * 0.09, skin, model)
		-- the closed-eye line runs across the eye, a little below its middle (across the front edge on top faces)
		local down = if thin.Y > 0.5 then Vector3.zAxis else Vector3.yAxis
		local tall = math.max(0.09, size:Dot(down) * 0.24)
		local line = flatPart("EyelidLine", size * (Vector3.one - down) * 1.16 + down * tall + thin * 0.13, skin:Lerp(Color3.new(0, 0, 0), 0.72), model)
		local lower = if thin.Y > 0.5 then Vector3.zero else -Vector3.yAxis * size.Y * 0.16
		-- chasing: a dark slit looking ahead, and (not on top faces) the line becomes a brow slanting to the nose
		local across, ahead = Vector3.new(0, 0, 1), -Vector3.zAxis
		if thin.X < 0.5 then
			across, ahead = Vector3.xAxis, Vector3.new(-math.sign(at.X), 0, 0)
		end
		local pupil = flatPart("EyelidPupil", down * size:Dot(down) * 0.8 + across * size:Dot(across) * 0.3 + thin * 0.13, PUPIL, model)
		local tilt = if thin.X > 0.5 then CFrame.Angles(-0.3, 0, 0) else CFrame.Angles(0, 0, 0.3 * math.sign(at.X))
		local up, slit = size.Y * 0.5, ahead * size:Dot(across) * 0.12
		local other = twin(e)
		if other then
			-- both halves share one slit at the corner, and the side brow carries on level from the front one
			slit = (if thin.X > 0.5 then ahead else -ahead) * (size:Dot(across) * 0.35 + 0.115)
			if thin.X > 0.5 then
				tilt = CFrame.identity
				up += other.size[1] * k * 0.58 * math.sin(0.3)
			end
		end
		local brow = if thin.Y > 0.5 then nil else CFrame.new(at + out * 0.07 + Vector3.yAxis * up) * tilt
		-- the model still sits at rest at the origin here
		table.insert(lids, {
			lid = lid,
			line = line,
			pupil = pupil,
			skin = skin,
			box = box,
			offPupil = box.CFrame:ToObjectSpace(CFrame.new(at + out * 0.05 + slit)),
			offBrow = if brow then box.CFrame:ToObjectSpace(brow) else nil,
			offLid = box.CFrame:ToObjectSpace(CFrame.new(at + out * 0.03)),
			offLine = box.CFrame:ToObjectSpace(CFrame.new(at + out * 0.05 + lower)),
		})
	end
	return head, if #lids > 0 then lids else nil
end

-- Two eyelids (a skin block plus a dark closed-eye line) laid over the eye pixels on the head's sides.
local function buildLids(model: Model, spec: LidSpec): (BasePart?, { Lid }?)
	local head = model:FindFirstChild(spec.box)
	if not (head and head:IsA("BasePart")) then
		return nil, nil
	end
	local size = head.Size
	local hz = size.Z * (spec.z[2] - spec.z[1]) * 1.08
	local hy = size.Y * (spec.y[2] - spec.y[1]) * 1.08
	-- the imported head meshes are turned 180 degrees, so find which local Z side faces the front
	-- (-Z of the model, which still sits at rest at the origin here)
	local front = if head.CFrame:VectorToObjectSpace(Vector3.new(0, 0, -1)).Z < 0 then -1 else 1
	local cz = front * (size.Z / 2 - size.Z * (spec.z[1] + spec.z[2]) / 2)
	local cy = size.Y / 2 - size.Y * (spec.y[1] + spec.y[2]) / 2
	local skin = spec.skin:Lerp(Color3.new(0, 0, 0), 0.08)
	local dark = spec.skin:Lerp(Color3.new(0, 0, 0), 0.7)
	local px = hy / 2 -- every eye is two texture pixels tall
	local lids = {}
	for _, sx in { -1, 1 } do
		local lid = flatPart("Eyelid", Vector3.new(0.08, hy, hz), skin, model)
		local line = flatPart("EyelidLine", Vector3.new(0.1, math.max(0.1, px * 0.55), hz * 1.15), dark, model)
		table.insert(lids, {
			lid = lid,
			line = line,
			pupil = flatPart("EyelidPupil", Vector3.new(0.12, hy * 0.8, hz * 0.3), PUPIL, model),
			skin = skin,
			box = head,
			offPupil = CFrame.new(sx * (size.X / 2 + 0.05), cy, cz + front * hz * 0.12),
			offBrow = CFrame.new(sx * (size.X / 2 + 0.07), cy + hy * 0.5, cz) * CFrame.Angles(front * 0.3, 0, 0),
			offLid = CFrame.new(sx * (size.X / 2 + 0.03), cy, cz),
			-- the closed-eye line sits a little below the middle, like a sleepy smile
			offLine = CFrame.new(sx * (size.X / 2 + 0.07), cy - hy * 0.15, cz),
		})
	end
	return head, lids
end

-- "shut" (asleep, mid-blink), "open", or "glow" (chasing)
local function setEyeMode(v: Visual, mode: string)
	if v.eyeMode == mode then
		return
	end
	v.eyeMode = mode
	if v.lids then
		for _, l in v.lids do
			l.lid.Transparency = if mode == "open" then 1 else 0
			l.lid.Material = if mode == "glow" then Enum.Material.Neon else Enum.Material.SmoothPlastic
			l.lid.Color = if mode == "glow" then GLOW else l.skin
			l.line.Transparency = if mode == "shut" or (mode == "glow" and l.offBrow) then 0 else 1
			l.pupil.Transparency = if mode == "glow" then 0 else 1
		end
		return
	end
	local closed = mode == "shut"
	local angry = mode == "glow"
	for _, e in v.eyes do
		e.part.Color = if closed then v.body:Lerp(Color3.new(0, 0, 0), 0.25) else e.color
	end
	for _, p in v.pupils do
		p.part.Transparency = if closed then 1 else 0
		p.part.Color = if angry then GLOW else p.color
		p.part.Material = if angry then Enum.Material.Neon else Enum.Material.SmoothPlastic
	end
end

-- What the eyes do right now: shut asleep; on waking a beat shut, open, a quick blink, open; red in a chase.
local function eyeModeFor(state: string, age: number): string
	if state == "Sleep" then
		return "shut"
	elseif state == "Alert" then
		if age < 0.15 or (age > 0.4 and age < 0.5) then
			return "shut"
		end
		return "open"
	elseif state == "Chase" then
		return "glow"
	end
	return "open"
end

local function placeLids(v: Visual)
	local lids = v.lids
	if not lids or v.eyeMode == "open" then
		return
	end
	local glow = v.eyeMode == "glow"
	local n = 0
	for _, l in lids do
		local hcf = l.box.CFrame
		n += 1
		v.lidParts[n] = l.lid
		v.lidCfs[n] = hcf * l.offLid
		n += 1
		v.lidParts[n] = l.line
		v.lidCfs[n] = hcf * (if glow and l.offBrow then l.offBrow else l.offLine)
		n += 1
		v.lidParts[n] = l.pupil
		v.lidCfs[n] = hcf * l.offPupil
	end
	workspace:BulkMoveTo(v.lidParts, v.lidCfs, Enum.BulkMoveMode.FireCFrameChanged)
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
	local head, lids = nil, nil
	local kit = if mob then BoxMob.kit(species) else nil
	if mob and kit then
		head, lids = buildKitLids(model, kit.eyes or {}, mob.scale)
	elseif mob and LIDS[species] then
		head, lids = buildLids(model, LIDS[species])
	end

	-- sleep effects: pixel-font Zs and a couple of bubbles drifting up off the head
	local zzz = Instance.new("BillboardGui")
	zzz.Name = "Zzz"
	zzz.Size = UDim2.fromScale(5, 6)
	zzz.MaxDistance = FX_RANGE
	zzz.LightInfluence = 0
	local zs = {}
	for k = 1, 3 do
		local z = label(zzz, if k == 2 then "z" else "Z", rgb(210, 235, 255))
		z.Font = Enum.Font.Arcade
		z.AnchorPoint = Vector2.new(0.5, 0.5)
		z.TextStrokeColor3 = rgb(20, 40, 80)
		z.Size = UDim2.fromScale(0.3, 0.3)
		table.insert(zs, z)
	end
	local bubbles = {}
	for _ = 1, 2 do
		local b = Instance.new("Frame")
		b.AnchorPoint = Vector2.new(0.5, 0.5)
		b.BackgroundColor3 = rgb(200, 240, 255)
		b.BackgroundTransparency = 0.6
		b.SizeConstraint = Enum.SizeConstraint.RelativeXX
		local corner = Instance.new("UICorner")
		corner.CornerRadius = UDim.new(0.5, 0)
		corner.Parent = b
		local stroke = Instance.new("UIStroke")
		stroke.Color = rgb(240, 252, 255)
		stroke.Thickness = 1.5
		stroke.Parent = b
		b.Parent = zzz
		table.insert(bubbles, b)
	end
	if head then
		-- ride on the head, so the Zs come off the sleeping face rather than the middle of the body
		zzz.StudsOffsetWorldSpace = Vector3.new(0, head.Size.Y / 2 + 2.8, 0)
		zzz.Parent = head
	else
		zzz.StudsOffsetWorldSpace = Vector3.new(0, size.Y / 2 + 2.5, 0)
		zzz.Parent = root
	end

	local alert = Instance.new("BillboardGui")
	alert.Name = "Alert"
	alert.Size = UDim2.fromScale(4, 5)
	alert.StudsOffsetWorldSpace = Vector3.new(0, size.Y / 2 + 3, 0)
	alert.MaxDistance = 300
	alert.LightInfluence = 0
	alert.AlwaysOnTop = true
	alert.Enabled = false
	local bang = label(alert, "!", rgb(255, 60, 60))
	bang.Font = Enum.Font.Arcade
	bang.AnchorPoint = Vector2.new(0.5, 1)
	bang.Position = UDim2.fromScale(0.5, 1)
	bang.Size = UDim2.fromScale(1, 1)
	bang.TextStrokeColor3 = rgb(60, 0, 0)
	if head then
		-- over the face that just woke up (a box-mob's bounding box can be far taller, e.g. Loch Ness)
		alert.StudsOffsetWorldSpace = Vector3.new(0, head.Size.Y / 2 + 3.5, 0)
		alert.Parent = head
	else
		alert.Parent = root
	end

	-- how far below the server part the model's pivot hangs. A box-mob's pivot is under its belly,
	-- and the server put the part this high above the nest floor (its "Half", measured from the
	-- voxel sprite), so hang the box-mob from that, not from its own (usually taller) bounding box:
	-- that sank big ones into the sand (Megalodon 5 studs, Loch Ness 4, turtles 2). Then lift it by
	-- however far its Sleep pose dips below the belly, so flippers and legs don't poke through.
	local half = size.Y / 2
	if mob then
		half = part:GetAttribute("Half") or half
		mob:play("Sleep")
		local low = 0
		-- a second at a time: the first step finishes the blend out of Idle, the rest cover a whole breath
		for _ = 1, 4 do
			mob:step(1, CFrame.identity)
			for _, d in model:GetChildren() do
				if d:IsA("BasePart") and d ~= root and not d.Name:find("^Eyelid") then
					local c, h = d.CFrame, d.Size / 2
					for _, sx in { -1, 1 } do
						for _, sy in { -1, 1 } do
							for _, sz in { -1, 1 } do
								low = math.min(low, c:PointToWorldSpace(Vector3.new(sx * h.X, sy * h.Y, sz * h.Z)).Y)
							end
						end
					end
				end
			end
		end
		-- not all the way: with fin tips and jaw a touch into the sand it lies on it instead of hovering
		if not BURIED[species] then
			half += low * 0.6
		end
		half += 0.25
	end

	-- deep zones (5th area of a world and down) are dark: a soft light hangs over the guardian so
	-- you can see it sleeping by its nest. Rides the root, so it follows the mob when it chases.
	local biome = Config.Biomes[part:GetAttribute("Biome") or 0]
	if biome and (biome.indexInWorld or 0) >= 5 and root then
		local at = Instance.new("Attachment")
		at.Name = "DeepGlow"
		local light = Instance.new("PointLight")
		light.Color = rgb(170, 220, 255)
		light.Brightness = 0.8 -- stronger bleaches the pale ones (squid, isopod) to white
		light.Range = math.clamp(math.max(size.X, size.Z) + 12, 16, 40)
		light.Shadows = false
		light.Parent = at
		at.Parent = root
		at.WorldPosition = root.Position + Vector3.new(0, size.Y / 2 + 4, 0)
	end

	-- waking kicks up the sand; a chase leaves a trail of bubbles
	local puffAt = Instance.new("Attachment")
	puffAt.Name = "SandPuff"
	puffAt.Position = Vector3.new(0, if mob then 0.4 else -size.Y / 2 + 0.4, 0)
	puffAt.Parent = root
	local wide = math.clamp(math.max(size.X, size.Z), 6, 26)
	local puff = Instance.new("ParticleEmitter")
	puff.Texture = "rbxasset://textures/particles/smoke_main.dds"
	puff.Color = ColorSequence.new(rgb(236, 218, 176))
	puff.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, wide * 0.08), NumberSequenceKeypoint.new(1, wide * 0.32) })
	puff.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 1) })
	puff.Lifetime = NumberRange.new(0.7, 1.3)
	puff.Speed = NumberRange.new(wide * 0.5, wide * 1.0)
	puff.SpreadAngle = Vector2.new(80, 80)
	puff.Drag = 3
	puff.Rotation = NumberRange.new(0, 360)
	puff.RotSpeed = NumberRange.new(-60, 60)
	puff.LightInfluence = 1
	puff.Enabled = false
	puff.Parent = puffAt
	local trailAt = Instance.new("Attachment")
	trailAt.Name = "BubbleTrail"
	trailAt.Position = Vector3.new(0, if mob then size.Y * 0.4 else 0, size.Z * 0.35)
	trailAt.Parent = root
	local trail = Instance.new("ParticleEmitter")
	trail.Texture = "rbxasset://textures/whiteCircle.png"
	trail.Color = ColorSequence.new(rgb(214, 246, 255))
	trail.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(0.7, 0.6), NumberSequenceKeypoint.new(1, 0) })
	trail.Transparency = NumberSequence.new(0.45, 0.85)
	trail.Lifetime = NumberRange.new(0.6, 1.2)
	trail.Rate = 26
	trail.Speed = NumberRange.new(1, 4)
	trail.SpreadAngle = Vector2.new(60, 60)
	trail.Acceleration = Vector3.new(0, 6, 0)
	trail.Enabled = false
	trail.Parent = trailAt

	model.Parent = folder
	if mob then
		mob:step(0, part.CFrame * CFrame.new(0, -half, 0))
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
		half = half,
		eyes = eyes,
		pupils = pupils,
		body = if spec then spec.c1 else Color3.new(0.5, 0.5, 0.5),
		zzz = zzz,
		zs = zs,
		bubbles = bubbles,
		alert = alert,
		bang = bang,
		mob = mob,
		head = head,
		lids = lids,
		lidParts = {},
		lidCfs = {},
		eyeMode = "",
		attacks = part:GetAttribute("Attacks") or 0,
		puff = puff,
		trail = trail,
		lean = 0,
		pace = 0,
		owed = 0,
		skip = 0,
		reach = size.Magnitude / 2 + 6,
		size = size,
		held = false,
	}
	visuals[part] = v
	setEyeMode(v, "shut")
	placeLids(v)
end

---------------------------------------------------------------------------
-- Borrowing a guardian's model (client/MobAttack): the borrower poses it every frame, then gives it back
---------------------------------------------------------------------------
export type Hold = {
	model: Model,
	mob: any?, -- the clip player (nil for a voxel sprite)
	half: number, -- how high the middle is above the belly
	size: Vector3,
	start: CFrame, -- the belly's pose when it was borrowed (all poses here are the belly's)
	alive: () -> boolean,
	step: (CFrame, number) -> (), -- pose it, and move its clips on by so many seconds
	home: () -> CFrame, -- where the server has it now
	release: () -> (),
}

local function borrow(part: BasePart, v: Visual, copy: boolean): Hold
	local mob = v.mob
	v.held = true
	v.zzz.Enabled = false
	v.alert.Enabled = false
	v.trail.Enabled = false
	setEyeMode(v, "glow")
	local down = CFrame.new(0, -v.half, 0)
	return {
		model = v.model,
		mob = mob,
		half = v.half,
		size = v.size,
		start = v.cf * down,
		alive = function(): boolean
			return visuals[part] == v and v.model.Parent ~= nil
		end,
		step = function(cf: CFrame, dt: number)
			if visuals[part] ~= v then
				return
			end
			v.cf = cf * CFrame.new(0, v.half, 0)
			if mob then
				mob:step(dt, cf)
				placeLids(v)
			else
				v.model:PivotTo(v.cf)
			end
		end,
		home = function(): CFrame
			return part.CFrame * down
		end,
		release = function()
			if copy then
				destroyVisual(part)
				part:Destroy()
			elseif v.held then
				-- the loop picks it up again from here and glides it back to where the server has it
				v.held = false
				v.state = ""
				v.attacks = part:GetAttribute("Attacks") or 0
				v.parked = nil
			end
		end,
	}
end

-- nil when its model is not here (not streamed in, or already borrowed)
function Guardians.hold(part: BasePart): Hold?
	local v = visuals[part]
	if not v or v.held or not v.model.Parent then
		return nil
	end
	return borrow(part, v, false)
end

-- A passing copy of any species, only on this screen and gone on release (to try out attacks in Studio).
function Guardians.copy(species: string, cf: CFrame): Hold?
	local part = Instance.new("Part")
	part.Anchored = true
	part.CFrame = cf
	part:SetAttribute("Species", species)
	build(part)
	local v = visuals[part]
	if not v then
		part:Destroy()
		return nil
	end
	return borrow(part, v, true)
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

-- drifting pixel Zs (growing as they rise and fade) and a pair of slow bubbles
local function animateZzz(v: Visual, t: number)
	for k, z in v.zs do
		local cycle = (t * 0.4 + k / 3 + v.phase) % 1
		local sway = math.sin(cycle * 7 + k) * 0.06
		z.Position = UDim2.fromScale(0.35 + cycle * 0.4 + sway, 0.85 - cycle * 0.75)
		local s = 0.14 + cycle * 0.22
		z.Size = UDim2.fromScale(s, s)
		z.Rotation = math.sin(cycle * 5 + k) * 12
		local fade = if cycle < 0.12 then 1 - cycle / 0.12 else (cycle - 0.12) ^ 2
		z.TextTransparency = fade
		z.TextStrokeTransparency = fade
	end
	for k, b in v.bubbles do
		local cycle = (t * 0.28 + k * 0.5 + v.phase * 0.7) % 1
		b.Position = UDim2.fromScale(0.2 + math.sin(cycle * 9 + k) * 0.05, 0.95 - cycle * 0.8)
		local s = 0.05 + cycle * 0.05
		b.Size = UDim2.fromScale(s, s)
		local fade = if cycle > 0.8 then (cycle - 0.8) / 0.2 else 0
		b.BackgroundTransparency = 0.6 + fade * 0.4
		local stroke = b:FindFirstChildOfClass("UIStroke")
		if stroke then
			stroke.Transparency = fade
		end
	end
end

RunService.RenderStepped:Connect(function(dt)
	local t = os.clock()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	Animator.look()
	for part, v in visuals do
		if v.held or not part.Parent or not v.model.Parent then
			continue
		end
		local state = part:GetAttribute("State") or "Sleep"
		if state ~= v.state then
			v.state = state
			v.since = t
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
				elseif v.mob:current() == "Attack" then
					v.mob:queue("Swim") -- a bite in progress finishes first
				else
					v.mob:play("Swim")
				end
			end
			v.trail.Enabled = state == "Chase"
			if state == "Alert" and (part.Position - camPos).Magnitude < FX_RANGE then
				v.puff:Emit(18)
			end
		end
		local age = t - v.since
		setEyeMode(v, eyeModeFor(state, age))
		local attacks = part:GetAttribute("Attacks") or 0
		if attacks ~= v.attacks then
			v.attacks = attacks
			if v.mob then
				v.mob:playOnce("Attack", if state == "Chase" then "Chase" else nil)
			end
		end
		local target = part.CFrame
		local dist = (target.Position - camPos).Magnitude
		local far = dist > 260
		if far and state == "Sleep" then
			-- far away and asleep: skip the animation, but first make sure the model is really at its
			-- nest. Without this, a guardian that fell asleep while its model lagged behind (window in
			-- the background, low frame rate) stayed drawn by the dock forever.
			if v.parked ~= target then
				v.parked = target
				v.cf = target
				if v.mob then
					v.mob:step(0.3, target * CFrame.new(0, -v.half, 0)) -- (long enough to finish the blend)
					placeLids(v)
				else
					v.model:PivotTo(target)
				end
			end
			continue
		end
		-- asleep: posed less often from afar, and not at all behind your back
		local step = dt
		if v.mob and state == "Sleep" and age > 1 and v.cf == target then
			v.owed += dt
			v.skip -= 1
			local _, seen = Animator.seen(target.Position, v.reach)
			if not seen or v.skip > 0 then
				continue
			end
			v.skip = if dist > 120 then 3 elseif dist > 60 then 2 else 1
			step = math.min(v.owed, 0.3)
		end
		v.owed = 0
		v.parked = nil
		local offset = CFrame.new()
		if state == "Sleep" then
			v.cf = target
			local breathe = math.sin(t * 1.3 + v.phase)
			offset = CFrame.new(0, breathe * 0.25 - 0.2, 0) * CFrame.Angles(0, 0, breathe * 0.05)
			if dist < FX_RANGE then
				animateZzz(v, t)
			end
		elseif state == "Alert" then
			v.cf = target
			-- startled: leap up, then hover and shake while it wakes up
			local jump = math.max(0, math.sin(math.min(age / 0.45, 1) * math.pi)) * 4
			local shake = if age < 1.4 then (math.random() - 0.5) * 0.5 else 0
			offset = CFrame.new(shake, jump + math.min(age, 0.6) * 2, 0) * CFrame.Angles(0, 0, shake * 0.3)
			-- the "!" pops: shoots up big, settles, then gives a little throb
			local pop = if age < 0.18 then age / 0.18 * 1.35 elseif age < 0.32 then 1.35 - (age - 0.18) / 0.14 * 0.35 else 1 + math.sin(age * 9) * 0.06
			v.bang.Size = UDim2.fromScale(pop, pop)
			v.bang.Rotation = if age < 0.32 then (1 - age / 0.32) * -18 else 0
		else
			local was = v.cf
			v.cf = was:Lerp(target, 1 - math.exp(-12 * dt))
			if v.mob and dt > 0 then
				-- lean into turns like a real swimmer and let the tail beat with the real speed (the
				-- server already points the nose along the path, up and down slopes too)
				local a, b = was.LookVector, v.cf.LookVector
				local turn = math.clamp((a.Z * b.X - a.X * b.Z) / dt, -4, 4) -- + = to the left
				local speed = (v.cf.Position - was.Position).Magnitude / dt
				local ease = 1 - math.exp(-5 * dt)
				v.lean += (turn * 0.16 - v.lean) * ease
				v.pace += (speed - v.pace) * ease
			end
			local wiggleSpeed = if state == "Chase" then 11 else 5
			local wiggle = if state == "Chase" then 0.16 else 0.08
			offset = CFrame.new(0, math.sin(t * 3 + v.phase) * 0.3, 0) * CFrame.Angles(0, math.sin(t * wiggleSpeed) * wiggle, 0)
		end
		if v.mob then
			-- the clips do all the moving; the pivot sits under the belly, the server part at the middle
			if state == "Alert" then
				v.cf = target
			end
			if state == "Chase" or state == "Return" then
				local rate = math.clamp(0.75 + v.pace / (if state == "Chase" then 90 else 45), 0.8, 1.5)
				v.mob:step(dt, v.cf * CFrame.Angles(0, 0, v.lean) * CFrame.new(0, -v.half, 0), rate)
			else
				v.lean, v.pace = 0, 0
				v.mob:step(step, v.cf * CFrame.new(0, -v.half, 0))
			end
			placeLids(v)
		else
			v.model:PivotTo(v.cf * offset)
		end
	end
end)

return Guardians
