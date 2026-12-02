-- Boss Lagoon: a co-op boss fight (3 minutes, up to 12 players). Nobody has weapons: you dodge
-- the boss's moves, then hit its weak spot while it's stunned. Health is shared; getting hit
-- sends you to the respawn rock for a few seconds (nobody is knocked out). Gifts go by how much
-- you helped (weak-spot hits + thief crabs tagged).
--
-- Like the guardians, the server moves the boss and decides every warning and hit. Each boss in
-- BOSSES has a body (a greybox model for now; Blender box-mobs come later) and a brain that
-- runs one attack cycle at a time using the fight API below.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage.Shared.Config)
local Layout = require(ReplicatedStorage.Shared.MGLayout)
local Net = require(script.Parent.Parent.Parent.Net)
local Powerups = require(script.Parent.Parent.Powerups)

local MG = Config.MiniGames
local B = MG.boss
local Boss = {}
local rng = Random.new()
local rgb = Color3.fromRGB

local function part(parent: Instance, name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material?, shape: Enum.PartType?): BasePart
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = mat or Enum.Material.SmoothPlastic
	p.Shape = shape or Enum.PartType.Block
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

local function followHost(parent: Instance, name: string, prop: string, scale: number, cf: CFrame, clip: string): BasePart
	local h = part(parent, name, Vector3.new(1, 1, 1), cf, Color3.new(1, 1, 1))
	h.Transparency = 1
	h:SetAttribute("FollowProp", prop)
	h:SetAttribute("FollowClip", clip)
	h:SetAttribute("FollowScale", scale)
	h:SetAttribute("FollowSmooth", 12)
	CollectionService:AddTag(h, "MGFollow")
	return h
end

---------------------------------------------------------------------------
-- Captain Clamjaw: a giant hermit crab wearing a sunken ship's bow as its shell
---------------------------------------------------------------------------
local WOOD, WOOD_D, CRAB, CRAB_L = rgb(130, 85, 50), rgb(95, 60, 35), rgb(215, 85, 45), rgb(255, 150, 100)

-- the box-mob is drawn this much bigger than the greybox (you asked for a bigger boss); the
-- hit areas stay the greybox's, only the weak spot on its back follows the bigger model
local CLAMJAW_SCALE = 1.4

-- greybox body: parts placed relative to a pivot at the floor, front = -Z
local function clamjawBody(parent: Instance): Model
	local m = Instance.new("Model")
	m.Name = "Clamjaw"
	local core = part(m, "Core", Vector3.new(1, 1, 1), CFrame.new(), Color3.new(1, 1, 1))
	core.Transparency = 1
	m.PrimaryPart = core
	for _, side in { -1, 1 } do
		for _, zz in { -3, 0, 3 } do
			part(m, "Leg", Vector3.new(1.3, 3.4, 1.3), CFrame.new(side * 5.4, 1.7, zz) * CFrame.Angles(0, 0, math.rad(side * -18)), CRAB)
		end
		part(m, "EyeStalk", Vector3.new(0.6, 3, 0.6), CFrame.new(side * 2, 7.5, -5.4), CRAB)
		part(m, "Eye", Vector3.new(1.5, 1.5, 1.5), CFrame.new(side * 2, 9.4, -5.4), Color3.new(1, 1, 1), nil, Enum.PartType.Ball)
		part(m, "Pupil", Vector3.new(0.6, 0.6, 0.3), CFrame.new(side * 2, 9.4, -6.15), rgb(20, 20, 25))
	end
	part(m, "Body", Vector3.new(9, 3.6, 9), CFrame.new(0, 4.2, 0), CRAB)
	part(m, "Belly", Vector3.new(7, 1, 0.4), CFrame.new(0, 3.6, -4.6), CRAB_L)
	part(m, "Shell", Vector3.new(11, 8, 12), CFrame.new(0, 9.8, 2), WOOD, Enum.Material.WoodPlanks)
	part(m, "ShellBow", Vector3.new(7.5, 7.5, 4), CFrame.new(0, 9.6, -5.5), WOOD, Enum.Material.WoodPlanks)
	part(m, "ShellRail", Vector3.new(11.4, 0.8, 12.4), CFrame.new(0, 14, 2), WOOD_D, Enum.Material.WoodPlanks)
	part(m, "Keel", Vector3.new(1.2, 8.4, 16.2), CFrame.new(0, 9.8, 0), WOOD_D, Enum.Material.WoodPlanks)
	for _, side in { -1, 1 } do
		for _, zz in { -1.5, 2, 5.5 } do
			part(m, "Porthole", Vector3.new(0.5, 1.8, 1.8), CFrame.new(side * 5.55, 10.4, zz), rgb(30, 30, 40), Enum.Material.Metal, Enum.PartType.Cylinder)
		end
	end
	for _, side in { -1, 1 } do
		local name = if side < 0 then "ClawL" else "ClawR"
		part(m, name, Vector3.new(4.2, 3.4, 5.2), CFrame.new(side * 6.6, 3.2, -7.6), CRAB)
		part(m, name .. "Tip", Vector3.new(3.6, 1.2, 4.4), CFrame.new(side * 6.6, 5.3, -7.8), CRAB_L)
	end
	-- the Blender box-mob (client/ClamjawMob) draws over this greybox on clients that have it
	m:SetAttribute("BoxMob", "Captain Clamjaw")
	m:SetAttribute("MobScale", CLAMJAW_SCALE)
	m:SetAttribute("Anim", "Idle")
	CollectionService:AddTag(m, "BossBody")
	m.Parent = parent
	return m
