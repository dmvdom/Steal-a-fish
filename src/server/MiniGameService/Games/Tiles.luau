-- Jelly Drop in the Jellyfish Bloom: three floors of round jelly tiles on a hex grid. A tile you
-- step on wobbles for 0.6 s, then pops. Falling lands you on the floor below; fall through all
-- three and you're out. Tiles start popping on their own after a while, and in the last 30 s the
-- edge rings melt away. Last one standing (or anyone who survives the whole round) gets gold.
-- Spring Shell lets you jump up through a hole; Bubble Shield stops tiles popping under you.
--   * QUEEN JELLY floats up twice a round and slams one wedge of the top or middle floor: its tiles
--     glow for QUEEN_WARN seconds, then fall together. Never the bottom floor, never the middle ring.
--   * Jelly Star: whoever has one gets one saving bounce instead of falling out.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local Tiles = {} -- (Jellyfish Bloom)

local rng = Random.new()
local CRACK_TIME = 0.6
local QUEEN_AT = { 20, 46 } -- seconds into the round
local QUEEN_WARN = 2.8 -- seconds the wedge glows before it falls (you cross half of it in 1 s)
local QUEEN_RINGS = { 2, 5 } -- the wedge covers these rings; the middle always stays
local STAR_FIRST, STAR_EVERY = 10, 20 -- seconds
local STAR_LIFE = 14 -- then it turns up somewhere else
local STAR_REACH = 6
local STAR_COLOR = Color3.fromRGB(255, 225, 90)
local COLORS = { Color3.fromRGB(255, 140, 220), Color3.fromRGB(170, 120, 255), Color3.fromRGB(110, 200, 255) }
local NEIGHBOURS = { { 0, 0 }, { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 }, { 1, -1 }, { -1, 1 } }

type Tile = { home: CFrame, color: Color3, part: BasePart, state: string, t: number, layer: number, ring: number, q: number, r: number }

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
			grid[key(layer, q, r)] = { home = part.CFrame, color = part.Color, part = part, state = "ok", t = 0, layer = layer, ring = ringN, q = q, r = r }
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

