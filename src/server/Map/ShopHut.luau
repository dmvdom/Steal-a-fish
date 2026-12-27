-- The plaza kit's huts are too low and narrow for a shopkeeper behind the counter. roomy() makes a
-- placed hut (pivot = foot, front = -Z) `wide` times as wide and deep; the counter and floor keep their
-- height, the posts and walls grow `lift` studs taller, and the roof and sign board move up with them.
local ShopHut = {}

local STAY, STRETCH = { Counter = true, Floor = true }, { Posts = true, Walls = true }

function ShopHut.roomy(hut: Model, wide: number, lift: number)
	local base = hut:GetPivot()
	for _, p in hut:GetDescendants() do
		if p:IsA("BasePart") then -- its parts are only ever turned by 0 / 180 degrees, so X and Z stay X and Z
			local c, s = base:ToObjectSpace(p.CFrame), p.Size
			local up = if STAY[p.Name] then 0 elseif STRETCH[p.Name] then lift / 2 else lift
			p.Size = Vector3.new(s.X * wide, s.Y + (if STRETCH[p.Name] then lift else 0), s.Z * wide)
			p.CFrame = base * CFrame.new(c.X * wide, c.Y + up, c.Z * wide) * c.Rotation
		end
	end
	hut.WorldPivot = base
end

-- Where a sign goes on the hut's empty sign board, and how big it is. The kit's board sits under the
-- roof's overhang, where nobody can read it, so it moves out to the roof's front edge first.
function ShopHut.signSpot(hut: Model): (CFrame?, Vector3)
	local frame = hut:FindFirstChild("SignFrame", true)
	if not frame or not frame:IsA("BasePart") then
		return nil, Vector3.one
	end
	local base = hut:GetPivot()
	local at = base:ToObjectSpace(frame.CFrame).Position
	local front = at.Z - frame.Size.Z / 2
	for _, p in hut:GetDescendants() do
		if p:IsA("BasePart") and p ~= frame then
			front = math.min(front, base:ToObjectSpace(p.CFrame).Position.Z - p.Size.Z / 2)
		end
	end
	at = Vector3.new(at.X, at.Y + 0.5, front - frame.Size.Z / 2)
	frame.CFrame = base * CFrame.new(at) * base:ToObjectSpace(frame.CFrame).Rotation
	return base * CFrame.new(at.X, at.Y, at.Z - frame.Size.Z / 2 - 0.08), Vector3.new(frame.Size.X * 0.92, frame.Size.Y * 0.84, 0.12)
end

return ShopHut
