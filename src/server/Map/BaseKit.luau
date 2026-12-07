-- Base props from the Blender kit (assets/blender/make_base_props.py -> ServerStorage.BasePropsKit,
-- placement data in shared/BaseProps.luau): the claim sign at the front of every base and the
-- compact Current Treadmill with its upgrade board. Without the kit in the place it falls back to
-- plain parts so the game still works.
-- Runtime code relies on: ClaimSign.Face (invisible, text faces -Z; PlotService adds the gui and the
-- ClaimPrompt), Treadmill.Belt (invisible box you run on), Treadmill.Chevron (slid by the client),
-- Treadmill.UpgradeBoard (invisible, SpeedService adds the board gui), Treadmill.UpgradeButton (the
-- push button you step on; SpeedService colours it and handles the touch).
-- Boats update (2026-12-04): with ServerStorage.BoatKit in the place the treadmill is the Boat
-- Workshop (runway + paddle wheel + a cradle showing your boat). It keeps the "Treadmill" name and
-- the Belt / Chevron / UpgradeBoard / UpgradeButton parts so the step + upgrade code is unchanged;
-- it adds Treadmill.PaddleWheel (spun by the client), Treadmill.Cradle (BoatService puts your boat
-- there) and Treadmill.WorkshopSign (invisible, faces -Z; BoatService writes the sign).
local ServerStorage = game:GetService("ServerStorage")
local BaseProps = require(game.ReplicatedStorage.Shared.BaseProps)
local BoatKit = require(game.ReplicatedStorage.Shared.BoatKit)
local Util = require(script.Parent.Util)
local Models = require(script.Parent.Models)
local P, D = Util.P, Util.D

local BaseKit = {}

local function template(name: string): Model?
	local kit = ServerStorage:FindFirstChild("BasePropsKit")
	return kit and kit:FindFirstChild(name) :: Model?
end

local function v3(t: { number }): Vector3
	return Vector3.new(t[1], t[2], t[3])
end

-- Clones a kit model at `cf` (bottom centre) into `parent`, anchored and non-blocking.
local function placeKit(name: string, cf: CFrame, parent: Instance, modelName: string?): Model?
	local tpl = template(name)
	if not tpl then
		return nil
	end
	local m = tpl:Clone()
	m.Name = modelName or name
	m:PivotTo(cf)
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanTouch = false
			p.CanQuery = false
		end
	end
	m.Parent = parent
	return m
end

-- Invisible flat part over a sign's text panel (its Front face = the panel, facing -Z in model space).
local function facePart(name: string, cf: CFrame, face, parent: Instance): BasePart
	local c = v3(face.center)
	return P({
		Name = name,
		Size = Vector3.new(face.size[1], face.size[2], 0.05),
		CFrame = cf * CFrame.new(c.X, c.Y, c.Z - 0.03),
		Transparency = 1,
		CanCollide = false,
		CanTouch = false,
		CanQuery = false,
		Parent = parent,
	})
end

-- The claim sign: `floorCF` = centre of the plot's Floor top surface (front of the base = -Z).
function BaseKit.claimSign(plot: Model, floorCF: CFrame)
	local def = BaseProps.ClaimSign
	-- it stands on the sand just outside the front fence, so drop it to beach level
	local cf = floorCF * CFrame.new(def.spot.x, 0, def.spot.z)
	cf = CFrame.new(cf.X, Models.groundLift() - 0.15, cf.Z) * cf.Rotation
	local sign = Instance.new("Model")
	sign.Name = "ClaimSign"
	local art = placeKit("ClaimSign", cf, sign, "Art")
	if art then
		-- a thin collider so you can't walk through the board
		local c = v3(def.face.center)
		P({ Name = "Collider", Size = Vector3.new(def.size[1], 4, 1), CFrame = cf * CFrame.new(0, c.Y, -0.3), Transparency = 1, CanTouch = false, CanQuery = false, Parent = sign })
	else
		for _, sx in { -1, 1 } do
			P({ Name = "Post", Size = Vector3.new(0.6, 7.6, 0.6), CFrame = cf * CFrame.new(sx * 3.45, 3.8, 0), Color = Color3.fromRGB(168, 128, 96), Material = Enum.Material.Wood, Parent = sign })
		end
		P({ Name = "Board", Size = Vector3.new(7.6, 3.9, 0.3), CFrame = cf * CFrame.new(0, 4.95, -0.36), Color = Color3.fromRGB(40, 180, 175), Parent = sign })
	end
	facePart("Face", cf, def.face, sign)
	sign.Parent = plot
	return sign
