-- The game's music. Songs live in shared/Sounds, two for each mood; this file picks the mood from
-- where you are and what is happening, and crossfades.
--   Music.duck(amount, seconds?)  turns it down to amount (0..1); with seconds it comes back by itself.
--                                 The newest call counts: it replaces the one before.
--   Music.unduck()
--   Music.level()                 0..1, how hard the song hits right now (mostly bass); 0 when silent
--   Music.setMood(mood | nil)     "title" / "boss" / "chase" / "minigame" on top of the area; nil = the area again
--   Music.nowPlaying()            the title, or nil
--   Music.setRadio(near)          0..1: how close a playing lagoon radio is (client/PassShop)
-- What wins: setMood, then the boss, a mini-game, a chase, and last the area you're in.
-- Under water it sounds a little muffled, and very muffled for a moment when you dive in.
-- A song you come back to goes on where it was. Only the songs in use and the likely next ones are
-- loaded; a song that won't load is skipped for a while. Music slider at 0 = really stopped.
-- Studio test: the workspace attribute MusicTest = a mood name forces that mood ("" = normal again),
-- and MusicSkip = true jumps to a few seconds before the end of the song.
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Sounds = require(Shared.Sounds)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)

local player = Players.LocalPlayer
local LOW = Look.isLowEnd()

local Music = {}

local DEFAULT_LEVEL = 0.5
local FADE = 2 -- seconds between two areas
local SONG_FADE = 3 -- from one song to the next in the same mood
local CHASE_FADE = 0.4
local BORDER_TIME = 1.8 -- you must be in the new area this long before the music follows
local MAX_LOADED = if LOW then 3 else 5
local SLOW_TIME = 12 -- seconds before the mood's other song gets a try too (this one keeps loading)
local LOAD_TIME = 60 -- seconds before a song counts as broken
local BROKEN_TIME = 60 -- ... and is left alone this long
local CHASE_MEMORY = 20 -- a chase that starts later than this gets a fresh start
local TOAST_AGAIN = 300 -- seconds before the same title is shown again

