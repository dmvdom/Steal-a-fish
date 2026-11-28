-- Power-ups inside mini-games, plus the movement rules all five games share.
-- A pickup is an invisible anchored part tagged "MGFollow" (attributes FollowProp/FollowClip):
-- each client draws the Blender prop on it. Active power-ups are player attributes
-- PU_<Kind> = server time they run out, so the HUD can show timers.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local Net = require(script.Parent.Parent.Net)

local MG = Config.MiniGames
local Powerups = {}

local rng = Random.new()

local function now(): number
	return workspace:GetServerTimeNow()
end

function Powerups.hrp(p: Player): BasePart?
	local c = p.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- Sets a Blender emote on the player's character for everyone ("" / nil stops it).
function Powerups.emote(p: Player, name: string?, seconds: number?)
	local c = p.Character
	if not c then
		return
	end
	c:SetAttribute("Emote", name or "")
	c:SetAttribute("EmoteAt", now())
	if name and seconds then
		local at = c:GetAttribute("EmoteAt")
		task.delay(seconds, function()
			if c.Parent and c:GetAttribute("EmoteAt") == at then
				c:SetAttribute("Emote", "")
			end
		end)
	end
end

function Powerups.has(p: Player, kind: string): boolean
	return (p:GetAttribute("PU_" .. kind) or 0) > now()
end

function Powerups.consume(p: Player, kind: string)
	p:SetAttribute("PU_" .. kind, nil)
end

function Powerups.inked(p: Player): boolean
	return (p:GetAttribute("Inked") or 0) > now()
end

-- Walk speed / jump for someone in a game: everyone equal, then power-ups on top.
function Powerups.movement(p: Player)
	local c = p.Character
	local h = c and c:FindFirstChildOfClass("Humanoid")
	if not h then
		return
	end
	local ws, jh = MG.walkSpeed, MG.jumpHeight
	if p:GetAttribute("Frozen") or p:GetAttribute("OnRock") then
		ws, jh = 0, 0
	else
		if Powerups.has(p, "Turbo") then
			ws *= MG.turboMult
		end
		if Powerups.inked(p) then
			ws *= 0.35
		end
		if Powerups.has(p, "Spring") then
			jh = MG.springJump
		end
	end
	if math.abs(h.WalkSpeed - ws) > 0.01 then
		h.WalkSpeed = ws
	end
	h.UseJumpPower = false
	if math.abs(h.JumpHeight - jh) > 0.01 then
		h.JumpHeight = jh
	end
end

function Powerups.clearPlayer(p: Player)
	for kind in MG.powerups do
		p:SetAttribute("PU_" .. kind, nil)
	end
	p:SetAttribute("Inked", nil)
	p:SetAttribute("Frozen", nil)
	p:SetAttribute("OnRock", nil)
	local c = p.Character
	local h = c and c:FindFirstChildOfClass("Humanoid")
	if h then
		h.JumpHeight = MG.jumpHeight
	end
end

---------------------------------------------------------------------------
-- pickups
---------------------------------------------------------------------------
function Powerups.spawnPickup(round, kind: string, pos: Vector3): BasePart
	local def = MG.powerups[kind]
	local part = Instance.new("Part")
	part.Name = "Pickup"
	part.Size = Vector3.new(4, 4, 4)
	part.Transparency = 1
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CFrame = CFrame.new(pos + Vector3.new(0, 2.6, 0))
	part:SetAttribute("FollowProp", def.prop)
	part:SetAttribute("FollowClip", "Idle")
	part:SetAttribute("FollowRing", true)
	part:SetAttribute("Powerup", kind)
	part.Parent = round.folder
	CollectionService:AddTag(part, "MGFollow")
	return part
end

-- Every few seconds puts a random allowed power-up somewhere `spot()` says, up to `max` at once.
function Powerups.startSpawner(round, kinds: { string }, spot: () -> Vector3, interval: number?, max: number?)
	if #kinds == 0 then
		return
	end
	round.pickups = {}
	task.spawn(function()
		task.wait(4)
		while not round.ended do
			local alive = 0
			for part in round.pickups do
				if part.Parent then
					alive += 1
				else
					round.pickups[part] = nil
				end
			end
			if alive < (max or 4) then
				local kind = kinds[rng:NextInteger(1, #kinds)]
				local part = Powerups.spawnPickup(round, kind, spot())
				round.pickups[part] = true
			end
			task.wait((interval or 6) * rng:NextNumber(0.75, 1.25))
		end
	end)
end

local function inkBlast(round, user: Player, from: Vector3)
	Net.MiniGame:FireAllClients("inkblast", { pos = from })
	for _, p in round.players do
		if p ~= user and round.active[p] then
			local hrp = Powerups.hrp(p)
			if hrp and (hrp.Position - from).Magnitude <= MG.inkRadius then
				if Powerups.has(p, "Shield") then
					Powerups.consume(p, "Shield")
					Net.notify(p, "Your Bubble Shield blocked the ink!", Color3.fromRGB(140, 225, 255))
				else
					p:SetAttribute("Inked", now() + MG.inkDuration)
					Powerups.emote(p, "Dizzy", MG.inkDuration)
					Net.MiniGame:FireClient(p, "inked", { seconds = MG.inkDuration, by = user.DisplayName })
				end
			end
		end
	end
end

function Powerups.give(round, p: Player, kind: string)
	local def = MG.powerups[kind]
	if kind == "Ink" then
		local hrp = Powerups.hrp(p)
		if hrp then
			inkBlast(round, p, hrp.Position)
		end
	else
		p:SetAttribute("PU_" .. kind, math.max(p:GetAttribute("PU_" .. kind) or 0, now()) + def.duration)
	end
	Powerups.emote(p, "PowerUp", 0.9)
	Net.MiniGame:FireClient(p, "powerup", { kind = kind })
end

-- Collect pickups players walk into + keep everyone's movement right. Call every tick.
function Powerups.tick(round)
	if round.pickups then
		for part in round.pickups do
			if not part.Parent then
				round.pickups[part] = nil
				continue
			end
			for _, p in round.players do
				local hrp = round.active[p] and Powerups.hrp(p)
				if hrp and (hrp.Position - part.Position).Magnitude < 5.5 then
					local kind = part:GetAttribute("Powerup")
					round.pickups[part] = nil
					part:Destroy()
					Powerups.give(round, p, kind)
					break
				end
			end
		end
	end
	for _, p in round.players do
		if round.active[p] then
			Powerups.movement(p)
		end
	end
end

return Powerups