end

-- Boat Workshop where the treadmill was: the runway lands where the old belt was (plot x = 0).
local WORKSHOP_SPOT = { x = 3.25, z = 10.9 }

local function boatTemplate(name: string): Model?
	local kit = ServerStorage:FindFirstChild("BoatKit")
	return kit and kit:FindFirstChild(name) :: Model?
end

local function workshop(tm: Model, floorCF: CFrame): boolean
	local tpl = boatTemplate("Workshop")
	local def = BoatKit.Workshop
	if not tpl or not def then
		return false
	end
	local cf = floorCF * CFrame.new(WORKSHOP_SPOT.x, 0, WORKSHOP_SPOT.z)
	local art = tpl:Clone()
	art.Name = "Art"
	art:PivotTo(cf)
	for _, p in art:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = true
			p.CanCollide = false
			p.CanTouch = false
			p.CanQuery = false
		end
	end
	art.Parent = tm
	-- the runway top in the art sits ~0.2 below the manifest box centre + half height
	local bc, bs = v3(def.belt.center) - Vector3.new(0, 0.2, 0), v3(def.belt.size)
	P({ Name = "Belt", Size = bs, CFrame = cf * CFrame.new(bc), Transparency = 1, Parent = tm })
	-- low deck collider over the workshop floor (walkable, never walls anyone off)
	P({ Name = "Deck", Size = Vector3.new(def.size[1], 0.3, def.size[3]), CFrame = cf * CFrame.new(0, 0.15, 0), Transparency = 1, CanTouch = false, CanQuery = false, Parent = tm })
	for k = 0, 3 do
		D({
			Name = "Chevron",
			Size = Vector3.new(2.4, 0.04, 0.3),
			CFrame = cf * CFrame.new(bc.X, bc.Y + bs.Y / 2 + 0.03, bc.Z - bs.Z / 2 + (k + 0.5) * bs.Z / 4),
			Color = Color3.fromRGB(90, 255, 220),
			Material = Enum.Material.Neon,
			Transparency = 0.25,
			CanQuery = false,
			CanTouch = false,
			Parent = tm,
		})
	end
	local wheelTpl = boatTemplate("PaddleWheel")
	if wheelTpl then
		local w = wheelTpl:Clone()
		w.Name = "PaddleWheel"
		local axle = cf * CFrame.new(v3(def.spots.wheel))
		w:PivotTo(axle * CFrame.new(0, -BoatKit.PaddleWheel.size[2] / 2, 0))
		for _, p in w:GetDescendants() do
			if p:IsA("BasePart") then
				p.Anchored = true
				p.CanCollide = false
				p.CanTouch = false
				p.CanQuery = false
			end
		end
		w:SetAttribute("Axle", axle)
		w:SetAttribute("HalfHeight", BoatKit.PaddleWheel.size[2] / 2)
		w.Parent = tm
	end
	P({ Name = "Cradle", Size = Vector3.new(1, 0.2, 1), CFrame = cf * CFrame.new(v3(def.spots.cradle)), Transparency = 1, CanCollide = false, CanTouch = false, CanQuery = false, Parent = tm })
	local fc = v3(def.face.center)
	P({ Name = "WorkshopSign", Size = Vector3.new(def.face.size[1], def.face.size[2], 0.05), CFrame = cf * CFrame.new(fc.X, fc.Y, fc.Z - 0.03), Transparency = 1, CanCollide = false, CanTouch = false, CanQuery = false, Parent = tm })
	local bdef = BaseProps.TreadmillBoard
	local bcf = floorCF * CFrame.new(bdef.spot.x, 0, bdef.spot.z)
	placeKit("TreadmillBoard", bcf, tm, "BoardArt")
	facePart("UpgradeBoard", bcf, bdef.face, tm)
	return true
end