---------------------------------------------------------------------------
-- songs -> mix -> volume (slider, ducking, radio) -> water filter -> speakers
--            \-> analyzer (before the volume, so level() doesn't depend on the slider)
---------------------------------------------------------------------------
local folder = Instance.new("Folder")
folder.Name = "GameMusic"
folder.Parent = SoundService

local function make(className: string, name: string): any
	local inst = Instance.new(className)
	inst.Name = name
	inst.Parent = folder
	return inst
end
local function wire(from: Instance, to: Instance, parent: Instance)
	local w = Instance.new("Wire")
	w.SourceInstance = from
	w.TargetInstance = to
	w.Parent = parent
end

local mix: AudioFader = make("AudioFader", "Mix")
local master: AudioFader = make("AudioFader", "Volume")
local water: AudioEqualizer = make("AudioEqualizer", "Water")
local output: AudioDeviceOutput = make("AudioDeviceOutput", "Speakers")
local analyzer: AudioAnalyzer = make("AudioAnalyzer", "Level")
master.Volume = 0
water.MidRange = NumberRange.new(350, 2200)
water.Bypass = true
analyzer.SpectrumEnabled = false -- only while somebody asks for the level
wire(mix, master, mix)
wire(master, water, master)
wire(water, output, water)
wire(mix, analyzer, analyzer)

---------------------------------------------------------------------------
-- Settings
---------------------------------------------------------------------------
local bootAt = os.clock()
local function settings(): any
	local state = Store.state
	return if state and type(state.settings) == "table" then state.settings else {}
end
local function sliderLevel(): number
	-- wait for the save, so a player who turned music off never hears a blip of it
	if not Store.state and os.clock() - bootAt < 8 then
		return 0
	end
	local v = settings().music
	if type(v) ~= "number" or v ~= v then
		return DEFAULT_LEVEL
	end
	return math.clamp(v, 0, 1)
end
local function calm(): boolean
	return settings().calm == true or GuiService.ReducedMotionEnabled
end

---------------------------------------------------------------------------
-- Loaded songs. `x` is where a song is in its fade: 0 = silent, 1 = full. The volume follows a sine,
-- so two songs crossing over keep the same loudness together (equal power).
---------------------------------------------------------------------------
type Song = {
	track: Sounds.Track,
	mood: string,
	index: number,
	player: AudioPlayer,
	x: number,
	goal: number,
	seconds: number,
	askedAt: number, -- when it began to load
	usedAt: number, -- last time somebody wanted it
	startedAt: number,
}
local songs: { [number]: Song } = {} -- by asset id
local savedPos: { [number]: number } = {}
local brokenUntil: { [number]: number } = {}
local memory: { [string]: { index: number, leftAt: number } } = {} -- which song each mood is on
local front: Song? = nil -- the one you hear
local pending: Song? = nil -- the one that takes over as soon as it has loaded

local function remember(mood: string)
	local m = memory[mood]
	if not m then
		-- the first song in the list is the one a mood is remembered by; the chase alternates
		m = { index = if mood == "chase" then math.random(1, #Sounds.Music.chase) else 1, leftAt = -1000 }
		memory[mood] = m
	end
	return m
end

local function silence(song: Song)
	local pos = song.player.TimePosition
	if song.player.IsPlaying then
		savedPos[song.track.id] = if pos >= song.track.to - 6 then nil else pos
		song.player:Stop()
	end
	song.x, song.goal = 0, 0
	song.player.Volume = 0
end

local function unload(song: Song)
	silence(song)
	songs[song.track.id] = nil
	song.player:Destroy()
end

-- keeps the newest few; never `keep`, the one playing, fading or about to play
local function makeRoom(keep: Song)
	local count = 0
	for _ in songs do
		count += 1
	end
	while count > MAX_LOADED do
		local worst: Song? = nil
		for _, s in songs do
			if s ~= keep and s ~= front and s ~= pending and s.x <= 0 and s.goal <= 0 and (not worst or s.usedAt < worst.usedAt) then
				worst = s
			end
		end
		if not worst then
			return
		end
		unload(worst)
		count -= 1
	end
end

-- Gets a song ready (starts loading it if needed). nil = it is known to be broken.
local function load(mood: string, index: number): Song?
	local track = Sounds.Music[mood][index]
	local now = os.clock()
	if now < (brokenUntil[track.id] or 0) then
		return nil
	end
	local song = songs[track.id]
	if song then
		song.usedAt = now
		return song
	end
	local p = Instance.new("AudioPlayer")
	p.Name = track.title
	p.Volume = 0
	p.Asset = Sounds.uri(track.id)
	p.Parent = folder
	wire(p, mix, p)
	local new: Song = { track = track, mood = mood, index = index, player = p, x = 0, goal = 0, seconds = FADE, askedAt = now, usedAt = now, startedAt = 0 }
	songs[track.id] = new
	makeRoom(new)
	return new
end

-- the wanted song of a mood, or the next one that isn't broken
local function loadAny(mood: string, index: number): Song?
	local list = Sounds.Music[mood]
	for i = 0, #list - 1 do
		local song = load(mood, (index - 1 + i) % #list + 1)
		if song then
			return song
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- What should be playing
---------------------------------------------------------------------------
local override: string? = nil
local testMood: string? = nil
local chasing = false
local chaseAt = 0
local night = 0
local wasNight: boolean? = nil

task.spawn(function()
	Store.Remotes:WaitForChild("Chase").OnClientEvent:Connect(function(kind: any)
		chasing = kind == "start"
		chaseAt = os.clock()
	end)
end)

local skyModule: any = nil
local skyLooked = -100
local function readNight()
	if not skyModule and os.clock() - skyLooked > 5 then
		skyLooked = os.clock()
		local inst = script.Parent:FindFirstChild("Sky")
		if inst then
			local ok, mod = pcall(require, inst)
			skyModule = if ok and type(mod) == "table" and mod.night then mod else nil
		end
	end
	if skyModule then
		local ok, n = pcall(skyModule.night)
		if ok and type(n) == "number" and n == n then
			night = n
		end
	end
	-- a gap between the two switch points, so dusk doesn't flip back and forth
	if wasNight == nil then
		wasNight = night > 0.5
	elseif wasNight and night < 0.35 then
		wasNight = false
	elseif not wasNight and night > 0.65 then
		wasNight = true
	end
end

local function areaMood(): (string?, boolean) -- mood, true = in the sea
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local cam = workspace.CurrentCamera
	local pos = if root then root.Position elseif cam then cam.CFrame.Position else nil
	if not pos or pos ~= pos then
		return nil, false
	end
	local world = Config.worldAtZ(pos.Z)
	local index = Config.biomeAtZ(pos.Z)
	if world == 2 then
		return "world2", index ~= nil
	elseif world == 3 then
		return "world3", index ~= nil
	elseif world == 4 then
		-- the beach to the drowned city, then the haunted, stormy deep
		local b: any = index and Config.Biomes[index]
		return if b and b.indexInWorld >= 5 then "world4Deep" else "world4", index ~= nil
	end
	local biome: any = index and Config.Biomes[index]
	if not biome then
		return if wasNight then "beachNight" else "beach", false
	elseif biome.cave then
		return "cave", true
	end
	return if (biome.indexInWorld or 1) >= 4 then "deep" else "shallow", true
end

local function nearBoss(): boolean
	local cam = workspace.CurrentCamera
	if not cam then
		return false
	end
	for _, m in CollectionService:GetTagged("BossBody") do
		if m:IsDescendantOf(workspace) and m:IsA("PVInstance") and (m:GetPivot().Position - cam.CFrame.Position).Magnitude < 250 then
			return true
		end
	end
	return false
end

local area: string? = nil -- the area whose music you hear
local nextArea: string? = nil
local nextAreaAt = 0
local inSea = false

local function pickMood(): string?
	-- the area is followed all the time, so it is right the moment a chase ends
	local mood, sea = areaMood()
	inSea = sea
	if mood then
		if area == nil or mood == area then
			area, nextArea = mood, nil
		elseif nextArea ~= mood then
			nextArea, nextAreaAt = mood, os.clock()
		elseif os.clock() - nextAreaAt >= BORDER_TIME then
			area, nextArea = mood, nil
		end
	end

	if testMood then
		return testMood
	elseif override then
		return override
	end
	local game_ = player:GetAttribute("InMiniGame")
	if game_ ~= nil then
		return if game_ == "Boss" then "boss" else "minigame"
	elseif nearBoss() then
		return "boss" -- watching the fight
	end
	if chasing and os.clock() - chaseAt > 150 then
		chasing = false -- the end was missed
	end
	return if chasing then "chase" else area
end

-- ducking and radio: where they are going and where they are now, 1 = full volume
local duckTo, duckUntil = 1, math.huge
local duckNow = 1
local radioTo, radioNow = 1, 1

---------------------------------------------------------------------------
-- "now playing": a small pill at the bottom, over the carry bar
---------------------------------------------------------------------------
local gui = Ui.new("ScreenGui", { Name = "NowPlaying", ResetOnSpawn = false, DisplayOrder = 2, Enabled = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, Parent = player:WaitForChild("PlayerGui") })
local pill = Ui.new("CanvasGroup", {
	Name = "Pill",
	AnchorPoint = Vector2.new(0.5, 1),
	AutomaticSize = Enum.AutomaticSize.X,
	Size = UDim2.fromOffset(0, 34),
	BackgroundColor3 = Ui.T.GLASS_DEEP,
	BackgroundTransparency = 0.25,
	BorderSizePixel = 0,
	GroupTransparency = 1,
	Parent = gui,
})
Ui.corner(17).Parent = pill
local pillScale = Ui.new("UIScale", { Parent = pill })
Ui.new("UIPadding", { PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 18), Parent = pill })
Ui.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, VerticalAlignment = Enum.VerticalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Padding = UDim.new(0, 10), Parent = pill })
local barBox = Ui.new("Frame", { Name = "Bars", BackgroundTransparency = 1, Size = UDim2.fromOffset(20, 18), LayoutOrder = 1, Parent = pill })
local bars: { Frame } = {}
for i = 1, 3 do
	local bar = Ui.new("Frame", {
		BackgroundColor3 = Ui.T.CORAL:Lerp(Ui.T.GOLD, (i - 1) / 2),
		BorderSizePixel = 0,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, (i - 1) * 7, 1, 0),
		Size = UDim2.new(0, 5, 0.4, 0),
		Parent = barBox,
	})
	Ui.corner(2).Parent = bar
	bars[i] = bar
