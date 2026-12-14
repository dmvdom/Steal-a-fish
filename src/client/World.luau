-- Client world effects: underwater look, biome titles, biome gates, treadmill steps,
-- guide arrows, chase reactions, tank fish animation, rainbow fish, own-plot prompts.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
local TweenService = game:GetService("TweenService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Config = require(Shared.Config)
local Look = require(Shared.Look)
local Format = require(Shared.Format)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)

local player = Players.LocalPlayer
local map = workspace:WaitForChild("Map")
local plots = map:WaitForChild("Plots")
local biomes = map:WaitForChild("Biomes")

local World = {}
local smoothSharks: () -> ()
local animateBelt: (number) -> ()

local function hrp(): BasePart?
	local c = player.Character
	return c and c:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function myPlot(): Model?
	local idx = player:GetAttribute("PlotIndex")
	return idx and plots:FindFirstChild("Plot" .. idx) :: Model?
end

---------------------------------------------------------------------------
-- Underwater look + biome titles
---------------------------------------------------------------------------
local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere") or Ui.new("Atmosphere", { Parent = Lighting })
local cc = Ui.new("ColorCorrectionEffect", { Name = "Underwater", Parent = Lighting })
local SURFACE = Look.SURFACE -- the Sunset Lagoon haze (the server sets the same values)
-- phones / low graphics: no bloom, sun rays or shadows (colours stay the same)
Look.lowGraphics(Look.isLowEnd())
pcall(function()
	UserSettings():GetService("UserGameSettings"):GetPropertyChangedSignal("SavedQualityLevel"):Connect(function()
		Look.lowGraphics(Look.isLowEnd())
	end)
end)
-- how many areas the home ocean has (for the shallow-to-deep sunset gradient)
local homeAreas = 0
for _, b in Config.Biomes do
	if b.world == 1 and not b.cave then
		homeAreas = math.max(homeAreas, b.indexInWorld or 0)
	end
end
local currentZone: any = -1

local bubblePart = Ui.new("Part", { Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, Transparency = 1, Size = Vector3.new(30, 1, 30), Parent = workspace })
local bubbles = Ui.new("ParticleEmitter", {
	Color = ColorSequence.new(Color3.fromRGB(220, 245, 255)),
	Transparency = NumberSequence.new(0.4),
	Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(1, 0.35) }),
	Lifetime = NumberRange.new(3, 5),
	Speed = NumberRange.new(2, 5),
	EmissionDirection = Enum.NormalId.Top,
	SpreadAngle = Vector2.new(10, 10),
	Rate = 0,
	LightEmission = 0.5,
	Parent = bubblePart,
})
-- tiny specks of plankton drifting slowly around the camera while it's underwater
local planktonPart = Ui.new("Part", { Anchored = true, CanCollide = false, CanQuery = false, CanTouch = false, Transparency = 1, Size = Vector3.new(44, 22, 44), Parent = workspace })
local plankton = Ui.new("ParticleEmitter", {
	Color = ColorSequence.new(Color3.fromRGB(235, 255, 245)),
	Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.2, 0.55), NumberSequenceKeypoint.new(0.8, 0.55), NumberSequenceKeypoint.new(1, 1) }),
	Size = NumberSequence.new(0.08, 0.12),
	Lifetime = NumberRange.new(5, 8),
	Speed = NumberRange.new(0.3, 0.9),
	SpreadAngle = Vector2.new(180, 180),
	Acceleration = Vector3.new(0, 0.15, 0),
	Rate = 0,
	LightEmission = 0.6,
	Shape = Enum.ParticleEmitterShape.Box,
	ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume,
	Parent = planktonPart,
})

local function playSound(id: string, volume: number)
	local s = Instance.new("Sound")
	s.SoundId = id
	s.Volume = volume
	s.Parent = workspace.CurrentCamera
	s:Play()
	game:GetService("Debris"):AddItem(s, 4)
end
World.playSound = playSound

local BASE_AMBIENT = Lighting.Ambient
local BASE_OUTDOOR = Lighting.OutdoorAmbient