end

-- box-mob animation signals: a loop ("Anim") and one-shots ("Once" + a counter so repeats replay)
local function anim(fight, loop: string)
	if fight.model then
		fight.model:SetAttribute("Anim", loop)
	end
end
local function once(fight, name: string)
	local m = fight.model
	if m then
		m:SetAttribute("Once", name)
		m:SetAttribute("OnceSeq", (m:GetAttribute("OnceSeq") or 0) + 1)
	end
end

local function clamjawBrain(api, fight)
	fight.cycle = (fight.cycle or 0) + 1
	if fight.phase == 1 then
		-- 1) walk up to someone and slam a claw down; it gets stuck with its barnacles out
		local target = api.target()
		if target then
			api.walkTo(target, 2.4, 13, 11)
			api.face(target)
			local reach = fight.pos + api.flatDir(target) * math.min(14, (Vector3.new(target.X, fight.pos.Y, target.Z) - fight.pos).Magnitude)
			if fight.model then
				fight.model:SetAttribute("ClawAt", reach) -- the box-mob lunges so its claw lands here
			end
			once(fight, "Slam")
			api.slam({ reach }, 1.3, 9)
			fight.clawAt = reach
			anim(fight, "Stuck")
			api.fire("stuck", { pos = reach })
			api.weakSpot(reach + Vector3.new(0, 3, 0), 3)
			fight.clawAt = nil
			anim(fight, "Idle")
			if fight.model then
				fight.model:SetAttribute("ClawAt", nil)
			end
		end
		if api.over() then
			return
		end
		-- 2) cannonballs from the portholes: rows of circles
		api.cannons(3)
		-- 3) every third cycle, call out the thief crabs
		if fight.cycle % 3 == 0 then
			api.thieves(2)
		end
	else
		-- phase 2: the shell is cracked; it spins across the arena like a top (jump it), ends up
		-- dizzy with the barnacles on its back, then fires a bigger volley
		local target = api.target() or api.centre
		anim(fight, "Spin")
		api.spinDash(target)
		anim(fight, "Dizzy")
		if api.over() then
			return
		end
		local k = if fight.model then CLAMJAW_SCALE else 1
		api.weakSpot(fight.pos - fight.facing * 2.5 * k + Vector3.new(0, 5.5 * k, 0), 3)
		anim(fight, "Idle")
		if api.over() then
			return
		end
		api.cannons(5)
		if fight.cycle % 3 == 0 then
			api.thieves(3)
		end
	end
