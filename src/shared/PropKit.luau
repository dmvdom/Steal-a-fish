-- Builds the voxel props made in Blender (shared/BlenderProps.luau, written by
-- assets/blender/make_minigame_props.py) and samples their animation clips.
--
-- A prop is a Model with an invisible PrimaryPart "PropRoot" at its pivot (the bottom centre for
-- props that stand on the ground, the middle for floating pickups). Every part carries attribute
-- G = its group index; client/PropAnim.luau poses the groups from the clips.
local CollectionService = game:GetService("CollectionService")

local Props = require(script.Parent.BlenderProps)

local PropKit = {}

local SHAPES = { Block = Enum.PartType.Block, Ball = Enum.PartType.Ball, Cylinder = Enum.PartType.Cylinder }
local MATERIALS = {
	SmoothPlastic = Enum.Material.SmoothPlastic,
	Neon = Enum.Material.Neon,
	Glass = Enum.Material.Glass,
	Metal = Enum.Material.Metal,
	WoodPlanks = Enum.Material.WoodPlanks,
	Ice = Enum.Material.Ice,
	Foil = Enum.Material.Foil,
	Sand = Enum.Material.Sand,
	Slate = Enum.Material.Slate,
	Grass = Enum.Material.Grass,
	ForceField = Enum.Material.ForceField,
}

function PropKit.data(name: string): any
	return Props[name]
end

-- x, y, z, rx, ry, rz starting at t[i]
function PropKit.cf(t: { number }, i: number): CFrame
	return CFrame.new(t[i], t[i + 1], t[i + 2]) * CFrame.Angles(t[i + 3], t[i + 4], t[i + 5])
end

local function scaled(c: CFrame, s: number): CFrame
	return CFrame.new(c.Position * s) * c.Rotation
end

-- Height of the prop's bottom below its pivot (studs, before scale), so it can stand on a floor.
function PropKit.bottom(name: string): number
	local d = Props[name]
	return if d then d.Bottom else 0
end

export type BuildOptions = {
	scale: number?,
	collide: boolean?, -- parts collide (default false)
	shadow: boolean?, -- cast shadows (default true)
	clip: string?, -- clip the client loops (default: "Idle" when the prop has one)
	animate: boolean?, -- tag it so every client animates it (default true)
	parent: Instance?,
	name: string?,
}

-- Builds the prop with its pivot at `pivot`. Parts are anchored.
function PropKit.build(name: string, pivot: CFrame, opts: BuildOptions?): Model
	local o: BuildOptions = opts or {}
	local d = Props[name]
	assert(d, "PropKit: unknown prop " .. tostring(name))
	local s = o.scale or 1
	local model = Instance.new("Model")
	model.Name = o.name or name
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	local root = Instance.new("Part")
	root.Name = "PropRoot"
	root.Size = Vector3.new(0.2, 0.2, 0.2)
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.CFrame = pivot
	root.Parent = model
	model.PrimaryPart = root
	local rests = {}
	for gi, g in d.Groups do
		rests[gi] = PropKit.cf(g.Rest, 1)
	end
	local collide = o.collide == true
	local shadow = o.shadow ~= false
	for _, p in d.Parts do
		local gi = p[1]
		local part = Instance.new("Part")
		part.Name = d.Groups[gi].Name
		part.Shape = SHAPES[p[15]] or Enum.PartType.Block
		part.Size = Vector3.new(p[2], p[3], p[4]) * s
		part.CFrame = pivot * scaled(rests[gi], s) * scaled(PropKit.cf(p, 5), s)
		part.Color = Color3.fromRGB(p[11], p[12], p[13])
		part.Material = MATERIALS[p[14]] or Enum.Material.SmoothPlastic
		part.Transparency = p[16]
		part.TopSurface = Enum.SurfaceType.Smooth
		part.BottomSurface = Enum.SurfaceType.Smooth
		part.Anchored = true
		part.CanCollide = collide
		part.CanQuery = collide
		part.CanTouch = false
		part.CastShadow = shadow and p[16] < 0.3
		part:SetAttribute("G", gi)
		part.Parent = model
	end
	model:SetAttribute("Prop", name)
	model:SetAttribute("PropScale", s)
	local clip = o.clip or (if d.Clips.Idle then "Idle" else nil)
	if clip and d.Clips[clip] then
		model:SetAttribute("PropClip", clip)
	end
	if o.animate ~= false and next(d.Clips) ~= nil then
		CollectionService:AddTag(model, "BlenderProp")
	end
	model.Parent = o.parent
	return model
end

-- Group `gi`'s pose (relative to the pivot, unscaled) and scale at time t in `clip`.
-- Returns nil when the clip doesn't move that group.
function PropKit.sample(name: string, clipName: string, groupName: string, t: number): (CFrame?, Vector3?)
	local d = Props[name]
	local clip = d and d.Clips[clipName]
	local track = clip and clip.Groups[groupName]
	if not track then
		return nil, nil
	end
	local stride = if track.Scaled then 9 else 6
	local n = clip.Frames
	local f = t * clip.Fps
	local f0, f1, a
	if clip.Loop then
		f = f % n
		f0 = math.floor(f)
		f1 = (f0 + 1) % n
		a = f - f0
	else
		f = math.clamp(f, 0, n - 1)
		f0 = math.floor(f)
		f1 = math.min(f0 + 1, n - 1)
		a = f - f0
	end
	local i0, i1 = f0 * stride + 1, f1 * stride + 1
	local c = PropKit.cf(track, i0):Lerp(PropKit.cf(track, i1), a)
	if track.Scaled then
		local s0 = Vector3.new(track[i0 + 6], track[i0 + 7], track[i0 + 8])
		local s1 = Vector3.new(track[i1 + 6], track[i1 + 7], track[i1 + 8])
		return c, s0:Lerp(s1, a)
	end
	return c, nil
end

-- Length of a clip in seconds (0 when missing).
function PropKit.length(name: string, clipName: string): number
	local d = Props[name]
	local clip = d and d.Clips[clipName]
	return if clip then clip.Frames / clip.Fps else 0
end

return PropKit
