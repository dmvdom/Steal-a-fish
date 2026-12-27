-- Living reefs, client side (Living reefs chat): makes the server-built reefs (Map/Reefs.luau) move.
--   * sway: kelp, anemones, sea grass, sea fans and glow stalks rock gently (only near the camera)
--   * glow: lights in glowing reef pieces pulse softly
--   * fish schools: little Blender reef fish (SmallFishKit) swim in schools + loners round the zone you're in
--     and the zones either side, and dart away from you (client only, so they cost the server nothing)
--   * far reef pieces that the haze hides are not drawn
--   * low graphics (Look.isLowEnd): no sway / pulsing, fewer fish, no bubbles or light shafts, and the
--     small floor clutter is hidden
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local ReefModels = require(ReplicatedStorage.Shared.ReefModels)
local Look = require(ReplicatedStorage.Shared.Look)
local Animator = require(script.Parent.Animator)

local FISH_LEFT = "rbxassetid://77370416532846"
local FISH_RIGHT = "rbxassetid://123153781655776"

local NEAR = 140 -- studs: pieces closer than this to the camera move
local AMP = { KelpTall = 4, Anemone = 7, SeaGrass = 9, FanCoral = 3, GlowStalk = 5 } -- sway degrees
local SPEED = { KelpTall = 0.7, Anemone = 1.3, SeaGrass = 1.1, FanCoral = 0.6, GlowStalk = 0.9 }
-- pieces hidden on low graphics (small clutter), and floor tile parts hidden on low graphics
local CLUTTER = { ReefStarfish = true, ReefSeaGrass = true, ReefGlowMushroom = true, ReefBarrel = true, ReefCrate = true }
local FLOOR_CLUTTER = { ReefFloorShells = true, ReefFloorRubble = true, ReefFloorGlass = true, ReefFloorGlassWarm = true, ReefFloorPebbles = true }

local low = Look.isLowEnd()

type Swayer = { parts: { BasePart }, rel: { CFrame }, pivot: CFrame, axis: Vector3, phase: number, amp: number, speed: number, n: number }
local swayers: { [Model]: Swayer } = {}
local lights: { [PointLight]: number } = {}

local function reefFolders(): { Folder }
	local out = {}
	local map = workspace:FindFirstChild("Map")
	-- the seaweed in every base's Big Tank (Map/SeaPlants)
	local plots = map and map:FindFirstChild("Plots")
	for _, plot in plots and plots:GetChildren() or {} do
		local tank = plot:FindFirstChild("BigTank")
		local decor = tank and tank:FindFirstChild("Decor")
		if decor then
			table.insert(out, decor :: Folder)
		end
	end
	local biomes = map and map:FindFirstChild("Biomes")
	local cam = workspace.CurrentCamera
	if not biomes or not cam then
		return out
	end
	local here = Config.biomeAtZ(cam.CFrame.Position.Z)
	if not here then
		here = Config.biomeAtZ(cam.CFrame.Position.Z - 60) -- on the beach: the first zone below
	end
	if not here then
		return out
	end
	for i = here - 1, here + 1 do
		local b = Config.Biomes[i]
		if b and b.world == Config.Biomes[here].world then
			local area = biomes:FindFirstChild("Biome" .. i)
			local f = area and area:FindFirstChild("Reefs")
			if f then
				table.insert(out, f :: Folder)
			end
		end
	end
	return out
end

---------------------------------------------------------------------------
-- far reef: pieces the haze hides anyway are not drawn (they were over half of all triangles at sea).
-- The sea is cut into strips along Z; the strips round the camera are shown, the rest hidden.
-- Also hides the small clutter on low graphics.
local STRIP = 40 -- studs
local REACH, REACH_LOW = 650, 450 -- how far reef pieces are drawn
local STRIPS_A_TICK = 4 -- after a teleport the reef comes back over a few ticks, nearest strips first

local strips: { [number]: { [BasePart]: boolean } } = {} -- part -> is it small clutter
local stripOf: { [BasePart]: number } = {}
local shown: { [number]: boolean } = {}

