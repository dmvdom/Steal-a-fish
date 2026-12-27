-- Creature boat parts move while you sail (server/CaptainService welds each piece on its own
-- "Swing" weld): tails sweep, fins and wings flap, heads bob and lures sway. Faster boat, faster
-- strokes. Every client animates every boat nearby; the server never sees it.
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local RANGE = 250
local MAST_FADE = 0.7
local player = game:GetService("Players").LocalPlayer
type Swing = { weld: Weld, home: CFrame, slot: string, side: number }
type Rig = { list: { Swing }, seen: { [Instance]: boolean }, root: BasePart?, phase: number }
local rigs: { [Instance]: Rig } = {}

-- Far boats stream in bit by bit, so a rig keeps looking for pieces it hasn't met yet.
local function fill(folder: Instance, rig: Rig)
	if not rig.root or not rig.root.Parent then
		rig.root = folder.Parent and folder.Parent:FindFirstChild("Root") :: BasePart?
	end
	for _, m in folder:GetChildren() do
		local joint = m:FindFirstChild("Joint")
		local weld = joint and joint:FindFirstChild("Swing") :: Weld?
		if weld and not rig.seen[weld] then
			rig.seen[weld] = true
			table.insert(rig.list, { weld = weld, home = weld.C0, slot = m:GetAttribute("Slot") or "", side = m:GetAttribute("Side") or 0 })
		end
	end
	-- your own mast stands between you and the camera: see-through for you, solid for everybody else
	if folder.Parent and folder.Parent:GetAttribute("Owner") == player.UserId then
		for _, m in folder:GetChildren() do
			if m:GetAttribute("Slot") == "Mast" then
				for _, p in m:GetDescendants() do
					if p:IsA("BasePart") then
						p.LocalTransparencyModifier = MAST_FADE
					end
				end
			end
		end
	end
	for i = #rig.list, 1, -1 do -- pieces that streamed out again
		local weld = rig.list[i].weld
		if not weld:IsDescendantOf(workspace) then
			weld.C0 = rig.list[i].home -- so it starts straight if it comes back
			rig.seen[weld] = nil
			table.remove(rig.list, i)
		end
	end
end
local function add(folder: Instance)
	if not rigs[folder] then
		rigs[folder] = { list = {}, seen = {}, root = nil, phase = 0 }
	end
end
CollectionService:GetInstanceAddedSignal("CreatureParts"):Connect(add)
CollectionService:GetInstanceRemovedSignal("CreatureParts"):Connect(function(f)
	rigs[f] = nil
end)
for _, f in CollectionService:GetTagged("CreatureParts") do
	add(f)
end
task.spawn(function()
	while true do
		for folder, rig in rigs do
			fill(folder, rig)
		end
		task.wait(0.5)
	end
end)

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