-- underwater tint follows the camera
local function setTint(zone: any) -- area number, or nil above water
	if zone == currentZone then
		return
	end
	currentZone = zone
	local info = TweenInfo.new(0.8)
	if zone == nil then
		TweenService:Create(atmosphere, info, SURFACE):Play()
		TweenService:Create(cc, info, { TintColor = Color3.new(1, 1, 1), Saturation = 0.1, Contrast = 0, Brightness = 0 }):Play()
		bubbles.Rate = 0
		plankton.Rate = 0
	else
		local b = Config.Biomes[zone]
		-- fog thickens with depth inside each world (not with the global area number)
		local depthIndex = b.indexInWorld or zone
		local density = if b.cave then 0.3 elseif b.world > 1 then 0.26 + depthIndex * 0.04 else 0.25 + depthIndex * 0.015
		-- Sunset Lagoon: the home ocean runs warm turquoise (shallows) to deep purple-blue (deepest area)
		local water = b.water
		if b.world == 1 and not b.cave and homeAreas > 1 then
			water = Look.water(b.water, (depthIndex - 1) / (homeAreas - 1))
		end
		TweenService:Create(atmosphere, info, { Density = density, Offset = 0, Glare = 0, Color = water, Decay = water:Lerp(Color3.new(0, 0, 0), 0.35), Haze = 1.2 }):Play()
		-- a clear sea-coloured cast so the sea floor never reads as dry sand (eggs keep their outlines)
		TweenService:Create(cc, info, { TintColor = Color3.new(1, 1, 1):Lerp(water, 0.48), Saturation = 0.14, Contrast = 0.1, Brightness = if b.cave then 0.05 else 0.02 + 0.03 * math.max(0, depthIndex - 4) }):Play()
		bubbles.Rate = 25
		plankton.Rate = 60
	end
	-- caves block the sun: lift the ambient light while you're inside one. Underwater the warm
	-- golden-hour light turns cool (turquoise, then purple deeper) so the sea floor never looks like dry sand.
	local inCave = type(zone) == "number" and Config.Biomes[zone].cave == true
	local grade = Lighting:FindFirstChild("SunsetGrade")
	if type(zone) == "number" and not inCave then
		local b = Config.Biomes[zone]
		-- stops at 0.6 of the deep look so guardians in the deepest zones stay visible
		local d = if b.world == 1 and homeAreas > 1 then 0.6 * ((b.indexInWorld or 1) - 1) / (homeAreas - 1) else 0.5
		TweenService:Create(Lighting, info, Look.underLight(d)):Play()
		if grade then
			TweenService:Create(grade, info, { TintColor = Color3.new(1, 1, 1), Saturation = 0.05 }):Play()
		end
	else
		TweenService:Create(Lighting, info, {
			Ambient = if inCave then Color3.fromRGB(150, 160, 210) else BASE_AMBIENT,
			OutdoorAmbient = if inCave then Color3.fromRGB(170, 180, 220) else BASE_OUTDOOR,
			ColorShift_Top = Look.LIGHTING.ColorShift_Top,
		}):Play()
		if grade then
			TweenService:Create(grade, info, { TintColor = Look.GRADE.TintColor, Saturation = Look.GRADE.Saturation }):Play()
		end
	end
end

-- biome titles follow the character
local titleZone: number? = -1
local function setTitle(zone: number?)
	if zone == titleZone then
		return
	end
	local first = titleZone == -1
	titleZone = zone
	if first then
		return
	end
	if zone == nil then
		Hud.notify("SAFE ZONE - The Beach", Color3.fromRGB(120, 255, 140), "big")
	else
		local b = Config.Biomes[zone]
		Hud.notify(b.name, b.accent:Lerp(Color3.new(1, 1, 1), 0.3), "big")
		local state = Store.state
		if state then
			local ok = state.speed >= b.recSpeed
			-- shown once the zone title (a 3 s "big" notice in the same spot) has faded
			local text = if ok then "You're fast enough to escape the guardians here" else "Recommended Speed: " .. Format.short(b.recSpeed) .. "  (you: " .. Format.short(state.speed) .. ") - careful!"
			task.delay(2.6, function()
				Hud.notify(text, if ok then Color3.fromRGB(120, 255, 140) else Color3.fromRGB(255, 120, 90))
			end)
		end
	end
