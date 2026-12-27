--!strict
-- The pixel models of ReplicatedStorage.MiniModels riding on the moving things of a mini-game: thief crabs, the
-- pearl, coins, gems and treasure chests. The server only moves an invisible part (tag "MGFollow"); this draws it.
-- MiniRide.new(host) gives nil when there is no pixel model for it: the caller then uses the PropKit prop.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local PropAnim = require(script.Parent.PropAnim)

local MiniRide = {}

-- FollowProp -> model, how big next to the prop it replaces, how far up (studs at scale 1), and how it moves
type Look = { model: string, size: number, up: number, move: string }
local LOOKS: { [string]: Look } = {
	CrabThief = { model = "Thief Crab", size = 1, up = 2, move = "crab" },
	PearlOrb = { model = "Giant Pearl", size = 0.6, up = 0, move = "float" },
	Coin = { model = "Gold Coin", size = 0.8, up = 0, move = "spin" },
	Gem = { model = "Big Gem", size = 0.75, up = 0, move = "spin" },
	GiftChest = { model = "Treasure Chest", size = 0.9, up = 0, move = "chest" },
}

type Piece = { part: BasePart, rel: CFrame, hinge: CFrame }
type Rider = {
	host: BasePart,
	model: Model,
	pieces: { Piece },
	move: string,
	up: number,
	smooth: number,
	cf: CFrame,
	seed: number,
	step: number, -- how far the legs have walked
}
local riders: { Rider } = {}
local moved: { BasePart } = {}
local places: { CFrame } = {}

local function crabPose(r: Rider, name: string, t: number, holding: boolean): CFrame?
	local leg = tonumber(string.match(name, "^Leg(%d)$"))
	if leg then
		local side = if leg <= 3 then 1 else -1
		local beat = r.step + leg * math.pi * 0.7
		return CFrame.Angles(0, math.sin(beat) * 0.4, side * math.max(math.cos(beat), 0) * 0.25)
	elseif name == "ClawR" or name == "ClawL" then
		local side = if name == "ClawR" then 1 else -1
		if holding then -- it has the pearl: claws up, waving
			return CFrame.Angles(0.9 + math.sin(t * 9 + side) * 0.2, 0, side * 0.25)
		end
		return CFrame.Angles(math.sin(t * 5 + side) * 0.12, side * math.sin(t * 6) * 0.15, 0)
	end
	return nil
end

local loop: RBXScriptConnection? = nil
local function update(dt: number)
	local t = os.clock()
	table.clear(moved)
	table.clear(places)
	for i = #riders, 1, -1 do
		local r = riders[i]
		if not r.model.Parent or not r.host.Parent then
			riders[i] = riders[#riders]
			riders[#riders] = nil
			continue
		end
		local before = r.cf.Position
		r.cf = if r.smooth > 0 then r.cf:Lerp(r.host.CFrame, 1 - math.exp(-r.smooth * dt)) else r.host.CFrame
		local holding = r.host:GetAttribute("FollowClip") == "Cheer"
		local now = r.cf + Vector3.new(0, r.up, 0)
		if r.move == "spin" then
			now = (r.cf + Vector3.new(0, math.sin(t * 2.4 + r.seed) * 0.2, 0)) * CFrame.Angles(0, t * 2.6 + r.seed, 0)
		elseif r.move == "float" then
			now = (r.cf + Vector3.new(0, math.sin(t * 2) * 0.15, 0)) * CFrame.Angles(0, t * 0.8, 0)
		elseif r.move == "crab" then
			r.step += math.min((r.cf.Position - before).Magnitude, 3) * 1.5
			now = now * CFrame.new(0, math.abs(math.sin(r.step)) * 0.15, 0) * CFrame.Angles(0, 0, math.sin(r.step) * 0.06)
		elseif r.move == "chest" then -- a little hop now and then: "open me!"
			local beat = (t + r.seed) % 1.6
			if beat < 0.35 then
				local k = math.sin(beat / 0.35 * math.pi)
				now = now * CFrame.new(0, k * 0.5, 0) * CFrame.Angles(0, 0, math.sin(beat * 50) * 0.05)
			end
		end
		for _, p in r.pieces do
			local pose: CFrame? = nil
			if r.move == "crab" then
				pose = crabPose(r, p.part.Name, t, holding)
			elseif r.move == "chest" and p.part.Name == "Lid" then
				pose = CFrame.Angles(math.max(math.sin((t + r.seed) * 3.9), 0) * 0.12, 0, 0)
			end
			table.insert(moved, p.part)
			table.insert(places, if pose then now * p.hinge * pose * p.hinge:Inverse() * p.rel else now * p.rel)
		end
	end
	if #moved > 0 then
		workspace:BulkMoveTo(moved, places, Enum.BulkMoveMode.FireCFrameChanged)
	elseif loop then
		loop:Disconnect()
		loop = nil
	end
end

function MiniRide.new(host: BasePart): Model?
	local look = LOOKS[tostring(host:GetAttribute("FollowProp"))]
	local folder = ReplicatedStorage:FindFirstChild("MiniModels")
	local source = look and folder and folder:FindFirstChild(look.model)
	if not source or not source:IsA("Model") then
		return nil
	end
	local model = source:Clone()
	local k = look.size * ((host:GetAttribute("FollowScale") :: number?) or 1)
	local pivot = model:GetPivot()
	local pieces: { Piece } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide, d.CanQuery, d.CanTouch, d.CastShadow = false, false, false, false
			local rel = pivot:ToObjectSpace(d.CFrame)
			local hinge = rel * d.PivotOffset
			table.insert(pieces, {
				part = d,
				rel = CFrame.new(rel.Position * k) * rel.Rotation,
				hinge = CFrame.new(hinge.Position * k) * hinge.Rotation,
			})
		end
	end
	model:ScaleTo(k)
	model:PivotTo(host.CFrame)
	model.Parent = PropAnim.localFolder()
	table.insert(riders, {
		host = host,
		model = model,
		pieces = pieces,
		move = look.move,
		up = look.up * k,
		smooth = (host:GetAttribute("FollowSmooth") :: number?) or 0,
		cf = host.CFrame,
		seed = math.random() * 6,
		step = 0,
	})
	if not loop then
		loop = RunService.RenderStepped:Connect(update)
	end
	return model
end

return MiniRide
