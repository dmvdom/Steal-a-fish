-- Boss Lagoon: a co-op boss fight (3 minutes, up to 12 players). Nobody has weapons: you dodge
-- the boss's moves, then hit its weak spot while it's stunned. Health is shared; getting hit
-- sends you to the respawn rock for a few seconds (nobody is knocked out). Gifts go by how much
-- you helped (weak-spot hits + thief crabs tagged).
--
-- Like the guardians, the server moves the boss and decides every warning and hit. Each boss in
-- BOSSES has a body (a greybox model; client/BossMob draws the Blender box-mob over it) and a brain
-- that runs one attack cycle at a time using the fight API below.
--
-- The show around it (cutscenes, impacts, sounds) is drawn by client/MiniActs/Boss:
--   * prepare() already puts the boss and its props in the arena, so the intro cutscene can end on
--     exactly the picture the fight starts with. No attack or weak spot exists before run().
--   * at half health the weak spot closes and the boss changes for a few seconds (TRANSFORM): it
--     can't attack or be hit, players keep their camera, and the clock gets those seconds back.
--   * quick weak-spot hits build one team combo; a full combo is a TEAM SMASH (extra damage).
--   * run() leaves round.finale for the final-blow or it-got-away scene.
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
		if api.over() or fight.changeNow then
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
		if api.over() then
			return
		end
		-- new in phase 2: a claw quake, one ring to jump over
		if fight.cycle % 2 == 0 then
			api.quake()
		end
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
-- The Lantern Matriarch: a huge deep-sea angler queen in a dark trench. Her lure pulses and
-- pulls everyone in (hide behind a rock), she bite-lunges along a line, and she spits swarms
-- of lantern fry that knock you back. Carry a lantern jelly into her lure: two in a row stun
-- her, her lure droops to the floor, and everyone can hit it.
---------------------------------------------------------------------------
local MAT_SCALE = 1
local LURE_REST = Vector3.new(0, 15.3, -8.1) -- model space, from make_matriarch.py
local LURE_STUN = Vector3.new(0, 3.6, -11.5) -- where the lure hangs when she's stunned
local MAT_SKIN, MAT_DARK, MAT_GLOW, MAT_FIN = rgb(40, 36, 70), rgb(24, 20, 45), rgb(150, 255, 240), rgb(70, 60, 120)
local JELLY_FEED_RANGE = 10 -- how close (flat) to her lure a carried jelly gets fed
local JELLY_COMBO = 20 -- seconds the second jelly has to follow the first

local function matriarchBody(parent: Instance): Model
	local m = Instance.new("Model")
	m.Name = "Matriarch"
	local core = part(m, "Core", Vector3.new(1, 1, 1), CFrame.new(), Color3.new(1, 1, 1))
	core.Transparency = 1
	m.PrimaryPart = core
	part(m, "Body", Vector3.new(10, 9, 13), CFrame.new(0, 7.5, 0), MAT_SKIN)
	part(m, "Jaw", Vector3.new(9.6, 2.6, 7), CFrame.new(0, 4.6, -6.9), MAT_DARK)
	part(m, "Stalk", Vector3.new(0.8, 4, 0.8), CFrame.new(0, 14, -4), MAT_FIN)
	part(m, "Stalk2", Vector3.new(0.7, 0.7, 4), CFrame.new(0, 16, -6), MAT_FIN)
	local lure = part(m, "Lure", Vector3.new(2.2, 2.2, 2.2), CFrame.new(LURE_REST), MAT_GLOW, Enum.Material.Neon, Enum.PartType.Ball)
	local light = Instance.new("PointLight")
	light.Color = MAT_GLOW
	light.Range = 22
	light.Brightness = 2
	light.Parent = lure
	part(m, "TailFin", Vector3.new(0.8, 8, 5), CFrame.new(0, 7.5, 9.5), MAT_FIN)
	for _, side in { -1, 1 } do
		part(m, "Fin", Vector3.new(4, 0.5, 3), CFrame.new(side * 7, 6.5, 0), MAT_FIN)
		part(m, "Eye", Vector3.new(1.6, 1.6, 1.6), CFrame.new(side * 4.9, 10.6, -5.2), rgb(255, 245, 150), Enum.Material.Neon)
	end
	m:SetAttribute("BoxMob", "The Lantern Matriarch")
	m:SetAttribute("MobScale", MAT_SCALE)
	m:SetAttribute("Anim", "Idle")
	m:SetAttribute("Dark", 1) -- clients turn the trench dark (client/BossMob)
	CollectionService:AddTag(m, "BossBody")
	m.Parent = parent
	return m
end

local function lurePos(api): Vector3
	return api.bodyCF() * (LURE_REST * MAT_SCALE)
end

-- waits, but gives up early when the fight ends or two jellies just stunned her
local function mwait(api, fight, seconds: number): boolean
	local t0 = os.clock()
	while os.clock() - t0 < seconds do
		if api.over() or fight.stunNow then
			return false
		end
		task.wait(0.05)
	end
	return true
end

-- the arena props, put up before the intro cutscene
local function matriarchScenery(round)
	local centre, R = round.zone.arena.Position, round.zone.arenaRadius
	-- cover rocks: the lure pulse can't pull you from behind one
	local set = { rocks = {}, jellies = {} }
	for k = 1, 5 do
		local a = k / 5 * math.pi * 2 + 0.3
		local p = centre + Vector3.new(math.cos(a), 0, math.sin(a)) * R * 0.5
		local rock = part(round.folder, "ShelterRock", Vector3.new(8, 8, 5), CFrame.lookAt(p + Vector3.new(0, 4, 0), centre + Vector3.new(0, 4, 0)), rgb(70, 72, 88), Enum.Material.Slate)
		rock.CanCollide = true
		rock.CanQuery = true
		CollectionService:AddTag(rock, "ShelterRock")
		table.insert(set.rocks, rock)
	end
	-- four floating lantern jellies between the rocks
	for k = 1, 4 do
		local a = k / 4 * math.pi * 2 + math.pi / 4
		local home = centre + Vector3.new(math.cos(a), 0, math.sin(a)) * R * 0.62 + Vector3.new(0, 3.5, 0)
		local j = part(round.folder, "LanternJelly", Vector3.new(2.6, 2.6, 2.6), CFrame.new(home), MAT_GLOW, Enum.Material.Neon, Enum.PartType.Ball)
		j.Transparency = 0.15
		local l = Instance.new("PointLight")
		l.Color = MAT_GLOW
		l.Range = 18
		l.Brightness = 2
		l.Parent = j
		CollectionService:AddTag(j, "LanternJelly")
		table.insert(set.jellies, { part = j, light = l, home = home, holder = nil :: Player?, back = 0, k = k })
	end
	return set
