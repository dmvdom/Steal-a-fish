-- Small helpers for building the cartoony UI in code.
local TweenService = game:GetService("TweenService")

local Ui = {}

Ui.FONT = Enum.Font.FredokaOne

function Ui.new(className: string, props: { [string]: any }, children: { Instance }?): any
	local inst = Instance.new(className)
	for k, v in props do
		if k ~= "Parent" then
			(inst :: any)[k] = v
		end
	end
	if children then
		for _, c in children do
			c.Parent = inst
		end
	end
	if props.Parent then
		inst.Parent = props.Parent
	end
	return inst
end

function Ui.corner(radius: number?): UICorner
	return Ui.new("UICorner", { CornerRadius = UDim.new(0, radius or 12) })
end

function Ui.stroke(thickness: number?, color: Color3?): UIStroke
	return Ui.new("UIStroke", {
		Thickness = thickness or 3,
		Color = color or Color3.fromRGB(20, 30, 50),
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
	})
end

function Ui.textStroke(thickness: number?): UIStroke
	return Ui.new("UIStroke", { Thickness = thickness or 2, Color = Color3.fromRGB(15, 20, 35) })
end

function Ui.gradient(top: Color3, bottom: Color3): UIGradient
	return Ui.new("UIGradient", {
		Color = ColorSequence.new(top, bottom),
		Rotation = 90,
	})
end

function Ui.label(props: { [string]: any }): TextLabel
	local defaults = {
		BackgroundTransparency = 1,
		Font = Ui.FONT,
		TextColor3 = Color3.new(1, 1, 1),
		TextScaled = true,
		Text = "",
	}
	for k, v in props do
		if k ~= "StrokeThickness" then
			defaults[k] = v
		end
	end
	local l = Ui.new("TextLabel", defaults)
	Ui.textStroke(props.StrokeThickness).Parent = l
	return l
end

-- A chunky rounded button with a colour gradient and a press animation.
function Ui.button(props: { [string]: any }, color: Color3, onClick: (() -> ())?): TextButton
	local defaults = {
		AutoButtonColor = false,
		BackgroundColor3 = Color3.new(1, 1, 1),
		Font = Ui.FONT,
		TextColor3 = Color3.new(1, 1, 1),
		TextScaled = true,
		Text = "",
	}
	for k, v in props do
		defaults[k] = v
	end
	local b = Ui.new("TextButton", defaults)
	Ui.corner(10).Parent = b
	Ui.stroke(3).Parent = b
	local h, s, v = color:ToHSV()
	Ui.gradient(Color3.fromHSV(h, s * 0.8, math.min(v * 1.15, 1)), Color3.fromHSV(h, s, v * 0.8)).Parent = b
	local pad = Ui.new("UIPadding", {
		PaddingTop = UDim.new(0.15, 0),
		PaddingBottom = UDim.new(0.15, 0),
		PaddingLeft = UDim.new(0.06, 0),
		PaddingRight = UDim.new(0.06, 0),
	})
	pad.Parent = b
	b.TextStrokeTransparency = 0
	b.TextStrokeColor3 = Color3.fromRGB(15, 20, 35)
	local scale = Ui.new("UIScale", { Scale = 1 })
	scale.Parent = b
	b.MouseEnter:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.05 }):Play()
	end)
	b.MouseLeave:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1 }):Play()
	end)
	b.MouseButton1Down:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.06), { Scale = 0.94 }):Play()
	end)
	b.MouseButton1Up:Connect(function()
		TweenService:Create(scale, TweenInfo.new(0.1), { Scale = 1.05 }):Play()
	end)
	if onClick then
		b.Activated:Connect(onClick)
	end
	return b
end

function Ui.panel(props: { [string]: any }, color: Color3?): Frame
	local defaults = {
		BackgroundColor3 = color or Color3.fromRGB(35, 75, 120),
		BorderSizePixel = 0,
	}
	for k, v in props do
		defaults[k] = v
	end
	local f = Ui.new("Frame", defaults)
	Ui.corner(16).Parent = f
	Ui.stroke(4).Parent = f
	return f
end

function Ui.pop(gui: GuiObject)
	local scale = gui:FindFirstChildOfClass("UIScale") or Ui.new("UIScale", { Parent = gui })
	scale.Scale = 0.6
	TweenService:Create(scale, TweenInfo.new(0.35, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()
end

return Ui