end

---------------------------------------------------------------------------
-- Treadmill
---------------------------------------------------------------------------
local stepGui = Ui.new("ScreenGui", { Name = "Steps", ResetOnSpawn = false, Parent = player:WaitForChild("PlayerGui") })
local lastStep = 0

local function floatText(text: string)
	local l = Ui.label({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5 + (math.random() - 0.5) * 0.12, 0.55),
		Size = UDim2.fromOffset(220, 40),
		Text = text,
		TextColor3 = Color3.fromRGB(255, 230, 80),
		Parent = stepGui,
	})
	TweenService:Create(l, TweenInfo.new(0.9), { Position = l.Position - UDim2.fromScale(0, 0.12), TextTransparency = 1 }):Play()
	task.delay(0.9, function()
		l:Destroy()
	end)
end

-- Treadmill: stepping on snaps you onto the belt and keeps you running (AFK friendly).
-- Jump (or press the button) to get off.
local UserInputService = game:GetService("UserInputService")
local locked = false
local needsExit = false -- after getting off, leave the belt before it can grab you again
local runTrack: AnimationTrack? = nil
local holdAttachment: Attachment? = nil
local alignPos: AlignPosition? = nil
local alignRot: AlignOrientation? = nil

local afkBar = Ui.panel({
	Name = "AfkBar",
	AnchorPoint = Vector2.new(0.5, 1),
	Position = UDim2.new(0.5, 0, 1, -16),
	Size = UDim2.fromOffset(380, 56),
	Visible = false,
	Parent = stepGui,
}, Color3.fromRGB(30, 80, 60))
Ui.label({ Position = UDim2.new(0, 12, 0, 8), Size = UDim2.new(1, -150, 1, -16), Text = "AUTO-RUNNING (AFK)", TextXAlignment = Enum.TextXAlignment.Left, Parent = afkBar })

local function beltOf(): BasePart?
	local plot = myPlot()
	local treadmill = plot and plot:FindFirstChild("Treadmill")
	return treadmill and treadmill:FindFirstChild("Belt") :: BasePart?
end

local function releaseTreadmill(hop: boolean?)
	if not locked then
		return
	end
	locked = false
	needsExit = true
	afkBar.Visible = false
	if runTrack then
		runTrack:Stop(0.2)
		runTrack = nil
	end
	for _, inst in { alignPos, alignRot, holdAttachment } do
		if inst then
			inst:Destroy()
		end
	end
	alignPos, alignRot, holdAttachment = nil, nil, nil
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = hrp()
	local belt = beltOf()
	if humanoid then
		humanoid.AutoRotate = true
	end
	if root and belt and hop ~= false then
		-- hop off the front end of the treadmill
		root.CFrame = belt.CFrame * CFrame.new(0, 4, -belt.Size.Z / 2 - 5)
		root.AssemblyLinearVelocity = Vector3.zero
	end
end
World.releaseTreadmill = releaseTreadmill
World.isOnTreadmill = function(): boolean -- AfkCinematic: the cutscene only runs on the treadmill
	return locked
end

Ui.button({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -8, 0.5, 0), Size = UDim2.fromOffset(128, 40), Text = "GET OFF" }, Color3.fromRGB(230, 120, 50), function()
	releaseTreadmill(true)
end).Parent = afkBar
-- teleporting home while on the treadmill should let go first
task.defer(function()
	local home = Hud.menuButtons.Home
	if home then
		home.MouseButton1Down:Connect(function()
			releaseTreadmill(false)
		end)
	end
end)