-- The Boat Workshop (or, without the boat kit, the Current Treadmill; you face -Z on it) + its upgrade board.
function BaseKit.treadmill(plot: Model, floorCF: CFrame, accent: Color3)
	local def = BaseProps.Treadmill
	local tm = Instance.new("Model")
	tm.Name = "Treadmill"
	local cf = floorCF * CFrame.new(def.spot.x, 0, def.spot.z)
	local art = if workshop(tm, floorCF) then nil else placeKit("Treadmill", cf, tm, "Art")
	if tm:FindFirstChild("Belt") then
		-- Boat Workshop built
	elseif art then
		local b = def.belt
		local bc, bs = v3(b.center), v3(b.size)
		P({ Name = "Belt", Size = bs, CFrame = cf * CFrame.new(bc), Transparency = 1, Parent = tm })
		-- low deck collider so the treadmill reads as solid without walling anyone off
		P({ Name = "Deck", Size = Vector3.new(def.size[1], 0.6, def.size[3] - 1.4), CFrame = cf * CFrame.new(0, 0.3, bc.Z), Transparency = 1, CanTouch = false, CanQuery = false, Parent = tm })
		for k = 0, 3 do
			D({
				Name = "Chevron",
				Size = Vector3.new(2.4, 0.04, 0.3),
				CFrame = cf * CFrame.new(0, bc.Y + bs.Y / 2 + 0.03, bc.Z - bs.Z / 2 + (k + 0.5) * bs.Z / 4),
				Color = Color3.fromRGB(90, 255, 220),
				Material = Enum.Material.Neon,
				Transparency = 0.25,
				CanQuery = false,
				CanTouch = false,
				Parent = tm,
			})
		end
		local bdef = BaseProps.TreadmillBoard
		local bcf = floorCF * CFrame.new(bdef.spot.x, 0, bdef.spot.z)
		placeKit("TreadmillBoard", bcf, tm, "BoardArt")
		facePart("UpgradeBoard", bcf, bdef.face, tm)
	else
		local function at(x: number, y: number, z: number): CFrame
			return floorCF * CFrame.new(x, y - 0.8, z - 10 + def.spot.z)
		end
		P({ Name = "Frame", Size = Vector3.new(6, 0.8, 11), CFrame = at(0, 1.2, 10), Color = Color3.fromRGB(50, 60, 80), Parent = tm })
		P({ Name = "Belt", Size = Vector3.new(4, 0.4, 10), CFrame = at(0, 1.7, 10), Color = Color3.fromRGB(35, 40, 50), Material = Enum.Material.Rubber, Parent = tm })
		P({ Name = "UpgradeBoard", Size = Vector3.new(5, 3, 0.4), CFrame = at(-6.2, 4.5, 4.6), Color = Color3.fromRGB(20, 60, 90), Parent = tm })
		D({ Name = "BoardLeg", Size = Vector3.new(0.4, 3, 0.4), CFrame = at(-6.2, 1.8, 4.6), Color = accent, Parent = tm })
	end
	-- big arcade push button on the floor in front of the board: step on it to upgrade
	-- (SpeedService turns the cap green when you can afford it, red when you can't)
	local bdef = BaseProps.TreadmillBoard
	local pcf = floorCF * CFrame.new(bdef.spot.x, 0, bdef.spot.z - 3) * CFrame.Angles(0, 0, math.pi / 2)
	D({ Shape = Enum.PartType.Cylinder, Name = "ButtonRim", Size = Vector3.new(0.35, 4, 4), CFrame = pcf * CFrame.new(0.175, 0, 0), Color = Color3.fromRGB(52, 48, 60), Material = Enum.Material.Metal, Parent = tm })
	D({ Shape = Enum.PartType.Cylinder, Name = "ButtonRing", Size = Vector3.new(0.4, 3.4, 3.4), CFrame = pcf * CFrame.new(0.2, 0, 0), Color = Color3.fromRGB(196, 200, 206), Material = Enum.Material.Metal, Parent = tm })
	local cap = P({
		Shape = Enum.PartType.Cylinder,
		Name = "UpgradeButton",
		Size = Vector3.new(0.45, 2.8, 2.8),
		CFrame = pcf * CFrame.new(0.42, 0, 0),
		Color = Color3.fromRGB(235, 60, 60),
		Material = Enum.Material.Neon,
		CanCollide = false,
		CanQuery = false,
		Parent = tm,
	})
	cap:SetAttribute("RestCFrame", cap.CFrame)
	tm.Parent = plot
	return tm
end

return BaseKit
