-- Player bases: wooden beach decks with a bamboo fence, tiki entrance, the humongous Big Tank,
-- a Sell stand, 12 hatchery tanks, a Current Treadmill and a cash collect pad.
-- Runtime code relies on: Floor, Sign(.Owner), Tanks/TankN(Anchor, Glass), Treadmill(Belt,
-- Chevron, UpgradeBoard), CollectPad, Spawn.
local Config = require(game.ReplicatedStorage.Shared.Config)
local Util = require(script.Parent.Util)
local P, D = Util.P, Util.D
local BigTank = require(script.Parent.BigTank)
local Models = require(script.Parent.Models)

local ACCENTS = {
	Color3.fromRGB(60, 150, 255),
	Color3.fromRGB(40, 200, 180),
	Color3.fromRGB(160, 90, 240),
	Color3.fromRGB(255, 150, 50),
	Color3.fromRGB(255, 100, 170),
	Color3.fromRGB(110, 210, 80),
}
local TANK_Z = { -28, -16, -4, 8, 20, 32 }
local WOOD = Color3.fromRGB(190, 140, 90)
local DARKWOOD = Color3.fromRGB(130, 90, 55)
local BAMBOO = Color3.fromRGB(215, 185, 110)
local THATCH = Color3.fromRGB(205, 170, 95)