local function lockOn(belt: BasePart, root: BasePart, humanoid: Humanoid)
	locked = true
	afkBar.Visible = true
	local height = if humanoid.RigType == Enum.HumanoidRigType.R6 then 3 else humanoid.HipHeight + root.Size.Y / 2
	local target = belt.CFrame * CFrame.new(0, belt.Size.Y / 2 + height, 0)
	root.CFrame = target
	root.AssemblyLinearVelocity = Vector3.zero
	humanoid.AutoRotate = false
	local att = Instance.new("Attachment")
	att.Name = "TreadmillHold"
	att.Parent = root
	local ap = Instance.new("AlignPosition")
	ap.Mode = Enum.PositionAlignmentMode.OneAttachment
	ap.Attachment0 = att
	ap.RigidityEnabled = true
	ap.Position = target.Position
	ap.Parent = root
	local ao = Instance.new("AlignOrientation")
	ao.Mode = Enum.OrientationAlignmentMode.OneAttachment
	ao.Attachment0 = att
	ao.RigidityEnabled = true
	ao.CFrame = target.Rotation
	ao.Parent = root
	holdAttachment, alignPos, alignRot = att, ap, ao
	-- play the character's own run animation
	local character = root.Parent
	local animate = character and character:FindFirstChild("Animate")
	local runFolder = animate and animate:FindFirstChild("run")
	local anim = runFolder and runFolder:FindFirstChildOfClass("Animation")
	local animator = humanoid:FindFirstChildOfClass("Animator")
	if anim and animator then
		runTrack = animator:LoadAnimation(anim)
		runTrack.Looped = true
		runTrack.Priority = Enum.AnimationPriority.Action
		runTrack:Play(0.2)
		runTrack:AdjustSpeed(math.clamp(humanoid.WalkSpeed / 16, 1, 3))
	end
end

UserInputService.JumpRequest:Connect(function()
	if locked then
		releaseTreadmill(true)
	end
end)
player.CharacterAdded:Connect(function()
	locked = false
	needsExit = false
	afkBar.Visible = false
	runTrack = nil
	alignPos, alignRot, holdAttachment = nil, nil, nil
end)

local function treadmillUpdate()
	local root = hrp()
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local belt = beltOf()
	if not root or not humanoid or not belt or humanoid.Health <= 0 then
		return
	end
	belt.AssemblyLinearVelocity = Vector3.zero
	local rel = belt.CFrame:PointToObjectSpace(root.Position)
	local onBelt = math.abs(rel.X) <= belt.Size.X / 2 and math.abs(rel.Z) <= belt.Size.Z / 2 and rel.Y > 0 and rel.Y < 7
	if not locked then
		if needsExit then
			if not onBelt then
				needsExit = false
			end
			return
		end
		if onBelt and not player:GetAttribute("Carrying") then
			lockOn(belt, root, humanoid)
		end
		return
	end
	if alignPos and (root.Position - alignPos.Position).Magnitude > 10 then
		releaseTreadmill(false) -- we were moved (teleport), let go
		return
	end
	if runTrack then
		runTrack:AdjustSpeed(math.clamp(humanoid.WalkSpeed / 16, 1, 3))
	end
	if os.clock() - lastStep >= Config.STEP_INTERVAL then
		lastStep = os.clock()
		Store.Remotes.Step:FireServer()
		if Store.state then
			floatText("+" .. Format.short(Store.state.stepGain) .. " Speed")
		end
	end
end

---------------------------------------------------------------------------
-- Guide arrows: a scrolling line of see-through light-blue arrows, outlined in black,
-- from the player's feet toward the current goal
---------------------------------------------------------------------------
local ARROW_COLOR = Color3.fromRGB(110, 205, 255)
local ARROW_TRANSPARENCY = 0.35
local ARROW_SPACING = 6
local ARROW_MAX = 40
local ARROW_SPEED = 6

local arrowFolder = Ui.new("Model", { Name = "GuideArrows", Parent = workspace })

local function arrowPart(className: string, size: Vector3, cf: CFrame, color: Color3, transparency: number, parent: Instance)
	Ui.new(className, {
		Size = size,
		CFrame = cf,
		Anchored = true,
		CanCollide = false,
		CanQuery = false,
		CanTouch = false,
		CastShadow = false,
		Material = Enum.Material.SmoothPlastic,
		Color = color,
		Transparency = transparency,
		Parent = parent,
	})
end

