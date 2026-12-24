-- Living Sky look: every lighting colour in the game, as a day cycle.
--   * Look.KEYS is the cycle: sunrise, turquoise morning, crisp tropical day, the golden-pink sunset, a
--     blue-violet night, dawn. Look.sample(p) blends between them (p = 0..1 round the cycle).
--   * Look.under(...) is the same idea for the water: sunlit turquoise by day, glowing teal-violet at night.
-- The server calls Look.apply() on start (Map/init.luau), which sets the day look and makes the effects.
-- After that each client (client/Sky.luau) keeps its own Lighting moving; the server never touches it again.
-- Look.lowGraphics() drops the costly effects on phones / low graphics settings; the colours stay.
--
-- What a script can't set: Lighting.LightingStyle and PrioritizeLightingQuality (saved in the place);
-- Lighting.Technology is old, read only and locked away from scripts. This place is Soft with quality
-- first, which already gives real sun shadows.
local Lighting = game:GetService("Lighting")

local Look = {}

local rgb = Color3.fromRGB

Look.CYCLE = 14 * 60 -- seconds for one whole day
Look.START_AT = 0.15 -- a new server starts here: bright day, about 5 minutes before the golden hour
Look.STYLE = Enum.LightingStyle.Soft -- Realistic is the other choice (heavier, sharper lamp shadows)

---------------------------------------------------------------------------
-- The day cycle
---------------------------------------------------------------------------
export type Values = { [string]: any }

-- Night: 0 = day, 1 = night. Lamps: how far lamps have brightened. Warm: how golden the light is.
-- GeographicLatitude swings the sun and moon: high up by day, low over the open sea at sunset and
-- all night (so the big moon hangs over the water you look at from the beach).
-- StartDistance keeps everything nearer than that free of haze.
local DAY: Values = {
	ClockTime = 9.6,
	GeographicLatitude = 2,
	Brightness = 2.6,
	ExposureCompensation = 0,
	Ambient = rgb(100, 112, 132),
	OutdoorAmbient = rgb(138, 152, 176),
	ColorShift_Top = rgb(70, 52, 22),
	ColorShift_Bottom = rgb(30, 45, 80),
	EnvironmentDiffuseScale = 0.45,
	Density = 0.22,
	Offset = 0.18,
	Color = rgb(200, 230, 255),
	Decay = rgb(95, 170, 240),
	Glare = 0.1,
	Haze = 0.35,
	StartDistance = 120,
	Cover = 0.56,
	CloudDensity = 0.32,
	CloudColor = rgb(255, 255, 255),
	Tint = rgb(255, 252, 246),
	Saturation = 0.2,
	Contrast = 0.12,
	GradeBrightness = 0,
	Bloom = 0.35,
	BloomSize = 18,
	BloomThreshold = 1.9,
	Rays = 0.06,
	RaysSpread = 0.4,
	Night = 0,
	Lamps = 0,
	Warm = 0,
}

local NIGHT: Values = {
	ClockTime = 20.2,
	GeographicLatitude = -38,
	Brightness = 2.8,
	ExposureCompensation = 0.28,
	Ambient = rgb(78, 84, 150),
	OutdoorAmbient = rgb(112, 124, 205),
	ColorShift_Top = rgb(60, 90, 190),
	ColorShift_Bottom = rgb(60, 50, 150),
	EnvironmentDiffuseScale = 0.3,
	Density = 0.25,
	Offset = 0.2,
	Color = rgb(110, 115, 220),
	Decay = rgb(70, 50, 170),
	Glare = 0.15,
	Haze = 0.8,
	StartDistance = 60,
	Cover = 0.42, -- thinner clouds, so the stars show
	CloudDensity = 0.2,
	CloudColor = rgb(90, 95, 190),
	Tint = rgb(236, 240, 255),
	Saturation = 0.24,
	Contrast = 0.08,
	GradeBrightness = 0.01,
	Bloom = 0.75,
	BloomSize = 26,
	BloomThreshold = 1.3,
	Rays = 0.05,
	RaysSpread = 0.5,
	Night = 1,
	Lamps = 1,
	Warm = 0,
}

