-- Builds pixelated (voxel) fish models from the sprites in FishSprites.
-- Every model faces -Z, has an invisible PrimaryPart "Root" at its centre,
-- and all other parts are welded to Root (unanchored, massless, no collision).
local Config = require(script.Parent.Config)
local FishSkins = require(script.Parent.FishSkins)
local FishLook = require(script.Parent.FishLook)
local Voxel = require(script.Parent.Voxel)
local Sprites = require(script.Parent.FishSprites)
local MobSprites = require(script.Parent.MobSprites)
local WorldSprites = require(script.Parent.WorldSprites)

local FishBuilder = {}

local VOXEL = 0.32

local FIXED = {
	W = Color3.fromRGB(245, 245, 245),
	K = Color3.fromRGB(25, 25, 30),
	R = Color3.fromRGB(255, 50, 50),
	Y = Color3.fromRGB(255, 215, 40),
	E = Color3.fromRGB(255, 255, 255),
	P = Color3.fromRGB(15, 15, 20),
}

local function shade(c: Color3, amount: number): Color3
	if amount < 0 then
		return c:Lerp(Color3.new(0, 0, 0), -amount)
	end
	return c:Lerp(Color3.new(1, 1, 1), amount)
end

---------------------------------------------------------------------------
-- Mutations (visual only)
---------------------------------------------------------------------------
local function sparkles(root: BasePart, color: Color3, rate: number)
	local p = Instance.new("ParticleEmitter")
	p.Name = "MutationSparkles"
	p.Color = ColorSequence.new(color)
	p.LightEmission = 1
	p.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 0) })
	p.Lifetime = NumberRange.new(0.6, 1.2)
	p.Rate = rate
	p.Speed = NumberRange.new(1, 2.5)
	p.SpreadAngle = Vector2.new(180, 180)
	p.Parent = root
end

local function bodyParts(model: Model)
	local out = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Name ~= "Root" and d.Name ~= "Eye" and d.Name ~= "Pupil" and d.Name ~= "Mark" then
			table.insert(out, d)
		end
	end
	return out
end

-- Rarity aura (world only; viewports skip lights/particles): Rare+ glow softly in the rarity
-- colour, Epic+ sparkle, Mythic/Secret also trail bubbles. One light + at most two emitters.
local AURA_TIER = { Rare = 1, Epic = 2, Legendary = 3, Mythic = 4, Secret = 5 }
local AURA_COLOR = {
	Rare = Color3.fromRGB(60, 160, 255),
	Epic = Color3.fromRGB(180, 90, 255),
	Legendary = Color3.fromRGB(255, 190, 40),
	Mythic = Color3.fromRGB(255, 60, 110),
	Secret = Color3.fromRGB(30, 255, 220),
}
function FishBuilder.applyRarityAura(model: Model, rarity: string?)
	local tier = rarity and AURA_TIER[rarity]
	local root = model.PrimaryPart
	if not tier or not root then
		return
	end
	local color = AURA_COLOR[rarity :: string]
	local light = Instance.new("PointLight")
	light.Name = "RarityGlow"
	light.Color = color
	light.Range = 6 + tier * 2
	light.Brightness = 0.5 + tier * 0.25
	light.Shadows = false
	light.Parent = root
	if tier >= 2 then
		local p = Instance.new("ParticleEmitter")
		p.Name = "RaritySparkles"
		p.Color = ColorSequence.new(color, Color3.new(1, 1, 1))
		p.LightEmission = 1
		p.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.25), NumberSequenceKeypoint.new(0.5, 0.35), NumberSequenceKeypoint.new(1, 0) })
		p.Transparency = NumberSequence.new(0.2, 1)
		p.Lifetime = NumberRange.new(0.8, 1.6)
		p.Rate = 1.5 + tier
		p.Speed = NumberRange.new(0.3, 1)
		p.SpreadAngle = Vector2.new(180, 180)
		p.Parent = root
	end
	if tier >= 4 then
		local b = Instance.new("ParticleEmitter")
		b.Name = "RarityBubbles"
		b.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		b.Color = ColorSequence.new(Color3.fromRGB(220, 250, 255), color)
		b.LightEmission = 0.6
		b.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(1, 0.4) })
		b.Transparency = NumberSequence.new(0.3, 1)
		b.Lifetime = NumberRange.new(1.2, 2)
		b.Rate = 6
		b.Speed = NumberRange.new(0.5, 1.2)
		b.Acceleration = Vector3.new(0, 2, 0)
		b.SpreadAngle = Vector2.new(25, 25)
		b.Parent = root
	end
