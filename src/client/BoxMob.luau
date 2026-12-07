-- Box-mobs: blocky creatures made in Blender (one box per body part, pivot at its joint) that
-- play Blender-made clips on this client. Shared by every box-mob (turtle guardians now, the
-- Loch Ness boss and the rest later), so there is only one clip player in the game.
--
-- Clip tables (e.g. shared/TurtleClips.luau, written by assets/blender/make_*.py):
--   Rig    = { Box = { Joint = {x,y,z}, Parent = "Box"|nil, Size = {..}, Offset = {..} } }
--   Cycles = { Name = { Seconds, Frames, Root = {6 per frame}, Bones = { Box = {3 per frame} } } }
--   Once   = { Name = { Seconds, Frames, Hit?, Root, Bones } }   (plays once, then holds)
-- Templates (the imported meshes + pixel textures) live in ReplicatedStorage.MobModels.<Name>:
-- one MeshPart per box, named after the box, model pivot (0, 0, 0) under the belly, front = -Z.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared

local BoxMob = {}

-- species -> template name + clip table
-- fit = extra size factor on top of the Mobs spec scale (that scale was tuned for the voxel sprite)
local SPECIES: { [string]: { template: string, clips: string, fit: number? } } = {
	["Giant Sea Turtle"] = { template = "SeaTurtle", clips = "TurtleClips" },
	["Astro Turtle"] = { template = "AstroTurtle", clips = "TurtleClips" },
	["Great White Shark"] = { template = "Shark", clips = "SharkClips" }, -- the Shark Chase thumbnail sharks
	["Megalodon"] = { template = "Megalodon", clips = "SharkClips" },
	-- assets/blender/make_crabs.py: thick box crabs in place of the flat voxel crab sprites
	["Coconut Crab"] = { template = "CoconutCrab", clips = "CrabClips" },
	["Nebula Crab"] = { template = "NebulaCrab", clips = "CrabClips" },
	["Japanese Spider Crab"] = { template = "SpiderCrab", clips = "SpiderCrabClips", fit = 0.85 },
	["Sprinkle Crab"] = { template = "SprinkleCrab", clips = "SpiderCrabClips", fit = 0.85 },
	["Captain Clamjaw"] = { template = "Clamjaw", clips = "ClamjawClips" }, -- Boss Lagoon (client/BossMob)
	["The Lantern Matriarch"] = { template = "Matriarch", clips = "MatriarchClips" }, -- Boss Lagoon (client/BossMob)
	["Old Tidewyrm"] = { template = "Tidewyrm", clips = "TidewyrmClips" }, -- Boss Lagoon (client/BossMob)
	["Loch Ness Monster"] = { template = "LochNess", clips = "NessieClips", fit = 0.6 }, -- Abyssal Trench egg boss (~40 studs long)
}

local FADE = 0.22 -- seconds to blend from one clip to the next

local clipCache: { [string]: any } = {}
local function clipsOf(name: string): any?
	if clipCache[name] == nil then
		local mod = Shared:FindFirstChild(name)
		local ok, data = false, nil
		if mod then
			ok, data = pcall(require, mod)
		end
		clipCache[name] = if ok and type(data) == "table" then data else false
	end
	return clipCache[name] or nil
end

local function templateOf(name: string): Model?
	local folder = ReplicatedStorage:FindFirstChild("MobModels")
	local t = folder and folder:FindFirstChild(name)
	return if t and t:IsA("Model") then t else nil
end

-- True when this species has a box-mob template and clips (otherwise use the voxel sprite).
function BoxMob.has(species: string): boolean
	local s = SPECIES[species]
	return s ~= nil and templateOf(s.template) ~= nil and clipsOf(s.clips) ~= nil
end

local function v3(t: { number }, s: number): Vector3
	return Vector3.new(t[1], t[2], t[3]) * s
end

type Track = { name: string, clip: any, once: boolean, t: number }
export type Mob = {
	model: Model,
	root: BasePart,
	height: number,
	play: (Mob, string) -> (),
	playOnce: (Mob, string, string?) -> (),
	step: (Mob, number, CFrame) -> (),
	current: (Mob) -> string,
}

