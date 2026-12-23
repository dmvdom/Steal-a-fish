-- Creature boat parts move while you sail (server/CaptainService welds each piece on its own
-- "Swing" weld): tails sweep, fins and wings flap, heads bob and lures sway. Faster boat, faster
-- strokes. Every client animates every boat nearby; the server never sees it.
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local RANGE = 250
type Swing = { weld: Weld, home: CFrame, slot: string, side: number }
local rigs: { [Instance]: { list: { Swing }, root: BasePart?, phase: number } } = {}

local function add(folder: Instance)
	local list = {}
	for _, m in folder:GetChildren() do
		local joint = m:WaitForChild("Joint", 5)
		local weld = joint and joint:WaitForChild("Swing", 5) :: Weld?
		if weld then
			table.insert(list, { weld = weld, home = weld.C0, slot = m:GetAttribute("Slot") or "", side = m:GetAttribute("Side") or 0 })
		end
	end
	if folder.Parent then
		rigs[folder] = { list = list, root = folder.Parent:FindFirstChild("Root") :: BasePart?, phase = 0 }
	end
end
CollectionService:GetInstanceAddedSignal("CreatureParts"):Connect(function(f)
	task.spawn(add, f)
end)
CollectionService:GetInstanceRemovedSignal("CreatureParts"):Connect(function(f)
	rigs[f] = nil
end)
for _, f in CollectionService:GetTagged("CreatureParts") do
	task.spawn(add, f)
end

RunService.Heartbeat:Connect(function(dt)
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local eye = cam.CFrame.Position
	for _, rig in rigs do
		local root = rig.root
		if not root or not root.Parent or (root.Position - eye).Magnitude > RANGE then
			continue
		end
		local go = math.clamp(root.AssemblyLinearVelocity.Magnitude / 60, 0, 1)
		rig.phase += dt * (2 + 6 * go)
		local p = rig.phase
		for _, s in rig.list do
			local r
			if s.slot == "Tail" then
				r = CFrame.Angles(0, math.sin(p) * (0.16 + 0.16 * go), 0)
			elseif s.slot == "Fins" then
				r = CFrame.Angles(0, 0, s.side * math.sin(p * 0.8) * (0.14 + 0.2 * go))
			elseif s.slot == "Bow" then
				r = CFrame.Angles(math.sin(p * 0.5) * 0.05, -math.sin(p) * 0.05, 0)
			else
				r = CFrame.Angles(math.sin(p * 0.6) * 0.05, 0, math.cos(p * 0.45) * 0.05)
			end
			s.weld.C0 = s.home * r
		end
	end
end)

return {}