end

function FishBuilder.applyMutation(model: Model, mutation: string)
	local root = model.PrimaryPart :: BasePart
	model:SetAttribute("Mutation", mutation)
	if mutation == "Normal" then
		return
	elseif mutation == "Shiny" then
		sparkles(root, Color3.fromRGB(200, 255, 255), 8)
	elseif mutation == "Glowing" then
		local light = Instance.new("PointLight")
		light.Color = Color3.fromRGB(120, 255, 140)
		light.Range = 10
		light.Brightness = 2
		light.Parent = root
		for _, p in bodyParts(model) do
			if p.Name == "Fin" then
				if FishSkins.isPixel(p) then
					(p :: MeshPart).TextureContent = Content.none
					p.Color = p.Color:Lerp(Color3.fromRGB(120, 255, 140), 0.45)
				end
				p.Material = Enum.Material.Neon
			end
		end
		sparkles(root, Color3.fromRGB(120, 255, 140), 6)
	elseif mutation == "Golden" then
		local gold = Color3.fromRGB(255, 195, 40)
		for _, p in bodyParts(model) do
			if FishSkins.isPixel(p) then
				FishSkins.apply(p, "Golden")
				p.Reflectance = 0.12
				continue
			end
			p.Color = gold:Lerp(p.Color, 0.2)
			p.Material = Enum.Material.Foil
		end
		sparkles(root, gold, 6)
	elseif mutation == "Diamond" then
		local ice = Color3.fromRGB(150, 235, 255)
		for _, p in bodyParts(model) do
			if FishSkins.isPixel(p) then
				FishSkins.apply(p, "Diamond")
				p.Reflectance = 0.2
				p.Transparency = math.max(p.Transparency, 0.08)
				continue
			end
			p.Color = ice:Lerp(p.Color, 0.15)
			p.Material = Enum.Material.Glass
			p.Transparency = math.max(p.Transparency, 0.15)
			p.Reflectance = 0.3
		end
		sparkles(root, Color3.fromRGB(220, 250, 255), 10)
	elseif mutation == "Rainbow" then
		model:SetAttribute("Rainbow", true) -- clients cycle the hue
		for _, p in bodyParts(model) do
			if FishSkins.isPixel(p) then
				FishSkins.apply(p, "Rainbow")
			end
		end
		sparkles(root, Color3.fromRGB(255, 120, 220), 10)
	elseif mutation == "Cosmic" then
		local purple = Color3.fromRGB(140, 70, 255)
		for _, p in bodyParts(model) do
			if FishSkins.isPixel(p) then
				FishSkins.apply(p, "Cosmic")
				continue
			end
			p.Color = purple:Lerp(p.Color, 0.25)
			p.Material = Enum.Material.ForceField
		end
		local light = Instance.new("PointLight")
		light.Color = purple
		light.Range = 14
		light.Brightness = 3
		light.Parent = root
		sparkles(root, Color3.fromRGB(255, 255, 255), 14)
	end
end

---------------------------------------------------------------------------
-- Public API
---------------------------------------------------------------------------
-- Builds a fish model. `mutation` is optional ("Normal" by default).
-- `extraScale` multiplies the species scale (use it to fit tanks/viewports).
-- `own` = what makes this one fish different from others of its kind (shared/FishLook): its look number, its
-- size ratio and at most how many markings to draw. Without it you get the plain fish of the kind.
export type Own = { look: number?, size: number?, most: number? }
function FishBuilder.build(fishName: string, mutation: string?, extraScale: number?, own: Own?): Model
	return FishBuilder.buildSpec(Config.FishByName[fishName] or Config.Fish[1], mutation, extraScale, own)
end

---------------------------------------------------------------------------
-- Blender mesh models
---------------------------------------------------------------------------
-- Imported models live in ReplicatedStorage.FishModels, one Model per fish name, already
-- facing -Z with Y up. Mesh part names come from Blender:
--   "Tentacle3_2__w50"  -> limb "Tentacle3", segment 2, swim weight 0.50
--   "Eye_L" / "Pupil_R" -> eyes (kept out of mutation recolours, used by guardians)
-- Template attributes: View ("side" | "front" | "top"), BaseSize (longest side in studs at scale 1).
local function meshTemplate(name: string): Model?
	local folder = game:GetService("ReplicatedStorage"):FindFirstChild("FishModels")
	local t = folder and folder:FindFirstChild(name)
	return if t and t:IsA("Model") then t else nil
