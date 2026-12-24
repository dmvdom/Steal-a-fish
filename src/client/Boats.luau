-- Boats (boats chat, 2026-12-04): drives your sub, the GRAB button, and every boat's claw.
--   * Subs cruise underwater: the height follows the sea floor on its own (a raycast under the
--     sub and one ahead of it). Rise / dive change how high above the floor it holds:
--     Space / Q or Left Ctrl on PC, R2 / L2 on a gamepad, and the big up/down buttons on phones.
--     It never goes closer than MIN_CLEAR to the floor or above the surface cap.
--   * Steering is camera-relative, the same on every device: push the stick (or WASD / arrows)
--     the way you want to go and the boat turns that way and speeds up. The server owns the
--     speed cap (BoatService); we read it from the player's WalkSpeed attribute.
--   * GRAB (big button, E, or ButtonX on a gamepad) drops the claw on the egg under the boat;
--     the egg in reach gets a yellow outline you can see through the water.
--   * Claws: when a boat's ClawSeq attribute ticks up, every client plays the drop + lift.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ContextActionService = game:GetService("ContextActionService")

local Config = require(ReplicatedStorage.Shared.Config)
local Store = require(script.Parent.Store)
local Ui = require(script.Parent.Ui)

-- Wakes, headlight, camera feel (client/SeaFx). It is only decoration, so a boat must still sail if
-- that file ever fails to load: then every call does nothing.
local SeaFx: any
do
	local ok, mod = pcall(function()
		return require((script.Parent :: any).SeaFx)
	end)
	if ok then
		SeaFx = mod
	else
		warn("[Boats] SeaFx did not load: " .. tostring(mod))
		SeaFx = setmetatable({ sail = {} }, {
			__index = function()
				return function() end
			end,
		})
	end
end

local player = Players.LocalPlayer
local B = Config.Boats
local boatsFolder = workspace:WaitForChild("Boats")
local clamFolder = workspace:WaitForChild("Clams")

local controls: any = nil
task.spawn(function()
	-- the classic PlayerModule, when the place has one; otherwise Humanoid.MoveDirection
	-- (the engine's own controls already make it camera-relative)
	local pm = player:WaitForChild("PlayerScripts"):WaitForChild("PlayerModule", 5)
	if pm then
		local ok, mod = pcall(require, pm :: ModuleScript)
		if ok and mod then
			controls = mod:GetControls()
		end
	end
end)

---------------------------------------------------------------------------
-- GRAB button
---------------------------------------------------------------------------
local grab: () -> () -- defined with the driving code below (the buttons need it first)
local gui = Ui.new("ScreenGui", { Name = "BoatGui", ResetOnSpawn = false, IgnoreGuiInset = false, Parent = player:WaitForChild("PlayerGui") })
local grabBtn = Ui.button({
	Name = "Grab",
	AnchorPoint = Vector2.new(1, 1),
	Position = UDim2.new(1, -24, 1, -150),
	Size = UDim2.fromOffset(150, 150),
	Text = "GRAB",
	TextSize = 34,
	Visible = false,
	Parent = gui,
}, Color3.fromRGB(60, 200, 110), function()
	grab()
end)
local grabCorner = grabBtn:FindFirstChildOfClass("UICorner") :: UICorner
grabCorner.CornerRadius = UDim.new(1, 0)
local hint = Ui.label({
	AnchorPoint = Vector2.new(0.5, 0),
	Position = UDim2.new(0.5, 0, 1, 4),
	Size = UDim2.fromOffset(220, 22),
	Text = "",
	TextSize = 16,
	Parent = grabBtn,
})
-- GRAB lights up gold when the claw can really reach an egg
local grabStroke = grabBtn:FindFirstChildOfClass("UIStroke") :: UIStroke?
local STROKE_PLAIN, STROKE_READY = Ui.T.INK, Ui.T.GOLD
local grabReady = false
local function showReady(ready: boolean)
	if ready ~= grabReady then
		grabReady = ready
		if ready then
			SeaFx.sound("tick", { volume = 0.35, pitch = 1.3 })
		end
		if grabStroke and not ready then
			grabStroke.Color, grabStroke.Thickness = STROKE_PLAIN, 3
		end
	end
	if ready and grabStroke then
		local beat = 0.5 + 0.5 * math.sin(os.clock() * 7)
		grabStroke.Color, grabStroke.Thickness = STROKE_READY, 4 + beat * 2.5
	end
end
-- Rise / dive: hold the button (touch or mouse). Each one remembers the press it's tracking and
-- lets go when that press ends, even if the finger slid off the button.
local held = { up = nil :: InputObject?, down = nil :: InputObject? }
local function holdButton(name: string, text: string, color: Color3, key: string): TextButton
	local b = Ui.button({ Name = name, AnchorPoint = Vector2.new(1, 1), Text = text, Visible = false, Parent = gui }, color)
	local corner = b:FindFirstChildOfClass("UICorner") :: UICorner
	corner.CornerRadius = UDim.new(0.3, 0)
	b.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
			(held :: any)[key] = input
		end
	end)
	return b