end

local function matriarchSetup(api, fight)
	local round = api.round
	fight.rocks, fight.jellies = fight.set.rocks, fight.set.jellies
	fight.carrying = {} :: { [Player]: any }
	fight.fed, fight.lastFed = 0, -math.huge

	local function show(j, on: boolean)
		j.part.Transparency = if on then 0.15 else 1
		j.light.Enabled = on
	end
	local function release(j)
		local p = j.holder
		if p then
			fight.carrying[p] = nil
			Powerups.emote(p, nil)
			p:SetAttribute("CarryJelly", nil)
		end
		j.holder = nil
		local w = j.part:FindFirstChild("CarryWeld")
		if w then
			w:Destroy()
		end
		j.part.Anchored = true
		j.part.CFrame = CFrame.new(j.home)
	end
	local function drop(j, respawnIn: number)
		release(j)
		show(j, false)
		j.back = os.clock() + respawnIn
	end
	local function take(j, p: Player, hrp: BasePart)
		j.holder = p
		fight.carrying[p] = j
		j.part.Anchored = false
		j.part.Massless = true
		j.part.CFrame = hrp.CFrame * CFrame.new(0, 3.6, 0)
		local w = Instance.new("WeldConstraint")
		w.Name = "CarryWeld"
		w.Part0 = hrp
		w.Part1 = j.part
		w.Parent = j.part
		Powerups.emote(p, "PearlCarry")
		p:SetAttribute("CarryJelly", true)
		Net.notify(p, "You've got a lantern jelly! Carry it to her glowing lure!", MAT_GLOW, "big")
	end
	-- getting hit (or knocked by fry) drops the jelly; it floats home a few seconds later
	fight.onToRock = function(p: Player)
		local j = fight.carrying[p]
		if j then
			drop(j, 3)
		end
	end
	fight.dropJelly = fight.onToRock

	task.spawn(function()
		while not api.over() do
			task.wait(0.1)
			if api.over() then
				break
			end
			local now = os.clock()
			for _, j in fight.jellies do
				if j.holder then
					local p = j.holder
					local hrp = api.isOn(p)
					if not hrp then
						drop(j, 3)
					elseif not fight.stunned and not fight.changing then
						local lp = lurePos(api)
						if Vector3.new(hrp.Position.X - lp.X, 0, hrp.Position.Z - lp.Z).Magnitude < JELLY_FEED_RANGE then
							-- fed! the jelly flies up into her lure
							round:fireNear("jellythrow", { from = hrp.Position + Vector3.new(0, 3.6, 0), to = lp })
							drop(j, 7)
							fight.tags[p] += 1
							fight.fed = if now - fight.lastFed <= JELLY_COMBO then fight.fed + 1 else 1
							fight.lastFed = now
							round:fireNear("lurefed", { count = fight.fed, need = 2, by = p.DisplayName })
							if fight.fed >= 2 then
								fight.fed = 0
								fight.stunNow = true
							end
						end
					end
				elseif j.back > 0 then
					if now >= j.back then
						j.back = 0
						show(j, true)
					end
				else
					j.part.CFrame = CFrame.new(j.home + Vector3.new(0, math.sin(now * 2 + j.k) * 0.6, 0))
					for _, p in round.players do
						local hrp = api.isOn(p)
						if hrp and not fight.carrying[p] and (hrp.Position - j.part.Position).Magnitude < 5 then
							take(j, p, hrp)
							break
						end
					end
				end
			end
		end
		for _, j in fight.jellies do
			release(j)
		end
	end)
end

-- lure pulse: her lure blazes and drags everyone toward her jaws (the client does the pull,
-- unless a rock is between you and the lure); then she chomps whoever got close
local function lurePulse(api, fight)
	local round = api.round
	once(fight, "Pulse")
	local mouth = fight.pos + fight.facing * 10 * MAT_SCALE
	api.warnCircle(mouth, 12)
	round:fireNear("lurepulse", { from = lurePos(api), delay = 1.2, seconds = 2.4, pull = 20 }) -- the pull
	round:fireNear("matpulse", { from = lurePos(api), delay = 1.2, seconds = 2.0, mouth = mouth, radius = 12 }) -- the show
	if not mwait(api, fight, 3.2) then
		api.clearWarnings()
		return
	end
	once(fight, "Lunge")
	if not mwait(api, fight, 0.4) then
		api.clearWarnings()
		return
	end
	api.clearWarnings()
	if api.over() then
		return
	end
	round:fireNear("bossslam", { targets = { mouth }, radius = 12, move = "chomp" })
	api.hitCircles({ mouth }, 12)
end

-- starfall (phase 2): she spits her lantern light up and it rains down on red circles
local function starfall(api, fight)
	local round = api.round
	local targets = {}
	for _, pos in api.alive() do
		if #targets < 6 then
			table.insert(targets, pos)
		end
	end
	for _ = 1, 4 do
		table.insert(targets, api.randomFloor())
	end
	once(fight, "Summon")
	for _, pos in targets do
		api.warnCircle(pos, 6)
	end
	round:fireNear("starfall", { from = lurePos(api), targets = targets, delay = 1.6, radius = 6 })
	local ok = mwait(api, fight, 1.6)
	api.clearWarnings()
	if not ok or api.over() then
		return
	end
	round:fireNear("bossslam", { targets = targets, radius = 6, move = "star" })
	api.hitCircles(targets, 6)
end

-- bite lunge: a warned line, then she shoots along it jaws first (dodge sideways)
local function biteLunge(api, fight, target: Vector3)
	local round = api.round
	api.face(target)
	local dir = fight.facing
	local stop = api.clamp(fight.pos + dir * 46, 12)
	local length = (stop - fight.pos).Magnitude
	if length < 6 then
		return
	end
	local mid = (fight.pos + stop) / 2
	local strip = api.part(api.folder, "Warning", Vector3.new(12, 0.3, length + 10), CFrame.lookAt(mid + Vector3.new(0, 0.3, 0), stop + Vector3.new(0, 0.3, 0)), rgb(255, 50, 50), Enum.Material.Neon)
	strip.Transparency = 0.45
	round:fireNear("lunge", { delay = 1.1, from = fight.pos, to = stop })
	if not mwait(api, fight, 1.1) then
		api.clearWarnings()
		return
	end
	api.clearWarnings()
	once(fight, "Lunge")
	local hitAlready: { [Player]: boolean } = {}
	while not api.over() do
		local flat = Vector3.new(stop.X - fight.pos.X, 0, stop.Z - fight.pos.Z)
		if flat.Magnitude < 1 then
			break
		end
		fight.pos += flat.Unit * math.min(flat.Magnitude, 60 * 0.03)
		local head = fight.pos + dir * 8 * MAT_SCALE
		for _, p in round.players do
			local hrp = not hitAlready[p] and api.isOn(p)
			if hrp then
				local d = Vector3.new(hrp.Position.X - head.X, 0, hrp.Position.Z - head.Z).Magnitude
				if d < 7 and hrp.Position.Y - api.centre.Y < 12 then
					hitAlready[p] = true
					api.toRock(p, head)
				end
			end
		end
		task.wait(0.03)
	end