local function dress(p: BasePart, clutter: boolean, on: boolean?)
	p.LocalTransparencyModifier = if on and not (low and clutter) then 0 else 1
end

local function addPiece(p: Instance)
	if not p:IsA("BasePart") or stripOf[p] then
		return
	end
	local parent = p.Parent
	local floor = FLOOR_CLUTTER[p.Name] == true
	if not floor and not (parent and parent:IsA("Model")) then
		return -- the sand itself stays
	end
	local k = p.Position.Z // STRIP
	local clutter = floor or (parent ~= nil and CLUTTER[parent.Name] == true)
	stripOf[p] = k
	strips[k] = strips[k] or {}
	strips[k][p] = clutter
	dress(p, clutter, shown[k])
end

local function dropPiece(p: Instance)
	local k = stripOf[p :: BasePart]
	if k then
		stripOf[p :: BasePart] = nil
		strips[k][p :: BasePart] = nil
	end
end

local function setStrip(k: number, on: boolean)
	shown[k] = if on then true else nil
	for p, clutter in strips[k] or {} do
		dress(p, clutter, on)
	end
end

local function updateStrips()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local z = cam.CFrame.Position.Z
	local reach = if low then REACH_LOW else REACH
	local mid, n = z // STRIP, reach // STRIP
	local left = STRIPS_A_TICK
	for i = 0, n do
		for _, k in { mid - i, mid + i } do
			if left > 0 and not shown[k] then
				if next(strips[k] or {}) then
					left -= 1
				end
				setStrip(k, true)
			end
		end
	end
	for k in shown do
		if left > 0 and math.abs(k - mid) > n + 1 then
			left -= 1
			setStrip(k, false)
		end
	end
end

task.spawn(function()
	local biomes = workspace:WaitForChild("Map"):WaitForChild("Biomes")
	local function watch(f: Instance)
		if f.Name == "Reefs" and f.Parent and f.Parent.Parent == biomes then
			f.DescendantAdded:Connect(addPiece)
			f.DescendantRemoving:Connect(dropPiece)
			for i, p in f:GetDescendants() do
				addPiece(p)
				if i % 1500 == 0 then
					task.wait()
				end
			end
		end
	end
	local function area(a: Instance)
		a.ChildAdded:Connect(watch)
		for _, f in a:GetChildren() do
			task.spawn(watch, f)
		end
	end
	biomes.ChildAdded:Connect(area)
	for _, a in biomes:GetChildren() do
		area(a)
	end
	while true do
		updateStrips()
		task.wait(0.05)
	end
end)

-- Every second: pick up pieces near the camera and drop far ones.
local function scan()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local n = 0
	local camPos = cam.CFrame.Position
	local seen: { [Model]: boolean } = {}
	for _, f in reefFolders() do
		for _, c in f:GetChildren() do
			n += 1
			if n % 150 == 0 then
				task.wait() -- over a few frames: about a thousand pieces at once is a small stutter
			end
			if c:IsA("Model") then
				local id = c.Name:sub(5)
				local info = ReefModels.Models[id]
				local d = (c:GetPivot().Position - camPos).Magnitude
				if info and info.sway and not low and d < NEAR then
					seen[c] = true
					local s = swayers[c]
					local kids = #c:GetChildren()
					if not s or s.n ~= kids then
						local pivot = c:GetPivot()
						local parts, rel = {}, {}
						local want = {}
						for _, n in info.sway do
							want[n] = true
						end
						for _, p in c:GetChildren() do
							if p:IsA("BasePart") and want[p.Name] then
								table.insert(parts, p)
								table.insert(rel, pivot:ToObjectSpace(p.CFrame))
							end
						end
						local a = math.random() * 2 * math.pi
						swayers[c] = {
							parts = parts,
							rel = rel,
							pivot = pivot,
							axis = Vector3.new(math.cos(a), 0, math.sin(a)),
							phase = math.random() * 10,
							amp = math.rad(c:GetAttribute("Sway") or AMP[id] or 4),
							speed = SPEED[id] or 1,
							n = kids,
						}
					end
				end
				if not low and d < NEAR + 30 then
					for _, p in c:GetChildren() do
						local l = p:FindFirstChildOfClass("PointLight")
						if l and not lights[l] and (p.Position - camPos).Magnitude < NEAR then
							lights[l] = l.Brightness
						end
					end
				end
			elseif c:IsA("BasePart") and not FLOOR_CLUTTER[c.Name] then
				for _, e in c:GetChildren() do
					if e:IsA("ParticleEmitter") and e.Name == "Bubbles" then
						e.Enabled = not low
					elseif e:IsA("Beam") then
						e.Enabled = not low
					elseif e:IsA("PointLight") and not low and (c.Position - camPos).Magnitude < NEAR and not lights[e] then
						lights[e] = e.Brightness
					end
				end
			end
		end
	end
	-- put far / gone pieces back where the server left them
	for m, s in swayers do
		if not seen[m] then
			if m.Parent then
				for k, p in s.parts do
					if p.Parent then
						p.CFrame = s.pivot * s.rel[k]
					end
				end
			end
			swayers[m] = nil
		end
	end
	for l, base in lights do
		if not l.Parent or low or (l.Parent:IsA("BasePart") and ((l.Parent :: BasePart).Position - camPos).Magnitude > NEAR + 40) then
			if l.Parent then
				l.Brightness = base
			end
			lights[l] = nil
		end
	end
