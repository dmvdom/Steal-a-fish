-- The VIP Cabana's door (Map/VipCabana): the prompt on the gate sells the VIP pass, and anyone inside
-- without it is put back on the carpet. The gate itself is opened per player by client/ShowPieces, so
-- this check is the one that counts.
local Players = game:GetService("Players")

local DataService = require(script.Parent.DataService)
local Net = require(script.Parent.Net)
local StoreService = require(script.Parent.StoreService)
local VipCabana = require(script.Parent.Map.VipCabana)

local map = workspace:WaitForChild("Map", 60)
local cabana = map and map:WaitForChild("VipCabana", 60)
if not cabana then
	return
end

local prompt = cabana:FindFirstChild("VipPrompt", true)
if prompt and prompt:IsA("ProximityPrompt") then
	prompt.Triggered:Connect(function(player)
		StoreService.prompt(player, "pass", "VIP")
	end)
end

local size = VipCabana.SIZE
local centre = VipCabana.at(0, 0, 0)
local carpet = VipCabana.at(0, 3.5, size.Z / 2 + 7) * CFrame.Angles(0, math.pi, 0) -- facing the cabana's front
carpet = CFrame.lookAt(carpet.Position, Vector3.new(centre.X, carpet.Y, centre.Z))

while true do
	task.wait(0.4)
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local profile = DataService.get(player)
		if character and root and profile and not Net.hasPass(profile, "VIP") then
			local p = centre:PointToObjectSpace(root.Position)
			-- the front line is a little inside the gate, so leaning on it is fine
			if math.abs(p.X) < size.X / 2 - 0.8 and p.Y > 0 and p.Y < size.Y and p.Z > -size.Z / 2 + 2 and p.Z < size.Z / 2 - 0.8 then
				local humanoid = character:FindFirstChildOfClass("Humanoid")
				if humanoid and humanoid.SeatPart then
					humanoid.Sit = false
					task.wait(0.1)
				end
				character:PivotTo(carpet)
				Net.notify(player, "The VIP Cabana is for VIP pass owners", Color3.fromRGB(255, 220, 140))
			end
		end
	end
end
