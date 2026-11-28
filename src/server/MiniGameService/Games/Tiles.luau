-- Jelly Drop in the Jellyfish Bloom: three floors of round jelly tiles on a hex grid. A tile you
-- step on wobbles for 0.6 s, then pops. Falling lands you on the floor below; fall through all
-- three and you're out. Tiles start popping on their own after a while, and in the last 30 s the
-- edge rings melt away. Last one standing (or anyone who survives the whole round) gets gold.
-- Spring Shell lets you jump up through a hole; Bubble Shield stops tiles popping under you.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Tiles = {} -- (Jellyfish Bloom)

local rng = Random.new()
local CRACK_TIME = 0.6
local COLORS = { Color3.fromRGB(255, 140, 220), Color3.fromRGB(170, 120, 255), Color3.fromRGB(110, 200, 255) }
local NEIGHBOURS = { { 0, 0 }, { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, -1 }, { -1, 1 } }

type Tile = { part: BasePart, state: string, t: number, layer: number, ring: number, q: number, r: number }

local function key(layer: number, q: number, r: number): string
	return layer .. ":" .. q .. ":" .. r
end

function Tiles.prepare(round)
	local T = Layout.tiles
	local grid: { [string]: Tile } = {}
	local folder = Instance.new("Folder")
	folder.Name = "Tiles"
	for layer = 1, #T.layers do
		for _, c in Layout.tileCoords() do
			local q, r, ringN = c[1], c[2], c[3]
			local part = Instance.new("Part")
			part.Name = "Tile"
			part.Shape = Enum.PartType.Cylinder
			part.Size = Vector3.new(T.thickness, T.radius * 2, T.radius * 2)
			part.CFrame = CFrame.new(Layout.tileCenter(layer, q, r)) * CFrame.Angles(0, 0, math.rad(90))
			part.Color = COLORS[layer]:Lerp(Color3.new(1, 1, 1), (ringN % 2) * 0.22)
			part.Material = Enum.Material.Glass
			part.Transparency = 0.12
			part.Anchored = true
			part.TopSurface = Enum.SurfaceType.Smooth
			part.BottomSurface = Enum.SurfaceType.Smooth
			part.Parent = folder
			grid[key(layer, q, r)] = { part = part, state = "ok", t = 0, layer = layer, ring = ringN, q = q, r = r }
		end
	end
	folder.Parent = round.folder
	round.tiles = grid
end