end

local function clamjawPhase2(fight)
	local m = fight.model
	if not m then
		return
	end
	m:SetAttribute("Phase", 2) -- the box-mob shows its cracked shell
	once(fight, "Crack")
	for _, name in { "Shell", "ShellBow" } do
		local p = m:FindFirstChild(name) :: BasePart?
		if p then
			p.Color = rgb(85, 55, 35)
		end
	end
	local core = m.PrimaryPart :: BasePart
	for k = 1, 3 do
		local crack = part(m, "Crack", Vector3.new(0.4, 6, 0.4), core.CFrame * CFrame.new(-3 + k * 1.5, 10, 8.05) * CFrame.Angles(0, 0, math.rad(20 * (k - 2))), rgb(255, 120, 60), Enum.Material.Neon)
		crack:SetAttribute("Rel", core.CFrame:ToObjectSpace(crack.CFrame))
	end
end

---------------------------------------------------------------------------
-- the stand-in boss (kept for testing the framework)
---------------------------------------------------------------------------
local function standInBrain(api, fight)
	local target = api.target() or api.centre
	api.walkTo(target, 2.5, if fight.phase == 2 then 18 else 13, 4)
	local targets = api.alive()
	for _ = 1, (if fight.phase == 2 then 5 else 3) do
		table.insert(targets, api.randomFloor())
	end
	api.slam(targets, if fight.phase == 2 then 1.1 else 1.4, 8)
	local look = fight.facing
	api.weakSpot(fight.pos + look * 9 + Vector3.new(0, 2.5, 0), if fight.phase == 2 then 2.6 else 3.5)
end

-- A boss = name, health, body, brain (+ optional phase-2 hook)
local BOSSES = {
	Clamjaw = {
		name = "Captain Clamjaw",
		hp = function(players: number): number
			return 12 + 6 * players
		end,
		body = clamjawBody,
		brain = clamjawBrain,
		onPhase2 = clamjawPhase2,
	},
	StandIn = {
		name = "The Big Crab (stand-in)",
		hp = function(players: number): number
			return 10 + 6 * players
		end,
		prop = { "CrabHost", 3 },
		brain = standInBrain,
	},
}
Boss.order = { "Clamjaw" } -- surfaces in turn (the Lantern Matriarch and Old Tidewyrm join later)
local nextIndex = 1

-- the name of the boss that surfaces next
function Boss.nextName(): string
	return BOSSES[Boss.order[nextIndex]].name
end

function Boss.spawn(round, i: number, n: number): CFrame
	return round:ringSpot(i, n, 44)
end

function Boss.prepare(round)
	local id = Boss.order[nextIndex]
	nextIndex = nextIndex % #Boss.order + 1
	round.bossDef = BOSSES[id]
end

