-- The VIP Cabana just off Shell Square (store chat): a thatched beach cabana with loungers, a
-- hammock and lanterns. Purely a hangout spot: nothing inside gives cash, Speed or eggs.
-- Everyone can see in; the front gate part "VipGate" is solid, and client/PassShop.luau turns
-- it off locally for players who own the VIP pass. Side and back walls are invisible.
local HubLayout = require(game.ReplicatedStorage.Shared.HubLayout)
local Util = require(script.Parent.Util)
local P, D = Util.P, Util.D

local VipCabana = {}

local SAND = Color3.fromRGB(240, 215, 165)
local WOOD = Color3.fromRGB(176, 122, 78)
local DARK = Color3.fromRGB(116, 76, 50)
local THATCH = Color3.fromRGB(214, 172, 98)
local GOLD = Color3.fromRGB(255, 200, 70)
local CORAL = Color3.fromRGB(255, 132, 112)
local TEAL = Color3.fromRGB(60, 170, 175)

local W, DEPTH, H = 18, 14, 11 -- footprint and post height (studs)

function VipCabana.ensure(map: Instance): Model
	local existing = map:FindFirstChild("VipCabana")
	if existing then
		return existing :: Model
	end
	local spot: CFrame = HubLayout.spots.VipCabana
	local m = Instance.new("Model")
	m.Name = "VipCabana"
	-- local frame: +Z = towards the plaza (the open front), y = 0 on the sand
	local function at(x: number, y: number, z: number): CFrame
		return spot * CFrame.new(x, y, -z) -- CFrame.lookAt faces -Z, so flip z: front = +z here
	end
	local function part(fn, props)
		local cf = props.CF
		props.CF = nil
		props.CFrame = cf
		props.Parent = props.Parent or m
		return fn(props)
	end

	-- deck
	part(P, { Name = "Deck", Size = Vector3.new(W, 1, DEPTH), CF = at(0, 0.5, 0), Color = WOOD, Material = Enum.Material.WoodPlanks })
	part(D, { Name = "DeckEdge", Size = Vector3.new(W + 1, 0.6, DEPTH + 1), CF = at(0, 0.3, 0), Color = DARK, Material = Enum.Material.WoodPlanks })
	part(D, { Name = "Rug", Size = Vector3.new(10, 0.08, 6), CF = at(0, 1.04, -0.5), Color = TEAL, Material = Enum.Material.Fabric })
	-- posts + roof
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			part(P, { Name = "Post", Size = Vector3.new(1, H, 1), CF = at(sx * (W / 2 - 0.6), 1 + H / 2, sz * (DEPTH / 2 - 0.6)), Color = DARK, Material = Enum.Material.Wood })
		end
	end
	part(P, { Name = "RoofBase", Size = Vector3.new(W + 3, 0.8, DEPTH + 3), CF = at(0, H + 1.4, 0), Color = THATCH, Material = Enum.Material.Grass })
	for _, sz in { -1, 1 } do
		part(P, {
			Class = "WedgePart",
			Name = "Roof",
			Size = Vector3.new(W + 3, 4, (DEPTH + 3) / 2),
			CF = at(0, H + 3.8, sz * (DEPTH + 3) / 4) * CFrame.Angles(0, if sz > 0 then math.pi else 0, 0),
			Color = THATCH,
			Material = Enum.Material.Grass,
		})
	end
	-- sign over the front
	local sign = part(D, { Name = "Sign", Size = Vector3.new(11, 2.6, 0.4), CF = at(0, H - 0.6, DEPTH / 2 + 0.2), Color = GOLD })
	local label = Util.surfaceText(sign, Enum.NormalId.Front, "VIP CABANA", Color3.fromRGB(90, 40, 60), 30)
	label.Font = Enum.Font.DenkOne
	label.TextStrokeTransparency = 1
	-- loungers
	for _, sx in { -1, 1 } do
		local x = sx * 5.2
		part(D, { Name = "Lounger", Size = Vector3.new(3, 0.6, 6), CF = at(x, 1.6, 1), Color = Color3.new(1, 1, 1), CanCollide = true })
		part(D, { Name = "LoungerBack", Size = Vector3.new(3, 0.5, 2.6), CF = at(x, 2.4, -2.4) * CFrame.Angles(math.rad(35), 0, 0), Color = CORAL, CanCollide = true })
		local seat = part(P, { Class = "Seat", Name = "LoungeSeat", Size = Vector3.new(2.4, 0.4, 3), CF = at(x, 2, 0.5), Transparency = 1 })
		seat.CanCollide = false
	end
	-- hammock between the back posts
	part(D, { Name = "Hammock", Size = Vector3.new(W - 4, 0.3, 2.6), CF = at(0, 4, -DEPTH / 2 + 1.4), Color = CORAL, Material = Enum.Material.Fabric })
	for _, sx in { -1, 1 } do
		part(D, { Name = "HammockRope", Size = Vector3.new(1.6, 0.2, 0.2), CF = at(sx * (W / 2 - 1.6), 4.6, -DEPTH / 2 + 1.4) * CFrame.Angles(0, 0, sx * math.rad(30)), Color = SAND })
	end
	-- lanterns hanging from the roof
	for k = -1, 1 do
		local lamp = part(D, { Name = "Lantern", Size = Vector3.new(1.1, 1.4, 1.1), CF = at(k * 5.5, H - 1.4, 0), Color = Color3.fromRGB(255, 180, 90), Material = Enum.Material.Neon })
		local light = Instance.new("PointLight")
		light.Color = Color3.fromRGB(255, 190, 120)
		light.Range = 16
		light.Brightness = 1.4
		light.Parent = lamp
	end
	-- the gate (front) and invisible walls (sides + back) that keep it VIP-only
	local gate = part(P, { Name = "VipGate", Size = Vector3.new(W - 2, 7, 0.4), CF = at(0, 4.5, DEPTH / 2 - 0.2), Color = GOLD, Material = Enum.Material.Glass, Transparency = 0.35, CastShadow = false })
	gate:SetAttribute("Note", "Solid for non-VIP; client/PassShop.luau turns collision off locally for VIP owners")
	for _, sx in { -1, 1 } do
		part(D, { Name = "Rope", Size = Vector3.new(0.3, 0.3, DEPTH - 1), CF = at(sx * (W / 2 - 0.6), 3.2, 0), Color = GOLD })
		part(P, { Name = "Wall", Size = Vector3.new(0.4, H + 1, DEPTH), CF = at(sx * (W / 2 - 0.2), 1 + (H + 1) / 2, 0), Transparency = 1 })
	end
	part(P, { Name = "Wall", Size = Vector3.new(W, H + 1, 0.4), CF = at(0, 1 + (H + 1) / 2, -DEPTH / 2 + 0.2), Transparency = 1 })

	m.Parent = map
	return m
end

return VipCabana