end

---------------------------------------------------------------------------
-- fish schools: little Blender reef fish (ReplicatedStorage.SmallFishKit, built by
-- assets/blender/make_small_fish.py) swim in schools, plus a few loners near the floor, in the zone
-- you're in and the zones either side. Tinted from the zone's reef palette. They dart away from you
-- when you swim into them. Falls back to the old box fish if the kit isn't in the place.
---------------------------------------------------------------------------
local KIT_NAME = "SmallFishKit"
local SCHOOLERS = { "Minnow", "Minnow", "Needle", "Banded", "Tang", "Butterfly", "Angel" }
local LONERS = { "Puffer", "Puffer", "Angel", "Butterfly", "Tang" }
local FAR = 230 -- studs: schools farther than this keep swimming but are hidden and not moved
local SCARE = 10 -- studs: a school this close to your character darts away

type Fish = { model: Model, body: BasePart, tail: BasePart, bodyRel: CFrame, tailRel: CFrame, hinge: number, offset: Vector3, phase: number }
type School = { fish: { Fish }, pos: Vector3, vel: Vector3, target: Vector3, biome: number, loner: boolean, speed: number, wob: number, shown: boolean, drawn: Vector3 }
local schools: { School } = {}
local fishFolder = Instance.new("Folder")
fishFolder.Name = "ReefFishClient"
fishFolder.Parent = workspace

local function color(c: { number }?): Color3
	return if c then Color3.fromRGB(c[1], c[2], c[3]) else Color3.fromRGB(255, 160, 120)
end

local function bare(p: BasePart)
	p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
end

-- old box fish (no kit in the place)
local function boxFish(tint: Color3, scale: number): Fish
	local m = Instance.new("Model")
	m.Name = "ReefFish"
	local body = Instance.new("Part")
	body.Name = "Body"
	body.Size = Vector3.new(0.35, 0.7, 1.4) * scale
	body.Color = tint
	body.Material = Enum.Material.SmoothPlastic
	bare(body)
	for _, side in { { Enum.NormalId.Left, FISH_LEFT }, { Enum.NormalId.Right, FISH_RIGHT } } do
		local d = Instance.new("Decal")
		d.Face = side[1]
		d.Texture = side[2]
		d.Color3 = tint
		d.Parent = body
	end
	body.Parent = m
	local tail = Instance.new("Part")
	tail.Name = "Tail"
	tail.Size = Vector3.new(0.12, 0.6, 0.45) * scale
	tail.Color = tint:Lerp(Color3.new(1, 1, 1), 0.25)
	tail.Material = Enum.Material.SmoothPlastic
	bare(tail)
	tail.Parent = m
	local h = 0.7 * scale
	return { model = m, body = body, tail = tail, bodyRel = CFrame.identity, tailRel = CFrame.new(0, 0, 0.9 * scale), hinge = h, offset = Vector3.zero, phase = 0 }