end
local pillText = Ui.label({ Name = "Text", LayoutOrder = 2, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromOffset(0, 20), TextScaled = false, TextSize = 18, StrokeThickness = 1.5, Parent = pill })

local pillRest = UDim2.new(0.5, 0, 1, -92)
local function placePill()
	local cam = workspace.CurrentCamera
	local y = if cam then cam.ViewportSize.Y else 720
	-- same sizes as the HUD (Hud.applyScale); the carry bar under it is 60 high
	local phone = y < 500
	local s = math.clamp(y / 760, 0.55, 1)
	pillScale.Scale = if phone then 0.72 else s
	pillRest = UDim2.new(0.5, 0, 1, if phone then -62 else -math.floor(90 * s))
end

local shownAt: { [number]: number } = {}
local toastSong: Song? = nil -- waiting for a good moment
local toastUntil = 0
local toastToken = 0

local function showToast(song: Song)
	shownAt[song.track.id] = os.clock()
	toastToken += 1
	local my = toastToken
	pillText.Text = "now playing: " .. song.track.title
	placePill()
	local still = calm()
	pill.Position = if still then pillRest else pillRest + UDim2.fromOffset(0, 16)
	pill.GroupTransparency = 1
	gui.Enabled = true
	TweenService:Create(pill, TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Position = pillRest, GroupTransparency = 0.1 }):Play()
	task.spawn(function()
		local t0 = os.clock()
		while my == toastToken and os.clock() - t0 < 4.5 do
			if not still then
				local hit = Music.level()
				local t = os.clock() * 7
				for i, bar in bars do
					bar.Size = UDim2.new(0, 5, math.clamp(0.2 + 0.75 * hit * (0.65 + 0.35 * math.sin(t + i * 2.1)), 0.15, 1), 0)
				end
			end
			task.wait(1 / 20)
		end
		if my ~= toastToken then
			return
		end
		TweenService:Create(pill, TweenInfo.new(0.6), { GroupTransparency = 1 }):Play()
		task.wait(0.65)
		if my == toastToken then
			gui.Enabled = false
		end
	end)
