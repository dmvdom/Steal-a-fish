-- Eggs in the ocean: spawning in nests, stealing (hold E), carrying, and the guardian mobs.
-- Every nest has a guardian sleeping next to it. Stealing one of its eggs startles it awake; it
-- chases the thief back to the beach, then swims home and falls asleep again.
-- The server only moves an invisible "GuardianRoot" part per guardian; clients draw and animate
-- the creature (see client/Guardians.luau).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Mobs = require(Shared.Mobs)
local FishBuilder = require(Shared.FishBuilder)
local ClamBuilder = require(Shared.ClamBuilder)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local FishPerks = require(Shared.FishPerks)

local ClamService = {}

local ATTACK_HOLD = 2 -- seconds a guardian stays where it caught someone: client/MobAttack plays its attack there

local map = workspace:WaitForChild("Map")
local biomesFolder = map:WaitForChild("Biomes")
local rng = Random.new()

local clamFolder = Instance.new("Folder")
clamFolder.Name = "Clams"
clamFolder.Parent = workspace
-- A Persistent model, not a Folder: with StreamingEnabled a GuardianRoot that swims away from a
-- player stops getting position updates on that client, so the drawn guardian froze mid-swim
-- (often by the dock) while the server had it home asleep. Persistent keeps every root updated.
local guardianFolder = Instance.new("Model")
guardianFolder.Name = "Guardians"
guardianFolder.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
guardianFolder.Parent = workspace

type Guardian = {
	part: BasePart,
	species: string,
	nest: any,
	state: string, -- "Sleep" | "Alert" | "Chase" | "Return"
	target: Player?,
	temp: boolean,
	pos: Vector3,
	half: number, -- half height (keeps it resting on the sea floor)
	reach: number, -- catch distance
	holdUntil: number?, -- stays put after a catch until its attack is over (os.clock)
}
type Nest = { biome: number, home: CFrame, spots: { any }, guardian: Guardian?, boss: string? }
type Spot = { part: BasePart, nest: Nest, biome: number, clam: Model?, rarity: string?, variant: string?, respawnAt: number }
type Carry = { rarity: string, variant: string, chased: boolean, biome: number, nest: Nest?, world: number }
type Chase = { guardian: Guardian, mult: number, easy: boolean, start: number, delay: number, shield: number?, shieldUntil: number? }

local nests: { Nest } = {}
local spots: { Spot } = {}
local guardians: { Guardian } = {}
local carries: { [Player]: Carry } = {}
local chases: { [Player]: Chase } = {}
local shieldReady: { [Player]: number } = {} -- Shield perk cooldown (os.clock)
local dropped: { Spot } = {} -- eggs dropped in the sea (caught or the Drop button), grabbable again

---------------------------------------------------------------------------
-- Helpers
---------------------------------------------------------------------------
local function pickWeighted(weights: { [string]: number }): string
	local total = 0
	for _, w in weights do
		total += w
	end
	local r = rng:NextNumber() * total
	for k, w in weights do
		r -= w
		if r <= 0 then
			return k
		end
	end
	return next(weights) :: string
end

local function rollVariant(): string
	for i = #Config.ClamVariants, 2, -1 do
		local v = Config.ClamVariants[i]
		if rng:NextNumber() < v.chance then
			return v.name
		end
	end
	return "Normal"
end

local function isSpecial(rarity: string, variant: string): boolean
	return Config.rarityIndex(rarity) >= 5 or variant == "Golden" or variant == "Diamond"
end

-- Size of each species, measured once by building its model.
local sizeCache: { [string]: Vector3 } = {}
local function sizeOf(species: string): Vector3
	local s = sizeCache[species]
	if not s then
		local m = FishBuilder.buildSpec(Mobs.spec(species), "Normal")
		local _, size = m:GetBoundingBox()
		m:Destroy()
		s = size
		sizeCache[species] = size
	end
	return s
end

---------------------------------------------------------------------------
-- Guardians
---------------------------------------------------------------------------
local function setState(g: Guardian, state: string)
	g.state = state
	g.part:SetAttribute("State", state)
end

