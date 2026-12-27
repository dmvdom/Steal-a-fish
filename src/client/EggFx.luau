-- Rings, moons and sparks that turn round the pixel eggs ("Orbit" parts, see shared/ClamBuilder).
-- This screen only: eggs in nests, in somebody's hands and on the fountain. The ones in the hatcheries are moved by
-- EggLife, which uses EggFx.spin too. Only the nearest few turn, about 30 times a second.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local GuiService = game:GetService("GuiService")

local Look = require(ReplicatedStorage:WaitForChild("Shared").Look)
local Store = require(script.Parent.Store)

local EggFx = {}

local LOW = Look.isLowEnd()
local NEAR = if LOW then 40 else 70 -- studs from the camera
local MOST = if LOW then 4 else 12 -- parts turning at the same time
local RATE = if LOW then 1 / 15 else 1 / 30

function EggFx.calm(): boolean
	local settings = Store.state and Store.state.settings
	return GuiService.ReducedMotionEnabled or (type(settings) == "table" and settings.calm == true)
end

-- Where an orbit part is at time t. `pos`, `rot` and `size` are its own place in the egg. Its attributes: Spin = the
-- axis times the speed (radians a second), Hub = the middle it turns round, from its own middle in sizes of the part,
-- Bob = how far it floats up and down, in heights of the part.
function EggFx.spin(part: BasePart, pos: Vector3, rot: CFrame, size: Vector3, t: number): CFrame
	local spin, hub = part:GetAttribute("Spin"), part:GetAttribute("Hub")
	if typeof(spin) ~= "Vector3" or typeof(hub) ~= "Vector3" then
		return CFrame.new(pos) * rot
	end
	local speed = spin.Magnitude
	local arm = hub * size
	local lift = (part:GetAttribute("Bob") or 0) * size.Y * math.sin(t * 1.7 + pos.Y)
	local turn = if speed > 0 then CFrame.fromAxisAngle(spin / speed, (t * speed) % (math.pi * 2)) else CFrame.identity
	return CFrame.new(pos + arm + Vector3.new(0, lift, 0)) * turn * CFrame.new(-arm) * rot
end

type Turner = { part: BasePart, weld: Weld, root: BasePart, rest: CFrame }
local near: { Turner } = {}
-- the place each part was built in: the joint changes while it turns
local rests: { [BasePart]: CFrame } = setmetatable({}, { __mode = "k" }) :: any
local plots: Instance? = nil

local function scan()
	table.clear(near)
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	if not plots then
		local map = workspace:FindFirstChild("Map")
		plots = map and map:FindFirstChild("Plots")
	end
	local eye = camera.CFrame.Position
	local found: { { who: Turner, far: number } } = {}
	for _, part in CollectionService:GetTagged("EggOrbit") do
		if not part:IsA("BasePart") or not part:IsDescendantOf(workspace) or (plots and part:IsDescendantOf(plots)) then
			continue -- (in a picture on the screen, or an egg of EggLife)
		end
		local weld = part:FindFirstChild("OrbitWeld")
		local root = weld and weld:IsA("Weld") and weld.Part0
		if not root then
			continue
		end
		local far = (root.Position - eye).Magnitude
		if far < NEAR then
			local rest = rests[part]
			if not rest then
				rest = (weld :: Weld).C0
				rests[part] = rest
			end
			table.insert(found, { who = { part = part, weld = weld :: Weld, root = root, rest = rest }, far = far })
		end
	end
	table.sort(found, function(a, b)
		return a.far < b.far
	end)
	for i = 1, math.min(MOST, #found) do
		near[i] = found[i].who
	end
end

local sinceScan, sinceTurn, t = math.random() * 0.5, 0, 0
RunService.Heartbeat:Connect(function(dt)
	sinceScan += dt
	sinceTurn += dt
	if sinceScan >= 0.5 then
		sinceScan = 0
		scan()
	end
	if sinceTurn < RATE or #near == 0 then
		return
	end
	t += math.min(sinceTurn, 0.25) * (if EggFx.calm() then 0.35 else 1)
	sinceTurn = 0
	for _, o in near do
		if o.weld.Parent and o.root.Parent then
			local at = EggFx.spin(o.part, o.rest.Position, o.rest.Rotation, o.part.Size, t)
			if o.part.Anchored then
				o.weld.Enabled = false -- (the egg on the fountain: with a live joint the whole egg would come along)
				o.part.CFrame = o.root.CFrame * at
			else
				o.weld.C0 = at
			end
		end
	end
end)

return EggFx