end

-- not over the title screen, the AFK camera or a hatch
local function goodMoment(): boolean
	local cinematic = gui.Parent and gui.Parent:FindFirstChild("AfkCinematic")
	return duckNow > 0.7 and radioNow > 0.7 and not player:GetAttribute("InTitle") and not (cinematic and cinematic:IsA("ScreenGui") and cinematic.Enabled)
end

local function wantToast(song: Song)
	if song.mood ~= "chase" and os.clock() - (shownAt[song.track.id] or -1000) > TOAST_AGAIN then
		toastSong, toastUntil = song, os.clock() + 15
	end
end

---------------------------------------------------------------------------
-- Volume: slider x ducking x radio, moved smoothly
---------------------------------------------------------------------------
function Music.duck(amount: number, seconds: number?)
	if type(amount) ~= "number" or amount ~= amount then
		return
	end
	duckTo = math.clamp(amount, 0, 1)
	-- nobody needs a duck for a whole minute: if its unduck() got lost, the music still comes back
	duckUntil = os.clock() + (if type(seconds) == "number" and seconds == seconds then math.clamp(seconds, 0, 60) else 60)
end

function Music.unduck()
	duckTo = 1
end

function Music.setRadio(near: number)
	radioTo = if type(near) == "number" and near == near then 1 - 0.94 * math.clamp(near, 0, 1) else 1
end

---------------------------------------------------------------------------
-- Swapping songs
---------------------------------------------------------------------------
-- `song` has loaded: fade it in and everything else out
local function start(song: Song, seconds: number)
	local now = os.clock()
	local old = front
	for _, s in songs do
		if s ~= song and (s.goal > 0 or s.x > 0) then
			s.goal = 0
			s.seconds = seconds
		end
	end
	if old and old.mood ~= song.mood then
		remember(old.mood).leftAt = now
	end
	local m = remember(song.mood)
	local p = song.player
	if not p.IsPlaying then
		local from = savedPos[song.track.id] or song.track.from
		if song.mood == "chase" and now - m.leftAt > CHASE_MEMORY then
			from = song.track.from -- a chase opens with the hook
		end
		if from >= song.track.to - 6 or from >= p.TimeLength - 1 then
			from = song.track.from
		end
		p.TimePosition = from
		p:Play()
	end
	m.index = song.index
	song.goal = 1
	song.seconds = seconds
	song.startedAt = now
	song.usedAt = now
	front = song
	pending = nil
	wantToast(song)
end

local want: string? = nil
local lastEnd: Song? = nil

