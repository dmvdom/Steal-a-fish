-- Makes voxel fish feel alive: a travelling tail wave for side-view fish, flapping wings for
-- rays, and a gentle sway for front-facing creatures (crabs, octopuses, jellies...).
-- Works on tank fish (tagged "TankFish") and anything registered with Animator.register.
-- Animated models are anchored and unwelded locally, then posed every frame with BulkMoveTo.
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")

local Animator = {}

-- A limb (e.g. a tentacle) of mesh segments that curls as a chain of joints.
type Arm = { parts: { BasePart }, rels: { CFrame }, joints: { Vector3 }, axis: Vector3, phase: number }
type Entry = { model: Model, parts: { BasePart }, rels: { CFrame }, w: { number }, kind: string, phase: number, halfLen: number, arms: { Arm } }
local entries: { [Model]: Entry } = {}

local RANGE = 140

function Animator.register(model: Model)
	if entries[model] then
		return
	end
	local root = model.PrimaryPart
	if not root then
		return
	end
	local kind = model:GetAttribute("AnimKind") or "side"
	local parts, rels, w = {}, {}, {}
	local halfLen = 0.01
	local limbs: { [string]: { BasePart } } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("WeldConstraint") then
			d:Destroy() -- local only; lets us pose each part ourselves
		end
	end
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root then
			local weight = p:GetAttribute("Bend") or p:GetAttribute("Flap") or p:GetAttribute("Sway") or 0
			p.Anchored = true
			local limb = p:GetAttribute("Arm")
			if limb then
				limbs[limb] = limbs[limb] or {}
				table.insert(limbs[limb], p)
			elseif weight > 0.01 then
				table.insert(parts, p)
				table.insert(rels, root.CFrame:ToObjectSpace(p.CFrame))
				table.insert(w, weight)
			end
			halfLen = math.max(halfLen, math.abs(root.CFrame:PointToObjectSpace(p.Position).Z))
		end
	end
	root.Anchored = true
	-- limbs: segments sorted from the body out; joints sit between neighbouring segments
	local arms = {}
	local n = 0
	for _, segs in limbs do
		n += 1
		table.sort(segs, function(a, b)
			return (a:GetAttribute("Seg") or 0) < (b:GetAttribute("Seg") or 0)
		end)
		local arm: Arm = { parts = segs, rels = {}, joints = {}, axis = Vector3.xAxis, phase = n * 0.9 }
		local cs = {}
		for i, sp in segs do
			arm.rels[i] = root.CFrame:ToObjectSpace(sp.CFrame)
			cs[i] = arm.rels[i].Position
		end
		for i = 1, #segs do
			if i == 1 then
				local nxt = cs[2] or (cs[1] * 1.2)
				arm.joints[i] = cs[1] - (nxt - cs[1]) / 2
			else
				arm.joints[i] = (cs[i - 1] + cs[i]) / 2
			end
		end
		-- curl up and down around a horizontal axis across the limb
		local out = cs[#cs] - arm.joints[1]
		local flat = Vector3.new(out.X, 0, out.Z)
		if flat.Magnitude > 0.01 then
			arm.axis = flat.Unit:Cross(Vector3.yAxis)
		end
		table.insert(arms, arm)
	end
	entries[model] = { model = model, parts = parts, rels = rels, w = w, kind = kind, phase = math.random() * 10, halfLen = halfLen, arms = arms }
end

local function onTagged(m: Instance)
	if m:IsA("Model") then
		task.defer(Animator.register, m)
	end
end
CollectionService:GetInstanceAddedSignal("TankFish"):Connect(onTagged)
for _, m in CollectionService:GetTagged("TankFish") do
	onTagged(m)
end

local cfs: { CFrame } = {}
RunService.RenderStepped:Connect(function()
	local t = os.clock()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for model, e in entries do
		local root = model.PrimaryPart
		if not model.Parent or not root then
			entries[model] = nil
			continue
		end
		if (#e.parts == 0 and #e.arms == 0) or (root.Position - camPos).Magnitude > RANGE then
			continue
		end
		local base = root.CFrame
		local speed = model:GetAttribute("SwimSpeed") or 3.2
		local tt = t * speed + e.phase
		table.clear(cfs)
		if e.kind == "top" then
			-- wings flap up and down around the body's centre line
			local a = math.sin(tt * 0.7) * 0.38
			for i, rel in e.rels do
				local side = if rel.Position.X >= 0 then 1 else -1
				cfs[i] = base * CFrame.Angles(0, 0, side * a * e.w[i]) * rel
			end
		elseif e.kind == "front" then
			for i, rel in e.rels do
				local p = rel.Position
				local off = Vector3.new(math.sin(tt + p.Y * 0.6) * 0.35 * e.w[i], 0, math.cos(tt * 0.8 + p.X) * 0.2 * e.w[i])
				cfs[i] = base * CFrame.new(off) * rel
			end
		else
			-- a wave travels from the middle of the body down to the tail tip
			local pivotZ = e.halfLen * 0.05
			for i, rel in e.rels do
				local bend = e.w[i]
				local angle = math.sin(tt - bend * 2.4) * 0.38 * bend
				cfs[i] = base * CFrame.new(0, 0, pivotZ) * CFrame.Angles(0, angle, 0) * CFrame.new(0, 0, -pivotZ) * rel
			end
		end
		if #e.parts > 0 then
			workspace:BulkMoveTo(e.parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end
		-- limbs: each joint bends a little, with the wave travelling out to the tip
		for _, arm in e.arms do
			local m = CFrame.identity
			table.clear(cfs)
			for i, rel in arm.rels do
				local j = arm.joints[i]
				local ang = math.sin(tt * 0.55 - i * 0.7 + arm.phase) * (0.07 + i * 0.025)
				m = m * CFrame.new(j) * CFrame.fromAxisAngle(arm.axis, ang) * CFrame.new(-j)
				cfs[i] = base * m * rel
			end
			workspace:BulkMoveTo(arm.parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end
end)

return Animator
