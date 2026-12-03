-- Sunset Lagoon look: the golden-hour lighting preset and the underwater depth colours.
-- The server applies Look.apply() on start (Map/init.luau). The client (World.luau) uses
-- Look.SURFACE when you come up for air, Look.water() for the underwater tint, and
-- Look.lowGraphics() to drop the costly effects on phones / low graphics settings.
local Lighting = game:GetService("Lighting")

local Look = {}

local rgb = Color3.fromRGB

-- Lighting properties (golden hour: low sun, warm light, shadows leaning purple)
Look.LIGHTING = {
	ClockTime = 17.6,
	GeographicLatitude = 23,
	Brightness = 2.4,
	ExposureCompensation = 0.1,
	ColorShift_Top = rgb(255, 196, 150),
	ColorShift_Bottom = rgb(130, 90, 150),
	OutdoorAmbient = rgb(175, 135, 160),
	Ambient = rgb(105, 85, 115),
	EnvironmentDiffuseScale = 0.45,
	EnvironmentSpecularScale = 0.6,
	GlobalShadows = true,
}

-- Above-water haze: warm peach haze over the sea, pink-orange towards the horizon
Look.SURFACE = {
	Density = 0.3,
	Offset = 0.12,
	Color = rgb(255, 196, 165),
	Decay = rgb(215, 120, 140),
	Glare = 0.55,
	Haze = 1.4,
}

-- Post effects (light, so phones cope; lowGraphics turns the costly ones off). Bloom and SunRays
-- reuse the ones already saved in the place, so there are never two of each.
Look.GRADE = { TintColor = rgb(255, 238, 222), Saturation = 0.14, Contrast = 0.07, Brightness = 0.01 }
Look.BLOOM = { Intensity = 0.55, Size = 22, Threshold = 1.7 }
Look.SUNRAYS = { Intensity = 0.07, Spread = 0.55 }

-- Underwater in the home ocean: warm turquoise in the shallows, turning deep purple-blue
-- as you go down the areas. The area's own water colour still shows through.
Look.SHALLOW = rgb(95, 215, 200)
Look.MID = rgb(70, 130, 200)
Look.DEEP = rgb(55, 35, 120)
Look.BLEND = 0.55 -- how much of the sunset gradient goes over the area's own colour

local function set(inst: Instance, props: { [string]: any })
	for k, v in props do
		(inst :: any)[k] = v
	end
end

local function ensure(className: string, name: string): Instance
	local inst = Lighting:FindFirstChild(name)
	if not inst or not inst:IsA(className) then
		inst = Instance.new(className)
		inst.Name = name
		inst.Parent = Lighting
	end
	return inst :: Instance
end

-- Server: sets the whole preset (safe to call again).
function Look.apply()
	set(Lighting, Look.LIGHTING)
	local atm = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	set(atm, Look.SURFACE)
	atm.Parent = Lighting
	set(ensure("ColorCorrectionEffect", "SunsetGrade"), Look.GRADE)
	set(ensure("BloomEffect", "Bloom"), Look.BLOOM)
	set(ensure("SunRaysEffect", "SunRays"), Look.SUNRAYS)
end

-- The underwater tint colour for an area: `depth` 0 = shallowest area of the home ocean, 1 = deepest.
function Look.water(areaWater: Color3, depth: number): Color3
	local d = math.clamp(depth, 0, 1)
	local sunset = if d < 0.5 then Look.SHALLOW:Lerp(Look.MID, d * 2) else Look.MID:Lerp(Look.DEEP, (d - 0.5) * 2)
	return areaWater:Lerp(sunset, Look.BLEND)
end

-- Underwater light: cool turquoise in the shallows, purple-blue at the deepest area (depth 0..1).
Look.UNDER_SHALLOW = { ColorShift_Top = rgb(150, 230, 225), OutdoorAmbient = rgb(130, 180, 195), Ambient = rgb(90, 130, 150) }
Look.UNDER_DEEP = { ColorShift_Top = rgb(130, 120, 220), OutdoorAmbient = rgb(110, 100, 170), Ambient = rgb(80, 70, 130) }
function Look.underLight(depth: number): { [string]: Color3 }
	local d = math.clamp(depth, 0, 1)
	local out = {}
	for k, v in Look.UNDER_SHALLOW do
		out[k] = v:Lerp(Look.UNDER_DEEP[k], d)
	end
	return out
end

-- Client: is this a phone, or a low graphics setting? (Automatic counts as fine on a computer.)
function Look.isLowEnd(): boolean
	local UserInputService = game:GetService("UserInputService")
	local phone = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local ok, level = pcall(function()
		return UserSettings():GetService("UserGameSettings").SavedQualityLevel.Value
	end)
	local lowSetting = ok and level >= 1 and level <= 3
	return phone or lowSetting
end

-- Client: turns the costly effects off for this player only (client Lighting changes stay local).
-- The colours stay the same, so the game still looks like the sunset.
function Look.lowGraphics(on: boolean)
	local bloom = Lighting:FindFirstChild("Bloom")
	local rays = Lighting:FindFirstChild("SunRays")
	if bloom then
		(bloom :: BloomEffect).Enabled = not on
	end
	if rays then
		(rays :: SunRaysEffect).Enabled = not on
	end
	Lighting.GlobalShadows = not on
	Lighting.EnvironmentSpecularScale = if on then 0 else Look.LIGHTING.EnvironmentSpecularScale
end

return Look