end

-- Fish swim toward -Z (CFrame.lookAt's forward) and the Animator bends toward +Z (the tail).
-- Some templates were exported nose toward +Z; spot them by their eyes and turn them around.
-- half the size of a piece in the directions of the fish
local function halfOf(rel: CFrame, size: Vector3): Vector3
	local x, y, z = rel.XVector * size.X, rel.YVector * size.Y, rel.ZVector * size.Z
	return (Vector3.new(math.abs(x.X), math.abs(x.Y), math.abs(x.Z)) + Vector3.new(math.abs(y.X), math.abs(y.Y), math.abs(y.Z)) + Vector3.new(math.abs(z.X), math.abs(z.Y), math.abs(z.Z))) / 2
end

local headFlip: { [Model]: boolean } = {}
local function needsFlip(template: Model, tcf: CFrame): boolean
	local cached = headFlip[template]
	if cached ~= nil then
		return cached
	end
	local z, n = 0, 0
	for _, d in template:GetDescendants() do
		if d:IsA("BasePart") and d.Name:match("^Eye") then
			z += tcf:PointToObjectSpace(d.Position).Z
			n += 1
		end
	end
	local flip = (template:GetAttribute("View") or "side") ~= "front" and n > 0 and z / n > 0.05
	headFlip[template] = flip
	return flip
end

local NO_MARKS = { Rainbow = true } -- (its colours run over the whole fish; the markings stay as they are)
local function buildMesh(template: Model, spec, mutation: string?, extraScale: number?, own: Own?): Model
	local model = Instance.new("Model")
	model.Name = spec.name
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(0.5, 0.5, 0.5)
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Anchored = true
	root.Massless = true
	root.CFrame = CFrame.new()
	root.Parent = model
	model.PrimaryPart = root

	local tcf, tsize = template:GetBoundingBox()
	local baseSize = template:GetAttribute("BaseSize") or 7
	local scale = baseSize * (spec.scale or 1) * (extraScale or 1) / math.max(tsize.X, tsize.Y, tsize.Z)
	local pixel = template:GetAttribute("Pixel") == true -- made by assets/voxel: coloured by the shared picture
	local look = if pixel and own and own.look then FishLook.read(own.look, own.size) else nil
	local build = if look then Vector3.new(look.wide, look.tall, 1) else Vector3.one
	local tints = look ~= nil and (mutation == nil or mutation == "Normal" or mutation == "Shiny")
	local hosts: { [string]: BasePart } = {}
	local turn = CFrame.identity
	if pixel then
		-- the nose always points to -z in the template, but Roblox hands out the box in the frame of the parts, which
		-- the upload turned round
		tcf = CFrame.new(tcf.Position)
	elseif needsFlip(template, tcf) then
		turn = CFrame.Angles(0, math.pi, 0)
	end
	for _, src in template:GetDescendants() do
		if not src:IsA("BasePart") then
			continue
		end
		local p = src:Clone()
		p:ClearAllChildren()
		for _, c in src:GetChildren() do
			if c:IsA("SurfaceAppearance") then
				c:Clone().Parent = p
			end
		end
		-- name tokens after "__": w<0-100> swim weight, c<RRGGBB> colour, n = glowing (neon)
		local raw = src.Name
		local base = raw:match("^(.-)__") or raw
		local w = raw:match("__w(%d+)")
		local hex = raw:match("__c(%x%x%x%x%x%x)")
		if hex then
			p.Color = Color3.fromHex(hex)
			p.Material = Enum.Material.SmoothPlastic
		end
		if raw:find("__n", 1, true) then
			p.Material = Enum.Material.Neon
		elseif raw:find("__g", 1, true) then
			p.Material = Enum.Material.Glass
			p.Transparency = 0.25
		end
		-- "Spine1_2" or "Spine1_2_stripe": limb Spine1, segment 2 (several parts can share a segment)
		local limb, seg = base:match("^(%a+%d+)_(%d+)")
		p:SetAttribute("Piece", base)
		if pixel then
			p:SetAttribute("Pixel", true)
		end
		if limb then
			p:SetAttribute("Arm", limb)
			p:SetAttribute("Seg", tonumber(seg))
		end
		p.Name = if base:match("^Eye") then "Eye" elseif base:match("^Pupil") then "Pupil" elseif base:match("^Fin") or (pixel and base:match("_fin$")) then "Fin" else "Body"
		if w then
			p:SetAttribute("Weight", tonumber(w) / 100)
		end
		local rel = turn * tcf:ToObjectSpace(src.CFrame)
		local stretch, at = build, rel.Position * build
		if look then
			if p.Name == "Fin" then
				local k = look.fin
				if base:match("^Fin") then
					-- side fins grow away from the body
					local h = halfOf(rel, src.Size)
					at += Vector3.new(math.sign(at.X) * h.X * (k - 1) * (if math.abs(at.X) > h.X * 0.5 then 1 else 0), 0, h.Z * (k - 1) * 0.6)
					stretch *= k
				else
					stretch *= Vector3.new(1, k, 1)
				end
				if tints then
					FishLook.tinted(p, look.fins)
				end
			elseif tints and p.Name == "Body" then
				FishLook.tinted(p, look.body)
			end
			if not raw:find("__n", 1, true) and not raw:find("__t", 1, true) then
				hosts[base] = p
			end
		end
		-- (the pieces are only ever turned by quarter turns, so the stretch can be turned along)
		local along = rel:VectorToObjectSpace(stretch)
		along = if look then Vector3.new(math.abs(along.X), math.abs(along.Y), math.abs(along.Z)) else Vector3.one
		p.Size = src.Size * along * scale
		p.CFrame = root.CFrame * (rel - rel.Position + at * scale)
		p.Anchored = false
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Massless = true
		p.CastShadow = false
		p.Parent = model
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = root
		weld.Part1 = p
		weld.Parent = p
	end
	if look then
		local long = math.max(tsize.X, tsize.Y, tsize.Z) * scale
		for _, mark in FishLook.marks(spec.name, look, own and own.most) do
			local host = hosts[mark.piece]
			if not host then
				continue
			end
			local m = Instance.new("Part")
			m.Name = "Mark"
			m:SetAttribute("On", mark.piece) -- the piece it moves with (Animator)
			m.Size = mark.size * build * long
			m.CFrame = root.CFrame * CFrame.new(mark.pos * build * long)
			m.Color = if mutation and not NO_MARKS[mutation] then FishSkins.tint(mark.color, mutation) else mark.color
			m.Material = if mark.glow then Enum.Material.Neon else Enum.Material.SmoothPlastic
			m.TopSurface, m.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
			m.CanCollide, m.CanQuery, m.CanTouch, m.CastShadow, m.Massless = false, false, false, false, true
			m.Parent = model
			local weld = Instance.new("WeldConstraint")
			weld.Part0 = root
			weld.Part1 = m
			weld.Parent = m
		end
	end

	local view = template:GetAttribute("View") or "side"
	local maxX, maxY, maxZ = 0.01, 0.01, 0.01
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root and p.Name ~= "Mark" then
			local rel = p.Position
			maxX, maxY, maxZ = math.max(maxX, math.abs(rel.X)), math.max(maxY, math.abs(rel.Y)), math.max(maxZ, math.abs(rel.Z))
		end
	end
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root and p.Name ~= "Mark" and not p:GetAttribute("Arm") then
			local w = p:GetAttribute("Weight")
			local rel = p.Position
			if view == "top" then
				p:SetAttribute("Flap", w or math.clamp((math.abs(rel.X) / maxX - 0.2) / 0.8, 0, 1))
			elseif view == "front" then
				p:SetAttribute("Sway", w or 0)
			else
				p:SetAttribute("Bend", w or math.clamp((rel.Z / maxZ - 0.05) / 0.95, 0, 1) ^ 1.3)
			end
		end
	end
	model:SetAttribute("AnimKind", view)
	model:SetAttribute("FishName", spec.name)
	model:SetAttribute("Rarity", spec.rarity)
	model:SetAttribute("Mesh", true)
	if view == "front" then
		model:SetAttribute("FaceOn", true)
	elseif view == "top" then
		model:SetAttribute("TopView", true)
	end
	FishBuilder.applyMutation(model, mutation or "Normal")
	FishBuilder.applyRarityAura(model, spec.rarity)
	return model
end

-- Builds from a raw spec table (same fields as Config.Fish entries; `sprite` overrides the sprite name).
function FishBuilder.buildSpec(spec, mutation: string?, extraScale: number?, own: Own?): Model
	local template = meshTemplate(spec.name)
	if template then
		return buildMesh(template, spec, mutation, extraScale, own)
	end
	local model = Instance.new("Model")
	model.Name = spec.name
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(0.5, 0.5, 0.5)
	root.Transparency = 1
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Anchored = true
	root.Massless = true
	root.CFrame = CFrame.new()
	root.Parent = model
	model.PrimaryPart = root

	local spriteName = spec.sprite or spec.name
	local sprite = Sprites[spriteName] or WorldSprites[spriteName] or MobSprites[spriteName] or Sprites.Clownfish
	local palette = {
		A = spec.c1,
		B = spec.c2,
		C = spec.c3,
		D = shade(spec.c1, -0.35),
		L = shade(spec.c1, 0.4),
		G = spec.c2,
	}
	local glow = sprite.glow or ""
	local glass = sprite.glass or ""
	local function colorOf(ch: string): Color3
		local up = ch:upper()
		return (spec.pal and spec.pal[up]) or palette[up] or FIXED[up] or spec.c1
	end
	local function styleOf(ch: string)
		if ch == "E" then
			return { name = "Eye" }
		elseif ch == "P" then
			return { name = "Pupil" }
		end
		local name = if ch:match("%l") then "Fin" else "Body"
		if glow:find(ch, 1, true) then
			return { name = name, material = Enum.Material.Neon }
		elseif glass:find(ch, 1, true) then
			return { name = name, material = Enum.Material.Glass, transparency = 0.35 }
		end
		return { name = name }
	end
	Voxel.sprite(model, root, sprite, colorOf, styleOf, VOXEL * (spec.scale or 1) * (extraScale or 1))

	-- Tag every part with how much it should move when the fish swims (used by the client animator):
	--   side view: Bend 0 (head) .. 1 (tail tip)   top view (rays): Flap 0 (body) .. 1 (wing tip)
	--   front view: Sway 0 (top) .. 1 (bottom, e.g. tentacles)
	local view = sprite.view or "side"
	local maxX, maxY, maxZ = 0.01, 0.01, 0.01
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root then
			local rel = p.Position - root.Position
			maxX, maxY, maxZ = math.max(maxX, math.abs(rel.X)), math.max(maxY, math.abs(rel.Y)), math.max(maxZ, math.abs(rel.Z))
			if p.Name == "Fin" then
				p.Transparency = math.max(p.Transparency, 0.12)
			end
		end
	end
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root then
			local rel = p.Position - root.Position
			if view == "top" then
				p:SetAttribute("Flap", math.clamp((math.abs(rel.X) / maxX - 0.2) / 0.8, 0, 1))
			elseif view == "front" then
				p:SetAttribute("Sway", math.clamp((-rel.Y / maxY + 0.2) / 1.2, 0, 1))
			else
				p:SetAttribute("Bend", math.clamp((rel.Z / maxZ - 0.05) / 0.95, 0, 1) ^ 1.3)
			end
		end
	end
	model:SetAttribute("AnimKind", view)

	if glow ~= "" then
		local light = Instance.new("PointLight")
		light.Color = palette.G
		light.Range = 10
		light.Brightness = 1.5
		light.Parent = root
	end
	model:SetAttribute("FishName", spec.name)
	model:SetAttribute("Rarity", spec.rarity)
	if sprite.view == "front" then
		model:SetAttribute("FaceOn", true) -- looks best viewed from the front
	elseif sprite.view == "top" then
		model:SetAttribute("TopView", true) -- flat creature, tilt its back toward the viewer
	end
	FishBuilder.applyMutation(model, mutation or "Normal")
	FishBuilder.applyRarityAura(model, spec.rarity)
	return model
end

function FishBuilder.extents(model: Model): Vector3
	local _, size = model:GetBoundingBox()
	return size
end

-- how far to turn a fish so a camera on its -Z side sees its best side
function FishBuilder.cardYaw(model: Model): number
	local mesh = model:GetAttribute("Mesh")
	if model:GetAttribute("FaceOn") then
		return if mesh then 0 else 180 -- (the pixel ones are mirrored)
	elseif mesh then
		-- nose towards you; round ones (crabs, jellies, puffers) further, as their face is only on the front
		local _, size = model:GetBoundingBox()
		return if size.X > size.Z * 0.6 then 40 else 65
	end
	return 115
end

return FishBuilder
