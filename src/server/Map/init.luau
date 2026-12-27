-- Builds the whole map in code (beach bases, sloping ocean, biomes, decorations).
-- The server calls Map.build() on start if Workspace.Map is missing, so the map can never be
-- lost with an unsaved place. You can also build it in Studio edit mode to look at / tweak it.
local Map = {}

-- Sunset Lagoon golden-hour preset (src/shared/Look.luau); runs on every start, even if the map was saved.
local function setupLighting()
	require(game:GetService("ReplicatedStorage").Shared.Look).apply()
end

-- `yield` = true pauses between sections (use it from Studio edit mode so Studio doesn't freeze).
function Map.build(yield: boolean?): Folder
	local existing = workspace:FindFirstChild("Map")
	if existing then
		setupLighting()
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

	-- short breaks while building, and the map goes in whole at the end: players never see (or fall
	-- through) half a map, and clients that wait for workspace.Map find everything in it
	local Util = require(script.Util)
	Util.startPacing()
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
		function() require(script.LostSea).build(map) end, -- The Lost Dimension's beach and scenery; before the reefs, which grow round it
		function() require(script.Reefs).ensure(map) end, -- Blender coral reefs + reef floor (Living reefs chat)
	}
	for _, step in steps do
		step()
		if yield then
			task.wait()
		end
	end
	Util.stopPacing()
	map.Parent = workspace
	return map
end

return Map
