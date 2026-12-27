-- Sound effects by name (the list with asset ids is in shared/Sounds).
--   Sfx.play("coin")
--   Sfx.play("splash", { at = position, volume = 0.5, pitch = 1.2, pitchVary = 0.1 })
-- `at` (a Vector3 or a part) makes it 3D; without it the sound is flat. An unknown name does nothing,
-- and nothing in here can throw into the caller.
-- Also: click / hover for every button in PlayerGui, coins when cash comes in, a splash when you go
-- under water, chase stings, and the "Sounds" slider (state.settings.sfx), also for the older Sound
-- objects other files still make. A button with the attribute NoSfx = true stays quiet.
-- Studio test: set the workspace attribute SfxTest to a name on the client to hear it.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Sounds = require(Shared.Sounds)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer
local rng = Random.new()
local LOW = Look.isLowEnd()

local Sfx = {}

local DEFAULT_LEVEL = 0.8
local GROUP = "GameSfx" -- our emitters are heard by our own listener only, so the slider covers them
local HEAR_RANGE = 180 -- studs: anything further away is not even started
local MAX_VOICES = if LOW then 4 else 7 -- players kept for each sound file
local LATE = 0.35 -- a sound that still isn't loaded this long after it was asked for is dropped

---------------------------------------------------------------------------
-- Where the sound goes: players -> (emitter -> listener) -> slider -> speakers
---------------------------------------------------------------------------
local folder = Instance.new("Folder")
folder.Name = "GameSfx"
folder.Parent = SoundService

local function wire(from: Instance, to: Instance, parent: Instance): Wire
	local w = Instance.new("Wire")
	w.SourceInstance = from
	w.TargetInstance = to
	w.Parent = parent
	return w
end

local output = Instance.new("AudioDeviceOutput")
output.Parent = folder
local fader = Instance.new("AudioFader")
fader.Volume = DEFAULT_LEVEL
fader.Parent = folder
wire(fader, output, folder)

-- the ears sit in the camera; a new camera gets new ones
local listener: AudioListener? = nil
local function placeListener()
	local cam = workspace.CurrentCamera
	if not cam or (listener and listener.Parent == cam) then
		return
	end
	if listener then
		listener:Destroy()
	end
	local l = Instance.new("AudioListener")
	l.AudioInteractionGroup = GROUP
	l.Parent = cam
	wire(l, fader, l)
	listener = l
end
placeListener()
workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(placeListener)

-- one hidden part holds every emitter (on attachments, which can sit anywhere in the world)
local anchor = Instance.new("Part")
anchor.Name = "SfxAnchor"
anchor.Anchored = true
anchor.CanCollide = false
anchor.CanQuery = false
anchor.CanTouch = false
anchor.CastShadow = false
anchor.Transparency = 1
anchor.Size = Vector3.one
anchor.CFrame = CFrame.identity
anchor.Parent = workspace

-- older Sound objects (World, Effects, footsteps) follow the same slider through this group
local oldSounds = Instance.new("SoundGroup")
oldSounds.Name = "OldSfx"
oldSounds.Volume = DEFAULT_LEVEL
oldSounds.Parent = SoundService

---------------------------------------------------------------------------
-- The slider
---------------------------------------------------------------------------
local function level(): number
	local state = Store.state
	local settings = state and state.settings
	local v = type(settings) == "table" and settings.sfx
	if type(v) ~= "number" or v ~= v then
		return DEFAULT_LEVEL
	end
	return math.clamp(v, 0, 1)
end

local shownLevel = -1
local function applyLevel()
	local v = level()
	if v ~= shownLevel then
		shownLevel = v
		fader.Volume = v
		oldSounds.Volume = v
	end
end
applyLevel()
Store.onChanged(applyLevel)

---------------------------------------------------------------------------
-- Voices: a few reusable players for each sound file, made when first needed
---------------------------------------------------------------------------
type Voice = { player: AudioPlayer, wire: Wire, spot: Attachment?, emitter: AudioEmitter?, token: number, busyUntil: number, started: number }
type Group = { dead: boolean, endsAt: number, voices: { { voice: Voice, token: number } } }

