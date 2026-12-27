-- Written by assets/blender/make_shopkeepers2.py. Run in Studio (Edit) after inserting the uploaded
-- ShopkeepersKit2.glb as ServerStorage.ShopkeepersKit2Import. Puts SmoothieKeeper and MarketKeeper into the
-- existing ServerStorage.ShopkeepersKit (pivot = bottom centre, facing +Z of the pivot, like the first five)
-- and leaves every other model in there alone. Safe to run again: it replaces only its own two models.
-- keeper|size|part=r,g,b,material,sx,sy,sz,px,py,pz;...   (part size and place in studs, as it must stand: facing +Z)
local MANIFEST = [==[
SmoothieKeeper|4.56 x 7.44 x 3.19|SmoothieKeeper_Belly=255,236,200,SmoothPlastic,1.364,2.700,0.525,0.000,3.470,0.617;SmoothieKeeper_BellyLine=240,200,150,SmoothPlastic,1.232,2.720,0.425,0.000,3.500,0.608;SmoothieKeeper_Coral=255,122,84,SmoothPlastic,4.019,6.926,2.784,-0.109,3.479,0.111;SmoothieKeeper_CoralDark=226,84,62,SmoothPlastic,4.118,7.063,2.939,-0.128,3.531,0.135;SmoothieKeeper_Eyes=24,24,38,SmoothPlastic,1.536,0.816,1.593,0.716,6.063,0.747;SmoothieKeeper_Fin=255,190,70,SmoothPlastic,4.556,4.838,2.810,0.001,5.019,-0.185;SmoothieKeeper_Glass=205,240,248,SmoothPlastic,0.866,1.557,0.860,1.688,4.489,1.040;SmoothieKeeper_Leaf=52,158,88,SmoothPlastic,2.164,0.771,1.963,0.018,4.667,-0.105;SmoothieKeeper_Lens=58,44,98,SmoothPlastic,1.254,0.392,1.092,0.416,6.824,0.372;SmoothieKeeper_Pink=255,92,150,SmoothPlastic,2.228,1.498,2.010,-0.043,5.107,-0.106;SmoothieKeeper_Shades=30,176,180,SmoothPlastic,3.024,0.920,1.906,-0.404,6.659,0.016;SmoothieKeeper_Smoothie=150,232,72,SmoothPlastic,0.777,0.873,0.740,1.667,4.747,1.040;SmoothieKeeper_Steel=200,210,222,Metal,0.887,1.696,0.794,-1.625,6.338,0.556;SmoothieKeeper_Straw=236,62,72,SmoothPlastic,0.301,0.785,0.130,1.801,5.726,0.940;SmoothieKeeper_White=250,250,246,SmoothPlastic,2.916,2.555,2.460,0.564,5.682,0.130;SmoothieKeeper_Yellow=255,222,72,SmoothPlastic,3.305,1.051,2.357,0.533,4.930,0.067
MarketKeeper|4.57 x 7.43 x 3.19|MarketKeeper_Band=214,56,62,SmoothPlastic,1.874,0.415,1.861,0.023,6.749,-0.350;MarketKeeper_Beak=255,200,66,SmoothPlastic,2.722,1.650,1.837,0.441,4.985,0.671;MarketKeeper_Cream=255,244,220,SmoothPlastic,3.012,6.126,0.975,-0.494,3.993,0.292;MarketKeeper_Eyes=24,24,38,SmoothPlastic,2.966,1.191,0.887,-0.470,6.305,0.159;MarketKeeper_Face=255,176,160,SmoothPlastic,1.658,1.844,1.138,0.288,6.512,0.113;MarketKeeper_Feather=248,248,244,SmoothPlastic,4.252,5.690,2.290,0.043,3.595,-0.402;MarketKeeper_FeatherGrey=206,214,224,SmoothPlastic,4.414,4.482,1.961,0.070,3.330,-0.619;MarketKeeper_Fish=58,132,232,SmoothPlastic,3.813,1.778,0.723,-0.239,6.212,0.179;MarketKeeper_FishDark=34,88,184,SmoothPlastic,4.263,2.027,0.935,-0.163,5.698,0.032;MarketKeeper_Pencil=255,220,60,SmoothPlastic,0.229,0.720,0.328,-0.470,6.931,0.344;MarketKeeper_Pouch=255,138,38,SmoothPlastic,2.891,5.520,2.242,0.321,2.760,0.421;MarketKeeper_PouchLine=232,100,26,SmoothPlastic,1.587,1.170,1.665,0.969,5.045,0.727;MarketKeeper_Straw=238,204,118,SmoothPlastic,2.513,0.996,2.494,0.004,6.784,-0.333;MarketKeeper_StrawDark=212,168,82,SmoothPlastic,1.946,0.840,1.935,0.012,6.879,-0.340;MarketKeeper_Teal=24,158,160,SmoothPlastic,3.240,4.065,2.375,0.000,2.963,-0.382;MarketKeeper_WingTip=62,68,88,SmoothPlastic,3.992,3.156,1.180,-0.145,4.079,-0.100
]==]
local SS = game:GetService("ServerStorage")
local src = SS:FindFirstChild("ShopkeepersKit2Import")
assert(src, "ServerStorage.ShopkeepersKit2Import missing")
local kit = SS:FindFirstChild("ShopkeepersKit")
assert(kit, "ServerStorage.ShopkeepersKit missing: open the right place first")
local others = {}
for _, m in kit:GetChildren() do
	others[m] = true