-- Builds a box-mob and its clip player. `scale` multiplies the template (1 = Blender size).
function BoxMob.build(species: string, scale: number?): (Model, any)
	local s = SPECIES[species]
	local template = templateOf(s.template) :: Model
	local data = clipsOf(s.clips)
	local k = (scale or 1) * (s.fit or 1)

	local model = Instance.new("Model")
	model.Name = species
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(0.5, 0.5, 0.5)
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.Parent = model
	model.PrimaryPart = root

	local parts: { BasePart } = {}
	local names: { string } = {}
	local rest: { CFrame } = {}
	local top = 0
	for _, src in template:GetChildren() do
		if src:IsA("BasePart") and data.Rig[src.Name] then
			local p = src:Clone()
			local rel = src.CFrame -- templates sit at the origin, so this is model space
			p.Size = src.Size * k
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.CastShadow = true
			p.CFrame = rel.Rotation + rel.Position * k
			p.Parent = model
			table.insert(parts, p)
			table.insert(names, src.Name)
			table.insert(rest, rel.Rotation + rel.Position * k)
			top = math.max(top, (rel.Position.Y + src.Size.Y / 2) * k)
		end
	end

	local rig = data.Rig
	local fps = data.Fps or 30
	local joints: { [string]: Vector3 } = {}
	for box, r in rig do
		joints[box] = v3(r.Joint, k)
	end

	local mob = { model = model, root = root, height = top }
	local cur: Track? = nil
	local prev: Track? = nil
	local fade = 1
	local after: string? = nil

	local function find(name: string): (any, boolean)
		if data.Cycles[name] then
			return data.Cycles[name], false
		end
		return data.Once and data.Once[name], true
	end

	-- Reads one clip at time t: root values (6) and each bone's (3), blended between frames.
	local function sample(track: Track, out: { [string]: { number } })
		local clip = track.clip
		local n = clip.Frames
		local f = track.t * fps
		local i0, i1, a
		if track.once then
			f = math.min(f, n - 1)
			i0 = math.floor(f)
			i1 = math.min(i0 + 1, n - 1)
		else
			f = f % n
			i0 = math.floor(f)
			i1 = (i0 + 1) % n
		end
		a = f - math.floor(f)
		local r = {}
		for c = 1, 6 do
			local x0 = clip.Root[i0 * 6 + c] or 0
			local x1 = clip.Root[i1 * 6 + c] or 0
			r[c] = x0 + (x1 - x0) * a
		end
		out.__root = r
		for box, arr in clip.Bones do
			local b = {}
			for c = 1, 3 do
				local x0 = arr[i0 * 3 + c] or 0
				local x1 = arr[i1 * 3 + c] or 0
				b[c] = x0 + (x1 - x0) * a
			end
			out[box] = b
		end
	end

	function mob.current(_self): string
		return if cur then cur.name else ""
	end

	local function start(name: string, once: boolean)
		local clip, isOnce = find(name)
		if not clip then
			return
		end
		prev = cur
		cur = { name = name, clip = clip, once = once or isOnce, t = 0 }
		fade = if prev then 0 else 1
	end

	-- Loops a cycle (Swim, Chase, Idle, Sleep...). Does nothing if it's already playing.
	function mob.play(_self, name: string)
		after = nil
		if cur and cur.name == name then
			return
		end
		start(name, false)
	end

	-- Plays a one-shot (Attack, Wake...) and then loops `thenLoop` (or the loop it interrupted).
	function mob.playOnce(_self, name: string, thenLoop: string?)
		local back = thenLoop or (if cur and not cur.once then cur.name else nil)
		start(name, true)
		after = back
	end

	local poseA: { [string]: any } = {}
	local poseB: { [string]: any } = {}
	local cfs: { CFrame } = {}
	local T: { [string]: CFrame } = {}

	-- Advances the clips by dt and poses every box under `base` (the model's pivot in the world).
	function mob.step(_self, dt: number, base: CFrame)
		if not cur then
			return
		end
		cur.t += dt
		if prev then
			prev.t += dt
			fade = math.min(1, fade + dt / FADE)
			if fade >= 1 then
				prev = nil
			end
		end
		if cur.once and after and cur.t >= cur.clip.Seconds then
			local nextLoop = after
			after = nil
			start(nextLoop, false)
		end
		table.clear(poseA)
		sample(cur, poseA)
		local pose = poseA
		if prev and fade < 1 then
			table.clear(poseB)
			sample(prev, poseB)
			-- blend old -> new
			local mixed = {}
			for key, va in poseA do
				local vb = poseB[key]
				if vb then
					local m = {}
					for c = 1, #va do
						m[c] = vb[c] + (va[c] - vb[c]) * fade
					end
					mixed[key] = m
				else
					mixed[key] = va
				end
			end
			pose = mixed
		end
		-- forward kinematics: each box turns at its joint, on top of its parent's turn
		table.clear(T)
		local function solve(box: string): CFrame
			local done = T[box]
			if done then
				return done
			end
			local r = rig[box]
			local j = joints[box]
			local cf
			if r.Parent == nil then
				local rv = pose.__root or { 0, 0, 0, 0, 0, 0 }
				cf = CFrame.new(j + Vector3.new(rv[1], rv[2], rv[3]) * k) * CFrame.Angles(rv[4], rv[5], rv[6]) * CFrame.new(-j)
			else
				local b = pose[box]
				local turn = if b then CFrame.Angles(b[1], b[2], b[3]) else CFrame.identity
				cf = solve(r.Parent) * CFrame.new(j) * turn * CFrame.new(-j)
			end
			T[box] = cf
			return cf
		end
		for i, box in names do
			cfs[i] = base * solve(box) * rest[i]
		end
		root.CFrame = base
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end

	-- the moment a one-shot's bite lands (seconds in), for effects
	mob.hitTime = function(name: string): number?
		local clip = data.Once and data.Once[name]
		return clip and clip.Hit
	end

	mob:play("Idle")
	return model, mob
end

return BoxMob