local pools: { [string]: { Voice } } = {}

local function newVoice(uri: string): Voice
	local p = Instance.new("AudioPlayer")
	p.Asset = uri
	p.Parent = folder
	return { player = p, wire = wire(p, fader, p), spot = nil, emitter = nil, token = 0, busyUntil = 0, started = 0 }
end

local function takeVoice(uri: string): Voice
	local pool = pools[uri]
	if not pool then
		pool = {}
		pools[uri] = pool
	end
	local now = os.clock()
	local oldest: Voice? = nil
	for _, v in pool do
		if now >= v.busyUntil then
			return v
		end
		if not oldest or v.started < oldest.started then
			oldest = v
		end
	end
	if #pool < MAX_VOICES or not oldest then
		local v = newVoice(uri)
		table.insert(pool, v)
		return v
	end
	return oldest
end

local function route(v: Voice, at: Vector3?)
	if not at then
		if v.wire.TargetInstance ~= fader then
			v.wire.TargetInstance = fader
		end
		return
	end
	local spot, emitter = v.spot, v.emitter
	if not spot or not emitter then
		local s = Instance.new("Attachment")
		s.Parent = anchor
		local e = Instance.new("AudioEmitter")
		e.AudioInteractionGroup = GROUP
		e:SetDistanceAttenuation({ [0] = 1, [15] = 1, [60] = 0.45, [140] = 0.1, [HEAR_RANGE] = 0 })
		e.Parent = s
		v.spot, v.emitter = s, e
		spot, emitter = s, e
	end
	(spot :: Attachment).WorldPosition = at
	if v.wire.TargetInstance ~= emitter then
		v.wire.TargetInstance = emitter
	end
end