-- a copy of `base` with some values changed
local function with(base: Values, changes: Values): Values
	local t = table.clone(base)
	for k, v in changes do
		t[k] = v
	end
	return t
end

local SUNRISE = with(DAY, {
	ClockTime = 6.45,
	GeographicLatitude = -34,
	Brightness = 2.3,
	ExposureCompensation = 0.1,
	Ambient = rgb(110, 95, 125),
	OutdoorAmbient = rgb(170, 142, 165),
	ColorShift_Top = rgb(250, 185, 140),
	ColorShift_Bottom = rgb(110, 90, 150),
	Density = 0.27,
	Offset = 0.12,
	Color = rgb(255, 208, 184),
	Decay = rgb(235, 145, 165),
	Glare = 0.5,
	Haze = 1.1,
	StartDistance = 30,
	Cover = 0.52,
	CloudColor = rgb(255, 215, 205),
	Tint = rgb(255, 240, 230),
	Bloom = 0.42,
	Rays = 0.1,
	RaysSpread = 0.5,
	Lamps = 0.35,
	Warm = 0.8,
})

-- `at` = where in the cycle (0..1). Two keys with the same colours hold that look between them.
Look.KEYS = {
	{ at = 0, v = SUNRISE },
	{
		at = 0.065, -- turquoise morning
		v = with(DAY, {
			ClockTime = 7.8,
			GeographicLatitude = -14,
			Brightness = 2.4,
			ExposureCompensation = 0.05,
			Ambient = rgb(95, 115, 130),
			OutdoorAmbient = rgb(140, 168, 180),
			ColorShift_Top = rgb(120, 90, 50),
			ColorShift_Bottom = rgb(40, 60, 90),
			Density = 0.24,
			Offset = 0.1,
			Color = rgb(190, 240, 240),
			Decay = rgb(110, 205, 225),
			Glare = 0.25,
			Haze = 0.9,
			StartDistance = 70,
			Cover = 0.5,
			CloudColor = rgb(255, 250, 245),
			Tint = rgb(248, 255, 252),
			Saturation = 0.22,
			Rays = 0.08,
			Warm = 0.15,
		}),
	},
	{ at = 0.15, v = DAY },
	{ at = 0.52, v = with(DAY, { ClockTime = 15.3 }) },
	{
		at = 0.575, -- golden hour
		v = with(DAY, {
			ClockTime = 16.7,
			GeographicLatitude = -22,
			ExposureCompensation = 0.06,
			Ambient = rgb(108, 92, 112),
			OutdoorAmbient = rgb(172, 145, 150),
			ColorShift_Top = rgb(235, 170, 100),
			ColorShift_Bottom = rgb(110, 80, 130),
			Density = 0.25,
			Offset = 0.14,
			Color = rgb(255, 220, 180),
			Decay = rgb(240, 150, 130),
			Glare = 0.45,
			Haze = 0.9,
			StartDistance = 50,
			Cover = 0.54,
			CloudColor = rgb(255, 228, 200),
			Tint = rgb(255, 243, 226),
			Saturation = 0.22,
			Bloom = 0.4,
			Rays = 0.1,
			RaysSpread = 0.5,
			Lamps = 0.15,
			Warm = 0.6,
		}),
	},
	{
		at = 0.62, -- the pink sunset, sun just over the sea
		v = with(SUNRISE, {
			ClockTime = 17.5,
			Brightness = 2.4,
			Ambient = rgb(105, 85, 115),
			OutdoorAmbient = rgb(175, 135, 160),
			ColorShift_Top = rgb(255, 196, 150),
			ColorShift_Bottom = rgb(130, 90, 150),
			Density = 0.26,
			Color = rgb(255, 196, 165),
			Decay = rgb(215, 120, 140),
			Glare = 0.6,
			Haze = 1.2,
			CloudColor = rgb(255, 190, 180),
			Tint = rgb(255, 238, 222),
			Lamps = 0.7,
			Warm = 1,
		}),
	},
	{
		at = 0.655, -- purple dusk
		v = with(NIGHT, {
			ClockTime = 18.2,
			GeographicLatitude = -36,
			Brightness = 2.3,
			ExposureCompensation = 0.2,
			Ambient = rgb(95, 80, 135),
			OutdoorAmbient = rgb(145, 118, 185),
			ColorShift_Top = rgb(200, 130, 190),
			ColorShift_Bottom = rgb(80, 70, 160),
			EnvironmentDiffuseScale = 0.4,
			Density = 0.28,
			Offset = 0.14,
			Color = rgb(225, 140, 200),
			Decay = rgb(110, 80, 190),
			Glare = 0.3,
			Haze = 1.3,
			StartDistance = 30,
			Cover = 0.5,
			CloudDensity = 0.28,
			CloudColor = rgb(200, 140, 200),
			Tint = rgb(248, 235, 255),
			Bloom = 0.6,
			BloomThreshold = 1.5,
			Night = 0.55,
			Warm = 0.5,
		}),
	},
	{ at = 0.7, v = NIGHT },
	{ at = 0.945, v = with(NIGHT, { ClockTime = 27.6 }) },
	{
		at = 0.975, -- dawn
		v = with(NIGHT, {
			ClockTime = 29.4,
			GeographicLatitude = -36,
			Brightness = 2.4,
			ExposureCompensation = 0.2,
			Ambient = rgb(100, 88, 135),
			OutdoorAmbient = rgb(148, 126, 178),
			ColorShift_Top = rgb(180, 130, 170),
			ColorShift_Bottom = rgb(90, 75, 160),
			EnvironmentDiffuseScale = 0.4,
			Density = 0.28,
			Offset = 0.14,
			Color = rgb(235, 165, 195),
			Decay = rgb(130, 100, 200),
			Glare = 0.3,
			Haze = 1.2,
			StartDistance = 30,
			Cover = 0.48,
			CloudDensity = 0.26,
			CloudColor = rgb(225, 170, 205),
			Tint = rgb(250, 238, 252),
			Bloom = 0.55,
			BloomThreshold = 1.5,
			Night = 0.45,
			Lamps = 0.8,
			Warm = 0.5,
		}),
	},
	{ at = 1, v = with(SUNRISE, { ClockTime = 30.45 }) }, -- the same as the first key, a day later
} :: { { at: number, v: Values } }