end

local function kitFish(species: string, tint: Color3, accent: Color3, scale: number): Fish?
	local kit = ReplicatedStorage:FindFirstChild(KIT_NAME)
	local tpl = kit and kit:FindFirstChild("SmallFish" .. species)
	if not tpl then
		return nil
	end
	local m = tpl:Clone() :: Model
	local body = m:FindFirstChild("Body") :: BasePart?
	local tail = m:FindFirstChild("Tail") :: BasePart?
	if not body or not tail then
		m:Destroy()
		return nil
	end
	for _, p in m:GetChildren() do
		if p:IsA("BasePart") then
			local rel = p.CFrame
			p.Size *= scale
			p.CFrame = CFrame.new(rel.Position * scale) * rel.Rotation
			bare(p)
			if p.Name == "Body" or p.Name == "Tail" then
				p.Color = tint
			elseif p.Name == "Accent" then
				p.Color = accent
			end
		end
	end
	-- Accent and Eyes ride on Body, so each fish is only two moves a frame
	for _, n in { "Accent", "Eyes" } do
		local p = m:FindFirstChild(n) :: BasePart?
		if p then
			p.Anchored = false
			local w = Instance.new("WeldConstraint")
			w.Part0, w.Part1 = body, p
			w.Parent = body
		end
	end
	local hinge = (m:GetAttribute("Hinge") or 0.4) * scale
	return { model = m, body = body, tail = tail, bodyRel = body.CFrame, tailRel = tail.CFrame, hinge = hinge, offset = Vector3.zero, phase = 0 }
end

local function zoneTarget(i: number, loner: boolean): Vector3
	local b = Config.Biomes[i]
	local half = Config.MAP_HALF_WIDTH - 30
	local top = math.min(b.floorY + (if loner then 8 else 18), Config.WATER_Y - 4)
	local yLow = b.floorY + (if loner then 2 else 3)
	if b.cave then
		top = math.min(top, b.floorY + 14)
	end
	return Vector3.new(math.random() * 2 * half - half, yLow + math.random() * math.max(1, top - yLow), b.zEnd + 20 + math.random() * math.max(1, b.zStart - b.zEnd - 60))
end

