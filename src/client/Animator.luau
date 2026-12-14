-- Makes voxel fish feel alive: a travelling tail wave for side-view fish, flapping wings for
-- rays, and a gentle sway for front-facing creatures (crabs, octopuses, jellies...).
-- Works on tank fish (tagged "TankFish") and anything registered with Animator.register.
-- Animated models are anchored and unwelded locally, then posed every frame with BulkMoveTo.
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")

local Animator = {}

-- A limb (e.g. a tentacle) of mesh segments that curls as a chain of joints.
-- A spine ("Spine1") bends side to side instead, so a fish's body and tail swish as one.
-- Several parts can share a segment (e.g. a body piece and its stripe); they move together.
type Arm = { parts: { BasePart }, rels: { CFrame }, segOf: { number }, joints: { Vector3 }, axis: Vector3, phase: number, spine: boolean }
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
	-- Read every part's pose BEFORE removing the welds, and pin it back once anchored. Right after a
	-- PivotTo, welded unanchored parts only catch up with the root on the next physics step; destroying
	-- the welds first stranded them where the model was built (the world origin, by the beach dock),
	-- while the root alone went to the nest: every voxel guardian was drawn at the dock in pieces.
	local poses: { [BasePart]: CFrame } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			poses[d] = d.CFrame
		end
	end
	-- a weld from the root to something outside the model (a follower fish welded to its owner)
	-- stays, and the root stays unanchored so it keeps riding along; only the inner welds go
	local heldByOutside = false
	for _, d in model:GetDescendants() do
		if d:IsA("WeldConstraint") then
			local a0, a1 = d.Part0, d.Part1
			local outside = (a0 and not a0:IsDescendantOf(model)) or (a1 and not a1:IsDescendantOf(model))
			if outside then
				heldByOutside = true
			else
				d:Destroy() -- local only; lets us pose each part ourselves
			end
		end
	end
	for p, cf in poses do
		if not (heldByOutside and p == root) then
			p.Anchored = true
			p.CFrame = cf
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
	root.Anchored = not heldByOutside
	-- limbs: segments sorted from the body out; joints sit between neighbouring segments
	local arms = {}
	local n = 0
	for name, segParts in limbs do
		n += 1
		-- group by segment number, then order segments from the body out
		local bySeg: { [number]: { BasePart } } = {}
		local order = {}
		for _, sp in segParts do
			local k = sp:GetAttribute("Seg") or 0
			if not bySeg[k] then
				bySeg[k] = {}
				table.insert(order, k)
			end
			table.insert(bySeg[k], sp)
		end
		table.sort(order)
		local arm: Arm = { parts = {}, rels = {}, segOf = {}, joints = {}, axis = Vector3.xAxis, phase = n * 0.9, spine = name:match("^Spine") ~= nil }
		local cs = {}
		for i, k in order do
			local sum, cnt = Vector3.zero, 0
			for _, sp in bySeg[k] do
				local rel = root.CFrame:ToObjectSpace(sp.CFrame)
				table.insert(arm.parts, sp)
				table.insert(arm.rels, rel)
				table.insert(arm.segOf, i)
				-- the biggest part of a segment decides where its centre is
				local vol = sp.Size.X * sp.Size.Y * sp.Size.Z
				sum += rel.Position * vol
				cnt += vol
			end
			cs[i] = sum / math.max(cnt, 1e-6)
		end
		for i = 1, #order do
			if i == 1 then
				local nxt = cs[2] or (cs[1] * 1.2)
				arm.joints[i] = cs[1] - (nxt - cs[1]) / 2
			else
				arm.joints[i] = (cs[i - 1] + cs[i]) / 2
			end
		end
		if arm.spine then
			-- "SpineV" (whales, axolotls...) undulates up and down; "Spine" swishes side to side
			arm.axis = if name:match("^SpineV") then Vector3.xAxis else Vector3.yAxis
		else
			-- curl up and down around a horizontal axis across the limb
			local out = cs[#cs] - arm.joints[1]
			local flat = Vector3.new(out.X, 0, out.Z)
			if flat.Magnitude > 0.01 then
				arm.axis = flat.Unit:Cross(Vector3.yAxis)
			end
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
for _, tag in { "TankFish", "FollowerFish" } do
	CollectionService:GetInstanceAddedSignal(tag):Connect(onTagged)
	for _, m in CollectionService:GetTagged(tag) do
		onTagged(m)
	end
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
			table.clear(cfs)
			-- one transform per segment, built joint by joint from the body out
			local segM = {}
			local m = CFrame.identity
			local nj = #arm.joints
			for i, j in arm.joints do
				local ang
				if arm.spine then
					-- the bends add up along the body, so scale them by the number of joints:
					-- a 4-piece fish and a 10-piece serpent both end up with a similar tail swing
					ang = math.sin(tt - i * (3.6 / nj)) * (0.24 / nj + 1.4 * i / (nj * (nj + 1)))
				else
					ang = math.sin(tt * 0.55 - i * 0.7 + arm.phase) * (0.07 + i * 0.025)
				end
				m = m * CFrame.new(j) * CFrame.fromAxisAngle(arm.axis, ang) * CFrame.new(-j)
				segM[i] = m
			end
			for i, rel in arm.rels do
				cfs[i] = base * segM[arm.segOf[i]] * rel
			end
			workspace:BulkMoveTo(arm.parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end
end)

return Animator
