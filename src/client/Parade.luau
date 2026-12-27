-- Giant Parade (a developer product, server: StoreService): giant fish swim across the sky over the
-- bases with the buyer's name above the leader. Each client swims its own fish; nothing is kept.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local FishBuilder = require(Shared.FishBuilder)
local Look = require(Shared.Look)
local Animator = require(script.Parent.Animator)
local Ui = require(script.Parent.Ui)

local Parade = {}

local FROM_X, TO_X = -420, 420
local PATH_Y, PATH_Z = 62, 112
local GAP = 62 -- studs between two fish
local SPEED = 52 -- studs a second
local FAR = 1100 -- nobody this far from the beach can see it
local CAST = {
	{ "Whale Shark", 58 },
	{ "Orca", 36 },
	{ "Manta Ray", 40 },
	{ "Megalodon", 62 },
	{ "Kraken", 52 },
}

local function makeFish(name: string, long: number): (Model?, any)
	local model = FishBuilder.build(name, "Normal")
	local root = model.PrimaryPart
	if not root then
		model:Destroy()
		return nil, nil
	end
	local size = FishBuilder.extents(model)
	model:ScaleTo(model:GetScale() * long / math.max(size.X, size.Y, size.Z, 0.1))
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
		end
	end
	return model, Animator.poser(model)
end

local busy = false
function Parade.play(name: string)
	local cam = workspace.CurrentCamera
	if busy or not cam or (cam.CFrame.Position - Vector3.new(0, PATH_Y, PATH_Z)).Magnitude > FAR then
		return
	end
	busy = true
	local folder = Instance.new("Folder")
	folder.Name = "Parade"
	folder.Parent = workspace
	local swimmers = {}
	for i, c in CAST do
		if (Look.isLowEnd() and i > 3) or not Config.FishByName[c[1]] then
			continue
		end
		local ok, model, poser = pcall(makeFish, c[1], c[2])
		if ok and model then
			table.insert(swimmers, { model = model, poser = poser, lag = #swimmers * GAP, side = if #swimmers % 2 == 0 then 0 else 16 })
		end
		task.wait() -- one fish a frame, so nothing freezes
	end
	local leader = swimmers[1]
	if not leader then
		folder:Destroy()
		busy = false
		return
	end
	local bb = Instance.new("BillboardGui")
	bb.Name = "ParadeName"
	bb.Size = UDim2.fromScale(70, 12)
	bb.StudsOffsetWorldSpace = Vector3.new(0, 24, 0)
	bb.LightInfluence = 0
	bb.MaxDistance = 900
	bb.Parent = leader.model.PrimaryPart -- it comes and goes with the leader
	Ui.label({ Size = UDim2.fromScale(1, 1), Text = name .. "'s Giant Parade", TextColor3 = Ui.T.GOLD, StrokeThickness = 3, Parent = bb })

	local t = 0
	local total = (TO_X - FROM_X + #swimmers * GAP) / SPEED
	local link: RBXScriptConnection
	link = RunService.PreRender:Connect(function(dt)
		t += dt
		if t > total then
			link:Disconnect()
			folder:Destroy()
			for _, s in swimmers do
				s.model:Destroy()
			end
			busy = false
			return
		end
		for _, s in swimmers do
			local x = FROM_X + t * SPEED - s.lag
			local on = x > FROM_X and x < TO_X
			if on ~= (s.model.Parent ~= nil) then
				s.model.Parent = if on then folder else nil
			end
			if on then
				local function at(px: number): Vector3
					return Vector3.new(px, PATH_Y + math.sin(px / 55) * 9, PATH_Z + s.side + math.sin(px / 90) * 14)
				end
				s.poser:step(dt, CFrame.lookAt(at(x), at(x + 4)))
			end
		end
	end)
end

return Parade
