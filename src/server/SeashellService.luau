-- Rare Seashell pickups (Seashells = gems). Now and then a shell washes up on the sea floor of a
-- zone: very rare near the shore, a bit more common deeper (Config.SeashellPickups). The first
-- player to touch it gets its Seashells (earned ones, so they work for potions too), up to a
-- daily cap per player. Everything is decided here; clients only see the prop and an effect.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage.Shared.Config)
local PropKit = require(ReplicatedStorage.Shared.PropKit)
local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)

local SeashellService = {}

local S = Config.SeashellPickups
local rng = Random.new()

local folder = Instance.new("Folder")
folder.Name = "Seashells"
folder.Parent = workspace

type Shell = { model: Model, hitbox: BasePart, value: number, expires: number, taken: boolean }
local live: { [number]: Shell } = {} -- [zone index] = its shell (one per zone at most)

local function today(): number
	return math.floor(os.time() / 86400)
end

-- How many more Seashells this player may pick up today.
function SeashellService.allowance(profile): number
	if profile.shellDay ~= today() then
		profile.shellDay = today()
		profile.shellToday = 0
	end
	return math.max(0, S.DAILY_CAP - (profile.shellToday or 0))
end

local function remove(zone: number)
	local s = live[zone]
	if s then
		live[zone] = nil
		s.model:Destroy()
	end
end

local function onTouch(zone: number, shell: Shell, hit: BasePart)
	if shell.taken then
		return
	end
	local character = hit.Parent
	local player = character and Players:GetPlayerFromCharacter(character)
	local hrp = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not player or not hrp then
		return
	end
	-- the touch is the client's physics: check the player really is next to it
	if (hrp.Position - shell.hitbox.Position).Magnitude > 12 then
		return
	end
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local room = SeashellService.allowance(profile)
	if room <= 0 then
		if not shell.hitbox:GetAttribute("Warned" .. player.UserId) then
			shell.hitbox:SetAttribute("Warned" .. player.UserId, true)
			Net.notify(player, "Your shell pouch is full for today! Come back tomorrow.", Color3.fromRGB(255, 200, 120))
		end
		return
	end
	shell.taken = true
	local value = shell.value
	-- Shell Luck perk: a chance at +1 bonus Seashell (followed fish, capped; still inside the daily pouch)
	local luck = Net.perks(profile).shells
	if luck and math.random() < luck then
		value += 1
	end
	local amount = math.min(value, room)
	profile.gems += amount -- earned Seashells (gemsBought untouched)
	profile.shellToday = (profile.shellToday or 0) + amount
	Net.Fx:FireAllClients("shell", shell.hitbox.Position, Color3.fromRGB(255, 190, 170), amount)
	Net.notify(player, string.format("+%d Seashell%s  A rare find!", amount, if amount == 1 then "" else "s"), Color3.fromRGB(255, 190, 170), "big")
	remove(zone)
	Net.dirty(player)
end

-- A spot on the floor of this zone (raycast down onto the terrain/sand), or nil.
local function floorSpot(zone: number): Vector3?
	local b = Config.Biomes[zone]
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local exclude = { folder }
	for _, name in { "Clams", "Fx", "Guardians" } do
		local f = workspace:FindFirstChild(name)
		if f then
			table.insert(exclude, f)
		end
	end
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(exclude, p.Character)
		end
	end
	params.FilterDescendantsInstances = exclude
	params.IgnoreWater = true
	for _ = 1, 8 do
		local x = rng:NextNumber(-0.8, 0.8) * Config.MAP_HALF_WIDTH
		local z = rng:NextNumber(b.zEnd + 15, b.zStart - 15)
		local hit = workspace:Raycast(Vector3.new(x, b.floorY + 40, z), Vector3.new(0, -80, 0), params)
		-- the open floor only: not on top of a rock, reef or wreck
		if hit and math.abs(hit.Position.Y - b.floorY) < 6 and hit.Normal.Y > 0.8 then
			return hit.Position
		end
	end
	return nil
end

local function spawnShell(zone: number)
	local pos = floorSpot(zone)
	if not pos then
		return
	end
	local depth = Config.Biomes[zone].indexInWorld
	local cf = CFrame.new(pos + Vector3.new(0, 1.8, 0)) * CFrame.Angles(0, rng:NextNumber(0, math.pi * 2), 0)
	local model = PropKit.build("Seashell", cf, { scale = 1.3, shadow = false, name = "Seashell", parent = folder })
	local hitbox = Instance.new("Part")
	hitbox.Name = "Hitbox"
	hitbox.Shape = Enum.PartType.Ball
	hitbox.Size = Vector3.new(6, 6, 6)
	hitbox.CFrame = cf
	hitbox.Transparency = 1
	hitbox.Anchored = true
	hitbox.CanCollide = false
	hitbox.CanQuery = false
	hitbox.CanTouch = true
	hitbox.Parent = model
	-- a soft glow + sparkles so a lucky diver spots it from a distance
	local light = Instance.new("PointLight")
	light.Color = Color3.fromRGB(255, 200, 180)
	light.Range = 14
	light.Brightness = 2
	light.Parent = hitbox
	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Color = ColorSequence.new(Color3.fromRGB(255, 230, 210), Color3.fromRGB(255, 160, 150))
	sparkle.Size = NumberSequence.new(0.5, 0)
	sparkle.Lifetime = NumberRange.new(0.8, 1.4)
	sparkle.Rate = 6
	sparkle.Speed = NumberRange.new(1, 2)
	sparkle.SpreadAngle = Vector2.new(180, 180)
	sparkle.LightEmission = 1
	sparkle.Parent = hitbox
	model:SetAttribute("Zone", zone)
	local shell: Shell = {
		model = model,
		hitbox = hitbox,
		value = S.VALUE[depth] or 1,
		expires = os.time() + S.LIFETIME,
		taken = false,
	}
	live[zone] = shell
	hitbox.Touched:Connect(function(hit)
		onTouch(zone, shell, hit)
	end)
end

-- Studio testing: put a shell in a zone right away, next to a player if given.
function SeashellService.debugSpawn(zone: number, near: Vector3?)
	remove(zone)
	spawnShell(zone)
	local s = live[zone]
	if s and near then
		local cf = CFrame.new(near + Vector3.new(6, 0, 0))
		s.model:PivotTo(cf)
	end
	return s ~= nil
end

task.spawn(function()
	while true do
		task.wait(S.CHECK)
		local now = os.time()
		for zone, b in Config.Biomes do
			local s = live[zone]
			if s and now >= s.expires then
				remove(zone)
			elseif not s and rng:NextNumber() < (S.CHANCE[b.indexInWorld] or 0) then
				spawnShell(zone)
			end
		end
	end
end)

return SeashellService