local function buildPlot(i: number, cx: number, parent: Folder)
	local PZ = Config.PLOT_Z
	local plot = Instance.new("Model")
	plot.Name = "Plot" .. i
	plot:SetAttribute("Index", i)
	plot:SetAttribute("Owner", 0)
	local accent = ACCENTS[i]
	local function at(x: number, y: number, z: number): Vector3
		return Vector3.new(cx + x, y, PZ + z)
	end
	local decor = Util.folder("Decor", plot)

	P({ Name = "Floor", Size = Vector3.new(90, 0.8, 90), Position = at(0, 0.4, 0), Color = WOOD, Material = Enum.Material.WoodPlanks, Parent = plot })
	D({ Name = "FloorEdge", Size = Vector3.new(92, 0.6, 92), Position = at(0, 0.25, 0), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = decor })

	-- low fence (posts + rails) with an invisible wall for collision
	local function fence(x0: number, z0: number, x1: number, z1: number)
		local len = math.max(math.abs(x1 - x0), math.abs(z1 - z0))
		local alongX = math.abs(x1 - x0) > 0
		local mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
		for _, ry in { 2.2, 4.2 } do
			D({ Name = "Rail", Size = if alongX then Vector3.new(len, 0.6, 0.6) else Vector3.new(0.6, 0.6, len), Position = at(mx, ry, mz), Color = BAMBOO, Material = Enum.Material.Wood, Parent = decor })
		end
		local n = math.floor(len / 6)
		for k = 0, n do
			local t = k / n
			local px, pz = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
			D({ Name = "Post", Size = Vector3.new(1.2, 5.6, 1.2), Position = at(px, 2.8, pz), Color = DARKWOOD, Material = Enum.Material.Wood, Parent = decor })
			D({ Name = "PostCap", Size = Vector3.new(1.4, 0.6, 1.4), Position = at(px, 5.9, pz), Color = accent, Parent = decor })
		end
		P({ Name = "Wall", Size = if alongX then Vector3.new(len, 6, 0.4) else Vector3.new(0.4, 6, len), Position = at(mx, 3, mz), Transparency = 1, Parent = plot })
	end
	fence(-45, 45, 45, 45)
	fence(-45, -45, -45, 45)
	fence(45, -45, 45, 45)
	fence(-45, -45, -15, -45)
	fence(15, -45, 45, -45)

	-- tiki entrance arch + owner sign
	for _, sx in { -1, 1 } do
		for s = 0, 5 do
			P({ Name = "Pillar", Size = Vector3.new(3, 3.6, 3), Position = at(sx * 16.5, 1.8 + s * 3.6, -45), Color = if s % 2 == 0 then BAMBOO else accent, Material = Enum.Material.Wood, Parent = decor })
		end
		local flame = D({ Name = "Torch", Size = Vector3.new(1.6, 1.6, 1.6), Position = at(sx * 16.5, 23, -45), Color = Color3.fromRGB(255, 150, 40), Material = Enum.Material.Neon, Parent = decor })
		local fire = Instance.new("Fire")
		fire.Size = 3
		fire.Heat = 6
		fire.Parent = flame
	end
	P({ Name = "ArchBeam", Size = Vector3.new(38, 3, 3.5), Position = at(0, 22, -45), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = decor })
	for k = -3, 3 do
		D({ Class = "WedgePart", Name = "Thatch", Size = Vector3.new(5.4, 2.5, 3), Position = at(k * 5.4, 24.7, -46), Color = THATCH, Material = Enum.Material.Grass, Parent = decor })
	end
	local sign = P({ Name = "Sign", Size = Vector3.new(30, 5, 0.4), Position = at(0, 18, -46.9), Color = Color3.fromRGB(30, 70, 110), Parent = plot })
	Util.surfaceText(sign, Enum.NormalId.Front, "Empty Aquarium", Color3.new(1, 1, 1), 30).Name = "Owner"

	-- tanks on wooden stands (1-6 on the left wall, 7-12 on the right)
	local tanks = Util.folder("Tanks", plot)
	local n = 0
	for _, side in { -1, 1 } do
		for _, tz in TANK_Z do
			n += 1
			local tank = Instance.new("Model")
			tank.Name = "Tank" .. n
			tank:SetAttribute("Index", n)
			local tx = side * 37
			-- Blender plank stand (parts Base, BaseTrim, Rope, Shell; top of the trim at y 4.05)
			local stand = Models.place("TankStand", CFrame.new(at(tx, 0.8, tz)), nil, { accent = accent })
			if stand then
				Models.unpack(stand, tank)
			else
				P({ Name = "Base", Size = Vector3.new(8, 3, 8), Position = at(tx, 2.3, tz), Color = DARKWOOD, Material = Enum.Material.WoodPlanks, Parent = tank })
				P({ Name = "BaseTrim", Size = Vector3.new(8.4, 0.5, 8.4), Position = at(tx, 3.8, tz), Color = accent, Parent = tank })
			end
			P({ Name = "Sand", Size = Vector3.new(6.8, 0.5, 6.8), Position = at(tx, 4.25, tz), Color = Color3.fromRGB(240, 220, 170), Material = Enum.Material.Sand, Parent = tank })
			P({ Name = "Glass", Size = Vector3.new(7.2, 6.4, 7.2), Position = at(tx, 7.3, tz), Color = Color3.fromRGB(140, 220, 255), Material = Enum.Material.Glass, Transparency = 0.55, CastShadow = false, Parent = tank })
			P({ Name = "Rim", Size = Vector3.new(7.8, 0.5, 7.8), Position = at(tx, 10.7, tz), Color = accent, Parent = tank })
			D({ Name = "Pebble", Size = Vector3.new(1, 0.8, 1), Position = at(tx - 2, 4.8, tz - 2), Color = Color3.fromRGB(150, 140, 160), Parent = tank })
			D({ Name = "Pebble", Size = Vector3.new(0.8, 0.6, 0.8), Position = at(tx + 2.2, 4.7, tz + 1.8), Color = Color3.fromRGB(255, 150, 120), Parent = tank })
			for s = 0, 2 do
				D({ Name = "Weed", Size = Vector3.new(0.5, 0.9, 0.5), Position = at(tx - side * 2.6 + (s % 2) * 0.25, 5 + s * 0.9, tz + 2.6), Color = Color3.fromRGB(60, 170 + s * 15, 80), Parent = tank })
			end
			P({ Name = "Anchor", Size = Vector3.new(1, 1, 1), Position = at(tx, 7.2, tz), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = tank })
			tank.Parent = tanks
		end
	end

	-- Current Treadmill (you face -Z on it)
	local tm = Instance.new("Model")
	tm.Name = "Treadmill"
	P({ Name = "Frame", Size = Vector3.new(13, 1.2, 28), Position = at(0, 1.4, 10), Color = Color3.fromRGB(50, 60, 80), Parent = tm })
	P({ Name = "Belt", Size = Vector3.new(8.5, 0.5, 26), Position = at(0, 2.1, 10), Color = Color3.fromRGB(35, 40, 50), Material = Enum.Material.Rubber, Parent = tm })
	for k = 0, 5 do
		D({ Name = "Chevron", Size = Vector3.new(5, 0.06, 0.8), Position = at(0, 2.38, k * 4.2), Color = Color3.fromRGB(80, 220, 255), Material = Enum.Material.Neon, CanQuery = false, CanTouch = false, Parent = tm })
	end
	for _, sx in { -1, 1 } do
		P({ Name = "Rail", Size = Vector3.new(0.8, 3.5, 26), Position = at(sx * 5.2, 3.5, 10), Color = accent, Parent = tm })
	end
	P({ Class = "WedgePart", Name = "Ramp", Size = Vector3.new(8.5, 1.55, 3), Position = at(0, 1.58, -4.5), Color = Color3.fromRGB(50, 60, 80), Parent = tm })
	P({ Name = "UpgradeBoard", Size = Vector3.new(11, 7, 0.6), Position = at(-12, 5.5, -2), Color = Color3.fromRGB(20, 60, 90), Parent = tm })
	for _, sx in { -1, 1 } do
		D({ Name = "BoardLeg", Size = Vector3.new(0.6, 2, 0.6), Position = at(-12 + sx * 4.5, 1.5, -2), Color = accent, Parent = tm })
	end
	tm.Parent = plot

	-- collect pad + spawn point
	D({ Name = "CollectPadRim", Size = Vector3.new(13, 0.5, 13), Position = at(0, 0.95, -32), Color = Color3.fromRGB(40, 140, 50), Parent = decor })
	P({ Name = "CollectPad", Size = Vector3.new(11, 0.6, 11), Position = at(0, 1.1, -32), Color = Color3.fromRGB(90, 255, 110), Material = Enum.Material.Neon, Parent = plot })
	P({ Name = "Spawn", Size = Vector3.new(2, 1, 2), Position = at(0, 3, -18), Transparency = 1, CanCollide = false, CanQuery = false, CanTouch = false, Parent = plot })

	-- surfboards by the entrance
	for k, sx in { -1, 1 } do
		local col = ({ Color3.fromRGB(255, 90, 90), Color3.fromRGB(255, 220, 70) })[k]
		local cf = CFrame.new(at(sx * 22, 4.5, -47.5)) * CFrame.Angles(math.rad(-12), 0, math.rad(sx * 6))
		D({ Name = "Surfboard", Size = Vector3.new(2.4, 9, 0.5), CFrame = cf, Color = col, Parent = decor })
		D({ Name = "SurfStripe", Size = Vector3.new(0.6, 9.02, 0.52), CFrame = cf, Color = Color3.new(1, 1, 1), Parent = decor })
	end

	plot.PrimaryPart = plot:FindFirstChild("Floor") :: BasePart
	BigTank.ensure(plot, accent)
	plot.Parent = parent
end

return function(plotsFolder: Folder, yield: boolean?)
	for i, cx in Config.PLOT_XS do
		buildPlot(i, cx, plotsFolder)
		if yield then
			task.wait()
		end
	end
end
