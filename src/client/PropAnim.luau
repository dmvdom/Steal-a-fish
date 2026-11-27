-- Plays the Blender clips of PropKit props on this client: every model tagged "BlenderProp" loops
-- its PropClip attribute; PropAnim.play runs a one-shot clip (the gift chest opening, a jump pad's
-- boing); PropAnim.follow glues a client-built prop to a server part (pickups, crab thieves).
-- Parts are anchored, so moving them here never replicates.
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local PropKit = require(ReplicatedStorage.Shared.PropKit)

local PropAnim = {}

type Group = { name: string, parts: { BasePart }, rels: { CFrame }, sizes: { Vector3 }, rest: CFrame }
type Entry = {
	model: Model,
	root: BasePart,
	name: string,
	scale: number,
	groups: { Group },
	clip: string?,
	t0: number,
	onDone: (() -> ())?,
	thenClip: string?,
	host: BasePart?,
	offset: CFrame,
	pivot: CFrame,
	smooth: number,
	dirty: boolean,
}

local entries: { [Model]: Entry } = {}
local RANGE = 260

local function scaled(c: CFrame, s: number): CFrame
	return CFrame.new(c.Position * s) * c.Rotation
end

function PropAnim.register(model: Model): Entry?
	if entries[model] then
		return entries[model]
	end
	local name = model:GetAttribute("Prop")
	local root = model:FindFirstChild("PropRoot") :: BasePart?
	local d = name and PropKit.data(name)
	if not d or not root then
		return nil
	end
	local s = model:GetAttribute("PropScale") or 1
	local pivot = root.CFrame
	local groups: { Group } = {}
	for gi, g in d.Groups do
		groups[gi] = { name = g.Name, parts = {}, rels = {}, sizes = {}, rest = PropKit.cf(g.Rest, 1) }
	end
	for _, p in model:GetChildren() do
		if p:IsA("BasePart") and p ~= root then
			local gi = p:GetAttribute("G")
			local g = gi and groups[gi]
			if g then
				table.insert(g.parts, p)
				-- part pose relative to its group's rest pose, unscaled
				local inGroup = (pivot * scaled(g.rest, s)):ToObjectSpace(p.CFrame)
				table.insert(g.rels, CFrame.new(inGroup.Position / s) * inGroup.Rotation)
				table.insert(g.sizes, p.Size / s)
			end
		end
	end
	local e: Entry = {
		model = model,
		root = root,
		name = name,
		scale = s,
		groups = groups,
		clip = model:GetAttribute("PropClip"),
		t0 = os.clock() + math.random() * 3,
		onDone = nil,
		thenClip = nil,
		host = nil,
		offset = CFrame.identity,
		pivot = pivot,
		smooth = 0,
		dirty = false,
	}
	entries[model] = e
	return e
end

-- Plays `clip` once from the start (or looping if the clip loops). `thenClip` loops afterwards.
function PropAnim.play(model: Model, clip: string, onDone: (() -> ())?, thenClip: string?)
	local e = PropAnim.register(model)
	if not e then
		return
	end
	e.clip = clip
	e.t0 = os.clock()
	e.onDone = onDone
	e.thenClip = thenClip
	e.dirty = true
end

-- Keeps the prop on `host` (offset applied in the host's space). smooth > 0 eases toward it
-- (higher = snappier), 0 snaps.
function PropAnim.follow(model: Model, host: BasePart, offset: CFrame?, smooth: number?)
	local e = PropAnim.register(model)
	if not e then
		return
	end
	e.host = host
	e.offset = offset or CFrame.identity
	e.smooth = smooth or 0
	e.pivot = host.CFrame * e.offset
end

-- Folder for client-only props (made here, so it never replicates).
function PropAnim.localFolder(): Folder
	local f = workspace:FindFirstChild("LocalProps")
	if not f then
		f = Instance.new("Folder")
		f.Name = "LocalProps"
		f.Parent = workspace
	end
	return f :: Folder
end

-- A client-only prop (not tagged, so only this client sees it).
function PropAnim.spawn(name: string, pivot: CFrame, opts: PropKit.BuildOptions?): Model
	local o = table.clone(opts or {}) :: any
	o.animate = false
	o.parent = o.parent or PropAnim.localFolder()
	local m = PropKit.build(name, pivot, o)
	PropAnim.register(m)
	return m
end

local function onTagged(m: Instance)
	if m:IsA("Model") then
		task.defer(function()
			if m.Parent then
				PropAnim.register(m)
			end
		end)
	end
end
CollectionService:GetInstanceAddedSignal("BlenderProp"):Connect(onTagged)
for _, m in CollectionService:GetTagged("BlenderProp") do
	onTagged(m)
end

local parts: { BasePart } = {}
local cfs: { CFrame } = {}

RunService.RenderStepped:Connect(function(dt)
	local now = os.clock()
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	table.clear(parts)
	table.clear(cfs)
	for model, e in entries do
		if not model.Parent then
			entries[model] = nil
			continue
		end
		local moved = false
		if e.host then
			if not e.host.Parent then
				continue
			end
			local target = e.host.CFrame * e.offset
			e.pivot = if e.smooth > 0 then e.pivot:Lerp(target, math.min(1, dt * e.smooth)) else target
			e.root.CFrame = e.pivot
			moved = true
		end
		if (e.pivot.Position - camPos).Magnitude > RANGE then
			continue
		end
		local clip = e.clip
		local t = now - e.t0
		if clip and not e.dirty then
			local d = PropKit.data(e.name)
			local c = d.Clips[clip]
			if c and not c.Loop and t > c.Frames / c.Fps then
				local done = e.onDone
				e.onDone = nil
				if e.thenClip then
					e.clip = e.thenClip
					e.t0 = now
					e.thenClip = nil
				end
				if done then
					task.spawn(done)
				end
			end
		end
		local reset = e.dirty
		e.dirty = false
		local s = e.scale
		for _, g in e.groups do
			local pose, gscale = nil, nil
			if clip then
				pose, gscale = PropKit.sample(e.name, clip, g.name, t)
			end
			if not pose and not moved and not reset then
				continue
			end
			local gcf = e.pivot * scaled(pose or g.rest, s)
			for i, p in g.parts do
				local rel = g.rels[i]
				if gscale then
					local pos = rel.Position * gscale
					table.insert(cfs, gcf * CFrame.new(pos * s) * rel.Rotation)
					local r = rel.Rotation
					local base = g.sizes[i]
					local sx = math.abs(r.XVector.X) * gscale.X + math.abs(r.XVector.Y) * gscale.Y + math.abs(r.XVector.Z) * gscale.Z
					local sy = math.abs(r.YVector.X) * gscale.X + math.abs(r.YVector.Y) * gscale.Y + math.abs(r.YVector.Z) * gscale.Z
					local sz = math.abs(r.ZVector.X) * gscale.X + math.abs(r.ZVector.Y) * gscale.Y + math.abs(r.ZVector.Z) * gscale.Z
					local size = Vector3.new(base.X * sx, base.Y * sy, base.Z * sz) * s
					if p.Shape == Enum.PartType.Ball then
						local m = math.min(size.X, size.Y, size.Z)
						size = Vector3.new(m, m, m)
					end
					p.Size = size
				else
					table.insert(cfs, gcf * CFrame.new(rel.Position * s) * rel.Rotation)
					if reset then
						p.Size = g.sizes[i] * s
					end
				end
				table.insert(parts, p)
			end
		end
	end
	if #parts > 0 then
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end)

return PropAnim