-- a fresh tile again (the Jelly Star needs something to land on)
local function restore(tile: Tile)
	local pop = tile.state == "gone"
	tile.state = "ok"
	TweenService:Create(tile.part, TweenInfo.new(if pop then 0.2 else 0.05), { CFrame = tile.home, Color = STAR_COLOR, Transparency = 0.05 }):Play()
	tile.part.CanCollide = true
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

	-- which floor someone is on (1 top .. 3 bottom)
	local function layerOf(hrp: BasePart): number
		local y = arena:PointToObjectSpace(hrp.Position).Y - 3
		return if y > T.layers[1] - 3 then 1 elseif y > T.layers[2] - 3 then 2 else 3
	end

	-- Queen Jelly
	local begun = os.clock()
	local visits = 0
	local slam: { at: number, tiles: { Tile }, layer: number, angle: number, pos: Vector3 }? = nil
	local function callQueen(now: number)
		local onLayer = { 0, 0 }
		for _, p in round.players do
			local hrp = round.active[p] and Powerups.hrp(p)
			local l = if hrp then layerOf(hrp) else 3
			if l < 3 then
				onLayer[l] += 1
			end
		end
		-- the busier of the two upper floors; with everyone at the bottom it's just a show overhead
		local layer = if onLayer[1] >= onLayer[2] and onLayer[1] > 0 then 1 else 2
		local wedge = rng:NextInteger(0, 5)
		local tiles = {}
		for _, tile in grid do
			if tile.layer == layer and tile.ring >= QUEEN_RINGS[1] and tile.ring <= QUEEN_RINGS[2] and tile.state == "ok" then
				local x, z = Layout.tileXZ(tile.q, tile.r)
				if math.floor((math.atan2(z, x) + 0.001) % (math.pi * 2) / (math.pi / 3)) % 6 == wedge then
					tile.state = "queen"
					table.insert(tiles, tile)
					TweenService:Create(tile.part, TweenInfo.new(QUEEN_WARN / 6, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, 5, true), { Color = Color3.fromRGB(255, 60, 160), Transparency = 0 }):Play()
				end
			end
		end
		local angle = (wedge + 0.5) * math.pi / 3
		local r = T.pitch * 3.4
		local pos = arena:PointToWorldSpace(Vector3.new(math.cos(angle) * r, T.layers[layer], math.sin(angle) * r))
		slam = { at = now + QUEEN_WARN, tiles = tiles, layer = layer, angle = angle, pos = pos }
		round:fireNear("queenwarn", { pos = pos, angle = angle, layer = layer, seconds = QUEEN_WARN })
	end

	-- Jelly Stars
	local stars: { { id: number, pos: Vector3, born: number } } = {}
	local hasStar: { [Player]: boolean } = {}
	local starId = 0
	local nextStar = begun + STAR_FIRST
	local maxStars = 1 + #round.players // 5
	local function putStar(now: number)
		for _ = 1, 30 do
			local c = coords[rng:NextInteger(1, #coords)]
			local layer = rng:NextInteger(1, #T.layers)
			-- on a floor somebody is on, so it can be reached
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and rng:NextNumber() < 0.5 then
					layer = layerOf(hrp)
				end
			end
			local tile = grid[key(layer, c[1], c[2])]
			if tile and tile.state == "ok" and tile.ring <= 3 then
				starId += 1
				local pos = tile.home.Position + Vector3.new(0, 4, 0)
				table.insert(stars, { id = starId, pos = pos, born = now })
				round:fireNear("jellystar", { id = starId, pos = pos })
				return
			end
		end
	end
	local function saveWithStar(p: Player, hrp: BasePart)
		hasStar[p] = nil
		local rel = arena:PointToObjectSpace(hrp.Position)
		local best: Tile? = nil
		local bestD = math.huge
		for _, tile in grid do
			if tile.layer == #T.layers and tile.ring <= 4 and tile.state ~= "queen" then
				local x, z = Layout.tileXZ(tile.q, tile.r)
				local d = Vector2.new(x - rel.X, z - rel.Z).Magnitude + (if tile.state == "ok" then 0 else 30)
				if d < bestD then
					best, bestD = tile, d
				end
			end
		end
		if best then
			restore(best)
			local land = best.home.Position
			local from = hrp.Position
			round:respawn(p, CFrame.new(land + Vector3.new(0, 9, 0)) * hrp.CFrame.Rotation)
			Powerups.emote(p, "PowerUp", 0.9)
			round:fireNear("starsave", { id = p.UserId, name = p.DisplayName, from = from, pos = land })
		end
	end
	local lastTwo = false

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
				if hasStar[p] then
					saveWithStar(p, hrp)
					continue
				end
				Powerups.emote(p, "Flail")
				round:fireNear("jellyfall", { id = p.UserId, name = p.DisplayName, pos = hrp.Position })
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
		-- the Queen comes, and lands
		if visits < #QUEEN_AT and now - begun >= QUEEN_AT[visits + 1] then
			visits += 1
			callQueen(now)
		end
		if slam and now >= slam.at then
			local s = slam
			slam = nil
			for _, tile in s.tiles do
				tile.state = "crack"
				tile.t = -math.huge -- falls right now, all together
			end
			round:fireNear("queenslam", { pos = s.pos, angle = s.angle, layer = s.layer })
		end
		-- stars
		if now >= nextStar then
			nextStar = now + STAR_EVERY
			if #stars < maxStars then
				putStar(now)
			end
		end
		for i = #stars, 1, -1 do
			local s = stars[i]
			local taker: Player? = nil
			for _, p in round.players do
				local hrp = round.active[p] and not hasStar[p] and Powerups.hrp(p)
				if hrp and (hrp.Position - s.pos).Magnitude < STAR_REACH then
					taker = p
					break
				end
			end
			if taker then
				hasStar[taker] = true
				table.remove(stars, i)
				round:fireNear("jellystargone", { id = s.id, by = taker.UserId, pos = s.pos })
			elseif now - s.born > STAR_LIFE then
				table.remove(stars, i)
				round:fireNear("jellystargone", { id = s.id, by = 0, pos = s.pos })
				nextStar = math.min(nextStar, now + 1.5)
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
		if alive == 2 and started >= 3 and not lastTwo then
			lastTwo = true
			local ids, names = {}, {}
			for _, p in round.players do
				if round.active[p] then
					table.insert(ids, p.UserId)
					table.insert(names, p.DisplayName)
				end
			end
			round:fireNear("lasttwo", { a = ids[1], b = ids[2], nameA = names[1], nameB = names[2] })
		end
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
			if p.Parent and not round.left[p] then
				local hrp = Powerups.hrp(p)
				local floor = "-"
				if hrp and round.active[p] then
					floor = ({ "Top floor", "Middle floor", "Bottom floor!" })[layerOf(hrp)]
					if hasStar[p] then
						floor ..= "  + JELLY STAR"
					end
				end
				Net.MiniGame:FireClient(p, "state", { g = round.id, timeLeft = left, board = board, stat = if round.active[p] then floor else "You're out - watch the rest!", mine = string.format("%d still standing", alive), alive = alive, star = hasStar[p] == true, floor = if hrp and round.active[p] then layerOf(hrp) else 0 })
			end
		end
	end
	do
		local last: Player? = nil
		for _, p in round.players do
			if round.active[p] then
				last = p
			end
		end
		local hrp = last and Powerups.hrp(last)
		round.finale = {
			won = last ~= nil,
			reason = if last == nil then "Everybody fell through the jelly!" elseif started >= 2 and round:activeCount() == 1 then "Last one standing!" else "You outlasted the jelly!",
			pos = if hrp then hrp.Position else Layout.tileCenter(1, 0, 0),
		}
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