-- number or Color3, a -> b
local function mix(a: any, b: any, t: number): any
	if typeof(a) == "Color3" then
		return a:Lerp(b, t)
	end
	return a + (b - a) * t
end
Look.mix = mix

local function clampPhase(p: any): number
	if type(p) ~= "number" or p ~= p or p == math.huge or p == -math.huge then
		return Look.START_AT
	end
	return p % 1
end

-- Where in the cycle a server is. `now` = workspace:GetServerTimeNow(). The server sets SkyStart and
-- SkyLength (server/SkyClock.luau), so everyone in it sees the same sky. Without them: plain day.
function Look.phase(now: number): number
	local start = workspace:GetAttribute("SkyStart")
	if type(start) ~= "number" then
		return Look.START_AT
	end
	local length = workspace:GetAttribute("SkyLength")
	if type(length) ~= "number" or length < 1 then
		length = Look.CYCLE
	end
	return clampPhase((now - start) / length)
end

-- The look at one moment of the cycle. Pass a table to fill it instead of making a new one.
-- ClockTime can come out above 24 (use % 24): that keeps the night running forwards.
function Look.sample(p: number, into: Values?): Values
	local out: Values = into or {}
	p = clampPhase(p)
	local keys = Look.KEYS
	local i = 1
	while i < #keys - 1 and p >= keys[i + 1].at do
		i += 1
	end
	local a, b = keys[i], keys[i + 1]
	local t = math.clamp((p - a.at) / (b.at - a.at), 0, 1)
	local s = t * t * (3 - 2 * t)
	for k, v in a.v do
		-- the clock runs evenly; colours ease in and out
		out[k] = mix(v, b.v[k], if k == "ClockTime" then t else s)
	end
	return out