local function zoneColors(i: number): ({ Color3 }, { Color3 })
	local sets = ReefModels.Zones[Config.Biomes[i].name]
	local p = sets and ReefModels.Palettes[sets[math.random(1, #sets)]]
	if not p then
		return { Color3.fromRGB(255, 160, 120) }, { Color3.fromRGB(255, 246, 236) }
	end
	return { color(p.Coral), color(p.CoralTip), color(p.Anemone), color(p.Mantle), color(p.Star), color(p.Crust) },
		{ color(p.CoralTip), color(p.Pearl), color(p.StarDots), color(p.Bulb), Color3.fromRGB(255, 246, 236) }
end

local function destroySchool(s: School)
	for _, f in s.fish do
		f.model:Destroy()
	end
	table.clear(s.fish)
end

local function makeSchool(i: number, loner: boolean): School
	local tints, accents = zoneColors(i)
	local species = if loner then LONERS[math.random(1, #LONERS)] else SCHOOLERS[math.random(1, #SCHOOLERS)]
	local slim = species == "Minnow" or species == "Needle"
	local n = if loner then 1 elseif slim then math.random(10, 16) else math.random(5, 9)
	if low and not loner then
		n = math.max(3, math.floor(n * 0.6))
	end
	local size = if loner then 0.9 + math.random() * 0.5 elseif slim then 0.6 + math.random() * 0.35 else 0.7 + math.random() * 0.45
	local tint = tints[math.random(1, #tints)]
	local accent = accents[math.random(1, #accents)]
	for _ = 1, 4 do
		if accent ~= tint then
			break
		end
		accent = accents[math.random(1, #accents)]
	end
	local spread = 1.2 + math.sqrt(n) * 1.1
	local s: School = {
		fish = {},
		pos = zoneTarget(i, loner),
		vel = Vector3.zero,
		target = zoneTarget(i, loner),
		biome = i,
		loner = loner,
		speed = if loner then 3 elseif slim then 8 else 6,
		wob = if loner then 0.3 else 0.7,
		shown = false, -- hidden until the first frame moves it into place
		drawn = Vector3.zero, -- where its fish were last put
	}
	for _ = 1, n do
		local sc = size * (0.85 + math.random() * 0.3)
		local f = kitFish(species, tint, accent, sc) or boxFish(tint, sc)
		if not loner then
			local a = math.random() * 2 * math.pi
			local r = spread * math.sqrt(math.random())
			f.offset = Vector3.new(math.cos(a) * r, (math.random() - 0.5) * spread * 0.5, math.sin(a) * r)
		end
		f.phase = math.random() * 10
		for _, p in f.model:GetChildren() do
			if p:IsA("BasePart") then
				p.LocalTransparencyModifier = 1
			end
		end
		f.model.Parent = fishFolder
		table.insert(s.fish, f)
	end
	return s
end

local function clearSchools()
	for _, s in schools do
		destroySchool(s)
	end
	table.clear(schools)
end

local function hasReefs(i: number): boolean
	local map = workspace:FindFirstChild("Map")
	local area = map and map:FindFirstChild("Biomes") and map.Biomes:FindFirstChild("Biome" .. i)
	return area ~= nil and area:FindFirstChild("Reefs") ~= nil
end

-- how many schools / loners each zone near you should have
local function wanted(here: number): { [string]: number }
	local out = {}
	out[here .. ":s"] = if low then 4 else 10
	out[here .. ":l"] = if low then 2 else 6
	if not low then
		for _, j in { here - 1, here + 1 } do
			local b = Config.Biomes[j]
			if b and b.world == Config.Biomes[here].world and hasReefs(j) then
				out[j .. ":s"] = 4
				out[j .. ":l"] = 2
			end
		end
	end
	return out
end

local function syncSchools(here: number?)
	if not here then
		clearSchools()
		return
	end
	local want = wanted(here)
	local have: { [string]: number } = {}
	for k = #schools, 1, -1 do
		local s = schools[k]
		local key = s.biome .. (if s.loner then ":l" else ":s")
		have[key] = (have[key] or 0) + 1
		if have[key] > (want[key] or 0) then
			destroySchool(s)
			table.remove(schools, k)
			have[key] -= 1
		end
	end
	for key, n in want do
		local i = tonumber(key:match("^(%-?%d+)")) :: number
		local loner = key:sub(-1) == "l"
		for _ = (have[key] or 0) + 1, n do
			table.insert(schools, makeSchool(i, loner))
			task.wait() -- one a frame: a whole zone of fish at once made the game hitch at every border
		end
	end
end

local currentBiome: number? = nil
local function updateBiome()
	local cam = workspace.CurrentCamera
	local p = cam and cam.CFrame.Position
	local i: number? = nil
	-- underwater, or just above the sea / on the beach looking out (fish show through the water)
	if p and p.Y < Config.WATER_Y + 60 then
		i = Config.biomeAtZ(p.Z) or Config.biomeAtZ(p.Z - 60)
	end
	if i and not hasReefs(i) then
		i = nil
	end
	if i ~= currentBiome then
		currentBiome = i
		syncSchools(i)
	end
end

---------------------------------------------------------------------------
-- per frame
---------------------------------------------------------------------------
local parts: { BasePart } = {}
local cfs: { CFrame } = {}
local pulse, odd = 0, false
RunService.Heartbeat:Connect(function(dt)
	local t = os.clock()
	table.clear(parts)
	table.clear(cfs)
	odd = not odd
	if not low then
		for _, s in swayers do
			local dist, seen = Animator.seen(s.pivot.Position, 30)
			if not seen or (dist > 70 and odd) then
				continue -- nobody sees it move
			end
			local rot = CFrame.fromAxisAngle(s.axis, s.amp * math.sin(t * s.speed + s.phase))
			local top = s.pivot * rot
			for k, p in s.parts do
				table.insert(parts, p)
				table.insert(cfs, top * s.rel[k])
			end
		end
		pulse += dt
		if pulse > 0.1 then
			pulse = 0
			for l, base in lights do
				l.Brightness = base * (0.75 + 0.25 * math.sin(t * 1.7 + base * 3))
			end
		end
	end
	local cam = workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	local char = Players.LocalPlayer.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	local rp = root and root.Position
	local half = Config.MAP_HALF_WIDTH - 10
	for _, s in schools do
		local b = Config.Biomes[s.biome]
		local to = s.target - s.pos
		if to.Magnitude < 5 then
			s.target = zoneTarget(s.biome, s.loner)
			to = s.target - s.pos
		end
		local want = to.Unit * s.speed
		local rate = 0.8
		if rp then
			local away = s.pos - rp
			if away.Magnitude < SCARE then
				-- dart away from the player, then pick somewhere new to go
				want = (if away.Magnitude > 0.1 then away.Unit else Vector3.xAxis) * s.speed * 2.5
				rate = 4
				s.target = zoneTarget(s.biome, s.loner)
			end
		end
		s.vel = s.vel:Lerp(want, math.min(1, dt * rate))
		local np = s.pos + s.vel * dt
		s.pos = Vector3.new(math.clamp(np.X, -half, half), math.clamp(np.Y, b.floorY + 1.5, Config.WATER_Y - 2.5), np.Z)
		local show = (s.pos - camPos).Magnitude < FAR
		local new = show and not s.shown
		if show ~= s.shown then
			s.shown = show
			for _, f in s.fish do
				for _, p in f.model:GetChildren() do
					if p:IsA("BasePart") then
						p.LocalTransparencyModifier = if show then 0 else 1
					end
				end
			end
		end
		if not show then
			continue
		end
		-- off screen, both where it is and where it was last drawn: it keeps swimming without being moved
		if not new and not select(2, Animator.seen(s.pos, 10)) and not select(2, Animator.seen(s.drawn, 10)) then
			continue
		end
		s.drawn = s.pos
		local v = s.vel
		local dir = Vector3.new(v.X, v.Y * 0.4, v.Z)
		dir = if dir.Magnitude > 0.05 then dir.Unit else -Vector3.zAxis
		local head = CFrame.lookAt(Vector3.zero, dir)
		local beat = 5 + s.vel.Magnitude * 0.8
		for _, f in s.fish do
			local wob = Vector3.new(math.sin(t * 1.3 + f.phase) * s.wob, math.sin(t * 0.9 + f.phase * 2) * s.wob * 0.5, math.cos(t * 1.1 + f.phase) * s.wob)
			local pos = s.pos + head:VectorToWorldSpace(f.offset) + wob
			local wig = math.sin(t * beat + f.phase) * 0.55
			local cf = CFrame.lookAt(pos, pos + dir) * CFrame.Angles(0, -wig * 0.12, 0)
			table.insert(parts, f.body)
			table.insert(cfs, cf * f.bodyRel)
			table.insert(parts, f.tail)
			table.insert(cfs, cf * CFrame.new(0, 0, f.hinge) * CFrame.Angles(0, wig, 0) * CFrame.new(0, 0, -f.hinge) * f.tailRel)
		end
	end
	if #parts > 0 then
		workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
	end
end)

task.spawn(function()
	while true do
		local ok, err = pcall(function()
			scan()
			updateBiome()
		end)
		if not ok then
			warn("[Reefs client] " .. tostring(err))
		end
		task.wait(1)
	end
end)

UserSettings():GetService("UserGameSettings"):GetPropertyChangedSignal("SavedQualityLevel"):Connect(function()
	local was = low
	low = Look.isLowEnd()
	if was ~= low then
		clearSchools()
		currentBiome = nil
		table.clear(swayers)
		for k in strips do
			setStrip(k, shown[k] == true)
		end
	end
end)

return {}
