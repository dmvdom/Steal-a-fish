-- Surface waves on the home sea (Waves chat): a looping layer on top of the water only.
--   * a shimmer sheet whose glints drift toward the beach
--   * foam crests that roll in from open water, grow brighter, and break at the shore
--   * each break sends a thin swash of foam up the sand, leaving a dark wet band that dries
-- Client-only parts (nothing replicates), no physics, nothing under the water is touched.
-- Cheap: a handful of parts moved with one BulkMoveTo per frame, and only while the camera is
-- above water near the home beach. Low graphics: fewer crests, no wet sand.
local RunService = game:GetService("RunService")
local UserSettings = UserSettings()

local Config = require(game.ReplicatedStorage.Shared.Config)
local Look = require(game.ReplicatedStorage.Shared.Look)
local Sky = require(script.Parent.Sky)

local CREST_IMAGE = "rbxassetid://101539679900127" -- assets/models/WaveCrest.png
local RIPPLE_IMAGE = "rbxassetid://138815559730167" -- assets/models/WaveRipple.png

local WIDTH = 2 * Config.MAP_HALF_WIDTH + 20
local WATER_Y = Config.WATER_Y
local EDGE_Z = Config.SAFE_Z - 2 -- where the water surface meets the sand
local START_Z = EDGE_Z - 125 -- crests appear this far out
local PERIOD = 9 -- seconds for one crest to roll in
local SWASH_UP = 6 -- how far up the sand a breaking wave runs
local NEAR = 320 -- only animate while the camera is this close to the shore line

local FOAM = Color3.fromRGB(255, 249, 238)
local WET = Color3.fromRGB(196, 160, 112)

-- the top face's texture runs the other way along Z, so the parts are turned round once
local TURN = CFrame.Angles(0, math.pi, 0)

local low = Look.isLowEnd()

local folder = Instance.new("Folder")
folder.Name = "SurfaceWaves"

local function sheet(name: string, sizeZ: number, y: number): BasePart
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = Vector3.new(WIDTH, 0.05, sizeZ)
	p.CFrame = CFrame.new(0, y, EDGE_Z - sizeZ / 2) * TURN
	p.Parent = folder
	return p
end

local function texture(part: BasePart, image: string, u: number, v: number, transparency: number): Texture
	local t = Instance.new("Texture")
	t.Face = Enum.NormalId.Top
	t.Texture = image
	t.StudsPerTileU = u
	t.StudsPerTileV = v
	t.Color3 = FOAM
	t.Transparency = transparency
	t.Parent = part
	return t
end

-- shimmer over the near-shore water
local SHIMMER_LEN = 150
local shimmerPart = sheet("Shimmer", SHIMMER_LEN, WATER_Y + 0.06)
local shimmer = texture(shimmerPart, RIPPLE_IMAGE, 34, 26, 0.35)
local shimmer2 = texture(shimmerPart, RIPPLE_IMAGE, 52, 40, 0.6) -- a second, larger layer drifting slower

-- crests
type Crest = { part: BasePart, tex: Texture, phase: number, drift: number }
local crests: { Crest } = {}
local CREST_LEN = 14
local function makeCrests(n: number)
	for _, c in crests do
		c.part:Destroy()
	end
	table.clear(crests)
	for i = 1, n do
		local p = sheet("Crest" .. i, CREST_LEN, WATER_Y + 0.1)
		local t = texture(p, CREST_IMAGE, 70, CREST_LEN, 1)
		t.OffsetStudsU = i * 23
		table.insert(crests, { part = p, tex = t, phase = (i - 1) / n, drift = (i % 2 == 0) and 1.2 or -0.9 })
	end
end
makeCrests(if low then 3 else 5)

-- swash and wet sand on the beach (heights measured from the sand at load)
local function sandTop(z: number): number
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { folder }
	params.IgnoreWater = true
	local hit = workspace:Raycast(Vector3.new(0, 20, z), Vector3.new(0, -40, 0), params)
	return if hit then hit.Position.Y else 0