end

---------------------------------------------------------------------------
-- Under water
---------------------------------------------------------------------------
-- The home ocean's own gradient: bright turquoise in the shallows, blue, then violet in the deep.
-- The area's own water colour still shows through.
Look.SHALLOW = rgb(60, 222, 212)
Look.MID = rgb(40, 140, 228)
Look.DEEP = rgb(74, 52, 178)
Look.BLEND = 0.58

-- The water colour of an area: `depth` 0 = shallowest area of the home ocean, 1 = deepest.
function Look.water(areaWater: Color3, depth: number): Color3
	local d = math.clamp(depth, 0, 1)
	local sea = if d < 0.5 then Look.SHALLOW:Lerp(Look.MID, d * 2) else Look.MID:Lerp(Look.DEEP, (d - 0.5) * 2)
	return areaWater:Lerp(sea, Look.BLEND)
end

-- What the water does to the light, shallow and deep, by day and by night. The sea floor used to look
-- flat because strong ambient light and a strong colour wash hid every shadow: here the sun does more
-- of the work near the surface and the wash is lighter. Deep down the ambient light rises again and
-- the contrast drops, so dark guardians on dark floors stay easy to see.
local WATER_DAY = {
	shallow = {
		Brightness = 2,
		ExposureCompensation = -0.2,
		Ambient = rgb(66, 112, 138),
		OutdoorAmbient = rgb(94, 152, 174),
		ColorShift_Top = rgb(90, 190, 160),
		WaterContrast = 0.17,
		WaterBrightness = 0,
		Rays = 0.22,
		Glare = 0.3,
		StartDistance = 60,
	},
	deep = {
		Brightness = 2.3,
		ExposureCompensation = 0.32,
		Ambient = rgb(100, 96, 165),
		OutdoorAmbient = rgb(128, 124, 205),
		ColorShift_Top = rgb(95, 95, 215),
		WaterContrast = 0.02,
		WaterBrightness = 0.08,
		Rays = 0.05,
		Glare = 0,
		StartDistance = 35,
	},
}
local WATER_NIGHT = {
	shallow = {
		Brightness = 2.8,
		ExposureCompensation = 0.25,
		Ambient = rgb(60, 94, 145),
		OutdoorAmbient = rgb(76, 126, 172),
		ColorShift_Top = rgb(60, 145, 195),
		WaterContrast = 0.08,
		WaterBrightness = 0.02,
		Rays = 0.08,
		Glare = 0.15,
		StartDistance = 45,
	},
	deep = {
		Brightness = 2.4,
		ExposureCompensation = 0.4,
		Ambient = rgb(96, 86, 172),
		OutdoorAmbient = rgb(118, 106, 205),
		ColorShift_Top = rgb(95, 75, 205),
		WaterContrast = 0,
		WaterBrightness = 0.09,
		Rays = 0.03,
		Glare = 0,
		StartDistance = 35,
	},
}
local NIGHT_SHALLOW, NIGHT_DEEP = rgb(16, 96, 124), rgb(58, 38, 135) -- dark teal, dark violet
local SUNSET_WATER = rgb(255, 172, 150)
local SUNSET_LIGHT = rgb(255, 190, 150)
-- caves have a roof: no sun, so the ambient light does it all
local CAVE = {
	Brightness = 2.4,
	ExposureCompensation = 0.12,
	Ambient = rgb(150, 160, 212),
	OutdoorAmbient = rgb(170, 180, 222),
	ColorShift_Top = rgb(90, 110, 190),
	WaterContrast = 0.04,
	WaterBrightness = 0.05,
	Rays = 0,
	Glare = 0,
	StartDistance = 45,
}
local CAVE_WATER = rgb(80, 130, 225)
local WHITE, BLACK = Color3.new(1, 1, 1), Color3.new(0, 0, 0)

