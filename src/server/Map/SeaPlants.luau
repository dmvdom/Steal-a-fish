-- Smooth seaweed, coral and rocks for the tanks and the mini-game island: the reef's own Blender
-- pieces (templates in ServerStorage.ReefKit), so they match the sculpted fish. Callers keep their old
-- part-built version as a fallback when the kit isn't in the place.
local ServerStorage = game:GetService("ServerStorage")

local ReefModels = require(game:GetService("ReplicatedStorage").Shared.ReefModels)
local Util = require(script.Parent.Util)

local SeaPlants = {}

local PALETTE = ReefModels.Palettes.ShallowPink
-- three natural greens, so a row of plants doesn't look copied
local TINTS = { Color3.fromRGB(70, 190, 110), Color3.fromRGB(120, 200, 80), Color3.fromRGB(40, 150, 120) }

local GREEN = { Grass = true, Kelp = true, KelpDark = true } -- the colour roles that get a tint

export type Colors = { [string]: Color3 } -- ReefModels colour role -> colour

local function template(id: string): (Model?, any)
	local kit = ServerStorage:FindFirstChild("ReefKit")
	local info = ReefModels.Models[id]
	return kit and kit:FindFirstChild(info.model) :: Model?, info
end

-- The piece's parts, `size` studs big, standing at `cf` (bottom centre), not parented yet.
local function build(id: string, cf: CFrame, size: Vector3, variant: number, colors: Colors?): { BasePart }?
	local tpl, info = template(id)
	if not tpl then
		return nil
	end
	Util.breathe()
	local full = tpl:GetExtentsSize()
	local k = Vector3.new(size.X / full.X, size.Y / full.Y, size.Z / full.Z)
	local pivot = tpl:GetPivot()
	local parts = {}
	for _, src in tpl:GetChildren() do
		if src:IsA("BasePart") then
			local p = src:Clone()
			local rel = pivot:ToObjectSpace(src.CFrame)
			-- kit parts are only ever yawed by 0/180 degrees, so their X/Z stay along the plant's X/Z
			p.Size = src.Size * k
			p.CFrame = cf * CFrame.new(rel.Position * k) * rel.Rotation
			local role = info.parts[src.Name]
			local c = PALETTE[role]
			local base = colors and colors[role] or (if c then Color3.fromRGB(c[1], c[2], c[3]) else src.Color)
			p.Color = if GREEN[role] then base:Lerp(TINTS[variant % #TINTS + 1], 0.55) else base
			p.Anchored = true
			p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
			table.insert(parts, p)
		end
	end
	return parts
end

-- A piece as a model called Reef<id>; client/Reefs.luau sways the soft ones (`sway` = degrees, default
-- its own). `colors` replaces the reef's colours by role. Returns nil if the kit is missing.
function SeaPlants.place(id: string, cf: CFrame, size: Vector3, variant: number, parent: Instance, sway: number?, colors: Colors?): Model?
	local parts = build(id, cf, size, variant, colors)
	if not parts then
		return nil
	end
	local m = Instance.new("Model")
	m.Name = "Reef" .. id
	for _, p in parts do
		p.Parent = m
	end
	m.WorldPivot = cf
	m:SetAttribute("Sway", sway)
	m.Parent = parent
	return m
end

-- Sea grass as one loose part called `name` (for the hatchery tanks, which resize their loose parts).
function SeaPlants.grassPart(name: string, cf: CFrame, size: Vector3, variant: number, parent: Instance): BasePart?
	local parts = build("SeaGrass", cf, size, variant)
	local p = parts and parts[1]
	if p then
		p.Name = name
		p.Parent = parent
	end
	return p
end

return SeaPlants
