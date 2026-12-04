-- Sunset Lagoon landmarks on the home beach: the coral archways over the shoreline, the lantern
-- lighthouse, lantern strings, tide pools and the sea stacks on the horizon. Blender templates live
-- in ServerStorage.LandmarksKit (assets/blender/make_landmarks.py); where each one goes, its glow
-- parts and how far it sinks into the sand come from shared/LandmarkModels.luau.
-- Returns true when the kit is in the place (HubDecor then skips its old block lighthouse).
local ServerStorage = game:GetService("ServerStorage")
local LandmarkModels = require(game.ReplicatedStorage.Shared.LandmarkModels)
local Models = require(script.Parent.Models)

local HORIZON_SINK = 6 -- sea stacks stand in the water: hide their flat foot below the surface

local function light(part: BasePart, color: { number }, range: number, brightness: number)
	local l = Instance.new("PointLight")
	l.Color = Color3.fromRGB(color[1], color[2], color[3])
	l.Range = range
	l.Brightness = brightness
	l.Shadows = false
	l.Parent = part
end

return function(hub: Folder): boolean
	local kit = ServerStorage:FindFirstChild("LandmarksKit")
	if not kit then
		return false
	end
	local f = Instance.new("Folder")
	f.Name = "Landmarks"
	local lift = Models.groundLift()
	for id, def in LandmarkModels do
		local template = kit:FindFirstChild(def.model) :: Model?
		if not template then
			continue
		end
		local glow = {}
		if def.glow then
			for _, name in def.glow.parts do
				glow[name] = true
			end
		end
		for i, s in def.spots do
			local m = template:Clone()
			m.Name = id
			local y = s.y + lift - (def.sink or 0) - (if def.horizon then HORIZON_SINK else 0)
			m:PivotTo(CFrame.new(s.x, y, s.z) * CFrame.Angles(0, math.rad(-s.yaw), 0))
			for _, p in m:GetDescendants() do
				if p:IsA("BasePart") then
					p.Anchored = true
					p.CanTouch = false
					if def.horizon then
						-- far-off silhouettes: nobody reaches them, so skip collisions and shadows work
						p.CanCollide = false
						p.CanQuery = false
					end
					if glow[p.Name] and def.glow then
						local main = def.glow.main == nil or def.glow.main == p.Name
						-- the lighthouse lamp shines outward from up high; keep it soft so it doesn't bleach the tower
						light(p, def.glow.color, if main then def.glow.range else def.glow.range * 0.3, if main then 0.9 else 0.5)
					end
				end
			end
			if def.horizon then
				m.ModelStreamingMode = Enum.ModelStreamingMode.Persistent -- keep the skyline visible from anywhere
			end
			m.Parent = f
		end
	end
	f.Parent = hub
	return true
end