-- One area's water. color = its colour, depth 0..1, fog = haze density, cave and home are 0 or 1
-- (numbers, so the client can glide from one area to the next).
export type Water = { color: Color3, depth: number, fog: number, cave: number, home: number }

-- The look under water for this area at this time (`night` and `warm` come from Look.sample).
function Look.under(w: Water, night: number, warm: number, into: Values?): Values
	local out: Values = into or {}
	local d = math.clamp(w.depth, 0, 1)
	local n = night * (1 - 0.7 * w.cave) -- hardly any night in a cave
	for k, dayShallow in WATER_DAY.shallow do
		local day = mix(dayShallow, WATER_DAY.deep[k], d)
		local dark = mix(WATER_NIGHT.shallow[k], WATER_NIGHT.deep[k], d)
		out[k] = mix(mix(day, dark, n), CAVE[k], w.cave)
	end
	-- the sunset reaches down into the shallows
	local gold = warm * (1 - d) * (1 - w.cave) * (1 - 0.6 * n)
	out.ColorShift_Top = out.ColorShift_Top:Lerp(SUNSET_LIGHT, 0.4 * gold)

	local color = w.color:Lerp(SUNSET_WATER, 0.2 * gold)
	-- the other worlds keep more of their own colour at night
	color = color:Lerp(NIGHT_SHALLOW:Lerp(NIGHT_DEEP, d), n * (0.35 + 0.27 * w.home))
	color = color:Lerp(CAVE_WATER, 0.35 * w.cave)
	out.Color = color:Lerp(WHITE, 0.08)
	out.Decay = color:Lerp(BLACK, 0.3)
	out.Density = w.fog
	out.Offset = 0
	out.Haze = 1.6
	out.RaysSpread = 0.8
	-- a sea-coloured cast so the floor never reads as dry sand (light enough to keep egg colours)
	out.WaterTint = WHITE:Lerp(color, mix(0.48, 0.32, d)) -- the pale sand of the shallows needs more
	out.WaterSaturation = 0.24
	-- the above-water grade steps back
	out.Tint = WHITE
	out.Saturation = 0.05
	out.Contrast = 0.04
	out.GradeBrightness = 0
	return out
end

-- Above water the "Underwater" colour effect does nothing (but a touch of colour).
Look.DRY = { WaterTint = WHITE, WaterSaturation = 0.06, WaterContrast = 0, WaterBrightness = 0 }

-- A boss's dark trench (client/BossMob.luau) was tuned against these two; Sky eases to them there.
Look.BOSS = { Brightness = 2.4, ExposureCompensation = 0.1 }

---------------------------------------------------------------------------
-- Putting a look on screen
---------------------------------------------------------------------------
-- Which value goes to which property of each effect
local ATMOSPHERE = { "Density", "Offset", "Color", "Decay", "Glare", "Haze", "StartDistance" }
local LIGHTING = { "GeographicLatitude", "Brightness", "ExposureCompensation", "ColorShift_Top", "ColorShift_Bottom" }
-- the four that BossMob.luau borrows during its dark fights
Look.BORROWED = { "ClockTime", "Ambient", "OutdoorAmbient", "EnvironmentDiffuseScale" }

-- Writes everything but the BORROWED four. Effects that aren't there (yet) are skipped.
function Look.write(v: Values)
	local light = Lighting :: any
	for _, k in LIGHTING do
		light[k] = v[k]
	end
	local atm = Lighting:FindFirstChildOfClass("Atmosphere") :: any
	if atm then
		for _, k in ATMOSPHERE do
			atm[k] = v[k]
		end
	end
	local grade = Lighting:FindFirstChild("SunsetGrade") :: any
	if grade then
		grade.TintColor = v.Tint
		grade.Saturation = v.Saturation
		grade.Contrast = v.Contrast
		grade.Brightness = v.GradeBrightness
	end
	local bloom = Lighting:FindFirstChild("Bloom") :: any
	if bloom then
		bloom.Intensity = v.Bloom
		bloom.Size = v.BloomSize
		bloom.Threshold = v.BloomThreshold
	end
	local rays = Lighting:FindFirstChild("SunRays") :: any
	if rays then
		rays.Intensity = v.Rays
		rays.Spread = v.RaysSpread
	end
	local clouds = workspace.Terrain:FindFirstChildOfClass("Clouds") :: any
	if clouds then
		clouds.Cover = v.Cover
		clouds.Density = v.CloudDensity
		clouds.Color = v.CloudColor
	end