local function think()
	local now = os.clock()
	readNight()
	want = pickMood()

	if sliderLevel() <= 0.001 then
		-- off: stop for real (the places are kept) and load nothing
		pending, toastSong = nil, nil
		if front then
			remember(front.mood).leftAt = now
			front = nil
		end
		for _, s in songs do
			s.goal, s.seconds = 0, 0.25
		end
		return
	end
	if not want then
		return
	end

	-- a song that never loads: out, and on to the next one
	for _, s in songs do
		if not s.player.IsReady and now - s.askedAt > LOAD_TIME then
			brokenUntil[s.track.id] = now + BROKEN_TIME
			if pending == s then
				pending = nil
			end
			if front == s then
				front = nil
			end
			unload(s)
			break
		end
	end

	-- slow, but maybe not broken: let the other song of the mood race it. Whichever is ready first plays
	local slow = pending
	if slow and not slow.player.IsReady and now - slow.askedAt > SLOW_TIME then
		local other = load(slow.mood, slow.index % #Sounds.Music[slow.mood] + 1)
		if other then
			pending = other
		end
	end

	local f = front
	if f and f.mood == want then
		if pending and pending.mood ~= want then
			pending = nil -- back before the other song had even loaded
		end
		local pos = f.player.TimePosition
		local over = pos >= f.track.to - SONG_FADE or (not f.player.IsPlaying and now - f.startedAt > 1)
		if over and not pending then
			pending = loadAny(want, f.index % #Sounds.Music[want] + 1)
			lastEnd = f
		elseif not over and pos > f.track.to - 30 then
			load(want, f.index % #Sounds.Music[want] + 1)
		end
	elseif not pending or pending.mood ~= want then
		local m = remember(want)
		local index = m.index
		if want == "chase" and now - m.leftAt > CHASE_MEMORY then
			index = index % #Sounds.Music.chase + 1 -- the other chase song this time
		end
		pending = loadAny(want, index)
	end

	local p = pending
	if p and p.player.IsReady then
		if p == front then
			-- the only song of this mood that works: go round again
			if not p.player.IsPlaying then
				savedPos[p.track.id] = nil
				p.x = 0
				start(p, SONG_FADE)
			end
		else
			local seconds = FADE
			if p.mood == "chase" then
				seconds = CHASE_FADE
			elseif front and front.mood == p.mood then
				seconds = SONG_FADE
			elseif p.mood == "boss" then
				seconds = 1
			end
			local ended = lastEnd
			start(p, seconds)
			if ended and ended ~= p then
				savedPos[ended.track.id] = nil -- it was over: from the top next time
			end
			lastEnd = nil
		end
	end

	-- what is likely next, once this one runs
	if front and now - front.startedAt > 4 then
		if inSea and want ~= "chase" then
			local m = remember("chase")
			loadAny("chase", if now - m.leftAt > CHASE_MEMORY then m.index % #Sounds.Music.chase + 1 else m.index)
		end
		if not LOW then
			if want == "beach" or want == "beachNight" then
				loadAny("shallow", remember("shallow").index)
			elseif want == "shallow" then
				local home = if wasNight then "beachNight" else "beach"
				loadAny(home, remember(home).index)
			elseif want == "title" then
				local home = if wasNight then "beachNight" else "beach"
				loadAny(home, remember(home).index)
			end
		end
	end

	if toastSong then
		if toastSong ~= front or now > toastUntil then
			toastSong = nil
		elseif toastSong.x > 0.5 and goodMoment() then
			local s = toastSong
			toastSong = nil
			showToast(s)
		end
	end
end

---------------------------------------------------------------------------
-- Every frame: fades, volume, water
---------------------------------------------------------------------------
local wet = 0 -- how muffled, 0..1
local under = false
local dive = 0 -- extra muffle right after going under, fades away

local function set(inst: any, prop: string, v: number, step: number)
	if math.abs(inst[prop] - v) > step then
		inst[prop] = v
	end
end

local function waterStep(dt: number)
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local y = cam.CFrame.Position.Y - Config.WATER_Y
	local was = under
	under = if under then y < 0.35 else y < -0.35
	if under and not was then
		dive = 1
	end
	dive = math.max(0, dive - dt / 1.6)
	-- most of the game is under water, so the lasting part stays gentle
	local mood = front and front.mood
	local base = if mood == "chase" or mood == "boss" then 0.18 else 0.4
	local goal = if under then base + (1 - base) * dive * dive else 0
	wet += (goal - wet) * (1 - math.exp(-dt * 12))
	if goal == 0 and wet < 0.01 then
		wet = 0
	end
	local dry = wet == 0
	if water.Bypass ~= dry then
		water.Bypass = dry
	end
	if not dry then
		set(water, "HighGain", -27 * wet, 0.2)
		set(water, "MidGain", -10 * wet, 0.1)
		set(water, "LowGain", 2 * wet, 0.1)
	end
end

local sinceThink = 1
RunService.Heartbeat:Connect(function(dt)
	dt = math.min(dt, 0.1)
	sinceThink += dt
	if sinceThink >= 0.15 then
		sinceThink = 0
		think()
	end

	for _, s in songs do
		if s.x ~= s.goal then
			local step = dt / math.max(s.seconds, 0.05)
			s.x = if s.goal > s.x then math.min(s.goal, s.x + step) else math.max(s.goal, s.x - step)
			if s.x <= 0 and s.goal <= 0 then
				silence(s)
			else
				s.player.Volume = s.track.gain * math.sin(s.x * math.pi / 2)
			end
		end
	end

	if os.clock() >= duckUntil then
		duckTo = 1
	end
	duckNow += (duckTo - duckNow) * (1 - math.exp(-dt * (if duckTo < duckNow then 16 else 3.5)))
	radioNow += (radioTo - radioNow) * (1 - math.exp(-dt * 2.5))
	local volume = sliderLevel() * duckNow * radioNow
	if volume == 0 then
		volume = master.Volume * math.exp(-dt * 12) -- switched off: a quick fade, not a click
		if volume < 0.002 then
			volume = 0
		end
	end
	set(master, "Volume", volume, if volume == 0 then 0 else 0.002)
	waterStep(dt)
end)

---------------------------------------------------------------------------
-- How hard it hits: mostly the bass, measured against the song's own quiet and loud parts, so a soft
-- song moves things as well as a loud one
---------------------------------------------------------------------------
local askedAt = -100
local readAt = 0
local shownHit = 0
local low, high = 0, 0.12

function Music.level(): number
	local now = os.clock()
	askedAt = now
	local f = front
	if not f or master.Volume <= 0.002 then
		shownHit = 0
		return 0
	end
	local dt = now - readAt
	if dt < 1 / 40 then
		return shownHit
	end
	readAt = now
	dt = math.min(dt, 0.25)
	local raw = analyzer.RmsLevel
	if not LOW then
		if not analyzer.SpectrumEnabled then
			analyzer.SpectrumEnabled = true
		end
		local spectrum = analyzer:GetSpectrum()
		-- 0..24000 Hz in even steps: add up everything under about 190 Hz
		local n = math.min(#spectrum, math.ceil(#spectrum * 190 / 24000))
		if n > 0 then
			local sum = 0
			for i = 1, n do
				sum += spectrum[i] * spectrum[i]
			end
			raw = 0.75 * math.sqrt(sum) + 0.25 * raw
		end
	end
	if raw ~= raw then
		return shownHit
	end
	high = if raw > high then raw else math.max(0.03, high + (raw - high) * math.min(1, dt * 0.25))
	low = if raw < low then raw else low + (raw - low) * math.min(1, dt * 0.6)
	local swing = math.clamp((raw - low) / math.max(high - low, 0.01), 0, 1)
	local goal = (0.3 * math.clamp(raw / high, 0, 1) + 0.7 * swing) * math.min(1, duckNow * radioNow)
	shownHit += (goal - shownHit) * (1 - math.exp(-dt * (if goal > shownHit then 26 else 7)))
	return math.clamp(shownHit, 0, 1)
end

-- nobody watching: stop working the spectrum out
task.spawn(function()
	while true do
		task.wait(3)
		if analyzer.SpectrumEnabled and os.clock() - askedAt > 3 then
			analyzer.SpectrumEnabled = false
		end
	end
end)

---------------------------------------------------------------------------
-- The rest of the module
---------------------------------------------------------------------------
function Music.setMood(mood: string?)
	override = if type(mood) == "string" and Sounds.Music[mood] then mood else nil
end

function Music.nowPlaying(): string?
	return if front then front.track.title else nil
end

if RunService:IsStudio() then
	workspace:GetAttributeChangedSignal("MusicTest"):Connect(function()
		local m = workspace:GetAttribute("MusicTest")
		testMood = if type(m) == "string" and Sounds.Music[m] then m else nil
	end)
	workspace:GetAttributeChangedSignal("MusicSkip"):Connect(function()
		if workspace:GetAttribute("MusicSkip") == true then
			if front then
				front.player.TimePosition = front.track.to - SONG_FADE - 4
			end
			workspace:SetAttribute("MusicSkip", false)
		end
	end)
end

return Music