function Tiles.spawn(round, i: number, n: number): CFrame
	-- spread players over the top floor, on the inner rings
	local spots = {}
	for _, c in Layout.tileCoords() do
		if c[3] <= 3 then
			table.insert(spots, c)
		end
	end
	local c = if n == 1 then { 0, 0 } else spots[math.floor((i - 1) * #spots / n) + 1]
	local p = Layout.tileCenter(1, c[1], c[2]) + Vector3.new(0, 4, 0)
	local centre = round.zone.arena.Position
	if Vector3.new(p.X - centre.X, 0, p.Z - centre.Z).Magnitude < 0.5 then
		return CFrame.new(p) * round.zone.arena.Rotation
	end
	return CFrame.lookAt(p, Vector3.new(centre.X, p.Y, centre.Z))
end

function Tiles.inBounds(round, pos: Vector3): boolean
	return (pos - round.zone.arena.Position).Magnitude < 260
end

local function crack(tile: Tile)
	if tile.state ~= "ok" then
		return
	end
	tile.state = "crack"
	tile.t = os.clock()
	tile.part.Color = Color3.fromRGB(255, 255, 255)
	tile.part.Transparency = 0.05
	-- wobble: a quick bob while it turns red
	TweenService:Create(tile.part, TweenInfo.new(CRACK_TIME, Enum.EasingStyle.Linear), { Color = Color3.fromRGB(255, 70, 90) }):Play()
	TweenService:Create(tile.part, TweenInfo.new(CRACK_TIME / 4, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, 1, true), { CFrame = tile.part.CFrame - Vector3.new(0, 0.35, 0) }):Play()
end

function Tiles.run(round)
	local T = Layout.tiles
	local grid = round.tiles
	local arena = round.zone.arena
	local bottom = arena.Position.Y + T.layers[#T.layers] - 22
	local started = #round.players
	local coords = Layout.tileCoords()
	Powerups.startSpawner(round, { "Spring", "Shield", "Turbo" }, function()
		for _ = 1, 20 do
			local c = coords[rng:NextInteger(1, #coords)]
			local tile = grid[key(rng:NextInteger(1, #T.layers), c[1], c[2])]
			if tile and tile.state == "ok" and tile.ring <= 4 then
				return tile.part.Position + Vector3.new(0, T.thickness / 2, 0)
			end
		end
		return Layout.tileCenter(1, 0, 0)
	end, 6, 3)

	local nextAuto = os.clock() + 18
	local MELT = { { 5, 30 }, { 4, 20 }, { 3, 10 } } -- ring, seconds left when it melts
	local melted = {}
	while round:timeLeft() > 0 do
		task.wait(0.08)
		local now = os.clock()
		-- tiles under players wobble and pop
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			if not hrp then
				continue
			end
			if hrp.Position.Y < bottom then
				Powerups.emote(p, "Flail")
				round:eliminate(p, "You fell through the jelly!")
				continue
			end
			if Powerups.has(p, "Shield") then
				continue
			end
			local rel = arena:PointToObjectSpace(hrp.Position)
			local q, r = Layout.tileAt(rel.X, rel.Z)
			for layer, ly in T.layers do
				local feet = rel.Y - 3
				if feet > ly - 1.5 and feet < ly + 2.5 then
					for _, n in NEIGHBOURS do
						local tile = grid[key(layer, q + n[1], r + n[2])]
						if tile and tile.state == "ok" then
							local x, z = Layout.tileXZ(tile.q, tile.r)
							if Vector2.new(x - rel.X, z - rel.Z).Magnitude < T.radius + 1 then
								crack(tile)
							end
						end
					end
				end
			end
		end
		-- after a while tiles pop on their own, faster and faster
		local left = round:timeLeft()
		if now >= nextAuto then
			local elapsed = round.duration - left
			nextAuto = now + math.max(0.3, 1.3 - elapsed / 90)
			for _ = 1, 1 + math.floor(elapsed / 30) do
				local c = coords[rng:NextInteger(1, #coords)]
				local tile = grid[key(rng:NextInteger(1, #T.layers), c[1], c[2])]
				if tile then
					crack(tile)
				end
			end
		end
		-- the last 30 s: the edge rings melt away
		for _, m in MELT do
			local ringN, at = m[1], m[2]
			if not melted[ringN] and left <= at then
				melted[ringN] = true
				round:fire("melt", { ring = ringN })
				for _, tile in grid do
					if tile.ring == ringN then
						task.delay(rng:NextNumber(0, 1.2), crack, tile)
					end
				end
			end
		end
		for _, tile in grid do
			if tile.state == "crack" and now - tile.t >= CRACK_TIME then
				tile.state = "gone"
				tile.part.CanCollide = false
				TweenService:Create(tile.part, TweenInfo.new(0.6, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Transparency = 1, CFrame = tile.part.CFrame - Vector3.new(0, 10, 0) }):Play()
			end
		end
		local alive = round:activeCount()
		if (started >= 2 and alive <= 1) or alive == 0 then
			break
		end
		local board = {}
		for _, p in round.players do
			table.insert(board, { name = p.DisplayName, value = if round.active[p] then "standing" else string.format("%ds", math.floor(round.outAt[p] or 0)), sort = if round.active[p] then 1e6 else (round.outAt[p] or 0) })
		end
		table.sort(board, function(a, b)
			return a.sort > b.sort
		end)
		for _, p in round.players do
			if p.Parent then
				local hrp = Powerups.hrp(p)
				local floor = "-"
				if hrp and round.active[p] then
					local y = arena:PointToObjectSpace(hrp.Position).Y - 3
					floor = if y > T.layers[1] - 3 then "Top floor" elseif y > T.layers[2] - 3 then "Middle floor" else "Bottom floor!"
				end
				Net.MiniGame:FireClient(p, "state", { timeLeft = left, board = board, stat = if round.active[p] then floor else "You're out - watch the rest!", mine = string.format("%d still standing", alive) })
			end
		end
	end
	local results = {}
	local full = round.duration
	for _, p in round.players do
		local alive = round.active[p]
		local lasted = if alive then full - math.max(0, round:timeLeft()) else (round.outAt[p] or 0)
		local tier = if alive then "Gold" elseif lasted >= full * 0.6 then "Silver" else "Bronze"
		table.insert(results, { player = p, value = if alive then 1e6 else lasted, text = if alive then "survived!" else string.format("%ds", math.floor(lasted)), tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	return results
end

return Tiles