local function setSpecies(g: Guardian, species: string)
	g.species = species
	local size = sizeOf(species)
	g.half = size.Y / 2
	g.reach = math.max(Config.SHARK_CATCH_DIST, math.max(size.X, size.Z) * 0.35)
	-- how far the part sits above the nest floor: clients hang Blender box-mobs (often taller than
	-- the voxel sprite measured here) from this, so their bellies rest on the floor, not under it.
	-- Set before Species: clients rebuild the model when Species changes and read Half then.
	g.part:SetAttribute("Half", g.half)
	g.part:SetAttribute("Species", species)
end

local function homePose(g: Guardian): CFrame
	return g.nest.home + Vector3.new(0, g.half + 0.3, 0)
end

local function newGuardian(nest: Nest, species: string, temp: boolean): Guardian
	local part = Instance.new("Part")
	part.Name = "GuardianRoot"
	part.Size = Vector3.new(2, 2, 2)
	part.Transparency = 1
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part:SetAttribute("Biome", nest.biome)
	local g: Guardian = { part = part, species = species, nest = nest, state = "Sleep", target = nil, temp = temp, pos = Vector3.zero, half = 2, reach = Config.SHARK_CATCH_DIST }
	setSpecies(g, species)
	local pose = homePose(g)
	g.pos = pose.Position
	part.CFrame = pose
	setState(g, "Sleep")
	part.Parent = guardianFolder
	table.insert(guardians, g)
	return g
end

local function removeGuardian(g: Guardian)
	local i = table.find(guardians, g)
	if i then
		table.remove(guardians, i)
	end
	g.part:Destroy()
end

