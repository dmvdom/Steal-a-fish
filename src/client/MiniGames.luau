-- Mini-game UI and effects: join invite, countdown, timer + leaderboard, hearts,
-- falling sharks for Shark Dodge, knockback when hit.
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local FishBuilder = require(Shared.FishBuilder)
local Mobs = require(Shared.Mobs)
local Ui = require(script.Parent.Ui)
local Store = require(script.Parent.Store)
local Hud = require(script.Parent.Hud)

local player = Players.LocalPlayer
local remote = Store.Remotes:WaitForChild("MiniGame") :: RemoteEvent

local gui = Ui.new("ScreenGui", { Name = "MiniGames", ResetOnSpawn = false, DisplayOrder = 8, Parent = player:WaitForChild("PlayerGui") })

-- Invite card
local invite = Ui.panel({ AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -16, 0.55, 0), Size = UDim2.fromOffset(300, 150), Visible = false, Parent = gui }, Color3.fromRGB(40, 30, 90))
local inviteTitle = Ui.label({ Position = UDim2.new(0, 12, 0, 8), Size = UDim2.new(1, -24, 0, 30), TextColor3 = Color3.fromRGB(255, 220, 90), Text = "MINI-GAME!", Parent = invite })
local inviteSub = Ui.label({ Position = UDim2.new(0, 12, 0, 40), Size = UDim2.new(1, -24, 0, 40), Parent = invite })
local yes = Ui.button({ Position = UDim2.new(0, 12, 1, -58), Size = UDim2.new(0.5, -18, 0, 46), Text = "JOIN" }, Color3.fromRGB(80, 200, 90), function()
	remote:FireServer("join")
end)
yes.Parent = invite
Ui.button({ Position = UDim2.new(0.5, 6, 1, -58), Size = UDim2.new(0.5, -18, 0, 46), Text = "NO" }, Color3.fromRGB(220, 80, 70), function()
	invite.Visible = false
end).Parent = invite

-- In-game panel
local panel = Ui.panel({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 16, 0.6, 0), Size = UDim2.fromOffset(230, 260), Visible = false, Parent = gui }, Color3.fromRGB(25, 35, 70))
local gameTitle = Ui.label({ Position = UDim2.new(0, 10, 0, 6), Size = UDim2.new(1, -20, 0, 28), TextColor3 = Color3.fromRGB(255, 220, 90), Parent = panel })
local timer = Ui.label({ Position = UDim2.new(0, 10, 0, 34), Size = UDim2.new(1, -20, 0, 24), Parent = panel })
local hearts = Ui.label({ Position = UDim2.new(0, 10, 0, 58), Size = UDim2.new(1, -20, 0, 26), TextColor3 = Color3.fromRGB(255, 90, 110), Parent = panel })
local board = Ui.new("Frame", { BackgroundTransparency = 1, Position = UDim2.new(0, 10, 0, 88), Size = UDim2.new(1, -20, 1, -96), Parent = panel })
Ui.new("UIListLayout", { Padding = UDim.new(0, 2), Parent = board })

local big = Ui.label({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.4), Size = UDim2.fromOffset(400, 120), TextColor3 = Color3.fromRGB(255, 230, 90), StrokeThickness = 4, Visible = false, Parent = gui })

local inviteToken = 0