end
-- the Blender sand tiles can't be hit by rays and their ripples reach ~0.46, so sit a bit higher
local beachY = math.max(sandTop(EDGE_Z + 2), sandTop(EDGE_Z + SWASH_UP), WATER_Y) + 0.15
local swashPart = sheet("Swash", 8, beachY + 0.06)
local swashTex = texture(swashPart, CREST_IMAGE, 70, 8, 1)
local wetPart = sheet("WetSand", SWASH_UP + 2, beachY + 0.03)
wetPart.Material = Enum.Material.Sand
wetPart.Color = WET
wetPart.CFrame = CFrame.new(0, beachY + 0.03, EDGE_Z + (SWASH_UP + 2) / 2 - 1)

folder.Parent = workspace

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local visible = true
local function setVisible(on: boolean)
	if visible == on then
		return
	end
	visible = on
	folder.Parent = if on then workspace else nil
end

local parts: { BasePart } = {}
local cfs: { CFrame } = {}

RunService.RenderStepped:Connect(function()
	local cam = workspace.CurrentCamera
	local cp = cam.CFrame.Position
	local near = cp.Y > WATER_Y - 0.5 and math.abs(cp.Z - EDGE_Z) < NEAR
	setVisible(near)
	if not near then
		return
	end
	local t = os.clock()
	local foamNow = FOAM:Lerp(Color3.fromRGB(110, 255, 230), Sky.night() * 0.7) -- the foam glows at night

	-- shimmer drifts in toward the beach
	shimmer.OffsetStudsV = (t * 2.2) % 26
	shimmer.OffsetStudsU = math.sin(t * 0.15) * 4
	shimmer2.OffsetStudsV = (t * 1.1) % 40
	shimmer2.OffsetStudsU = (t * 0.6) % 52

	table.clear(parts)
	table.clear(cfs)
	for _, c in crests do
		local p = (t / PERIOD + c.phase) % 1
		-- slow far out, faster as it shoals, then the front edge reaches the sand
		local travel = p ^ 1.35
		local frontZ = START_Z + (EDGE_Z + 1 - START_Z) * travel
		local fadeIn = smooth(p / 0.25)
		local breakOut = 1 - smooth((p - 0.9) / 0.1)
		local bright = 0.5 + 0.35 * smooth((p - 0.45) / 0.4)
		c.tex.Color3 = foamNow
		c.tex.Transparency = 1 - fadeIn * breakOut * bright
		c.tex.OffsetStudsU = (c.tex.OffsetStudsU + c.drift * 0.02) % 70
		table.insert(parts, c.part)
		table.insert(cfs, CFrame.new(0, WATER_Y + 0.1 + p * 0.04, frontZ - CREST_LEN / 2) * TURN)
	end

	-- swash: the newest breaking crest runs up the sand and slides back
	local s = (t / PERIOD * #crests) % 1 -- one swash per crest arrival
	local run = if s < 0.35 then smooth(s / 0.35) else 1 - smooth((s - 0.35) / 0.55)
	local swashFront = EDGE_Z - 2 + (SWASH_UP + 2) * run
	swashTex.Color3 = foamNow
	swashTex.Transparency = 1 - 0.75 * math.min(1, run * 1.6) * (1 - smooth((s - 0.7) / 0.3))
	table.insert(parts, swashPart)
	table.insert(cfs, CFrame.new(0, beachY + 0.06, swashFront - 4) * TURN)
	if not low then
		-- sand darkens under the swash and dries out before the next one
		local wet = if s < 0.4 then smooth(s / 0.4) else 1 - smooth((s - 0.4) / 0.6)
		wetPart.Transparency = 1 - 0.35 * wet
	else
		wetPart.Transparency = 1
	end
	workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
end)

UserSettings:GetService("UserGameSettings"):GetPropertyChangedSignal("SavedQualityLevel"):Connect(function()
	local nowLow = Look.isLowEnd()
	if nowLow ~= low then
		low = nowLow
		makeCrests(if low then 3 else 5)
	end
end)

return nil