end
local upBtn = holdButton("Rise", "▲", Color3.fromRGB(70, 170, 255), "up")
local downBtn = holdButton("Dive", "▼", Color3.fromRGB(40, 110, 200), "down")

local function onScale()
	local cam = workspace.CurrentCamera
	local small = cam and cam.ViewportSize.Y < 500
	local g, gx, gy = if small then 110 else 150, if small then 18 else 24, if small then 120 else 150
	-- on short screens the pair fits inside GRAB's height, so it never runs off the top
	local s = if small then math.floor((g - 8) / 2) else 80
	grabBtn.Size = UDim2.fromOffset(g, g)
	grabBtn.Position = UDim2.new(1, -gx, 1, -gy)
	-- the up/down pair stands just left of GRAB: up on top, down below
	upBtn.Size = UDim2.fromOffset(s, s)
	downBtn.Size = UDim2.fromOffset(s, s)
	upBtn.Position = UDim2.new(1, -(gx + g + 12), 1, -(gy + s + 8))
	downBtn.Position = UDim2.new(1, -(gx + g + 12), 1, -gy)
end
onScale()
if workspace.CurrentCamera then
	workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(onScale)
end

ContextActionService:BindAction("BoatGrab", function(_, state)
	if state == Enum.UserInputState.Begin and player:GetAttribute("Boating") then
		grab()
		return Enum.ContextActionResult.Sink
	end
	return Enum.ContextActionResult.Pass
end, false, Enum.KeyCode.E, Enum.KeyCode.ButtonX)