local function setBoard(rows)
	for _, c in board:GetChildren() do
		if c:IsA("TextLabel") then
			c:Destroy()
		end
	end
	for i, r in rows do
		if i > 6 then
			break
		end
		Ui.label({ Size = UDim2.new(1, 0, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, Text = string.format("%d. %s  %s", i, r.name, tostring(r.value)), Parent = board })
	end
end

local function fallingShark(target: Vector3)
	local m = FishBuilder.buildSpec(Mobs.spec("Great White Shark"), "Normal", 1.4)
	local root = m.PrimaryPart :: BasePart
	local start = CFrame.new(target + Vector3.new(0, 45, 0)) * CFrame.Angles(math.rad(-80), math.random() * 6, 0)
	m:PivotTo(start)
	m.Parent = workspace
	local cfv = Instance.new("CFrameValue")
	cfv.Value = start
	cfv.Changed:Connect(function(cf)
		m:PivotTo(cf)
	end)
	local tween = TweenService:Create(cfv, TweenInfo.new(0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { Value = CFrame.new(target + Vector3.new(0, 3, 0)) * start.Rotation })
	tween:Play()
	tween.Completed:Connect(function()
		local ring = Instance.new("Part")
		ring.Anchored = true
		ring.CanCollide = false
		ring.CanQuery = false
		ring.Material = Enum.Material.Neon
		ring.Color = Color3.fromRGB(200, 240, 255)
		ring.Size = Vector3.new(2, 0.3, 2)
		ring.CFrame = CFrame.new(target + Vector3.new(0, 0.5, 0))
		ring.Parent = workspace
		TweenService:Create(ring, TweenInfo.new(0.5), { Size = Vector3.new(18, 0.3, 18), Transparency = 1 }):Play()
		Debris:AddItem(ring, 0.6)
		task.delay(0.4, function()
			cfv:Destroy()
			m:Destroy()
		end)
	end)
	root.Anchored = true
end

remote.OnClientEvent:Connect(function(kind, info)
	if kind == "invite" then
		inviteToken += 1
		local my = inviteToken
		invite.Visible = true
		yes.Visible = true
		inviteTitle.Text = "MINI-GAME: " .. string.upper(info.game)
		task.spawn(function()
			for t = info.seconds, 1, -1 do
				if my ~= inviteToken or not invite.Visible then
					return
				end
				inviteSub.Text = "Join for gems! Starting in " .. t .. "s"
				task.wait(1)
			end
			if my == inviteToken then
				invite.Visible = false
			end
		end)
	elseif kind == "joined" then
		yes.Visible = false
		inviteSub.Text = "You're in! Get ready..."
	elseif kind == "closed" then
		invite.Visible = false
	elseif kind == "start" then
		invite.Visible = false
		panel.Visible = true
		gameTitle.Text = string.upper(info.game)
		hearts.Visible = info.game == "Shark Dodge"
		hearts.Text = "Hearts: 3"
		setBoard({})
		task.spawn(function()
			big.Visible = true
			for _, t in { "3", "2", "1", "GO!" } do
				big.Text = t
				Ui.pop(big)
				task.wait(0.75)
			end
			big.Visible = false
		end)
	elseif kind == "state" then
		timer.Text = string.format("Time left: %ds", math.max(0, math.ceil(info.timeLeft)))
		if info.hearts then
			hearts.Text = "Hearts: " .. string.rep("<3 ", info.hearts)
		end
		if info.game == "Keep the Pearl" then
			hearts.Visible = true
			hearts.Text = if info.holder then "Pearl: " .. info.holder else "Pearl is loose!"
		end
		setBoard(info.board or {})
	elseif kind == "slam" then
		for _, pos in info.targets do
			fallingShark(pos)
		end
	elseif kind == "hit" then
		Hud.notify("OUCH! " .. info.hearts .. " hearts left", Color3.fromRGB(255, 90, 90), "big")
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if root and humanoid and info.from then
			local away = Vector3.new(root.Position.X - info.from.X, 0, root.Position.Z - info.from.Z)
			if away.Magnitude < 0.1 then
				away = Vector3.new(1, 0, 0)
			end
			humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
			task.defer(function()
				root.AssemblyLinearVelocity = away.Unit * 45 + Vector3.new(0, 35, 0)
			end)
		end
	elseif kind == "pearl" then
		Hud.notify(info.holder .. " has the pearl!", Color3.fromRGB(255, 245, 200))
	elseif kind == "ended" then
		panel.Visible = false
	end
end)

return {}