end

local found = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		found[d.Name] = d
	end
end

local FLIP = CFrame.Angles(0, math.pi, 0)
local report, clean = {}, 0
local function say(...)
	table.insert(report, string.format(...))
end

for line in MANIFEST:gmatch("[^\n]+") do
	local name, want, list = line:match("^(.-)|(.-)|(.+)$")
	local bad = 0
	local parts, frame = {}, nil
	for item in list:gmatch("[^;]+") do
		local part, spec = item:match("^(.-)=(.+)$")
		local s = spec:split(",")
		local p = found[part]
		if not p then
			say("NO PART %s", part)
			bad += 1
			continue
		end
		frame = frame or p.CFrame.Rotation -- every part of the import has the same turn: take it out
		table.insert(parts, {
			src = p,
			color = Color3.fromRGB(tonumber(s[1]), tonumber(s[2]), tonumber(s[3])),
			material = (Enum.Material :: any)[s[4]],
			size = Vector3.new(tonumber(s[5]), tonumber(s[6]), tonumber(s[7])),
			at = Vector3.new(tonumber(s[8]), tonumber(s[9]), tonumber(s[10])),
			cf = frame:Inverse() * p.CFrame,
		})
	end
	if #parts == 0 then
		say("MISSING %s", name)
		continue
	end
	-- where every part must be, against where it is: as imported, or turned half round?
	local function off(turn)
		local sum, shift = 0, nil
		for _, e in parts do
			shift = shift or e.at - (turn * e.cf).Position
			sum += ((turn * e.cf).Position + shift - e.at).Magnitude
		end
		return sum / #parts, shift
	end
	local straight, shift = off(CFrame.identity)
	local turned, shiftTurned = off(FLIP)
	local turn = CFrame.identity
	if turned < straight then
		turn, shift, straight = FLIP, shiftTurned, turned
	end
	if straight > 0.05 then
		say("PLACE %s: parts are %.2f studs off on average", name, straight)
		bad += 1
	end
	local tpl = Instance.new("Model")
	tpl.Name = name
	for _, e in parts do
		if (e.src.Size - e.size).Magnitude > 0.06 then
			say("SIZE %s is %s, should be %s", e.src.Name, tostring(e.src.Size), tostring(e.size))
			bad += 1
		end
		local np = e.src:Clone()
		for _, c in np:GetChildren() do
			c:Destroy()
		end
		np.CFrame = turn * e.cf + shift
		np.Color = e.color
		np.Material = e.material
		np.Transparency = 0
		np.Anchored = true
		np.CanCollide = false
		np.CanTouch = false
		np.CanQuery = false
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		np.Parent = tpl
	end
	tpl.WorldPivot = CFrame.new()
	local was = kit:FindFirstChild(name)
	if was then
		others[was] = nil
		was:Destroy()
	end
	tpl.Parent = kit
	-- facing: the eyes are in front (+Z) of the middle of the model
	local eyes = tpl:FindFirstChild(name .. "_Eyes")
	if eyes and eyes.Position.Z <= 0 then
		say("FACING %s looks to -Z, it must be +Z", name)
		bad += 1
	end
	local box, size = tpl:GetBoundingBox()
	if math.abs(box.Position.Y - size.Y / 2) > 0.05 then
		say("FEET %s: bottom at %.2f, must be 0", name, box.Position.Y - size.Y / 2)
		bad += 1
	end
	say("%s: %d parts, size %.2f x %.2f x %.2f (should be %s), %s", name, #parts, size.X, size.Y, size.Z, want, if bad == 0 then "clean" else bad .. " PROBLEMS")
	clean += if bad == 0 then 1 else 0
end

local kept = 0
for m in others do
	kept += if m.Parent == kit then 1 else 0
end
if clean == 2 then
	src:Destroy()
else
	say("the import is kept in ServerStorage so you can look at it")
end
say("ShopkeepersKit2: %d of 2 keepers clean, %d other models in ShopkeepersKit untouched", clean, kept)
local text = table.concat(report, "\n")
print(text)
return text