-- one flat arrow, built around the origin, pointing along -Z (CFrame.lookAt's forward).
-- The fill is a shaft plus two wedge halves of the head (no overlaps, so the see-through
-- colour stays even); the black outline is thin solid bars around the outside edge only.
-- (A Highlight outline would be simpler, but the game already uses many and Roblox draws 31.)
local SHAFT_HALF, HEAD_HALF = 0.5, 1.3
local TAIL_Z, NECK_Z, TIP_Z = 1.8, -0.4, -2.2
local FILL_H, EDGE_H, EDGE_W = 0.2, 0.26, 0.14
local ARROW_OUTLINE = {
	Vector3.new(-SHAFT_HALF, 0, TAIL_Z),
	Vector3.new(SHAFT_HALF, 0, TAIL_Z),
	Vector3.new(SHAFT_HALF, 0, NECK_Z),
	Vector3.new(HEAD_HALF, 0, NECK_Z),
	Vector3.new(0, 0, TIP_Z),
	Vector3.new(-HEAD_HALF, 0, NECK_Z),
	Vector3.new(-SHAFT_HALF, 0, NECK_Z),
}
local function makeArrow(): Model
	local m = Instance.new("Model")
	m.Name = "Arrow"
	arrowPart("Part", Vector3.new(SHAFT_HALF * 2, FILL_H, TAIL_Z - NECK_Z), CFrame.new(0, 0, (TAIL_Z + NECK_Z) / 2), ARROW_COLOR, ARROW_TRANSPARENCY, m)
	local headLen = NECK_Z - TIP_Z
	for _, side in { 1, -1 } do
		-- wedge: right angle at the neck on the centre line, legs along +-X (half width) and -Z (to the tip)
		local cf = CFrame.fromMatrix(Vector3.new(side * HEAD_HALF / 2, 0, NECK_Z - headLen / 2), Vector3.new(0, -side, 0), Vector3.new(side, 0, 0))
		arrowPart("WedgePart", Vector3.new(FILL_H, HEAD_HALF, headLen), cf, ARROW_COLOR, ARROW_TRANSPARENCY, m)
	end
	for i, a in ARROW_OUTLINE do
		local b = ARROW_OUTLINE[i % #ARROW_OUTLINE + 1]
		local mid = (a + b) / 2
		arrowPart("Part", Vector3.new(EDGE_W, EDGE_H, (b - a).Magnitude + EDGE_W), CFrame.lookAt(mid, b), Color3.new(0, 0, 0), 0, m)
	end
	m.WorldPivot = CFrame.identity
	return m
end

local arrows: { Model } = {}
local arrowShown: { boolean } = {}
for i = 1, ARROW_MAX do
	arrows[i] = makeArrow()
	arrowShown[i] = false
end

local function showArrow(i: number, show: boolean)
	if arrowShown[i] ~= show then
		arrowShown[i] = show
		arrows[i].Parent = show and arrowFolder or nil
	end
end

local function hideArrows()
	for i = 1, ARROW_MAX do
		showArrow(i, false)
	end
end

local function drawArrows(from: Vector3, to: Vector3)
	local vec = to - from
	local dist = vec.Magnitude
	if dist < 4 then
		hideArrows()
		return
	end
	local dir = vec / dist
	local up = math.abs(dir.Y) > 0.95 and Vector3.zAxis or Vector3.yAxis
	local phase = (os.clock() * ARROW_SPEED) % ARROW_SPACING
	for i = 1, ARROW_MAX do
		local d = 3 + phase + (i - 1) * ARROW_SPACING
		if d < dist - 1.5 then
			local p = from + dir * d
			arrows[i]:PivotTo(CFrame.lookAt(p, p + dir, up))
			showArrow(i, true)
		else
			showArrow(i, false)
		end
	end
end

local highlight = Ui.new("Highlight", { FillTransparency = 0.6, OutlineColor = Color3.fromRGB(255, 255, 120), FillColor = Color3.fromRGB(255, 255, 120), Enabled = false, Parent = workspace.Terrain })

local function nearestClam(root: BasePart, state): Model?
	local best, bestDist = nil, math.huge
	local clams = workspace:FindFirstChild("Clams")
	if not clams then
		return nil
	end
	for _, m in clams:GetChildren() do
		if m:IsA("Model") and m.PrimaryPart then
			local b = m:GetAttribute("Biome") or 1
			local sameWorld = Config.Biomes[b].world == Config.worldAtZ(root.Position.Z)
			if sameWorld and state.speed >= Config.Biomes[b].recSpeed then
				local d = (m.PrimaryPart.Position - root.Position).Magnitude
				if d < bestDist then
					best, bestDist = m, d
				end
			end
		end
	end
	return best
end

local chased = false
local chaseShark: BasePart? = nil
local chaseTotal = 0

local function guideTarget(root: BasePart, state): (Vector3?, Instance?)
	local plot = myPlot()
	if not plot then
		-- no base yet: point at the nearest free base's claim sign (worked out from the layout,
		-- since a far plot's parts may not be streamed in)
		local spot = require(game.ReplicatedStorage.Shared.BaseProps).ClaimSign.spot
		local best, bestDist, bestPlot = nil, math.huge, nil
		for i, x in Config.PLOT_XS do
			local p = plots:FindFirstChild("Plot" .. i)
			if p and (p:GetAttribute("Owner") or 0) == 0 then
				local pos = Vector3.new(x + spot.x, 1.5, Config.PLOT_Z + spot.z)
				local d = (pos - root.Position).Magnitude
				if d < bestDist then
					best, bestDist, bestPlot = pos, d, p
				end
			end
		end
		return best, bestPlot and bestPlot:FindFirstChild("ClaimSign") or nil
	end
	if player:GetAttribute("Carrying") then
		local safeZ = Config.safeZAt(root.Position.Z)
		if chased or root.Position.Z < safeZ then
			return Vector3.new(root.Position.X, 2, safeZ + 15), nil
		end
		if plot then
			for n = 1, state.tanks do
				if not state.tankContent[tostring(n)] then
					local tank = plot.Tanks:FindFirstChild("Tank" .. n)
					local anchor = tank and tank:FindFirstChild("Anchor") :: BasePart?
					if tank and anchor then
						return anchor.Position, tank
					end
				end
			end
		end
		return nil
	end
	local step = state.tutorial
	if step == 1 then
		local clam = nearestClam(root, state)
		if clam then
			return (clam.PrimaryPart :: BasePart).Position + Vector3.new(0, 1, 0), clam
		end
	elseif step == 4 and plot then
		for key, entry in state.tankContent do
			if entry.kind == "clam" then
				local tank = plot.Tanks:FindFirstChild("Tank" .. key)
				local anchor = tank and tank:FindFirstChild("Anchor") :: BasePart?
				if tank and anchor then
					return anchor.Position, tank
				end
			end
		end
	elseif step == 5 and plot then
		local pad = plot:FindFirstChild("CollectPad") :: BasePart?
		if pad then
			return pad.Position, nil
		end
	elseif step == 6 and plot then
		local belt = plot:FindFirstChild("Treadmill") and (plot :: any).Treadmill:FindFirstChild("Belt")
		if belt then
			return belt.Position, nil
		end
	end
	return nil
end

local function updateGuide()
	local root = hrp()
	local state = Store.state
	if not root or not state then
		hideArrows()
		highlight.Enabled = false
		return
	end
	local pos, target = guideTarget(root, state)
	if pos then
		drawArrows(root.Position - Vector3.new(0, 2.5, 0), pos)
	else
		hideArrows()
	end
	highlight.Adornee = target
	highlight.Enabled = target ~= nil
end

---------------------------------------------------------------------------
-- Chase reactions
---------------------------------------------------------------------------
Store.Remotes:WaitForChild("Chase").OnClientEvent:Connect(function(kind, info)
	if kind == "start" then
		chased = true
		chaseShark = info.guardian
		chaseTotal = 0
		Hud.setChase(true, info.species)
		playSound("rbxasset://sounds/impact_water.mp3", 0.7)
		Hud.notify("STOLEN!", Color3.fromRGB(255, 220, 60), "big")
	elseif kind == "escaped" then
		chased = false
		Hud.setChase(false)
		Hud.notify("+" .. info.gems .. " Seashells  Successful escape!", Color3.fromRGB(110, 230, 255), "big")
		if info.streak > 1 then
			task.delay(0.6, function()
				Hud.notify(info.streak .. "x Streak!", Color3.fromRGB(255, 200, 60))
			end)
		end
	elseif kind == "caught" then
		chased = false
		Hud.setChase(false)
		Hud.notify("CHOMP! You got hit and dropped the egg!", Color3.fromRGB(255, 80, 80), "big")
		playSound("rbxasset://sounds/ouch.ogg", 0.8)
		local root = hrp()
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if root and humanoid and info.from then
			-- knocked back away from the guardian (pop into the air so the push carries)
			local away = root.Position - info.from
			away = Vector3.new(away.X, 0, away.Z)
			if away.Magnitude < 0.1 then
				away = Vector3.new(0, 0, 1)
			end
			humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
			local push = away.Unit * 42 + Vector3.new(0, 30, 0)
			task.defer(function()
				root.AssemblyLinearVelocity = push
			end)
			humanoid.CameraOffset = Vector3.new(0.6, 0.3, 0)
			task.delay(0.12, function()
				humanoid.CameraOffset = Vector3.zero
			end)
		end
	else
		chased = false
		Hud.setChase(false)
	end
end)

---------------------------------------------------------------------------
-- Tank fish bobbing + rainbow fish
---------------------------------------------------------------------------
local bobbing: { [Model]: CFrame } = {}
local function addBob(m: Instance)
	if m:IsA("Model") then
		task.defer(function()
			if m.Parent then
				bobbing[m] = m:GetPivot()
			end
		end)
	end
end
CollectionService:GetInstanceAddedSignal("TankFish"):Connect(addBob)
CollectionService:GetInstanceRemovedSignal("TankFish"):Connect(function(m)
	bobbing[m :: Model] = nil
end)
for _, m in CollectionService:GetTagged("TankFish") do
	addBob(m)
end

local rainbow: { [Model]: { BasePart } } = {}
local function watchRainbow(m: Instance)
	if m:IsA("Model") and m:GetAttribute("Rainbow") then
		task.defer(function()
			local parts = {}
			for _, d in m:GetDescendants() do
				if d:IsA("BasePart") and d.Name ~= "Root" and d.Name ~= "Eye" and d.Name ~= "Pupil" then
					table.insert(parts, d)
				end
			end
			rainbow[m] = parts
		end)
	end
end
workspace.DescendantAdded:Connect(watchRainbow)
workspace.DescendantRemoving:Connect(function(d)
	if rainbow[d :: any] then
		rainbow[d :: any] = nil
	end
end)
for _, d in workspace:GetDescendants() do
	watchRainbow(d)
end

---------------------------------------------------------------------------
---------------------------------------------------------------------------
-- Smooth shark rendering: hide the server shark and draw a local copy that glides
-- toward it, with a swimming tail wag (server CFrame updates arrive in steps).
---------------------------------------------------------------------------
local visuals: { [Model]: Model } = {}
local wasInWater = false

smoothSharks = function()
	local sharks = workspace:FindFirstChild("Sharks")
	if not sharks then
		return
	end
	local dt = 1 / 60
	for _, m in sharks:GetChildren() do
		if m:IsA("Model") and not visuals[m] and m.PrimaryPart then
			local copy = m:Clone()
			for _, d in m:GetDescendants() do
				if d:IsA("BasePart") then
					d.LocalTransparencyModifier = 1
				elseif d:IsA("Light") or d:IsA("ParticleEmitter") then
					d.Enabled = false
				end
			end
			copy.Parent = workspace.CurrentCamera
			visuals[m] = copy
		end
	end
	for server, copy in visuals do
		if not server.Parent then
			copy:Destroy()
			visuals[server] = nil
		else
			local target = server:GetPivot()
			local cur = copy:GetPivot()
			local wag = CFrame.Angles(0, math.sin(os.clock() * 9) * 0.12, 0)
			copy:PivotTo(cur:Lerp(target, math.min(1, dt * 12)) * wag)
		end
	end
end

-- treadmill chevrons slide along the belt
local chevronBase: { [BasePart]: CFrame } = {}
local wheelAngle, wheelT = 0, 0
animateBelt = function(t: number)
	local plot = myPlot()
	local treadmill = plot and plot:FindFirstChild("Treadmill")
	local belt = treadmill and treadmill:FindFirstChild("Belt") :: BasePart?
	if not belt then
		return
	end
	-- Boat Workshop: the paddle wheel turns slowly, and fast while you run on the runway
	local wheel = (treadmill :: Instance):FindFirstChild("PaddleWheel") :: Model?
	local axle = wheel and wheel:GetAttribute("Axle")
	if wheel and typeof(axle) == "CFrame" then
		wheelAngle += (if locked then 4 else 0.6) * (t - wheelT)
		wheelT = t
		wheel:PivotTo(axle * CFrame.Angles(wheelAngle, 0, 0) * CFrame.new(0, -((wheel:GetAttribute("HalfHeight") or 2.2) :: number), 0))
	end
	local len = belt.Size.Z
	for _, c in (treadmill :: Instance):GetChildren() do
		if c.Name == "Chevron" and c:IsA("BasePart") then
			local base = chevronBase[c]
			if not base then
				base = c.CFrame
				chevronBase[c] = base
			end
			local rel = belt.CFrame:PointToObjectSpace(base.Position)
			local z = ((rel.Z + len / 2 + t * 8) % len) - len / 2
			c.CFrame = belt.CFrame * CFrame.new(rel.X, rel.Y, z)
		end
	end
end

---------------------------------------------------------------------------
-- Only show prompts on your own plot
---------------------------------------------------------------------------
local function filterPrompts()
	local hasBase = player:GetAttribute("PlotIndex") ~= nil
	for _, plot in plots:GetChildren() do
		local owner = plot:GetAttribute("Owner") or 0
		local mine = owner == player.UserId
		for _, d in plot:GetDescendants() do
			if d:IsA("ProximityPrompt") then
				if d.Name == "ClaimPrompt" then
					-- claim pads: only on free bases, and only while you don't have one
					d.Enabled = owner == 0 and not hasBase
				else
					d.Enabled = mine
				end
			end
		end
	end
end

---------------------------------------------------------------------------
-- Loops
---------------------------------------------------------------------------
RunService.RenderStepped:Connect(function()
	local t = os.clock()
	treadmillUpdate()
	updateGuide()
	local root = hrp()
	local cam = workspace.CurrentCamera
	if root then
		setTitle(Config.biomeAtZ(root.Position.Z))
		local inWater = root.Position.Y < Config.WATER_Y - 2 and Config.biomeAtZ(root.Position.Z) ~= nil
		if inWater ~= wasInWater then
			wasInWater = inWater
			playSound("rbxasset://sounds/impact_water.mp3", 0.5)
		end
		if chased and chaseShark and chaseShark.Parent then
			local home = math.max(0, Config.safeZAt(root.Position.Z) - root.Position.Z)
			chaseTotal = math.max(chaseTotal, home)
			Hud.updateChaseMeter(home, (chaseShark:GetPivot().Position - root.Position).Magnitude, chaseTotal)
		end
	end
	if cam then
		local cp = cam.CFrame.Position
		-- below the surface counts as underwater even on the beach side of the safe line: the
		-- camera trailing a player at the water's edge is often there, and it used to look dry
		local zone: any = nil
		if cp.Y < Config.WATER_Y then
			zone = Config.biomeAtZ(cp.Z) or Config.biomeAtZ(Config.safeZAt(cp.Z) - 1)
		end
		setTint(zone)
	end
	animateBelt(t)
	smoothSharks()
	if cam then
		bubblePart.CFrame = CFrame.new(cam.CFrame.Position - Vector3.new(0, 12, 0))
		planktonPart.CFrame = CFrame.new(cam.CFrame.Position + cam.CFrame.LookVector * 14)
	end
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	for m, base in bobbing do
		if m.Parent and (base.Position - camPos).Magnitude < 160 then
			local phase = base.Position.X * 0.37 + base.Position.Z * 0.21
			m:PivotTo(base * CFrame.new(0, math.sin(t * 1.6 + phase) * 0.35, 0) * CFrame.Angles(0, math.sin(t * 0.7 + phase) * 0.5, math.sin(t * 2 + phase) * 0.05))
		end
	end
	local hue = (t * 0.25) % 1
	for _, parts in rainbow do
		for i, p in parts do
			p.Color = Color3.fromHSV((hue + i * 0.03) % 1, 0.7, 1)
		end
	end
end)


task.spawn(function()
	while true do
		filterPrompts()
		task.wait(2)
	end
end)

return World