end

local function ensure(className: string, name: string, parent: Instance)
	local inst = parent:FindFirstChildOfClass(className)
	if className == "ColorCorrectionEffect" then
		inst = parent:FindFirstChild(name) -- there can be several of these: go by name
	end
	if not inst then
		inst = Instance.new(className)
		inst.Name = name
		inst.Parent = parent
	end
end

-- Lighting properties that never change through the day
Look.LIGHTING = { EnvironmentSpecularScale = 0.6, GlobalShadows = true }

-- Server: makes the effects and sets the day look (safe to call again).
function Look.apply()
	ensure("Atmosphere", "Atmosphere", Lighting)
	ensure("ColorCorrectionEffect", "SunsetGrade", Lighting)
	ensure("BloomEffect", "Bloom", Lighting)
	ensure("SunRaysEffect", "SunRays", Lighting)
	ensure("Sky", "Sky", Lighting)
	ensure("Clouds", "Clouds", workspace.Terrain)
	local light = Lighting :: any
	for k, v in Look.LIGHTING do
		light[k] = v
	end
	-- (game scripts may not write these; the place is saved with them. Only Studio tools get through)
	pcall(function()
		light.LightingStyle = Look.STYLE
		light.PrioritizeLightingQuality = true
	end)
	local day = Look.sample(Look.START_AT)
	Look.write(day)
	for _, k in Look.BORROWED do
		light[k] = day[k]
	end
	-- the place's own sky pictures stay; a big moon and as many stars as Roblox draws
	local sky = Lighting:FindFirstChildOfClass("Sky") :: Sky
	sky.CelestialBodiesShown = true
	sky.StarCount = 5000
	sky.MoonAngularSize = 20
	sky.SunAngularSize = 14
	-- clouds only drift when there is wind (nothing else in the game uses it)
	if workspace.GlobalWind.Magnitude < 0.1 then
		workspace.GlobalWind = Vector3.new(7, 0, -4)
	end
end

---------------------------------------------------------------------------
-- Low-end devices
---------------------------------------------------------------------------
-- Client: is this a phone, or a low graphics setting? (Automatic counts as fine on a computer.)
-- Studio only: the workspace attribute ForceGraphics = "high" or "low" overrides it, to see both looks.
function Look.isLowEnd(): boolean
	local force = workspace:GetAttribute("ForceGraphics")
	if force and game:GetService("RunService"):IsStudio() then
		return force == "low"
	end
	local UserInputService = game:GetService("UserInputService")
	local phone = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local ok, level = pcall(function()
		return UserSettings():GetService("UserGameSettings").SavedQualityLevel.Value
	end)
	local lowSetting = ok and level >= 1 and level <= 3
	return phone or lowSetting
end

-- Client: turns the costly effects off for this player only (client Lighting changes stay local).
-- The colours stay the same, so the game still looks like itself.
function Look.lowGraphics(on: boolean)
	local bloom = Lighting:FindFirstChild("Bloom")
	local rays = Lighting:FindFirstChild("SunRays")
	local clouds = workspace.Terrain:FindFirstChildOfClass("Clouds")
	if bloom then
		(bloom :: BloomEffect).Enabled = not on
	end
	if rays then
		(rays :: SunRaysEffect).Enabled = not on
	end
	if clouds then
		(clouds :: Clouds).Enabled = not on
	end
	Lighting.GlobalShadows = not on
	Lighting.EnvironmentSpecularScale = if on then 0 else Look.LIGHTING.EnvironmentSpecularScale
end

return Look