end

-- lantern fry: little glowing fish that home in and knock you back (and make you drop a jelly)
local function frySwarm(api, fight, count: number)
	local round = api.round
	once(fight, "Summon")
	round:fireNear("fry", { count = count })
	local mouth = fight.pos + fight.facing * 9 * MAT_SCALE + Vector3.new(0, 3, 0)
	for k = 1, count do
		local pos = mouth + Vector3.new(rng:NextNumber(-4, 4), 0, rng:NextNumber(-4, 4))
		local fry = api.part(round.folder, "LanternFry", Vector3.new(1.2, 1, 1.8), CFrame.new(pos), rgb(255, 240, 120), Enum.Material.Neon)
		local l = Instance.new("PointLight")
		l.Color = rgb(255, 240, 150)
		l.Range = 7
		l.Parent = fry
		task.spawn(function()
			local born = os.clock()
			local wob = rng:NextNumber(0, 6)
			while fry.Parent and os.clock() - born < 9 and not api.over() and not fight.changing do
				local best, bestD = nil, math.huge
				for _, p in round.players do
					local hrp = api.isOn(p)
					if hrp then
						local d = (hrp.Position - pos).Magnitude
						if d < bestD then
							best, bestD = p, d
						end
					end
				end
				if not best then
					break
				end
				local hrp = Powerups.hrp(best) :: BasePart
				if bestD < 3.2 then
					Net.MiniGame:FireClient(best, "knock", { from = pos })
					if fight.carrying[best] then
						fight.dropJelly(best)
					end
					break
				end
				local to = (hrp.Position - pos).Unit
				local side = Vector3.new(-to.Z, 0, to.X) * math.sin(os.clock() * 6 + wob) * 0.6
				pos += (to + side).Unit * 15 * 0.1
				fry.CFrame = CFrame.lookAt(pos, pos + to)
				task.wait(0.1)
			end
			fry:Destroy()
		end)
		task.wait(0.08)
	end
	mwait(api, fight, 1.4)
end