-- keyboard / gamepad rise and dive (Space would be jump, which is off while you're in a sub)
local keys = { up = 0, down = 0 }
local function holdKey(which: string)
	return function(_, state)
		if not player:GetAttribute("Boating") then
			(keys :: any)[which] = 0
			return Enum.ContextActionResult.Pass
		end
		(keys :: any)[which] = if state == Enum.UserInputState.Begin then 1 else 0
		return Enum.ContextActionResult.Sink
	end
end
ContextActionService:BindActionAtPriority("BoatRise", holdKey("up"), false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.Space, Enum.KeyCode.ButtonR2)
ContextActionService:BindActionAtPriority("BoatDive", holdKey("down"), false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.Q, Enum.KeyCode.LeftControl, Enum.KeyCode.ButtonL2)

local eggOutline = Instance.new("Highlight")
eggOutline.Name = "GrabTarget"
eggOutline.FillTransparency = 0.8
eggOutline.FillColor = Color3.fromRGB(255, 230, 90)
eggOutline.OutlineColor = Color3.fromRGB(255, 230, 90)
eggOutline.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
eggOutline.Enabled = false
eggOutline.Parent = gui

---------------------------------------------------------------------------
-- Driving
---------------------------------------------------------------------------
local yaw: number? = nil
local speed = 0
local lean = 0
local driving: Model? = nil
local clawUntil = 0 -- while our claw is down the boat creeps, so it doesn't sail off the egg
local clearance = B.CRUISE -- how high above the floor the sub holds (rise / dive change it)

function grab()
	if player:GetAttribute("Boating") then
		clawUntil = os.clock() + B.CLAW_TIME * 0.6
		Store.request("Grab")
	end
end

local function myBoat(): Model?
	for _, m in boatsFolder:GetChildren() do
		if m:GetAttribute("Owner") == player.UserId then
			return m :: Model
		end
	end
	return nil
end

local function setJump(humanoid: Humanoid, on: boolean)
	humanoid:SetStateEnabled(Enum.HumanoidStateType.Jumping, on)
end

-- The egg under the sub (flat distance), and whether it's within the claw's reach up/down.
local function nearestEgg(pos: Vector3): (Model?, boolean)
	-- Claw Reach perk: the server sets PerkClaw (Shared/FishPerks); it also checks the grab
	local best, bestD, reach = nil, B.GRAB_RADIUS * (1 + (Players.LocalPlayer:GetAttribute("PerkClaw") or 0) + (Players.LocalPlayer:GetAttribute("PartsClaw") or 0)), false
	for _, m in clamFolder:GetChildren() do
		if m:IsA("Model") and m.PrimaryPart then
			local p = m:GetPivot().Position
			if p.Z < Config.safeZAt(p.Z) then
				local d = Vector3.new(p.X - pos.X, 0, p.Z - pos.Z).Magnitude
				if d <= bestD then
					best, bestD, reach = m :: Model, d, math.abs(p.Y - pos.Y) <= B.GRAB_HEIGHT
				end
			end
		end
	end
	return best, reach
end

-- Sea floor height under a point (only solid, collidable parts count).
local floorParams = RaycastParams.new()
floorParams.FilterType = Enum.RaycastFilterType.Exclude
floorParams.RespectCanCollide = true
local function floorAt(x: number, z: number, fromY: number): number?
	local ignore: { Instance } = { boatsFolder, clamFolder }
	for _, p in Players:GetPlayers() do
		if p.Character then
			table.insert(ignore, p.Character)
		end
	end
	floorParams.FilterDescendantsInstances = ignore
	local hit = workspace:Raycast(Vector3.new(x, fromY, z), Vector3.new(0, -250, 0), floorParams)
	return hit and hit.Position.Y
end

local wasBoating = false
RunService.RenderStepped:Connect(function(dt)
	dt = math.min(dt, 0.1)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local boat = player:GetAttribute("Boating") and myBoat() or nil
	local root = boat and boat.PrimaryPart
	local seat = boat and boat:FindFirstChild("Seat")
	local boating = humanoid ~= nil and root ~= nil and seat ~= nil and humanoid.SeatPart == seat
	if boating ~= wasBoating and humanoid then
		setJump(humanoid, not boating)
		wasBoating = boating
	end
	grabBtn.Visible = boating
	upBtn.Visible = boating
	downBtn.Visible = boating
	for key, input in held do
		if input and (input.UserInputState == Enum.UserInputState.End or input.UserInputState == Enum.UserInputState.Cancel) then
			(held :: any)[key] = nil
		end
	end
	if not boating or not root or not humanoid then
		driving = nil
		yaw = nil
		speed = 0
		eggOutline.Enabled = false
		showReady(false)
		local sail = SeaFx.sail
		sail.boat, sail.root, sail.speed, sail.turn = nil, nil, 0, 0
		return
	end
	if driving ~= boat then
		driving = boat
		local look = root.CFrame.LookVector
		yaw = math.atan2(-look.X, -look.Z)
		speed = 0
		clearance = B.CRUISE
	end
	local lv = root:FindFirstChild("Drive") :: LinearVelocity?
	local ao = root:FindFirstChild("Steer") :: AlignOrientation?
	if not lv or not ao then
		return
	end

	-- where the player is steering, relative to the camera
	local move = if controls then controls:GetMoveVector() else Vector3.zero
	local cam = workspace.CurrentCamera
	local camLook = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z)
	if camLook.Magnitude < 0.01 then
		camLook = root.CFrame.LookVector
	end
	camLook = camLook.Unit
	local camRight = Vector3.new(-camLook.Z, 0, camLook.X)
	local want = camLook * -move.Z + camRight * move.X
	if not controls then
		local md = humanoid.MoveDirection
		want = Vector3.new(md.X, 0, md.Z)
	end
	local mag = math.min(1, want.Magnitude)
	local cap = ((player:GetAttribute("WalkSpeed") or 16) :: number) * ((player:GetAttribute("BoatMult") or 1) :: number) -- x Swimming Gear (Old Barnacle's shop)
		* (1 + ((player:GetAttribute("PartsSpeed") or 0) :: number)) -- creature boat parts (CaptainKit)
	local diveSpeed = B.DIVE_SPEED * (1 + ((player:GetAttribute("PartsDive") or 0) :: number))
	local cur = yaw :: number
	local targetSpeed = 0
	local turn = 0
	if mag > 0.1 then
		local wantYaw = math.atan2(-want.X, -want.Z)
		local diff = (wantYaw - cur + math.pi) % (2 * math.pi) - math.pi
		turn = math.clamp(diff, -B.TURN_RATE * dt, B.TURN_RATE * dt)
		cur += turn
		-- slow down for sharp turns so the boat swings round instead of drifting wide
		targetSpeed = cap * mag * math.clamp(math.cos(diff), 0.25, 1)
	end
	yaw = cur
	if os.clock() < clawUntil then
		targetSpeed = math.min(targetSpeed, 4)
	end
	-- brake harder than you speed up, so letting go stops you over the egg
	local rate = if targetSpeed < speed then B.ACCEL * 3 else B.ACCEL
	speed += (targetSpeed - speed) * math.min(1, rate * dt)
	local heading = CFrame.Angles(0, cur, 0)
	local vel = heading.LookVector * speed

	-- stay in the ocean: inside the map's sides and not past the far end of this world
	local pos = root.Position
	local world = Config.Worlds[Config.worldAtZ(pos.Z)]
	local half = Config.MAP_HALF_WIDTH + 5
	if (pos.X > half and vel.X > 0) or (pos.X < -half and vel.X < 0) then
		vel = Vector3.new(0, 0, vel.Z)
	end
	if pos.Z < world.zBottom + 6 and vel.Z < 0 then
		vel = Vector3.new(vel.X, 0, 0)
	end
	-- cruise above the sea floor: look under the sub and a little ahead, take the higher one
	-- (rays start under a cave's roof, so the roof never counts as the floor)
	local ahead = pos + heading.LookVector * math.clamp(speed * 0.5, 4, 16)
	local surfaceY = math.min(Config.subTopAt(pos.Z), Config.subTopAt(ahead.Z)) -- the surface, or a cave roof
	local top = surfaceY + B.SURFACE_GAP + 2
	local from = math.min(pos.Y + 3, top)
	local f1 = floorAt(pos.X, pos.Z, from) or floorAt(pos.X, pos.Z, top) -- below the floor? look from the top
	local f2 = floorAt(ahead.X, ahead.Z, from)
	local floorY = if f1 and f2 then math.max(f1, f2) else (f1 or f2)
	-- rise / dive: move the height we hold above the floor, between MIN_CLEAR and the surface cap
	local vert = math.clamp(keys.up + (if held.up then 1 else 0), 0, 1) - math.clamp(keys.down + (if held.down then 1 else 0), 0, 1)
	local targetY
	if floorY then
		-- shallow water only squeezes the height for now; the wanted height is kept unless you press a key
		local room = math.max(B.MIN_CLEAR, surfaceY - floorY)
		local now = math.min(clearance, room)
		if vert ~= 0 then
			clearance = math.clamp(now + vert * diveSpeed * dt, B.MIN_CLEAR, room)
			now = clearance
			if vert > 0 and clearance >= room then
				clearance = math.huge -- risen to the top: stay just under the surface until you dive
			end
		end
		targetY = floorY + now
	else
		targetY = pos.Y + vert * B.DIVE_SPEED * 0.25
	end
	targetY = math.min(targetY, surfaceY)
	local vy = math.clamp((targetY - pos.Y) * 4, -30, 30)
	lv.VectorVelocity = Vector3.new(vel.X, vy, vel.Z)

	-- lean into turns, tip the nose up/down with the climb, gentle bob
	lean += ((turn / math.max(dt, 1e-3)) * -0.08 - lean) * math.min(1, dt * 6)
	local t = os.clock()
	local pitch = math.clamp(vy / 45, -0.3, 0.3) + math.sin(t * 1.7) * 0.015
	local roll = math.clamp(lean, -0.25, 0.25) + math.sin(t * 1.3) * 0.02
	ao.CFrame = heading * CFrame.Angles(pitch, 0, roll)

	-- what the boat really does (not what was asked for) drives the wake and the camera feel
	local real = root.AssemblyLinearVelocity
	local sail = SeaFx.sail
	sail.boat, sail.root, sail.cap = boat, root, cap
	sail.speed = math.min(Vector3.new(real.X, 0, real.Z).Magnitude, speed + 6)
	sail.turn = turn / math.max(dt, 1e-3)

	-- the egg the claw would get
	local egg, reach = nil, false
	if not player:GetAttribute("Carrying") then
		egg, reach = nearestEgg(pos)
	end
	eggOutline.Adornee = egg
	eggOutline.Enabled = egg ~= nil
	eggOutline.OutlineColor = if reach then Color3.fromRGB(255, 230, 90) else Color3.fromRGB(150, 200, 255)
	grabBtn.BackgroundTransparency = if egg and reach then 0 else 0.45
	showReady(egg ~= nil and reach)
	hint.Text = if player:GetAttribute("Carrying") then "Sail it home!" elseif egg and reach then "" elseif egg then "Dive closer!" else "Sail over an egg"
end)

player.CharacterAdded:Connect(function()
	wasBoating = false
end)

---------------------------------------------------------------------------
-- Claw animation (every boat, every client)
---------------------------------------------------------------------------
local playing: { [Model]: boolean } = {}

local function setVisible(m: Instance, on: boolean)
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.LocalTransparencyModifier = if on then 0 else 1
		end
	end
end

-- The stolen egg rides up in the claw. The server has already put it over the driver's head, so that
-- one is hidden on this screen until the claw is back up. (Transparency, because the camera scripts
-- keep resetting LocalTransparencyModifier on everything inside a character.)
type Haul = { copy: Model, carried: Model, drop: number, hidden: { { part: BasePart, was: number } } }

local function pickUp(owner: any): Haul?
	local driver = if type(owner) == "number" then Players:GetPlayerByUserId(owner) else nil
	local character = driver and driver.Character
	local carried = character and character:FindFirstChild("CarriedClam")
	if not carried or not carried:IsA("Model") or not carried.PrimaryPart then
		return nil
	end
	local copy = carried:Clone()
	copy.Name = "ClawEgg"
	for _, d in copy:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
		elseif d:IsA("WeldConstraint") or d:IsA("JointInstance") then
			d:Destroy()
		end
	end
	local hidden = {}
	for _, d in carried:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(hidden, { part = d, was = d.Transparency })
			d.Transparency = 1
		end
	end
	copy.Parent = workspace
	return { copy = copy, carried = carried, drop = copy:GetExtentsSize().Y * 0.7, hidden = hidden }
end

local function letGo(haul: Haul)
	haul.copy:Destroy()
	for _, h in haul.hidden do
		if h.part.Parent then
			h.part.Transparency = h.was
		end
	end
end

local WINDUP = 0.12 -- share of the time the claw hangs and shivers before it drops
local GRIP = 0.56 -- it holds on the egg from 0.5 (when the server grabs) until here

local function playClaw(boat: Model)
	if playing[boat] then
		return
	end
	local head = boat:FindFirstChild("ClawHead") :: Model?
	local crane = boat:FindFirstChild("ClawCrane")
	local tip = crane and crane:FindFirstChild("Tip", true) :: Attachment?
	local target = boat:GetAttribute("ClawTarget")
	if not head or not tip or typeof(target) ~= "Vector3" then
		return
	end
	playing[boat] = true
	local mine = boat:GetAttribute("Owner") == player.UserId
	local copy = head:Clone()
	for _, p in copy:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			for _, w in p:GetChildren() do
				if w:IsA("WeldConstraint") or w:IsA("JointInstance") then
					w:Destroy()
				end
			end
		end
	end
	copy.Parent = workspace
	setVisible(head, false)
	local rope = Instance.new("Part")
	rope.Name = "ClawRope"
	rope.Anchored = true
	rope.CanCollide = false
	rope.CanQuery = false
	rope.CanTouch = false
	rope.Color = Color3.fromRGB(226, 200, 146)
	rope.Material = Enum.Material.Fabric
	rope.Size = Vector3.new(0.15, 0.15, 1)
	rope.Parent = workspace
	local _, size = copy:GetBoundingBox()
	local hang = size.Y
	local start = os.clock()
	local dropped, landed, empty = false, false, false
	local haul: Haul? = nil
	local facing0 = math.random() * math.pi * 2
	local conn: RBXScriptConnection
	conn = RunService.RenderStepped:Connect(function()
		local a = (os.clock() - start) / B.CLAW_TIME
		if a >= 1 or not boat.Parent or not tip.Parent then
			conn:Disconnect()
			copy:Destroy()
			rope:Destroy()
			if haul then
				letGo(haul)
			end
			if head.Parent then
				setVisible(head, true)
			end
			playing[boat] = nil
			return
		end
		local top = tip.WorldPosition
		local bottom = Vector3.new(target.X, target.Y + hang * 0.75, target.Z)
		-- wind up, drop faster and faster, slam, hold on, then haul it up
		local k, shiver = 0, 0
		if a < WINDUP then
			shiver = 0.07
		elseif a < 0.5 then
			local u = (a - WINDUP) / (0.5 - WINDUP)
			k = u * u * (1.4 - 0.4 * u)
			if not dropped then
				dropped = true
				SeaFx.sound("whoosh", { at = if mine then nil else top, volume = 0.5, pitch = 1.15 })
			end
		elseif a < GRIP then
			k = 1
			shiver = 0.12
		else
			local u = (a - GRIP) / (1 - GRIP)
			k = 1 - u * u * (3 - 2 * u)
		end
		if a >= 0.5 and not landed then
			landed = true
			SeaFx.puff(target, nil, 14, 9)
			SeaFx.sound("thud", { at = if mine then nil else target, volume = 0.55, pitchVary = 0.08 })
		end
		if landed and not haul and not empty and a < 0.9 then
			haul = pickUp(boat:GetAttribute("Owner")) -- nil for as long as nothing was caught
		elseif haul and not haul.carried.Parent then
			letGo(haul) -- dropped again already
			haul = nil
			empty = true
		end
		local hookPos = top:Lerp(bottom, k) - Vector3.new(0, 0.35, 0)
		if shiver > 0 then
			hookPos += Vector3.new((math.random() - 0.5) * shiver, 0, (math.random() - 0.5) * shiver)
		end
		-- turns while it drops, then stops dead with the egg in it
		local facing = facing0 + math.min(a, 0.5) * 3
		copy:PivotTo(CFrame.new(hookPos - Vector3.new(0, hang, 0)) * CFrame.Angles(0, facing, 0))
		if haul then
			haul.copy:PivotTo(CFrame.new(hookPos - Vector3.new(0, hang * 0.7 + haul.drop, 0)) * CFrame.Angles(0, facing, 0))
		end
		local len = (top - hookPos).Magnitude
		rope.Size = Vector3.new(0.15, 0.15, math.max(0.1, len))
		rope.CFrame = CFrame.lookAt((top + hookPos) / 2, hookPos)
	end)
end

local seen: { [Model]: number } = {}
local function watch(boat: Instance)
	if not boat:IsA("Model") then
		return
	end
	seen[boat] = boat:GetAttribute("ClawSeq") or 0
	boat:GetAttributeChangedSignal("ClawSeq"):Connect(function()
		local n = boat:GetAttribute("ClawSeq") or 0
		if n > (seen[boat] or 0) then
			seen[boat] = n
			playClaw(boat)
		end
	end)
end
boatsFolder.ChildAdded:Connect(watch)
boatsFolder.ChildRemoved:Connect(function(b)
	seen[b :: Model] = nil
	playing[b :: Model] = nil
end)
for _, b in boatsFolder:GetChildren() do
	watch(b)
end

return {}