local function randomSpecies(biome: number): string
	local pool = Mobs.ByArea[biome] or Mobs.ByArea[1]
	return pool[rng:NextInteger(1, #pool)]
end

---------------------------------------------------------------------------
-- Eggs
---------------------------------------------------------------------------
local function clamBillboard(model: Model, rarity: string, variant: string, world: number)
	local root = model.PrimaryPart :: BasePart
	local special = isSpecial(rarity, variant)
	local g = Instance.new("BillboardGui")
	g.Name = "ClamGui"
	g.Size = if special then UDim2.fromScale(12, 3.2) else UDim2.fromScale(8, 2.2)
	g.StudsOffsetWorldSpace = Vector3.new(0, if special then 6 else 4.5, 0)
	g.MaxDistance = if special then 700 else 150
	g.LightInfluence = 0
	local t = Instance.new("TextLabel")
	t.BackgroundTransparency = 1
	t.Size = UDim2.fromScale(1, 0.6)
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.Text = ClamBuilder.displayName(rarity, variant, world)
	t.TextColor3 = Config.Rarities[rarity].color
	t.TextStrokeTransparency = 0.1
	t.Parent = g
	local s = t:Clone()
	s.Position = UDim2.fromScale(0, 0.6)
	s.Size = UDim2.fromScale(1, 0.4)
	s.Text = if special then "RARE FIND! STEAL IT" else "STEAL"
	s.TextColor3 = if special then Color3.fromRGB(255, 230, 90) else Color3.new(1, 1, 1)
	s.Parent = g
	g.Parent = root
end

local function makeEgg(spot: Spot, r: string, v: string, cf: CFrame, withPrompt: boolean): Model
	local model = ClamBuilder.build(r, v, 1, true, Config.eggSet(spot.biome))
	model:PivotTo(cf)
	clamBillboard(model, r, v, Config.eggSet(spot.biome))
	model:SetAttribute("Biome", spot.biome)
	model:SetAttribute("Special", isSpecial(r, v))
	model:SetAttribute("Lair", spot.nest ~= nil and spot.nest.boss ~= nil) -- boss-lair egg (lobby What's On board)
	if isSpecial(r, v) then
		-- always sent to every player (even far away) so its light beacon can be spotted
		model.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
	end
	spot.clam = model
	spot.rarity = r
	spot.variant = v
	if withPrompt then
		ClamService.addPrompt(spot)
	end
	model.Parent = clamFolder
	return model
end

function ClamService.addPrompt(spot: Spot)
	local model = spot.clam :: Model
	local r = spot.rarity :: string
	local v = spot.variant :: string
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "StealPrompt"
	prompt.ActionText = "Steal"
	prompt.ObjectText = ClamBuilder.displayName(r, v, Config.eggSet(spot.biome))
	prompt.HoldDuration = 0.8 + Config.rarityIndex(r) * 0.15
	prompt.MaxActivationDistance = 12
	prompt.RequiresLineOfSight = false
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.Parent = model.PrimaryPart
	prompt.Triggered:Connect(function(player)
		ClamService.trySteal(player, spot)
	end)
end

local function spawnClam(spot: Spot)
	if spot.clam then
		spot.clam:Destroy()
	end
	local biome = Config.Biomes[spot.biome]
	local cf = CFrame.new(spot.part.Position - Vector3.new(0, 0.5, 0)) * CFrame.Angles(0, rng:NextNumber() * math.pi * 2, 0)
	local lair = spot.nest.boss and Mobs.Bosses[spot.biome] -- boss lairs roll from the boss's better weights
	makeEgg(spot, pickWeighted(if lair then lair.clams else biome.clams), rollVariant(), cf, true)
end

-- Read the nests from the map and put a sleeping guardian next to each one.
for i = 1, #Config.Biomes do
	task.wait() -- one area per frame: see the note in init.server
	local folder = biomesFolder:FindFirstChild("Biome" .. i)
	local nestFolder = folder and folder:FindFirstChild("Nests")
	if nestFolder then
		for _, nf in nestFolder:GetChildren() do
			local home = nf:FindFirstChild("GuardianHome") :: BasePart?
			if home then
				local nest: Nest = { biome = i, home = home.CFrame, spots = {}, guardian = nil, boss = home:GetAttribute("Boss") :: string? }
				for _, p in nf:GetChildren() do
					if p:IsA("BasePart") and p.Name:sub(1, 4) == "Spot" then
						local spot: Spot = { part = p, nest = nest, biome = i, clam = nil, respawnAt = 0 }
						table.insert(nest.spots, spot)
						table.insert(spots, spot)
					end
				end
				nest.guardian = newGuardian(nest, nest.boss or randomSpecies(i), false)
				table.insert(nests, nest)
			end
		end
	end
end

---------------------------------------------------------------------------
-- Carrying
---------------------------------------------------------------------------
local function attachCarried(player: Player, rarity: string, variant: string)
	local character = player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not character or not hrp then
		return
	end
	local old = character:FindFirstChild("CarriedClam")
	if old then
		old:Destroy()
	end
	local carry = carries[player]
	local m = ClamBuilder.build(rarity, variant, 0.75, false, carry and carry.world)
	m.Name = "CarriedClam"
	local root = m.PrimaryPart :: BasePart
	root.Anchored = false
	m:PivotTo(hrp.CFrame * CFrame.new(0, 3.3, 0))
	local w = Instance.new("WeldConstraint")
	w.Part0 = hrp
	w.Part1 = root
	w.Parent = root
	m.Parent = character
end

function ClamService.getCarry(player: Player): Carry?
	return carries[player]
end

local function endChase(player: Player)
	local chase = chases[player]
	if not chase then
		return
	end
	chases[player] = nil
	local g = chase.guardian
	g.target = nil
	setState(g, "Return")
end

function ClamService.clearCarry(player: Player)
	carries[player] = nil
	endChase(player)
	player:SetAttribute("Carrying", nil)
	local character = player.Character
	local m = character and character:FindFirstChild("CarriedClam")
	if m then
		m:Destroy()
	end
end

---------------------------------------------------------------------------
-- Stealing + chase
---------------------------------------------------------------------------
-- how much faster than its Speed the player's boat goes (Swimming Gear, creature parts)
local function boatGear(player: Player): number
	return ((player:GetAttribute("BoatMult") or 1) :: number) * (1 + ((player:GetAttribute("PartsSpeed") or 0) :: number))
end

-- how fast the guardian swims right now (read every frame: gear can be swapped mid-chase)
local function huntSpeed(player: Player, chase: Chase, dist: number): number
	local gear = boatGear(player)
	local rules = Config.chaseRules(chase.guardian.nest.biome, gear)
	local speed = rules.speed
	if not chase.easy then
		-- far behind: sprint faster than the boat, easing off over the last 25 studs
		local sprint = math.max(speed, ((player:GetAttribute("WalkSpeed") or 16) :: number) * gear * Config.CHASE_SPRINT)
		speed += (sprint - speed) * math.clamp((dist - rules.keep) / 25, 0, 1)
	end
	return speed * chase.mult
end

local function startChase(player: Player, nest: Nest)
	local g = nest.guardian :: Guardian
	if g.target ~= nil then
		-- already chasing someone else: a second guardian of the same kind wakes up
		g = newGuardian(nest, g.species, true)
	end
	g.target = player
	setState(g, "Alert")
	local rules = Config.chaseRules(nest.biome, boatGear(player))
	local mult, easy = 1, false
	local boss = nest.boss and Mobs.Bosses[nest.biome]
	if boss then
		mult *= boss.speedMult or 1 -- bosses are huge: a bit slower so a fast player can still escape
		g.reach = boss.reach or g.reach
	end
	local profile = DataService.get(player)
	if profile and Net.potionActive(profile, "Repel") then
		mult *= Config.REPEL_MULT
	end
	local delay = rules.delay
	if profile and profile.tutorial <= 2 then
		-- the very first steal stays easy: the guardian wakes later and swims slower
		easy = true -- and never sprints
		mult *= Config.Boats.TUTORIAL_GUARD
		delay += Config.Boats.TUTORIAL_DELAY
	end
	-- Stealth perk: the guardian takes longer to wake up (followed fish, capped)
	local perks = if profile then Net.perks(profile) else {}
	delay *= 1 + (perks.stealth or 0)
	chases[player] = { guardian = g, mult = mult, easy = easy, start = os.clock(), delay = delay, shield = perks.shield }
	Net.Chase:FireClient(player, "start", { biome = nest.biome, speed = rules.speed * mult, guardian = g.part, species = g.species })
end

function ClamService.trySteal(player: Player, spot: Spot)
	local profile = DataService.get(player)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not profile or not spot.clam or not humanoid or humanoid.Health <= 0 then
		return
	end
	-- you need a base to bring the egg home to (PlotService sets PlotIndex when you claim one)
	if player:GetAttribute("PlotIndex") == nil then
		Net.notify(player, "Claim a base first!", Color3.fromRGB(255, 200, 80), "big")
		return
	end
	if carries[player] then
		Net.notify(player, "You're already carrying one!", Color3.fromRGB(255, 200, 80))
		return
	end
	local rarity, variant = spot.rarity :: string, spot.variant :: string
	spot.clam:Destroy()
	spot.clam = nil
	spot.respawnAt = os.time() + Config.CLAM_RESPAWN
	-- picking an egg back up on the beach (after dropping it there) doesn't wake anything up
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local onBeach = hrp ~= nil and hrp.Position.Z > Config.safeZAt(hrp.Position.Z)
	local world = Config.eggSet(spot.biome)
	carries[player] = { rarity = rarity, variant = variant, chased = not onBeach, biome = spot.biome, nest = spot.nest, world = world }
	player:SetAttribute("Carrying", ClamBuilder.displayName(rarity, variant, world))
	attachCarried(player, rarity, variant)
	profile.stolen = (profile.stolen or 0) + 1 -- lobby Top Thieves board (LobbyService)
	if profile.tutorial == 1 then
		profile.tutorial = if onBeach then 3 else 2
	end
	Net.dirty(player)
	if not onBeach then
		startChase(player, spot.nest)
	end
end

---------------------------------------------------------------------------
-- Dropped eggs (caught by a guardian, or the Drop button)
---------------------------------------------------------------------------
local DROPPED_LIFETIME = 45
local dropParams = RaycastParams.new()
dropParams.FilterType = Enum.RaycastFilterType.Exclude
dropParams.RespectCanCollide = true -- land on the sea floor, not on see-through decorations

local dropCount = 0
-- returns where the egg comes to rest and its number (the egg model has it as DropId)
local function dropEgg(player: Player, carry: Carry): (Vector3?, number?)
	local character = player.Character
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not hrp or not carry.nest then
		return nil, nil
	end
	local nest = carry.nest :: Nest
	local start = hrp.Position + Vector3.new(0, 2.5, 0)
	-- find the sea floor under the player
	local ignore: { Instance } = { clamFolder, guardianFolder }
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(ignore, p.Character)
		end
	end
	dropParams.FilterDescendantsInstances = ignore
	local hit = workspace:Raycast(hrp.Position, Vector3.new(0, -60, 0), dropParams)
	local floorY = if hit then hit.Position.Y else Config.Biomes[nest.biome].floorY
	local landing = Vector3.new(start.X, floorY, start.Z)
	local yaw = CFrame.Angles(0, rng:NextNumber() * math.pi * 2, 0)
	local drop: Spot = { part = hrp, nest = nest, biome = nest.biome, clam = nil, respawnAt = 0 }
	local model = makeEgg(drop, carry.rarity, carry.variant, CFrame.new(start) * yaw, false)
	dropCount += 1
	local dropId = dropCount
	model:SetAttribute("DropId", dropId) -- so whoever was caught can swap it for the egg out of their hands
	-- tumble down and bounce on the floor, then it can be grabbed again
	local cfv = Instance.new("CFrameValue")
	cfv.Value = CFrame.new(start) * yaw
	cfv.Changed:Connect(function(cf)
		if model.Parent then
			model:PivotTo(cf)
		end
	end)
	local tween = TweenService:Create(cfv, TweenInfo.new(0.7, Enum.EasingStyle.Bounce, Enum.EasingDirection.Out), { Value = CFrame.new(landing) * yaw })
	tween:Play()
	tween.Completed:Connect(function()
		cfv:Destroy()
		if model.Parent and drop.clam == model then
			ClamService.addPrompt(drop)
		end
	end)
	table.insert(dropped, drop)
	task.delay(DROPPED_LIFETIME, function()
		if drop.clam == model then
			model:Destroy()
			drop.clam = nil
		end
		local i = table.find(dropped, drop)
		if i then
			table.remove(dropped, i)
		end
	end)
	return landing, dropId
end

-- The egg a boat's claw can reach: the nearest one (flat distance) within `radius` of `pos`,
-- nest eggs and dropped ones alike, out in the sea. Returns the spot and the egg's position.
function ClamService.findGrabbable(pos: Vector3, radius: number): (Spot?, Vector3?)
	local best, bestPos, bestD = nil, nil, radius
	local function check(spot: Spot)
		local m = spot.clam
		if not m or not m.Parent then
			return
		end
		local p = m:GetPivot().Position
		if p.Z > Config.safeZAt(p.Z) then
			return -- on a beach: walk up and take it
		end
		local d = Vector3.new(p.X - pos.X, 0, p.Z - pos.Z).Magnitude
		if d <= bestD then
			best, bestPos, bestD = spot, p, d
		end
	end
	for _, spot in spots do
		check(spot)
	end
	for _, spot in dropped do
		check(spot)
	end
	return best, bestPos
end

-- An egg from this area made it home: remember the area. Finishing a world opens the one that needs it.
local function markZone(player: Player, profile, biome: number?)
	local b = biome and Config.Biomes[biome]
	if not b then
		return
	end
	profile.zonesDone = profile.zonesDone or {}
	local key = tostring(biome)
	if profile.zonesDone[key] then
		return
	end
	profile.zonesDone[key] = true
	for wi, w in Config.Worlds do
		if w.needs == b.world then
			local done, all = Config.zonesDone(profile, b.world)
			task.delay(2.5, function() -- after the escape message
				if Config.worldUnlocked(profile, wi) then
					return -- the gate opens in its own big scene (client/Dimension)
				elseif done >= all then
					Net.notify(player, string.format("Every zone of %s done! Rebirth to open %s", Config.Worlds[b.world].name, w.name), w.color, "big")
				else
					Net.notify(player, string.format("%s done! %d of %d zones to open %s", b.name, done, all, w.name), w.color)
				end
			end)
		end
	end
end

local function escaped(player: Player)
	local carry = carries[player]
	local profile = DataService.get(player)
	endChase(player)
	if not carry or not profile then
		return
	end
	carry.chased = false
	markZone(player, profile, carry.biome)
	profile.streak += 1
	profile.bestStreak = math.max(profile.bestStreak, profile.streak)
	profile.escapes += 1
	local gems = Config.escapeGems(profile.streak)
	profile.gems += gems
	if profile.tutorial == 2 then
		profile.tutorial = 3
	end
	Net.Chase:FireClient(player, "escaped", { gems = gems, streak = profile.streak })
	Net.dirty(player)
end

local function caught(player: Player, g: Guardian)
	local profile = DataService.get(player)
	local carry = carries[player]
	local drop, dropId, egg = nil, nil, nil
	if carry then
		drop, dropId = dropEgg(player, carry) -- the egg falls where you got hit
		egg = { rarity = carry.rarity, variant = carry.variant, world = carry.world }
	end
	ClamService.clearCarry(player)
	if profile then
		profile.streak = 0
		if profile.tutorial == 2 then
			profile.tutorial = 1 -- lost the tutorial egg, go steal another
		end
		Net.dirty(player)
	end
	Net.Chase:FireClient(player, "caught", { from = g.pos, guardian = g.part, species = g.species, egg = egg, drop = drop, dropId = dropId })
end

function ClamService.drop(player: Player)
	local carry = carries[player]
	if carry then
		dropEgg(player, carry)
		ClamService.clearCarry(player)
		local profile = DataService.get(player)
		if profile and profile.tutorial == 2 then
			profile.tutorial = 1
			Net.dirty(player)
		end
		Net.Chase:FireClient(player, "end", {})
		Net.notify(player, "You dropped it!", Color3.fromRGB(255, 200, 80))
	end
end

local function face(g: Guardian, toward: Vector3)
	local look = toward - g.pos
	if look.Magnitude > 0.1 then
		g.part.CFrame = CFrame.lookAt(g.pos, g.pos + look)
	else
		g.part.CFrame = CFrame.new(g.pos) * g.part.CFrame.Rotation
	end
end

RunService.Heartbeat:Connect(function(dt)
	-- chasing guardians
	for player, chase in chases do
		local g = chase.guardian
		local character = player.Character
		local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if not hrp or not g.part.Parent then
			ClamService.clearCarry(player)
			local profile = DataService.get(player)
			if profile and profile.tutorial == 2 then
				profile.tutorial = 1 -- the tutorial egg is gone, go steal another
				Net.dirty(player)
			end
			Net.Chase:FireClient(player, "end", {})
			continue
		end
		-- safe once you reach the beach of the world this guardian lives in
		if hrp.Position.Z > Config.Worlds[Config.Biomes[g.nest.biome].world].safeZ then
			escaped(player)
			continue
		end
		local target = hrp.Position + Vector3.new(0, 1, 0)
		local elapsed = os.clock() - chase.start
		if elapsed > 120 then
			escaped(player) -- outran it for two minutes: the egg is yours, and the client is told
			continue
		end
		if elapsed >= chase.delay then
			if g.state ~= "Chase" then
				setState(g, "Chase")
			end
			local delta = target - g.pos
			local dist = delta.Magnitude
			if dist <= g.reach and chase.shieldUntil and os.clock() < chase.shieldUntil then
				face(g, target)
				continue -- Shield perk: bounces off you
			end
			if dist <= g.reach and chase.shield and os.clock() >= (shieldReady[player] or 0) then
				-- Shield perk: the first hit is blocked for a few seconds (60 s cooldown)
				chase.shieldUntil = os.clock() + chase.shield
				shieldReady[player] = os.clock() + FishPerks.SHIELD_COOLDOWN
				player:SetAttribute("ShieldUntil", workspace:GetServerTimeNow() + chase.shield)
				Net.notify(player, string.format("🛡 Shield! %ss to get away", tostring(chase.shield)), Color3.fromRGB(130, 230, 255), "big")
				face(g, target)
				continue
			end
			if dist <= g.reach then
				-- clients play the guardian's attack (box-mobs have a Blender "Attack" clip)
				g.part:SetAttribute("Attacks", (g.part:GetAttribute("Attacks") or 0) + 1)
				g.holdUntil = os.clock() + ATTACK_HOLD
				caught(player, g)
				continue
			end
			-- ramp up to full speed over the first second of the chase
			local ramp = math.clamp((elapsed - chase.delay) / 1, 0.3, 1)
			g.pos += delta.Unit * math.min(huntSpeed(player, chase, dist) * ramp * dt, dist)
		end
		face(g, target)
	end
	-- guardians swimming home, then falling asleep again
	for i = #guardians, 1, -1 do
		local g = guardians[i]
		if g.state == "Return" then
			if g.holdUntil and os.clock() < g.holdUntil then
				continue
			end
			local home = homePose(g)
			local delta = home.Position - g.pos
			local dist = delta.Magnitude
			if g.temp and dist < 40 then
				removeGuardian(g)
			elseif dist < 1 then
				g.pos = home.Position
				g.part.CFrame = home
				setState(g, "Sleep")
			else
				local speed = Config.Biomes[g.nest.biome].guardSpeed * 0.5
				g.pos += delta.Unit * math.min(speed * dt, dist)
				face(g, home.Position)
			end
		end
	end
end)

---------------------------------------------------------------------------
-- Cleanup + respawns + global resets
---------------------------------------------------------------------------
local function hookCharacter(player: Player, character: Model)
	local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
	if humanoid then
		humanoid.Died:Connect(function()
			if carries[player] then
				ClamService.clearCarry(player)
				Net.Chase:FireClient(player, "end", {})
			end
		end)
	end
end

Players.PlayerAdded:Connect(function(player)
	player.CharacterAdded:Connect(function(c)
		hookCharacter(player, c)
	end)
end)
for _, p in Players:GetPlayers() do
	p.CharacterAdded:Connect(function(c)
		hookCharacter(p, c)
	end)
	if p.Character then
		task.spawn(hookCharacter, p, p.Character)
	end
end

Players.PlayerRemoving:Connect(function(player)
	carries[player] = nil
	endChase(player)
end)

local function resetAll(announce: boolean)
	local specials = {}
	local since = os.clock()
	for _, spot in spots do
		if os.clock() - since > 0.02 then -- hundreds of eggs: spread over frames, so nobody feels it
			task.wait()
			since = os.clock()
		end
		spawnClam(spot)
		local r, v = spot.rarity :: string, spot.variant :: string
		if Config.rarityIndex(r) >= 6 or v == "Golden" or v == "Diamond" then
			table.insert(specials, { name = ClamBuilder.displayName(r, v), biome = Config.Biomes[spot.biome].name, color = Config.Rarities[r].color })
		end
	end
	-- sleeping guardians may be replaced by a different species from the area's pool
	for _, nest in nests do
		local g = nest.guardian :: Guardian
		if g.state == "Sleep" and not nest.boss then
			setSpecies(g, randomSpecies(nest.biome))
			g.pos = homePose(g).Position
			g.part.CFrame = homePose(g)
		end
	end
	workspace:SetAttribute("NextReset", os.time() + Config.GLOBAL_RESET)
	if announce then
		Net.notifyAll("ALL EGGS RESET!", Color3.fromRGB(120, 230, 255), "banner")
		for i, s in specials do
			if i > 4 then
				break
			end
			task.delay(i * 0.6, function()
				Net.notifyAll("A " .. s.name .. " appeared in " .. s.biome .. "!", s.color, "global")
			end)
		end
	end
end

resetAll(false)

task.spawn(function()
	while true do
		task.wait(1)
		local now = os.time()
		for _, spot in spots do
			if not spot.clam and now >= spot.respawnAt then
				spawnClam(spot)
			end
		end
		if now >= (workspace:GetAttribute("NextReset") or 0) then
			resetAll(true)
		end
	end
end)

return ClamService