---------------------------------------------------------------------------
-- the fight
---------------------------------------------------------------------------
function Boss.run(round)
	local def = round.bossDef or BOSSES.StandIn
	local zone = round.zone
	local centre = zone.arena.Position
	local R = zone.arenaRadius
	local maxHp = def.hp(#round.players)
	local fight = {
		hp = maxHp,
		maxHp = maxHp,
		phase = 1,
		hits = {} :: { [Player]: number },
		tags = {} :: { [Player]: number },
		onRock = {} :: { [Player]: number },
		lastHit = {} :: { [Player]: number },
		pos = centre,
		facing = Vector3.new(0, 0, 1),
		spin = 0,
		clawAt = nil :: Vector3?,
		model = nil :: Model?,
		cycle = 0,
	}
	for _, p in round.players do
		fight.hits[p] = 0
		fight.tags[p] = 0
	end
	local folder = Instance.new("Folder")
	folder.Name = "Warnings"
	folder.Parent = round.folder
	local weak: BasePart? = nil

	-- body
	local host: BasePart? = nil
	if def.body then
		fight.model = def.body(round.folder)
	elseif def.prop then
		host = followHost(round.folder, "BossRoot", def.prop[1], def.prop[2], CFrame.new(centre), "Idle")
	end
	local function bodyCF(): CFrame
		local f = fight.facing
		return CFrame.lookAt(fight.pos, fight.pos + Vector3.new(f.X, 0, f.Z)) * CFrame.Angles(0, fight.spin, 0)
	end
	local rels: { [BasePart]: CFrame } = {}
	if fight.model then
		local core = fight.model.PrimaryPart :: BasePart
		for _, p in fight.model:GetChildren() do
			if p:IsA("BasePart") and p ~= core then
				rels[p] = core.CFrame:ToObjectSpace(p.CFrame)
			end
		end
	end
	local poseConn = RunService.Heartbeat:Connect(function()
		local cf = bodyCF()
		if host then
			host.CFrame = cf
		elseif fight.model and fight.model.Parent then
			local parts, cfs = {}, {}
			local core = fight.model.PrimaryPart :: BasePart
			table.insert(parts, core)
			table.insert(cfs, cf)
			for p, rel in rels do
				table.insert(parts, p)
				if fight.clawAt and p.Name == "ClawR" then
					table.insert(cfs, CFrame.new(fight.clawAt + Vector3.new(0, 1.2, 0)) * cf.Rotation * CFrame.Angles(math.rad(-25), 0, 0))
				elseif fight.clawAt and p.Name == "ClawRTip" then
					table.insert(cfs, CFrame.new(fight.clawAt + Vector3.new(0, 3.2, 0.3)) * cf.Rotation * CFrame.Angles(math.rad(-25), 0, 0))
				else
					table.insert(cfs, cf * rel)
				end
			end
			for _, p in fight.model:GetChildren() do
				local r = p:GetAttribute("Rel")
				if r and p:IsA("BasePart") then
					table.insert(parts, p)
					table.insert(cfs, cf * r)
				end
			end
			workspace:BulkMoveTo(parts, cfs, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end)

	Powerups.startSpawner(round, { "Shield", "Turbo", "Spring" }, function()
		return round:floorPoint(0.3, 0.85)
	end, 7, 3)
	round:fire("boss", { name = def.name, hp = maxHp, maxHp = maxHp })

	-----------------------------------------------------------------------
	-- the API a brain uses
	-----------------------------------------------------------------------
	local api = { centre = centre }

	function api.over(): boolean
		return fight.hp <= 0 or round:timeLeft() <= 0
	end

	function api.wait(seconds: number)
		local t0 = os.clock()
		while os.clock() - t0 < seconds and not api.over() do
			task.wait(0.05)
		end
	end

	function api.fire(kind: string, info: any)
		round:fireNear(kind, info)
	end

	-- floor positions of players still in the fight (not on the rock)
	function api.alive(): { Vector3 }
		local list = {}
		for _, p in round.players do
			local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
			if hrp then
				table.insert(list, Vector3.new(hrp.Position.X, centre.Y, hrp.Position.Z))
			end
		end
		return list
	end

	function api.target(): Vector3?
		local list = api.alive()
		return if #list > 0 then list[rng:NextInteger(1, #list)] else nil
	end

	function api.randomFloor(): Vector3
		return round:floorPoint(0, 0.9)
	end

	function api.flatDir(to: Vector3): Vector3
		local d = Vector3.new(to.X - fight.pos.X, 0, to.Z - fight.pos.Z)
		return if d.Magnitude > 0.01 then d.Unit else fight.facing
	end

	function api.face(to: Vector3)
		fight.facing = api.flatDir(to)
	end

	local function clamp(p: Vector3, margin: number): Vector3
		local flat = Vector3.new(p.X - centre.X, 0, p.Z - centre.Z)
		if flat.Magnitude > R - margin then
			flat = flat.Unit * (R - margin)
		end
		return Vector3.new(centre.X + flat.X, centre.Y, centre.Z + flat.Z)
	end

	-- walk toward `goal` until `stopAt` studs away (or out of time)
	function api.walkTo(goal: Vector3, seconds: number, speed: number, stopAt: number)
		local t0 = os.clock()
		goal = clamp(goal, 10)
		anim(fight, "Walk")
		while os.clock() - t0 < seconds and not api.over() do
			local flat = Vector3.new(goal.X - fight.pos.X, 0, goal.Z - fight.pos.Z)
			if flat.Magnitude <= stopAt then
				break
			end
			fight.facing = flat.Unit
			fight.pos += flat.Unit * math.min(flat.Magnitude - stopAt, speed * 0.05)
			task.wait(0.05)
		end
		anim(fight, "Idle")
	end

	-- hit -> the respawn rock for a few seconds (a Bubble Shield blocks it)
	local function toRock(p: Player, from: Vector3?)
		if not round.active[p] or fight.onRock[p] then
			return
		end
		if Powerups.has(p, "Shield") then
			Powerups.consume(p, "Shield")
			Net.notify(p, "POP! Your Bubble Shield saved you!", rgb(140, 225, 255), "big")
			return
		end
		fight.onRock[p] = os.clock() + B.respawn
		p:SetAttribute("OnRock", true)
		Powerups.emote(p, "Dizzy", B.respawn)
		round:respawn(p, Layout.bossRockCF() * CFrame.new(rng:NextNumber(-3, 3), 0, rng:NextNumber(-2, 2)))
		Net.MiniGame:FireClient(p, "rock", { seconds = B.respawn, from = from })
	end
	api.toRock = toRock

	local function warnCircle(pos: Vector3, radius: number)
		local w = part(folder, "Warning", Vector3.new(0.3, radius * 2, radius * 2), CFrame.new(pos + Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(255, 50, 50), Enum.Material.Neon, Enum.PartType.Cylinder)
		w.Transparency = 0.4
	end

	local function hitCircles(targets: { Vector3 }, radius: number)
		for _, pos in targets do
			for _, p in round.players do
				local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
				if hrp then
					local d = Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z).Magnitude
					if d <= radius and math.abs(hrp.Position.Y - pos.Y) < 12 then
						toRock(p, pos)
					end
				end
			end
		end
	end

	-- red circles, then the slam lands
	function api.slam(targets: { Vector3 }, delay: number, radius: number)
		for _, pos in targets do
			warnCircle(pos, radius)
		end
		round:fireNear("warn", { targets = targets, delay = delay })
		if host then
			host:SetAttribute("FollowClip", "Cheer")
		end
		api.wait(delay)
		folder:ClearAllChildren()
		if api.over() then
			return
		end
		round:fireNear("bossslam", { targets = targets })
		hitCircles(targets, radius)
		if host then
			host:SetAttribute("FollowClip", "Idle")
		end
	end

	-- rows of cannonballs fanning out from the boss
	function api.cannons(rows: number)
		local targets = {}
		local start = rng:NextNumber(0, math.pi * 2)
		for r = 1, rows do
			local a = start + r / rows * math.pi * 2
			local dir = Vector3.new(math.cos(a), 0, math.sin(a))
			for k = 1, 6 do
				local p = fight.pos + dir * (8 + k * 7)
				if Vector3.new(p.X - centre.X, 0, p.Z - centre.Z).Magnitude < R - 3 then
					table.insert(targets, Vector3.new(p.X, centre.Y, p.Z))
				end
			end
		end
		for _, pos in targets do
			warnCircle(pos, 5)
		end
		round:fireNear("warn", { targets = targets, delay = 1.5 })
		once(fight, "Cannon") -- the portholes fire 1.05 s in
		api.wait(1.05)
		round:fireNear("cannon", { from = fight.pos + Vector3.new(0, 10, 0), targets = targets, fall = 0.45 })
		api.wait(0.45)
		folder:ClearAllChildren()
		if api.over() then
			return
		end
		round:fireNear("bossslam", { targets = targets })
		hitCircles(targets, 5)
	end

	-- the weak spot glows at `pos` for `seconds`: touch it to hit the boss
	function api.weakSpot(pos: Vector3, seconds: number)
		local w = part(round.folder, "WeakSpot", Vector3.new(3.4, 3.4, 3.4), CFrame.new(pos), rgb(255, 230, 90), Enum.Material.Neon, Enum.PartType.Ball)
		weak = w
		round:fireNear("stun", { pos = pos, seconds = seconds })
		api.wait(seconds)
		w:Destroy()
		weak = nil
	end

	-- thief crabs run at players and steal their power-ups; tag one first to get rid of it
	function api.thieves(count: number)
		round:fireNear("thieves", { count = count })
		once(fight, "Summon")
		for k = 1, count do
			local side = if k % 2 == 0 then 1 else -1
			local pos = clamp(fight.pos + Vector3.new(side * 8, 0, k * 3), 6)
			local crab = followHost(round.folder, "Thief", "CrabThief", 0.6, CFrame.new(pos), "Walk")
			task.spawn(function()
				local born = os.clock()
				local fleeing = false
				while crab.Parent and os.clock() - born < 12 and not api.over() do
					local best, bestD = nil, math.huge
					for _, p in round.players do
						local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
						if hrp then
							local d = (Vector3.new(hrp.Position.X, pos.Y, hrp.Position.Z) - pos).Magnitude
							if d < bestD then
								best, bestD = p, d
							end
						end
					end
					if best and not fleeing then
						local hrp = Powerups.hrp(best) :: BasePart
						local to = Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z)
						if bestD < 4 then
							local stole = false
							for kind in MG.powerups do
								if Powerups.has(best, kind) then
									Powerups.consume(best, kind)
									stole = true
								end
							end
							if stole then
								Net.notify(best, "A thief crab stole your power-up!", rgb(170, 160, 255), "big")
								crab:SetAttribute("FollowClip", "Cheer")
								fleeing = true
							else
								-- you got to it first: tagged!
								fight.tags[best] += 1
								round:fireNear("tagged", { pos = pos, by = best.DisplayName })
								break
							end
						elseif to.Magnitude > 0.01 then
							pos = clamp(pos + to.Unit * math.min(bestD, 19 * 0.1), 4)
							crab.CFrame = CFrame.lookAt(pos, pos + to)
						end
					elseif fleeing then
						local away = Vector3.new(pos.X - centre.X, 0, pos.Z - centre.Z)
						pos = clamp(pos + (if away.Magnitude > 0.1 then away.Unit else Vector3.new(1, 0, 0)) * 2, 2)
						crab.CFrame = CFrame.lookAt(pos, pos + away)
						if Vector3.new(pos.X - centre.X, 0, pos.Z - centre.Z).Magnitude >= R - 3 then
							break
						end
					end
					task.wait(0.1)
				end
				crab:Destroy()
			end)
		end
	end

	-- spin like a top across the arena along a warned line; jump it
	function api.spinDash(target: Vector3)
		api.face(target)
		local dir = fight.facing
		local stop = clamp(fight.pos + dir * (R * 2), 10)
		local length = (stop - fight.pos).Magnitude
		local mid = (fight.pos + stop) / 2
		local strip = part(folder, "Warning", Vector3.new(14, 0.3, length), CFrame.lookAt(mid + Vector3.new(0, 0.3, 0), stop + Vector3.new(0, 0.3, 0)), rgb(255, 50, 50), Enum.Material.Neon)
		strip.Transparency = 0.45
		round:fireNear("spin", { delay = 1.2 })
		local t0 = os.clock()
		while os.clock() - t0 < 1.2 and not api.over() do
			fight.spin += 0.6
			task.wait(0.03)
		end
		folder:ClearAllChildren()
		local hitAlready: { [Player]: boolean } = {}
		while not api.over() do
			local flat = Vector3.new(stop.X - fight.pos.X, 0, stop.Z - fight.pos.Z)
			if flat.Magnitude < 1 then
				break
			end
			fight.pos += flat.Unit * math.min(flat.Magnitude, 42 * 0.03)
			fight.spin += 0.9
			for _, p in round.players do
				local hrp = round.active[p] and not fight.onRock[p] and not hitAlready[p] and Powerups.hrp(p)
				if hrp then
					-- a jump clears it: only feet near the floor get hit
					local d = Vector3.new(hrp.Position.X - fight.pos.X, 0, hrp.Position.Z - fight.pos.Z).Magnitude
					if d < 6 and hrp.Position.Y - centre.Y < 5 then
						hitAlready[p] = true
						toRock(p, fight.pos)
					end
				end
			end
			task.wait(0.03)
		end
		fight.spin = 0
		round:fireNear("dizzy", { pos = fight.pos })
	end

	-----------------------------------------------------------------------
	-- referee: rock timers, weak-spot touches, falls, the HUD
	-----------------------------------------------------------------------
	task.spawn(function()
		while not round.ended and not api.over() do
			local now = os.clock()
			for p, untilT in fight.onRock do
				if now >= untilT then
					fight.onRock[p] = nil
					p:SetAttribute("OnRock", nil)
					if round.active[p] then
						round:respawn(p, round:ringSpot(rng:NextInteger(1, 12), 12, 46))
					end
				end
			end
			for _, p in round.players do
				local hrp = round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
				if not hrp then
					continue
				end
				if hrp.Position.Y < centre.Y - 25 then
					toRock(p)
				elseif weak and (hrp.Position - weak.Position).Magnitude < 5.5 and now - (fight.lastHit[p] or 0) >= B.hitCooldown then
					fight.lastHit[p] = now
					fight.hits[p] += 1
					fight.hp -= 1
					round:fireNear("bosshit", { pos = weak.Position, by = p.DisplayName })
					once(fight, "Hurt")
					if fight.phase == 1 and fight.hp <= fight.maxHp / 2 then
						fight.phase = 2
						if def.onPhase2 then
							def.onPhase2(fight)
						end
						round:fireNear("phase2", { name = def.name })
					end
				end
			end
			local board = {}
			for p, h in fight.hits do
				table.insert(board, { name = p.DisplayName, value = h .. " hits", sort = h + fight.tags[p] })
			end
			table.sort(board, function(a, b)
				return a.sort > b.sort
			end)
			for _, p in round.players do
				if p.Parent then
					Net.MiniGame:FireClient(p, "state", {
						timeLeft = round:timeLeft(),
						board = board,
						bossHp = math.max(0, fight.hp),
						bossMax = fight.maxHp,
						bossName = def.name,
						stat = if fight.onRock[p] then "On the respawn rock..." else "Dodge, then hit the glowing weak spot!",
						mine = string.format("Your hits: %d   Crabs tagged: %d", fight.hits[p], fight.tags[p]),
					})
				end
			end
			task.wait(0.15)
		end
	end)

	while not api.over() do
		def.brain(api, fight)
		task.wait()
	end
	poseConn:Disconnect()
	folder:ClearAllChildren()
	local won = fight.hp <= 0
	if won and fight.model then
		anim(fight, "Defeat") -- a once-clip used as the loop holds its last pose
		-- the round folder goes right away; keep the beaten crab a few seconds to flop over
		fight.model.Parent = workspace
		game:GetService("Debris"):AddItem(fight.model, 4)
	end
	round:fireNear(if won then "bossdown" else "bossescape", { name = def.name })
	for p in fight.onRock do
		p:SetAttribute("OnRock", nil)
	end
	-- gifts by how much you helped (weak-spot hits; each thief crab tagged counts as one)
	local results = {}
	for _, p in round.players do
		local h = fight.hits[p] + fight.tags[p]
		local tier = if won then (if h >= 3 then "Gold" elseif h >= 1 then "Silver" else "Bronze") else (if h >= 3 then "Silver" else "Bronze")
		table.insert(results, { player = p, value = h, text = string.format("%d hits, %d crabs", fight.hits[p], fight.tags[p]), tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	return results
end

return Boss
