-- Blender-made map models: sand + water tiles, shore foam, palm trees, tank / Big Tank / Sell
-- stands, starfish and conch shells. Built by assets/blender/build_models.py, uploaded as one
-- Model asset and kept as templates in ServerStorage.BlenderModels (saved in the place, not
-- synced by Rojo). Each template's pivot is its authored origin (bottom centre, unrotated).
-- Every caller keeps its old part-built version as a fallback when a template is missing.
local ServerStorage = game:GetService("ServerStorage")

local Util = require(script.Parent.Util)

local Models = {}

-- Sand tiles are squashed to this fraction of their authored height (max ripple ~0.45 studs)
-- so feet don't sink in. Things that must show on top of the sand get lifted by groundLift().
Models.SAND_SCALE_Y = 0.65

local function template(name: string): Model?
	local folder = ServerStorage:FindFirstChild("BlenderModels")
	return folder and folder:FindFirstChild(name) :: Model?
end

function Models.has(name: string): boolean
	return template(name) ~= nil
end

-- How far to raise flat markers (safe lines, towels, nest beds) so the sand tiles don't cover them.
function Models.groundLift(): number
	return if template("SandTile") then 0.5 else 0
end

export type PlaceOpts = {
	scale: number?, -- uniform scale
	accent: Color3?, -- colour for parts with the Accent attribute (stand trims)
	parts: { [string]: { [string]: any } }?, -- per-part property overrides
}

-- Clones a template, applies options and pivots it to `cf`. Returns nil if the template is missing.
function Models.place(name: string, cf: CFrame, parent: Instance?, opts: PlaceOpts?): Model?
	local tpl = template(name)
	if not tpl then
		return nil
	end
	Util.breathe()
	local m = tpl:Clone()
	if opts then
		if opts.scale and opts.scale ~= 1 then
			m:ScaleTo(opts.scale)
		end
		for _, p in m:GetChildren() do
			if p:IsA("BasePart") then
				if opts.accent and p:GetAttribute("Accent") then
					p.Color = opts.accent
				end
				local over = opts.parts and opts.parts[p.Name]
				if over then
					for k, v in over do
						(p :: any)[k] = v
					end
				end
			end
		end
	end
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

-- Moves a placed model's parts straight into `parent` (for code that expects loose parts, like
-- the tank resizer) and removes the empty model. `rename` maps template part names to new ones.
function Models.unpack(m: Model, parent: Instance, rename: { [string]: string }?): { BasePart }
	local parts = {}
	for _, p in m:GetChildren() do
		if p:IsA("BasePart") then
			p.Name = rename and rename[p.Name] or p.Name
			p.Parent = parent
			table.insert(parts, p)
		end
	end
	m:Destroy()
	return parts
end

-- Lays a tile template (authored as a square of `tileSize` studs) over a sizeX by sizeZ
-- rectangle centred on `cf`, stretching tiles a little so a whole number fits. Tiles are
-- parented straight into `parent` as loose parts. `props` overrides per tile-part properties.
function Models.tiles(name: string, cf: CFrame, sizeX: number, sizeZ: number, parent: Instance, props: { [string]: { [string]: any } }?, scaleY: number?): boolean
	local tpl = template(name)
	if not tpl then
		return false
	end
	local base = tpl:FindFirstChildWhichIsA("BasePart") :: BasePart
	local tileSize = if name == "WaterTile" then 120 else if name == "SandTile" then 90 else base.Size.X
	local nx = math.max(1, math.round(sizeX / tileSize))
	local nz = math.max(1, math.round(sizeZ / tileSize))
	local sx, sz = sizeX / nx / tileSize, sizeZ / nz / tileSize
	local sy = scaleY or 1
	local pivot = tpl:GetPivot()
	for i = 0, nx - 1 do
		for k = 0, nz - 1 do
			local center = cf * CFrame.new(-sizeX / 2 + (i + 0.5) * sizeX / nx, 0, -sizeZ / 2 + (k + 0.5) * sizeZ / nz)
			Util.breathe()
			for _, src in tpl:GetChildren() do
				if src:IsA("BasePart") then
					local rel = pivot:ToObjectSpace(src.CFrame)
					local p = src:Clone()
					-- tile parts are only ever yawed by 0/180 degrees, so local X/Z stay along world X/Z
					p.Size = Vector3.new(src.Size.X * sx, src.Size.Y * sy, src.Size.Z * sz)
					p.CFrame = center * CFrame.new(rel.X * sx, rel.Y * sy, rel.Z * sz) * rel.Rotation
					local over = props and props[src.Name]
					if over then
						for key, v in over do
							(p :: any)[key] = v
						end
					end
					p.Parent = parent
				end
			end
		end
	end
	return true
end

return Models
