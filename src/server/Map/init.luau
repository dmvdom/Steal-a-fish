-- Builds the whole map in code (beach bases, sloping ocean, biomes, decorations).
-- The server calls Map.build() on start if Workspace.Map is missing, so the map can never be
-- lost with an unsaved place. You can also build it in Studio edit mode to look at / tweak it.
local Lighting = game:GetService("Lighting")

local Map = {}

local function setupLighting()
	Lighting.ClockTime = 14
	Lighting.Brightness = 2.5
	Lighting.OutdoorAmbient = Color3.fromRGB(150, 160, 180)
	Lighting.Ambient = Color3.fromRGB(90, 100, 120)
	Lighting.GlobalShadows = true
	local atm = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	atm.Density = 0.25
	atm.Color = Color3.fromRGB(200, 230, 255)
	atm.Decay = Color3.fromRGB(110, 170, 220)
	atm.Haze = 0.5
	atm.Glare = 0
	atm.Parent = Lighting
end

-- `yield` = true pauses between sections (use it from Studio edit mode so Studio doesn't freeze).
function Map.build(yield: boolean?): Folder
	local existing = workspace:FindFirstChild("Map")
	if existing then
		return existing :: Folder
	end
	for _, name in { "Baseplate" } do
		local o = workspace:FindFirstChild(name)
		if o then
			o:Destroy()
		end
	end
	local default = workspace:FindFirstChild("SpawnLocation")
	if default and default:IsA("SpawnLocation") and default.Parent == workspace then
		default:Destroy()
	end
	setupLighting()

	local map = Instance.new("Folder")
	map.Name = "Map"
	for _, n in { "Hub", "Plots", "Biomes", "Water", "Bounds" } do
		local f = Instance.new("Folder")
		f.Name = n
		f.Parent = map
	end
	map.Parent = workspace

	local steps = {
		function()
			require(script.Terrain)(map)
		end,
		function()
			require(script.Plots)(map:FindFirstChild("Plots") :: Folder, yield)
		end,
		function()
			require(script.Decor).reefKelpCoral(map)
		end,
		function()
			require(script.Decor).shipVentsAbyss(map)
		end,
		function()
			require(script.Decor).cave(map)
		end,
		function()
			require(script.WorldDecor)(map)
		end,
		function()
			require(script.HubDecor)(map:FindFirstChild("Hub") :: Folder)
		end,
	}
	for _, step in steps do
		step()
		if yield then
			task.wait()
		end
	end
	return map
end

return Map