local function matriarchBrain(api, fight)
	fight.cycle = (fight.cycle or 0) + 1
	-- two jellies in her lure: she's stunned, the lure droops to the floor, everyone hits it
	if fight.stunNow then
		fight.stunNow = false
		fight.stunned = true
		api.clearWarnings()
		anim(fight, "Stunned")
		api.fire("matstun", {})
		api.weakSpot(api.bodyCF() * (LURE_STUN * MAT_SCALE), 6, "She's stunned! Hit her drooping lure!")
		fight.stunned = false
		anim(fight, "Idle")
		return
	end
	local target = api.target()
	if target then
		api.walkTo(target, 2.2, 11, 20)
	end
	if api.over() or fight.stunNow then
		return
	end
	lurePulse(api, fight)
	if api.over() or fight.stunNow then
		return
	end
	biteLunge(api, fight, api.target() or api.centre)
	if fight.phase == 2 and not api.over() and not fight.stunNow then
		biteLunge(api, fight, api.target() or api.centre)
	end
	if api.over() or fight.stunNow then
		return
	end
	if fight.phase == 2 and fight.cycle % 2 == 0 then
		starfall(api, fight) -- takes turns with the fry
	elseif fight.cycle % 2 == 0 or fight.phase == 2 then
		frySwarm(api, fight, math.min(10, (if fight.phase == 2 then 6 else 4) + #api.alive()))
	end
end

local function matriarchPhase2(fight)
	local m = fight.model
	if m then
		m:SetAttribute("Dark", 2) -- darker: only players near a jelly glow
	end
	once(fight, "Rage")
end

---------------------------------------------------------------------------
-- Old Tidewyrm: an ancient sea serpent coiled round a lighthouse in a storm. Its tail sweeps
-- the arena (jump it), wave rings roll out from the tower (jump them), lightning strikes the
-- puddles. Light all three bell pads at once to ring the bell and stun it (a pad stays lit a
-- while after you step off, longer with fewer players, so a solo player can still do it).
-- Phase 2: it climbs the lighthouse; ride the bubble elevator up and ring the top bell.
---------------------------------------------------------------------------
local TW_LIFT = 25 -- how high phase 2 lifts the serpent up the tower
local TW_HEAD_GROUND = Vector3.new(0, 2.2, -15) -- its head when stunned on the ground (make_tidewyrm.py)
local TW_HEAD_HIGH = Vector3.new(0, 9.6, -10) -- its head drooped onto the gallery (phase 2, lifted)
local TOWER_H, TOWER_R, GALLERY_R = 32, 4, 9
local TW_SCALE, TW_DARK, TW_BELLY = rgb(40, 110, 110), rgb(22, 70, 75), rgb(215, 205, 160)
local PAD_OFF, PAD_ON = rgb(110, 90, 50), rgb(255, 215, 70)

local function tidewyrmBody(parent: Instance): Model
	local m = Instance.new("Model")
	m.Name = "Tidewyrm"
	local core = part(m, "Core", Vector3.new(1, 1, 1), CFrame.new(), Color3.new(1, 1, 1))
	core.Transparency = 1
	m.PrimaryPart = core
	part(m, "CoilF", Vector3.new(17, 3, 3), CFrame.new(0, 1.5, -7), TW_SCALE)
	part(m, "CoilB", Vector3.new(17, 3, 3), CFrame.new(0, 1.5, 7), TW_SCALE)
	part(m, "CoilL", Vector3.new(3, 3, 11), CFrame.new(-7, 1.5, 0), TW_SCALE)
	part(m, "CoilR", Vector3.new(3, 3, 11), CFrame.new(7, 1.5, 0), TW_SCALE)
	part(m, "Neck", Vector3.new(3, 18, 3), CFrame.new(0, 14.5, -7.5), TW_SCALE)
	part(m, "Head", Vector3.new(4, 3, 6), CFrame.new(0, 24, -10), TW_DARK)
	part(m, "Horns", Vector3.new(5.6, 1.4, 1), CFrame.new(0, 25.7, -6.5), TW_BELLY)
	part(m, "Tail", Vector3.new(2.4, 2, 30), CFrame.new(0, 2, 23.5), TW_SCALE)
	m:SetAttribute("BoxMob", "Old Tidewyrm")
	m:SetAttribute("Anim", "Idle")
	m:SetAttribute("Dark", 1) -- a stormy night on the fighters' screens (client/BossMob)
	m:SetAttribute("Storm", true)
	CollectionService:AddTag(m, "BossBody")
	m.Parent = parent
	return m
end

local function flatAngle(v: Vector3): number
	return math.atan2(v.X, v.Z)
end

-- the lighthouse, bell pads and puddles, put up before the intro cutscene
local function tidewyrmScenery(round)
	local centre = round.zone.arena.Position
	local f = round.folder
	local set = { pads = {}, puddles = {}, topBell = nil :: BasePart? }
	-- the lighthouse: red and white tower, a gallery round the top, the lamp room
	for k = 0, 3 do
		local seg = part(f, "Tower", Vector3.new(TOWER_H / 4, TOWER_R * 2, TOWER_R * 2), CFrame.new(centre + Vector3.new(0, TOWER_H / 8 + k * TOWER_H / 4, 0)) * CFrame.Angles(0, 0, math.rad(90)), if k % 2 == 0 then rgb(240, 240, 235) else rgb(200, 50, 45), Enum.Material.SmoothPlastic, Enum.PartType.Cylinder)
		seg.CanCollide = true
	end
	local gallery = part(f, "Gallery", Vector3.new(1, GALLERY_R * 2, GALLERY_R * 2), CFrame.new(centre + Vector3.new(0, TOWER_H + 0.5, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(60, 60, 70), Enum.Material.Metal, Enum.PartType.Cylinder)
	gallery.CanCollide = true
	local lamp = part(f, "Lamp", Vector3.new(5, 4, 5), CFrame.new(centre + Vector3.new(0, TOWER_H + 3, 0)), rgb(255, 235, 150), Enum.Material.Neon)
	lamp.CanCollide = true
	local light = Instance.new("PointLight")
	light.Color = rgb(255, 235, 150)
	light.Range = 40
	light.Brightness = 2
	light.Parent = lamp
	part(f, "Roof", Vector3.new(6, 1.2, 6), CFrame.new(centre + Vector3.new(0, TOWER_H + 5.6, 0)), rgb(200, 50, 45)).CanCollide = true
	-- the bubble elevator up to the gallery (client/MiniGames lifts anyone inside)
	local liftDir = Vector3.new(1, 0, 0)
	local liftPos = centre + liftDir * (GALLERY_R + 4)
	local column = part(f, "BubbleLift", Vector3.new(TOWER_H + 2, 5, 5), CFrame.new(liftPos + Vector3.new(0, (TOWER_H + 2) / 2, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(150, 225, 255), Enum.Material.Glass, Enum.PartType.Cylinder)
	column.Transparency = 0.7
	column:SetAttribute("Lift", 42)
	column:SetAttribute("Height", TOWER_H + 2)
	column:SetAttribute("Radius", 2.5)
	column:SetAttribute("Push", 14)
	column:SetAttribute("PushDir", -liftDir)
	CollectionService:AddTag(column, "BubbleLift")
	part(f, "LiftPad", Vector3.new(0.3, 6, 6), CFrame.new(liftPos + Vector3.new(0, 0.2, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(120, 220, 255), Enum.Material.Neon, Enum.PartType.Cylinder)
	-- the top bell, on the far side of the gallery (phase 2)
	set.topBell = part(f, "TopBell", Vector3.new(2.2, 2.6, 2.2), CFrame.new(centre - liftDir * (GALLERY_R - 2) + Vector3.new(0, TOWER_H + 2.3, 0)), PAD_OFF, Enum.Material.Metal)
	-- three bell pads round the tower, and puddles further out for the lightning
	for k = 0, 2 do
		local a = math.rad(90 + k * 120)
		local pos = centre + Vector3.new(math.cos(a), 0, math.sin(a)) * 20
		local pad = part(f, "BellPad", Vector3.new(0.4, 8, 8), CFrame.new(pos + Vector3.new(0, 0.25, 0)) * CFrame.Angles(0, 0, math.rad(90)), PAD_OFF, Enum.Material.Neon, Enum.PartType.Cylinder)
		local bell = part(f, "PadBell", Vector3.new(1.6, 2, 1.6), CFrame.new(pos + Vector3.new(0, 6, 0)), PAD_OFF, Enum.Material.Metal)
		local post = part(f, "PadPost", Vector3.new(0.4, 5, 0.4), CFrame.new(pos + Vector3.new(0, 4.5, 3.6)), rgb(80, 60, 40))
		local _ = post
		local pl = Instance.new("PointLight")
		pl.Color = PAD_ON
		pl.Range = 14
		pl.Enabled = false
		pl.Parent = pad
		table.insert(set.pads, { part = pad, bell = bell, light = pl, pos = pos, litUntil = 0, by = {} :: { [Player]: boolean } })
	end
	for k = 0, 5 do
		local a = math.rad(k * 60)
		local pos = centre + Vector3.new(math.cos(a), 0, math.sin(a)) * 33
		local pud = part(f, "Puddle", Vector3.new(0.2, 12, 12), CFrame.new(pos + Vector3.new(0, 0.15, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(70, 130, 190), Enum.Material.Glass, Enum.PartType.Cylinder)
		pud.Transparency = 0.25
		table.insert(set.puddles, { part = pud, pos = pos })
	end
	return set
end

local function tidewyrmSetup(api, fight)
	local round, centre = api.round, api.centre
	fight.floor = centre
	fight.pads, fight.puddles, fight.topBell = fight.set.pads, fight.set.puddles, fight.set.topBell

	-- bells: a pad lights while someone stands on it and stays lit `latch` seconds after
	local function latch(): number
		local n = #api.alive()
		return if n <= 1 then 12 elseif n == 2 then 8 elseif n == 3 then 5 else 3
	end
	task.spawn(function()
		while not api.over() do
			task.wait(0.1)
			local now = os.clock()
			if api.over() then
				break
			end
			local groundBells = fight.phase == 1 and not fight.stunned and not fight.stunNow
			local allLit = true
			for _, pad in fight.pads do
				if groundBells then
					for _, p in round.players do
						local hrp = api.isOn(p)
						if hrp and Vector3.new(hrp.Position.X - pad.pos.X, 0, hrp.Position.Z - pad.pos.Z).Magnitude < 4.5 and hrp.Position.Y - centre.Y < 8 then
							if now >= pad.litUntil then
								pad.by = {}
							end
							pad.litUntil = now + latch()
							pad.by[p] = true
						end
					end
				else
					pad.litUntil = 0
				end
				local lit = now < pad.litUntil
				pad.part.Color = if lit then PAD_ON else PAD_OFF
				pad.bell.Color = if lit then PAD_ON else PAD_OFF
				pad.light.Enabled = lit
				allLit = allLit and lit
			end
			if groundBells and allLit then
				-- DONG! everyone who lit a pad gets the credit
				local ringers: { [Player]: boolean } = {}
				for _, pad in fight.pads do
					for p in pad.by do
						ringers[p] = true
					end
					pad.litUntil = 0
					pad.by = {}
				end
				for p in ringers do
					if fight.tags[p] then
						fight.tags[p] += 1
					end
				end
				round:fireNear("bell", { pos = centre + Vector3.new(0, TOWER_H + 3, 0), top = false })
				fight.stunNow = true
			end
			-- the top bell (phase 2): touch it once you're up on the gallery
			local top = fight.topBell
			local ready = fight.phase == 2 and fight.high and not fight.stunned and not fight.stunNow
			top.Color = if ready then PAD_ON else PAD_OFF
			top.Material = if ready then Enum.Material.Neon else Enum.Material.Metal
			if ready then
				for _, p in round.players do
					local hrp = api.isOn(p)
					if hrp and (hrp.Position - top.Position).Magnitude < 5 then
						if fight.tags[p] then
							fight.tags[p] += 1
						end
						round:fireNear("bell", { pos = top.Position, top = true, by = p.DisplayName })
						fight.stunNow = true
						break
					end
				end
			end
		end
	end)
end

local function feetLow(api, hrp: BasePart, h: number?): boolean
	return hrp.Position.Y - api.centre.Y < (h or 4.4)
end

-- the tail sweeps a full circle round the tower: jump it
local function tailSweep(api, fight)
	local round = api.round
	anim(fight, "Sweep")
	api.warnCircle(api.centre, 41)
	round:fireNear("tailsweep", { delay = 1.3, centre = api.centre, radius = 41, seconds = math.pi * 2 / 2.6 })
	if not mwait(api, fight, 1.3) then
		api.clearWarnings()
		anim(fight, "Idle")
		return
	end
	api.clearWarnings()
	local speed = 2.6 -- radians a second
	local swept = 0
	local last = os.clock()
	while swept < math.pi * 2 and not api.over() and not fight.stunNow do
		task.wait(0.03)
		local now = os.clock()
		local step = math.min(0.1, now - last) * speed
		last = now
		local prevTail = flatAngle(api.bodyCF():VectorToWorldSpace(Vector3.new(0, 0, 1)))
		fight.spin += step
		swept += step
		for _, p in round.players do
			local hrp = api.isOn(p)
			if hrp and feetLow(api, hrp) then
				local rel = Vector3.new(hrp.Position.X - api.centre.X, 0, hrp.Position.Z - api.centre.Z)
				local d = rel.Magnitude
				if d > 8 and d < 41 then
					local delta = (flatAngle(rel) - prevTail) % (math.pi * 2)
					if delta <= step + 0.05 then
						api.toRock(p, hrp.Position)
					end
				end
			end
		end
	end
	-- keep it facing where the sweep left it, with no spin offset
	local head = api.bodyCF():VectorToWorldSpace(Vector3.new(0, 0, -1))
	fight.spin = 0
	fight.facing = Vector3.new(head.X, 0, head.Z).Unit
	anim(fight, if fight.high then "High" else "Idle")
end

-- wave rings roll out from the tower: jump each one as it reaches you
local function waveRings(api, fight, count: number)
	local target = api.target()
	if target then
		api.face(target)
	end
	once(fight, "Roar")
	api.fire("roar", { pos = api.bodyCF() * Vector3.new(0, 24, -10), delay = 0.55 })
	if not mwait(api, fight, 0.9) then
		return
	end
	api.ringWave({ centre = api.centre, start = 10, speed = 16, count = count, gap = 1.4 })
end

-- tide lanes (phase 2): it roars at the water and three waves crash out along warned lanes
local function tideLanes(api, fight)
	local round, R = api.round, api.R
	local target = api.target()
	if target then
		api.face(target)
	end
	once(fight, "Storm")
	local first = math.atan2(fight.facing.Z, fight.facing.X)
	local WIDTH, FROM, DELAY = 13, 10, 1.6
	local length = R - 2 - FROM
	local dirs = {}
	for k = 0, 2 do
		local a = first + k * math.pi * 2 / 3
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		local mid = api.centre + dir * (FROM + length / 2) + Vector3.new(0, 0.3, 0)
		local strip = part(api.folder, "Warning", Vector3.new(WIDTH, 0.3, length), CFrame.lookAt(mid, mid + dir), rgb(255, 50, 50), Enum.Material.Neon)
		strip.Transparency = 0.45
		table.insert(dirs, dir)
	end
	local info = { centre = api.centre, dirs = dirs, width = WIDTH, from = FROM, length = length, delay = DELAY }
	round:fireNear("tidelanes", info)
	local ok = mwait(api, fight, DELAY)
	api.clearWarnings()
	if not ok or api.over() then
		return
	end
	round:fireNear("tidecrash", info)
	for _, p in round.players do
		local hrp = api.isOn(p)
		if hrp and feetLow(api, hrp, 6) then
			local rel = Vector3.new(hrp.Position.X - api.centre.X, 0, hrp.Position.Z - api.centre.Z)
			for _, dir in dirs do
				local along = rel:Dot(dir)
				if along > FROM and along < FROM + length and (rel - dir * along).Magnitude < WIDTH / 2 then
					api.toRock(p, api.centre)
					break
				end
			end
		end
	end
	mwait(api, fight, 0.5)
end

-- lightning: some puddles glow, then the bolts land on them
local function lightning(api, fight, count: number)
	local round = api.round
	once(fight, "Storm")
	local list = table.clone(fight.puddles)
	local picks = {}
	for _ = 1, math.min(count, #list) do
		table.insert(picks, table.remove(list, rng:NextInteger(1, #list)))
	end
	for _, pud in picks do
		pud.part.Color = rgb(255, 240, 90)
		pud.part.Material = Enum.Material.Neon
	end
	local targets = {}
	for _, pud in picks do
		table.insert(targets, pud.pos)
	end
	round:fireNear("lightwarn", { targets = targets, delay = 1.3, radius = 6.5 })
	local ok = mwait(api, fight, 1.3)
	for _, pud in picks do
		pud.part.Color = rgb(70, 130, 190)
		pud.part.Material = Enum.Material.Glass
	end
	if not ok or api.over() then
		return
	end
	round:fireNear("lightning", { targets = targets })
	for _, p in round.players do
		local hrp = api.isOn(p)
		if hrp and feetLow(api, hrp, 6) then
			for _, pos in targets do
				if Vector3.new(hrp.Position.X - pos.X, 0, hrp.Position.Z - pos.Z).Magnitude < 6.5 then
					api.toRock(p, pos)
					break
				end
			end
		end
	end
	mwait(api, fight, 0.4)
end

local function tidewyrmBrain(api, fight)
	fight.cycle = (fight.cycle or 0) + 1
	if fight.stunNow then
		fight.stunNow = false
		fight.stunned = true
		fight.spin = 0
		api.clearWarnings()
		anim(fight, if fight.high then "HighStunned" else "Stunned")
		local head = api.bodyCF() * (if fight.high then TW_HEAD_HIGH else TW_HEAD_GROUND)
		api.weakSpot(head, 7, if fight.high then "The bell knocked it out! Hit its head on the gallery!" else "DONG! It's stunned! Hit its head!")
		fight.stunned = false
		anim(fight, if fight.high then "High" else "Idle")
		return
	end
	if fight.phase == 1 then
		tailSweep(api, fight)
		if api.over() or fight.stunNow then
			return
		end
		waveRings(api, fight, 2)
		if api.over() or fight.stunNow then
			return
		end
		lightning(api, fight, 3)
	else
		waveRings(api, fight, 3)
		if api.over() or fight.stunNow then
			return
		end
		lightning(api, fight, 4)
		if api.over() or fight.stunNow then
			return
		end
		tideLanes(api, fight)
	end
	mwait(api, fight, 1.5)
end

-- it changes by climbing the lighthouse; from now on the top bell stuns it
local function tidewyrmTransform(api, fight, seconds: number)
	fight.stunNow = false
	fight.stunned = false
	anim(fight, "Climb")
	api.fire("twclimb", { seconds = seconds, height = TW_LIFT })
	local t0 = os.clock()
	while os.clock() - t0 < seconds and not api.over() do
		fight.pos = fight.floor + Vector3.new(0, TW_LIFT * math.min(1, (os.clock() - t0) / seconds), 0)
		task.wait(0.03)
	end
	fight.pos = fight.floor + Vector3.new(0, TW_LIFT, 0)
	fight.high = true
	anim(fight, "High")
end

local function tidewyrmEnd(fight, won: boolean)
	if won and fight.floor then
		fight.pos = fight.floor -- back down to the rock to collapse
		fight.spin = 0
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

-- A boss = name, health, body, brain, and if it needs them: scenery (props put up before the intro),
-- setup (starts its own loops), onPhase2 (looks), transform (its own phase-2 change), onEnd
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
	Matriarch = {
		name = "The Lantern Matriarch",
		hp = function(players: number): number
			return 10 + 6 * players
		end,
		body = matriarchBody,
		brain = matriarchBrain,
		onPhase2 = matriarchPhase2,
		scenery = matriarchScenery,
		setup = matriarchSetup,
		walkClip = "Swim",
		hint = "Carry 2 lantern jellies into her lure to stun her!",
		tagLabel = "Jellies fed",
		tagWord = "jellies",
	},
	Tidewyrm = {
		name = "Old Tidewyrm",
		hp = function(players: number): number
			return 10 + 6 * players
		end,
		body = tidewyrmBody,
		brain = tidewyrmBrain,
		transform = tidewyrmTransform,
		face = Vector3.new(1, 0, 1).Unit, -- clear of the bubble elevator and the bell pads
		scenery = tidewyrmScenery,
		setup = tidewyrmSetup,
		onEnd = tidewyrmEnd,
		hint = "Run over all 3 bell pads to stun it!",
		tagLabel = "Bells rung",
		tagWord = "bells",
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
Boss.order = { "Clamjaw", "Matriarch", "Tidewyrm" } -- surfaces in turn
local nextIndex = 1

-- Studio testing: make `id` the next boss to surface
function Boss.forceNext(id: string)
	local i = table.find(Boss.order, id)
	if i then
		nextIndex = i
	end
end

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
	local def = BOSSES[id]
	round.bossDef, round.bossId = def, id
	local home = round.zone.arena.Position
	local face = def.face or Vector3.new(1, 0, 0) -- toward the last player's spawn spot (a solo player's too)
	if def.body then
		local m = def.body(round.folder)
		m:PivotTo(CFrame.lookAt(home, home + face))
		round.bossBody = m
	end
	if def.scenery then
		round.bossSet = def.scenery(round)
	end
	round.bossFace = face
end

-- Added to the "intro" event: the cutscene has to know who surfaces, and where. `key` = everyone gets
-- the long film once for each boss.
function Boss.introInfo(round): { [string]: any }
	return { key = round.bossId, boss = round.bossId, bossName = round.bossDef.name, pos = round.zone.arena.Position, face = round.bossFace }
end

---------------------------------------------------------------------------
-- the fight
---------------------------------------------------------------------------
local TRANSFORM = 2.8 -- seconds a boss needs to change at half health
local COMBO_GAP = 2.5 -- the team's next hit has to come this fast to keep the combo
local ROCK_GRACE = 1.5 -- seconds nothing hits you after you come back from the rock

function Boss.run(round)
	local def = round.bossDef or BOSSES.StandIn
	local zone = round.zone
	local centre = zone.arena.Position
	local R = zone.arenaRadius
	-- Studio testing: workspace attribute BossHp = a short fight
	local testHp = game:GetService("RunService"):IsStudio() and workspace:GetAttribute("BossHp")
	local maxHp = testHp or def.hp(#round.players)
	local fight = {
		hp = maxHp,
		maxHp = maxHp,
		phase = 1,
		hits = {} :: { [Player]: number },
		tags = {} :: { [Player]: number },
		onRock = {} :: { [Player]: number },
		lastHit = {} :: { [Player]: number },
		pos = centre,
		facing = def.face or Vector3.new(1, 0, 0),
		spin = 0,
		clawAt = nil :: Vector3?,
		model = nil :: Model?,
		set = round.bossSet or (def.scenery and def.scenery(round)), -- its props in the arena
		cycle = 0,
		combo = 0, -- the team's hits in a row
		lastTeamHit = -math.huge,
		changing = false, -- the phase-2 change is on: no attacks, no hits
		changeNow = false, -- half health was just reached
		grace = {} :: { [Player]: number }, -- nothing hits you before this time
		hero = nil :: Player?, -- who landed the last hit
		walkClip = def.walkClip or "Walk",
		onToRock = nil :: ((Player) -> ())?, -- a boss's hook when someone is sent to the rock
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
		local ready = round.bossBody
		fight.model = if ready and ready.Parent then ready else def.body(round.folder)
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
	round:fire("boss", { name = def.name, hp = maxHp, maxHp = maxHp, id = round.bossId, hint = def.hint })

	-----------------------------------------------------------------------
	-- the API a brain uses
	-----------------------------------------------------------------------
	local api = { centre = centre }

	function api.over(): boolean
		return fight.hp <= 0 or round.ended or round:timeLeft() <= 0 or round:activeCount() == 0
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
		anim(fight, fight.walkClip)
		while os.clock() - t0 < seconds and not api.over() and not fight.stunNow do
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
		if not round.active[p] or fight.onRock[p] or fight.changing or api.over() or os.clock() < (fight.grace[p] or 0) then
			return
		end
		if Powerups.has(p, "Shield") then
			Powerups.consume(p, "Shield")
			fight.grace[p] = os.clock() + 0.5 -- the same hit can't also land
			Net.notify(p, "POP! Your Bubble Shield saved you!", rgb(140, 225, 255), "big")
			return
		end
		fight.onRock[p] = os.clock() + B.respawn
		p:SetAttribute("OnRock", true)
		Powerups.emote(p, "Dizzy", B.respawn)
		round:respawn(p, Layout.bossRockCF() * CFrame.new(rng:NextNumber(-3, 3), 0, rng:NextNumber(-2, 2)))
		Net.MiniGame:FireClient(p, "rock", { seconds = B.respawn, from = from })
		if fight.onToRock then
			fight.onToRock(p)
		end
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
		round:fireNear("warn", { targets = targets, delay = delay, radius = radius })
		if host then
			host:SetAttribute("FollowClip", "Cheer")
		end
		api.wait(delay)
		folder:ClearAllChildren()
		if api.over() then
			return
		end
		round:fireNear("bossslam", { targets = targets, radius = radius, move = "slam" })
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
		round:fireNear("warn", { targets = targets, delay = 1.5, radius = 5 })
		once(fight, "Cannon") -- the portholes fire 1.05 s in
		api.wait(1.05)
		round:fireNear("cannon", { from = fight.pos + Vector3.new(0, 10, 0), targets = targets, fall = 0.45 })
		api.wait(0.45)
		folder:ClearAllChildren()
		if api.over() then
			return
		end
		round:fireNear("bossslam", { targets = targets, radius = 5, move = "cannon" })
		hitCircles(targets, 5)
	end

	-- rings that roll out along the floor from info.centre: jump each one as it reaches you
	function api.ringWave(info: { centre: Vector3, start: number, speed: number, count: number, gap: number })
		local BAND = 2.2
		round:fireNear("waverings", { centre = info.centre, start = info.start, speed = info.speed, count = info.count, gap = info.gap, maxR = R })
		local t0 = os.clock()
		local hit: { [number]: { [Player]: boolean } } = {}
		for i = 1, info.count do
			hit[i] = {}
		end
		while not api.over() and not fight.stunNow do
			local t = os.clock() - t0
			local alive = false
			for i = 1, info.count do
				local r = info.start + info.speed * (t - (i - 1) * info.gap)
				if r < R then
					alive = true
				end
				if r > info.start and r < R then
					for _, p in round.players do
						local hrp = not hit[i][p] and api.isOn(p)
						if hrp and feetLow(api, hrp) then
							local d = Vector3.new(hrp.Position.X - info.centre.X, 0, hrp.Position.Z - info.centre.Z).Magnitude
							if math.abs(d - r) < BAND then
								hit[i][p] = true
								toRock(p, hrp.Position)
							end
						end
					end
				end
			end
			if not alive then
				break
			end
			task.wait(0.03)
		end
	end

	-- the claw comes down in front of it and sends one ring across the whole floor
	function api.quake()
		local target = api.target()
		if target then
			api.face(target)
		end
		local spot = clamp(fight.pos + fight.facing * 13, 6)
		if fight.model then
			fight.model:SetAttribute("ClawAt", spot)
		end
		once(fight, "Slam")
		round:fireNear("quake", { pos = spot, delay = 1.3 })
		api.slam({ spot }, 1.3, 9)
		if not api.over() then
			api.ringWave({ centre = spot, start = 9, speed = 17, count = 1, gap = 1 })
		end
		if fight.model then
			fight.model:SetAttribute("ClawAt", nil)
		end
	end

	-- the weak spot glows at `pos` for `seconds`: touch it to hit the boss
	function api.weakSpot(pos: Vector3, seconds: number, msg: string?)
		local w = part(round.folder, "WeakSpot", Vector3.new(3.4, 3.4, 3.4), CFrame.new(pos), rgb(255, 230, 90), Enum.Material.Neon, Enum.PartType.Ball)
		-- fair play: a weak spot that is open when the clock runs out stays open to the end
		local short = seconds + 0.1 - round:timeLeft()
		if short > 0 then
			round.duration += short
			round:fireNear("overtime", {})
		end
		weak = w
		round:fireNear("stun", { pos = pos, seconds = seconds, msg = msg })
		local t0 = os.clock()
		while os.clock() - t0 < seconds and not api.over() and not fight.changeNow do
			task.wait(0.05)
		end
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
				while crab.Parent and os.clock() - born < 12 and not api.over() and not fight.changing do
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
		round:fireNear("spin", { delay = 1.2, from = fight.pos, to = stop })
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
	local comboNeed = math.clamp(#round.players + 2, 3, 8) -- hits in a row for a TEAM SMASH
	local lastCall = false
	task.spawn(function()
		while not round.ended and not api.over() do
			local now = os.clock()
			for p, untilT in fight.onRock do
				if now >= untilT then
					fight.onRock[p] = nil
					fight.grace[p] = now + ROCK_GRACE
					p:SetAttribute("OnRock", nil)
					if round.active[p] then
						round:respawn(p, round:ringSpot(rng:NextInteger(1, 12), 12, 46))
					end
				end
			end
			if not lastCall and round:timeLeft() <= 20 then
				lastCall = true
				round:fireNear("lastchance", { seconds = 20 })
			end
			for _, p in round.players do
				local hrp = fight.hp > 0 and round.active[p] and not fight.onRock[p] and Powerups.hrp(p)
				if not hrp then
					continue
				end
				if hrp.Position.Y < centre.Y - 25 then
					toRock(p)
				elseif weak and (hrp.Position - weak.Position).Magnitude < 5.5 and now - (fight.lastHit[p] or 0) >= B.hitCooldown then
					fight.lastHit[p] = now
					fight.hits[p] += 1
					fight.hero = p
					fight.combo = if now - fight.lastTeamHit <= COMBO_GAP then fight.combo + 1 else 1
					fight.lastTeamHit = now
					local smash = fight.combo % comboNeed == 0
					fight.hp = math.max(0, fight.hp - (if not smash then 1 elseif #round.players > 6 then 3 else 2))
					round:fireNear("bosshit", {
						pos = weak.Position,
						by = p.DisplayName,
						userId = p.UserId,
						combo = fight.combo,
						need = comboNeed,
						smash = smash,
						kill = fight.hp <= 0,
					})
					once(fight, "Hurt")
					if fight.phase == 1 and fight.hp > 0 and fight.hp <= fight.maxHp / 2 then
						fight.phase = 2
						fight.changeNow = true -- closes the weak spot; the main loop runs the change
						weak = nil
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
						stat = if fight.onRock[p] then "On the respawn rock..." else (def.hint or "Dodge, then hit the glowing weak spot!"),
						mine = string.format("Your hits: %d   %s: %d", fight.hits[p], def.tagLabel or "Crabs tagged", fight.tags[p]),
					})
				end
			end
			task.wait(0.15)
		end
	end)

	-- what a boss's own code (setup + moves) needs beyond the shared moves
	api.round = round
	api.R = R
	api.folder = folder
	api.part = part
	api.bodyCF = bodyCF
	api.clamp = clamp
	api.warnCircle = warnCircle
	api.hitCircles = hitCircles
	function api.isOn(p: Player): BasePart?
		return if round.active[p] and not fight.onRock[p] then Powerups.hrp(p) else nil
	end
	function api.clearWarnings()
		folder:ClearAllChildren()
	end
	if def.setup then
		def.setup(api, fight)
	end

	-- half health: nothing can hit anyone (or the boss) while it changes, and the clock gets the time back
	local function change()
		fight.changing = true
		fight.changeNow = false
		fight.stunNow = false
		fight.spin = 0
		folder:ClearAllChildren()
		round.duration += TRANSFORM
		if fight.model then
			fight.model:SetAttribute("ClawAt", nil)
			fight.model:SetAttribute("Phase", 2) -- client/BossMob: Clamjaw's cracks, embers and a glow
		end
		anim(fight, "Idle")
		if def.onPhase2 then
			def.onPhase2(fight)
		end
		round:fireNear("phase2", { name = def.name, id = round.bossId, pos = fight.pos, face = fight.facing, seconds = TRANSFORM })
		if def.transform then
			def.transform(api, fight, TRANSFORM)
		else
			api.wait(TRANSFORM)
		end
		fight.changing = false
	end

	while not api.over() do
		def.brain(api, fight)
		if fight.changeNow and not api.over() then
			change()
		end
		task.wait()
	end
	local won = fight.hp <= 0
	local high = math.max(0, fight.pos.Y - centre.Y) -- how far up the lighthouse the last hit found it
	if def.onEnd then
		def.onEnd(fight, won) -- e.g. the Tidewyrm drops back to the ground before it flops
		task.wait()
	end
	poseConn:Disconnect()
	folder:ClearAllChildren()
	local empty = round:activeCount() == 0
	local seconds = if won then 5 else 3.6
	if fight.model then
		-- the night and the storm lift; players in the round see the finale scene, everyone else
		-- sees the boss flop over (or sink back into the lagoon)
		fight.model:SetAttribute("Dark", nil)
		fight.model:SetAttribute("Storm", nil)
		fight.model:SetAttribute("ClawAt", nil)
		if won then
			anim(fight, "Defeat") -- a once-clip used as the loop holds its last pose
		else
			fight.model:SetAttribute("Exit", true)
		end
		if not empty then
			fight.model.Parent = workspace -- the round folder can go before the scene is over
			game:GetService("Debris"):AddItem(fight.model, seconds - 0.2)
		end
	end
	for p in fight.onRock do
		p:SetAttribute("OnRock", nil)
	end
	if won then
		for _, p in round.players do
			if round.active[p] then
				Powerups.emote(p, "Victory", seconds)
			end
		end
	end
	-- the framework fires this as "finale" and waits `seconds`; the same goes to people watching
	local ending = {
		won = won,
		reason = if won then def.name .. " is beaten!" else def.name .. " got away!",
		pos = fight.pos,
		seconds = seconds,
		boss = round.bossId,
		bossName = def.name,
		face = fight.facing,
		high = high,
		hero = if won and fight.hero then fight.hero.UserId else nil,
		left = fight.hp,
		team = round:activeCount(),
	}
	round.finale = ending
	round:fireNear(if won then "bossdown" else "bossescape", ending)
	-- gifts by how much you helped (weak-spot hits; each thief crab tagged counts as one)
	local results = {}
	for _, p in round.players do
		local h = fight.hits[p] + fight.tags[p]
		local tier = if won then (if h >= 3 then "Gold" elseif h >= 1 then "Silver" else "Bronze") else (if h >= 3 then "Silver" else "Bronze")
		if won and h >= 1 then
			-- the boss's trophy Big Tank skin (TankSkinService, the tank skins chat); once per player
			local svc = script:FindFirstAncestor("MiniGameService").Parent:FindFirstChild("TankSkinService")
			if svc then
				pcall(function()
					require(svc).grantTrophy(p, def.name)
				end)
			end
		end
		table.insert(results, { player = p, value = h, text = string.format("%d hits, %d %s", fight.hits[p], fight.tags[p], def.tagWord or "crabs"), tier = tier })
	end
	table.sort(results, function(a, b)
		return a.value > b.value
	end)
	return results
end

return Boss
