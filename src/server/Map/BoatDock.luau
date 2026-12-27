-- The Boat Dock: where the middle pier meets the beach, in front of the spawn arch. A sign, a "Set Sail"
-- prompt (attribute Opens = "Sail": server/ShopTourService -> BoatService.launch) and two painted boats
-- tied up beside the pier (looks only). Built at every start.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local BoatPaint = require(ReplicatedStorage.Shared.BoatPaint)
local Config = require(ReplicatedStorage.Shared.Config)
local ShopTour = require(ReplicatedStorage.Shared.ShopTour)
local FishermanStall = require(script.Parent.FishermanStall)
local Models = require(script.Parent.Models)
local Util = require(script.Parent.Util)

local P, D = Util.P, Util.D
local rgb = Color3.fromRGB
local Dock = {}

local WOOD, DARK, TEAL, CREAM = rgb(190, 140, 90), rgb(120, 80, 50), rgb(40, 150, 165), rgb(255, 245, 215)

function Dock.ensure(map: Instance): Model
	local existing = map:FindFirstChild("BoatDock")
	if existing and existing:IsA("Model") then
		return existing
	end
	local m = Instance.new("Model")
	m.Name = "BoatDock"
	local at = ShopTour.ById.Sail.at
	-- the sign's face looks inland (+Z), at players coming from the square
	local base = CFrame.new(at.X, Models.groundLift(), at.Z) * CFrame.Angles(0, math.pi, 0)
	m.WorldPivot = base
	for _, sx in { -1, 1 } do
		P({ Name = "SignPost", Size = Vector3.new(0.7, 8.4, 0.7), CFrame = base * CFrame.new(sx * 3.7, 4.2, 0), Color = DARK, Material = Enum.Material.Wood, Parent = m })
		D({ Name = "PostCap", Shape = Enum.PartType.Ball, Size = Vector3.new(1.1, 1.1, 1.1), CFrame = base * CFrame.new(sx * 3.7, 8.6, 0), Color = rgb(255, 205, 80), Parent = m })
		-- life rings on the posts
		D({ Name = "LifeRing", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.4, 2, 2), CFrame = base * CFrame.new(sx * 3.7, 3.4, -0.5) * CFrame.Angles(0, math.pi / 2, 0), Color = rgb(255, 110, 90), Parent = m })
		D({ Name = "LifeRingHole", Shape = Enum.PartType.Cylinder, Size = Vector3.new(0.44, 1, 1), CFrame = base * CFrame.new(sx * 3.7, 3.4, -0.5) * CFrame.Angles(0, math.pi / 2, 0), Color = CREAM, Parent = m })
	end
	D({ Name = "SignFrame", Size = Vector3.new(8.6, 3, 0.4), CFrame = base * CFrame.new(0, 6.4, 0), Color = WOOD, Material = Enum.Material.WoodPlanks, Parent = m })
	local board = D({ Name = "SignBoard", Size = Vector3.new(8, 2.4, 0.2), CFrame = base * CFrame.new(0, 6.4, -0.3), Color = TEAL, Parent = m })
	Util.surfaceText(board, Enum.NormalId.Front, "⛵ BOAT DOCK\nSet sail here!", CREAM, 40)
	FishermanStall.prompt(m, base * CFrame.new(0, 3.4, -1.6), "Set Sail", "Boat Dock", "Sail")

	-- two boats tied up at the pier, in paints from Rivet's garage
	local kit = ServerStorage:FindFirstChild("BoatKit")
	for i, show in { { id = "Skiff", skin = "SunsetStripe", x = -14.5, z = -15 }, { id = "Speedboat", skin = "SeaGlass", x = 14.5, z = -19 } } do
		local tpl = kit and kit:FindFirstChild(show.id)
		if tpl and tpl:IsA("Model") then
			local boat = tpl:Clone()
			boat.Name = "ShowBoat" .. i
			for _, p in boat:GetDescendants() do
				if p:IsA("BasePart") then
					p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch = true, false, false, false
				end
			end
			BoatPaint.apply(boat, show.skin)
			boat:PivotTo(CFrame.new(show.x, Config.WATER_Y - 0.7, show.z) * CFrame.Angles(0, math.rad(if show.x < 0 then 6 else -6), 0))
			boat.Parent = m
			local side = if show.x < 0 then -7.6 else 7.6
			local a, b = Vector3.new(side, 3.4, show.z - 2), Vector3.new(show.x - (if show.x < 0 then -2 else 2), 1.6, show.z - 2)
			D({ Name = "Rope", Size = Vector3.new(0.18, 0.18, (b - a).Magnitude), CFrame = CFrame.lookAt((a + b) / 2, b), Color = rgb(235, 215, 170), Material = Enum.Material.Fabric, Parent = m })
		end
	end
	m.Parent = map
	return m
end

return Dock
