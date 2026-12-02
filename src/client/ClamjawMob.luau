-- Draws Captain Clamjaw's Blender box-mob over the server's greybox body (Games/Boss.luau).
-- The server still moves the greybox Core and decides every warning and hit; this only hides the
-- greybox parts on this client and poses the box-mob on the Core, playing the clip the server
-- names in the model's attributes:
--   Anim = loop (Idle, Walk, Stuck, Spin, Dizzy, or Defeat to hold), Once + OnceSeq = one-shot
--   (Slam, Cannon, Summon, Crack, Hurt), ClawAt = where the big claw lands (the crab lunges
--   there during Slam/Stuck), Phase = 2 shows the cracked shell.
-- If the box-mob template isn't in the place (ReplicatedStorage.MobModels.Clamjaw), the
-- greybox stays as it is.
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local BoxMob = require(script.Parent.BoxMob)

local CLAW_TIP = Vector3.new(7.0, 0, -10.0) -- where the big claw's tip is in the Stuck pose (model space, scale 1; measured in Studio)

local active: { [Model]: () -> () } = {}

local function attach(body: Instance)
	if not body:IsA("Model") or active[body] then
		return
	end
	local species = body:GetAttribute("BoxMob")
	if type(species) ~= "string" or not BoxMob.has(species) then
		return
	end
	local core = body.PrimaryPart or body:FindFirstChild("Core")
	if not core then
		return
	end
	local scale = tonumber(body:GetAttribute("MobScale")) or 1
	local clawTip = CLAW_TIP * scale
	local ok, model, mob = pcall(BoxMob.build, species, scale)
	if not ok then
		warn("[ClamjawMob]", model)
		return
	end
	model.Parent = workspace
	local cracks = model:FindFirstChild("Cracks") :: BasePart?

	-- hide the greybox here (the server keeps it for clients without the template)
	local function hide(d: Instance)
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = 1
		end
	end
	for _, d in body:GetDescendants() do
		hide(d)
	end
	local conns = { body.DescendantAdded:Connect(hide) }

	local lastSeq = body:GetAttribute("OnceSeq")
	local lastAnim = nil
	local shift = 0 -- 0..1: how far the crab has lunged toward ClawAt

	local function update(dt: number)
		if not body.Parent or not core.Parent then
			return
		end
		local loop = body:GetAttribute("Anim") or "Idle"
		if loop ~= lastAnim then
			lastAnim = loop
			mob:play(loop)
		end
		local seq = body:GetAttribute("OnceSeq")
		if seq ~= lastSeq then
			lastSeq = seq
			local name = body:GetAttribute("Once")
			if type(name) == "string" and loop ~= "Defeat" then
				mob:playOnce(name, loop)
			end
		end
		if cracks then
			cracks.LocalTransparencyModifier = if body:GetAttribute("Phase") == 2 then 0 else 1
		end
		-- lunge so the claw lands on ClawAt during the slam and while it's stuck
		local base = (core :: BasePart).CFrame
		local clawAt = body:GetAttribute("ClawAt")
		local cur = mob:current()
		local want = if typeof(clawAt) == "Vector3" and (cur == "Stuck" or cur == "Slam") then 1 else 0
		shift += (want - shift) * math.min(1, dt * 6)
		if shift > 0.001 and typeof(clawAt) == "Vector3" then
			local tip = base:PointToWorldSpace(clawTip)
			local off = Vector3.new(clawAt.X - tip.X, 0, clawAt.Z - tip.Z)
			base += off * shift
		end
		mob:step(dt, base)
	end

	local stepConn = RunService.RenderStepped:Connect(update)
	table.insert(conns, stepConn)
	active[body] = function()
		for _, c in conns do
			c:Disconnect()
		end
		model:Destroy()
		active[body] = nil
	end
end

local function detach(body: Instance)
	local stop = active[body :: Model]
	if stop then
		stop()
	end
end

CollectionService:GetInstanceAddedSignal("BossBody"):Connect(attach)
CollectionService:GetInstanceRemovedSignal("BossBody"):Connect(detach)
for _, b in CollectionService:GetTagged("BossBody") do
	task.spawn(attach, b)
end

return {}