local function startLayer(layer: Sounds.Layer, group: Group, at: Vector3?, volume: number, pitch: number)
	local ids: any = layer.ids
	local id = if type(ids) == "table" then ids[rng:NextInteger(1, #ids)] else ids
	local v = takeVoice(Sounds.uri(id))
	local p = v.player
	v.token += 1
	local token = v.token
	local speed = math.clamp((layer.pitch or 1) * pitch, 0.25, 4)
	local now = os.clock()
	v.started = now
	v.busyUntil = now + (layer.to - layer.from) / speed + 0.05
	if p.IsPlaying then
		p:Stop()
	end
	route(v, at)
	p.PlaybackRegion = NumberRange.new(layer.from, layer.to)
	p.PlaybackSpeed = speed
	p.Volume = math.clamp(layer.volume * volume, 0, 6)
	p.TimePosition = layer.from
	p:Play()
	table.insert(group.voices, { voice = v, token = token })
	if not p.IsReady then
		-- first use: better silent than half a second too late
		task.delay(LATE, function()
			if v.token == token and not p.IsReady then
				p:Stop()
				v.busyUntil = 0
			end
		end)
	end
end

local function stopGroup(group: Group)
	group.dead = true
	for _, held in group.voices do
		if held.voice.token == held.token then
			held.voice.player:Stop()
			held.voice.busyUntil = 0
		end
	end
end

---------------------------------------------------------------------------
-- Play
---------------------------------------------------------------------------
local groups: { [string]: { Group } } = {}
local lastFlat: { [string]: number } = {}
local lastWorld: { [string]: number } = {} -- far away sounds must not swallow your own

local function number(v: any, default: number, lo: number, hi: number): number
	if type(v) ~= "number" or v ~= v then
		return default
	end
	return math.clamp(v, lo, hi)
end

local function playNow(name: string, opts: any)
	local effect = Sounds.Effects[name]
	if not effect or level() <= 0.001 then
		return
	end
	local at: Vector3? = nil
	local where = opts.at
	if typeof(where) == "Vector3" then
		at = where
	elseif typeof(where) == "Instance" and where:IsA("BasePart") then
		at = where.Position
	end
	if at then
		local cam = workspace.CurrentCamera
		-- (a broken position fails this test too)
		if not cam or not ((cam.CFrame.Position - at).Magnitude < HEAR_RANGE) then
			return
		end
	end
	local now = os.clock()
	local last = if at then lastWorld else lastFlat
	if now - (last[name] or -100) < (effect.gap or 0) then
		return
	end
	last[name] = now

	for _, cut in effect.cuts or {} do
		for _, g in groups[cut] or {} do
			stopGroup(g)
		end
	end
	local list = groups[name]
	if not list then
		list = {}
		groups[name] = list
	end
	for i = #list, 1, -1 do
		if list[i].dead or now >= list[i].endsAt then
			table.remove(list, i)
		end
	end
	while #list >= (effect.cap or 3) do
		stopGroup(list[1])
		table.remove(list, 1)
	end

	local vary = number(opts.pitchVary, effect.vary or 0, 0, 0.9)
	local pitch = number(opts.pitch, 1, 0.25, 4) * (1 + rng:NextNumber(-vary, vary))
	local volume = number(opts.volume, 1, 0, 3)
	local group: Group = { dead = false, endsAt = now, voices = {} }
	for _, layer in effect.layers do
		local delay = layer.delay or 0
		local seconds = (layer.to - layer.from) / math.clamp((layer.pitch or 1) * pitch, 0.25, 4)
		group.endsAt = math.max(group.endsAt, now + delay + seconds)
		if delay > 0 then
			task.delay(delay, function()
				if not group.dead then
					startLayer(layer, group, at, volume, pitch)
				end
			end)
		else
			startLayer(layer, group, at, volume, pitch)
		end
	end
	table.insert(list, group)
end

local warned = false
function Sfx.play(name: string, opts: { volume: number?, pitch: number?, pitchVary: number?, at: any }?)
	local ok, err = pcall(playNow, name, if type(opts) == "table" then opts else {})
	if not ok and not warned then
		warned = true -- once is enough to find it
		warn("Sfx:", err)
	end
end

-- Stops every copy of a sound (a long fanfare when its window closes, for example).
function Sfx.stop(name: string)
	for _, g in groups[name] or {} do
		stopGroup(g)
	end
end

-- Load everything quietly in the background: menus and eggs first, a few files at a time.
task.spawn(function()
	local order = { "click", "hover", "open", "close", "coin", "splash", "bubble", "thud", "crack1", "crack2", "crack3", "riser", "impact", "boom", "reveal", "reward", "alarm", "heartbeat" }
	for name in Sounds.Effects do
		if not table.find(order, name) then
			table.insert(order, name)
		end
	end
	task.wait(1)
	for _, name in order do
		for _, layer in Sounds.Effects[name].layers do
			local ids: any = layer.ids
			for _, id in if type(ids) == "table" then ids else { ids } do
				local uri = Sounds.uri(id)
				if not pools[uri] then
					pools[uri] = { newVoice(uri) }
					task.wait(if LOW then 0.25 else 0.12)
				end
			end
		end
	end
end)

---------------------------------------------------------------------------
-- Every button: hover and click. Buttons made with Ui.button already ask for these themselves; the
-- shortest-gap rule in playNow makes that one sound, not two.
---------------------------------------------------------------------------
local hooked: { [Instance]: boolean } = setmetatable({}, { __mode = "k" }) :: any

-- full-screen "tap anywhere" layers are not buttons to the player
local function quiet(b: GuiButton): boolean
	if b:GetAttribute("NoSfx") then
		return true
	end
	local cam = workspace.CurrentCamera
	local screen = if cam then cam.ViewportSize else Vector2.new(1280, 720)
	return b.AbsoluteSize.X * b.AbsoluteSize.Y > screen.X * screen.Y * 0.4
end

local function hook(inst: Instance)
	if not inst:IsA("GuiButton") or hooked[inst] then
		return
	end
	hooked[inst] = true
	local b = inst :: GuiButton
	b.Activated:Connect(function()
		if not quiet(b) then
			Sfx.play("click")
		end
	end)
	b.MouseEnter:Connect(function()
		if UserInputService.PreferredInput == Enum.PreferredInput.KeyboardAndMouse and b.Active and b.Interactable and not quiet(b) then
			Sfx.play("hover")
		end
	end)
end

task.spawn(function()
	local playerGui = player:WaitForChild("PlayerGui")
	playerGui.DescendantAdded:Connect(hook)
	for _, d in playerGui:GetDescendants() do
		hook(d)
	end
end)

---------------------------------------------------------------------------
-- Cash and chases
---------------------------------------------------------------------------
local quietCoinAt = 0
task.spawn(function()
	Store.Remotes:WaitForChild("Notify").OnClientEvent:Connect(function(text: any, _: any, style: any)
		if style ~= "cash" then
			return
		end
		if type(text) == "string" and string.sub(text, 1, 4) == "Auto" then
			-- auto-collect pays all the time: a soft one now and then
			if os.clock() - quietCoinAt > 6 then
				quietCoinAt = os.clock()
				Sfx.play("coin", { volume = 0.3 })
			end
		else
			Sfx.play("coin", { volume = 0.8 })
		end
	end)
end)
task.spawn(function()
	-- ("caught" plays on the hit itself, from client/MobAttack)
	local names = { start = "alarm", escaped = "escape" }
	Store.Remotes:WaitForChild("Chase").OnClientEvent:Connect(function(kind: any)
		if type(kind) == "string" and names[kind] then
			Sfx.play(names[kind], { volume = 0.8 })
		end
	end)
end)

---------------------------------------------------------------------------
-- Old Sound objects, and the splash when your character goes in or out of the water
---------------------------------------------------------------------------
local function adopt(inst: Instance)
	if inst:IsA("Sound") and inst.SoundGroup == nil then
		inst.SoundGroup = oldSounds
	end
end

local cameraConn: RBXScriptConnection? = nil
local function watchCamera()
	if cameraConn then
		cameraConn:Disconnect()
		cameraConn = nil
	end
	local cam = workspace.CurrentCamera
	if cam then
		cameraConn = cam.ChildAdded:Connect(adopt)
	end
end
watchCamera()
workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)

task.spawn(function()
	local root: BasePart? = nil
	local rootConn: RBXScriptConnection? = nil
	local wasIn: boolean? = nil
	while true do
		task.wait(0.1)
		applyLevel() -- the slider writes straight into Store.state while it is dragged
		local character = player.Character
		local now = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if now ~= root then
			root, wasIn = now, nil
			if rootConn then
				rootConn:Disconnect()
				rootConn = nil
			end
			if now then
				rootConn = now.ChildAdded:Connect(adopt) -- footsteps, swimming, jumping
				for _, c in now:GetChildren() do
					adopt(c)
				end
			end
		end
		if root then
			local pos = root.Position
			local inWater = pos.Y < Config.WATER_Y - 2 and Config.biomeAtZ(pos.Z) ~= nil
			if wasIn ~= nil and inWater ~= wasIn then
				-- other files splash at the surface itself: only fill in when nobody did
				local t = os.clock()
				if t - math.max(lastFlat.splash or -100, lastWorld.splash or -100) > 0.8 then
					Sfx.play("splash", { volume = if inWater then 0.7 else 0.4, pitch = if inWater then 1 else 1.2 })
				end
				if inWater then
					Sfx.play("bubble", { volume = 0.6 })
				end
			end
			wasIn = inWater
		end
	end
end)

if RunService:IsStudio() then
	workspace:GetAttributeChangedSignal("SfxTest"):Connect(function()
		local name = workspace:GetAttribute("SfxTest")
		if type(name) == "string" and name ~= "" then
			Sfx.play(name)
			workspace:SetAttribute("SfxTest", "") -- so the same name can be set again
		end
	end)
end

return Sfx
