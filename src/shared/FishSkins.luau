-- Colours of the pixel fish. All of them share one picture with 4096 colours (assets/voxel/atlas.png), and every
-- voxel face points at its colour there. So a golden or diamond fish is the same mesh with another picture.
-- The pictures sit in ReplicatedStorage.FishSkins: MeshParts Normal, Golden, Diamond and Cosmic (only their texture
-- counts) and a SurfaceAppearance Rainbow, a light grey picture that takes any tint. A missing picture is no problem:
-- the pieces then get one plain colour each.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FishSkins = {}

local hex = Color3.fromHex
-- dark to light; assets/voxel/skins.py makes the pictures from the same steps
FishSkins.RAMPS = {
	Golden = { hex("5a2c08"), hex("a85a10"), hex("e89a18"), hex("ffcc33"), hex("fff3b0") },
	Diamond = { hex("1c4a78"), hex("3f93c8"), hex("7fd4f2"), hex("c4f3ff"), hex("ffffff") },
	Cosmic = { hex("120a38"), hex("3c1a8c"), hex("8a35e0"), hex("e06cff"), hex("c8f4ff") },
}

-- one colour the way a skin shows it (for glowing pieces: neon has no picture)
function FishSkins.tint(color: Color3, skin: string): Color3
	local ramp = FishSkins.RAMPS[skin]
	if not ramp then
		return color
	end
	local light = (0.3 * color.R + 0.59 * color.G + 0.11 * color.B) ^ 0.8 * (#ramp - 1)
	local i = math.min(math.floor(light), #ramp - 2)
	return ramp[i + 1]:Lerp(ramp[i + 2], light - i)
end

local function find(name: string): Instance?
	local folder = ReplicatedStorage:FindFirstChild("FishSkins")
	return folder and folder:FindFirstChild(name)
end

function FishSkins.isPixel(part: BasePart): boolean
	return part:GetAttribute("Pixel") == true
end

-- give one piece of a pixel fish a skin: "Normal", "Golden", "Diamond", "Cosmic" or "Rainbow"
function FishSkins.apply(part: BasePart, skin: string)
	if part.Material == Enum.Material.Neon then
		part.Color = FishSkins.tint(part.Color, skin)
		return
	end
	local mesh = part :: MeshPart
	local src = find(skin)
	if skin == "Rainbow" then
		if src and not part:FindFirstChild("Rainbow") then
			src:Clone().Parent = part
		elseif not src then
			mesh.TextureContent = Content.none
		end
	elseif src then
		mesh.TextureContent = (src :: MeshPart).TextureContent
	else
		mesh.TextureContent = Content.none
		part.Color = FishSkins.tint(part.Color, skin)
	end
end

-- the moving colours of a rainbow fish; works for every kind of fish part
function FishSkins.hue(part: BasePart, color: Color3)
	local tinted = part:FindFirstChild("Rainbow")
	if tinted then
		(tinted :: SurfaceAppearance).Color = color
	else
		part.Color = color
	end
end

-- one flat colour over the whole piece (white hot, a silhouette). Returns a function that puts everything back.
function FishSkins.flat(part: BasePart, color: Color3): () -> ()
	local old = part.Color
	local tinted = part:FindFirstChild("Rainbow") or part:FindFirstChild("Shade")
	local picture = if FishSkins.isPixel(part) then (part :: MeshPart).TextureContent else nil
	if tinted then
		tinted.Parent = nil
	end
	if picture then
		(part :: MeshPart).TextureContent = Content.none
	end
	part.Color = color
	return function()
		part.Color = old
		if picture then
			(part :: MeshPart).TextureContent = picture
		end
		if tinted then
			tinted.Parent = part
		end
	end
end

return FishSkins
