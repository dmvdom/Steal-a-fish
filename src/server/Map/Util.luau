-- Small part-building helpers shared by the map builders.
local Util = {}

-- Roblox stops a script that runs too long without a pause, and the whole map is far more work than
-- that on a slow or busy machine. So a thread that builds a big piece calls startPacing(), and until
-- stopPacing() every part it makes may take a short break (one frame, at most every PACE seconds of
-- work). Other threads never pause here, so runtime code can use P / D as before.
local PACE = 0.4
local paced: { [thread]: number } = {} -- thread -> when it last took a break

function Util.startPacing()
	paced[coroutine.running()] = os.clock()
end

function Util.stopPacing()
	paced[coroutine.running()] = nil
end

-- take a break if this thread has worked long enough (call it in loops that clone models)
function Util.breathe()
	if next(paced) == nil then
		return
	end
	local me = coroutine.running()
	local last = paced[me]
	if last and os.clock() - last > PACE then
		task.wait()
		paced[me] = os.clock()
	end
end

-- P{ Name=, Size=, Position=/CFrame=, Color=, Material=, Class=, Parent=, ... }
function Util.P(props: { [string]: any }): BasePart
	Util.breathe()
	local p = Instance.new(props.Class or "Part") :: BasePart
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Material = Enum.Material.SmoothPlastic
	for k, v in props do
		if k ~= "Class" and k ~= "Parent" then
			(p :: any)[k] = v
		end
	end
	p.Parent = props.Parent
	return p
end

-- Decoration part: no collision, no shadow.
function Util.D(props: { [string]: any }): BasePart
	props.CanCollide = props.CanCollide or false
	if props.CastShadow == nil then
		props.CastShadow = false
	end
	return Util.P(props)
end

-- A cube of size s sitting on height y.
function Util.cube(f: Instance, x: number, y: number, z: number, s: number, color: Color3, mat: Enum.Material?, collide: boolean?): BasePart
	return Util.D({ Size = Vector3.new(s, s, s), Position = Vector3.new(x, y + s / 2, z), Color = color, Material = mat or Enum.Material.SmoothPlastic, CanCollide = collide or false, Parent = f })
end

-- Blocky rock cluster.
function Util.rock(f: Instance, x: number, y: number, z: number, s: number, color: Color3, mat: Enum.Material?)
	local m = mat or Enum.Material.Slate
	Util.cube(f, x, y, z, s, color, m, true)
	Util.cube(f, x + s * 0.45, y, z + s * 0.2, s * 0.6, color:Lerp(Color3.new(0, 0, 0), 0.15), m, true)
	Util.cube(f, x - s * 0.3, y + s * 0.5, z - s * 0.2, s * 0.5, color:Lerp(Color3.new(1, 1, 1), 0.1), m, true)
end

-- Text on a part face.
function Util.surfaceText(part: BasePart, face: Enum.NormalId, text: string, color: Color3, pixelsPerStud: number, rotation: number?): TextLabel
	local sg = Instance.new("SurfaceGui")
	sg.Face = face
	sg.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	sg.PixelsPerStud = pixelsPerStud
	sg.LightInfluence = 0
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(1, 1)
	t.BackgroundTransparency = 1
	t.Font = Enum.Font.FredokaOne
	t.TextScaled = true
	t.TextColor3 = color
	t.TextStrokeTransparency = 0
	t.Rotation = rotation or 0
	t.Text = text
	local pad = Instance.new("UIPadding")
	pad.PaddingTop = UDim.new(0.08, 0)
	pad.PaddingBottom = UDim.new(0.08, 0)
	pad.Parent = t
	t.Parent = sg
	sg.Parent = part
	return t
end

-- A copy of a model that is already in the place (ReplicatedStorage or ServerStorage, `folder`), scaled so
-- its widest side is `width` studs, as pure decoration. nil when the model is not there.
function Util.prop(folder: string, name: string, width: number, cf: CFrame, parent: Instance, as: string?): Model?
	local f = game:GetService("ReplicatedStorage"):FindFirstChild(folder) or game:GetService("ServerStorage"):FindFirstChild(folder)
	local tpl = f and f:FindFirstChild(name)
	if not (tpl and tpl:IsA("Model")) then
		return nil
	end
	Util.breathe()
	local m = tpl:Clone()
	local _, size = m:GetBoundingBox()
	m:ScaleTo(m:GetScale() * width / math.max(size.X, size.Z))
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored, p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = true, false, false, false, false
		end
	end
	m.Name = as or name
	m:PivotTo(cf)
	m.Parent = parent
	return m
end

function Util.folder(name: string, parent: Instance): Folder
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = parent
	return f
end

return Util
