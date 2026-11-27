-- Plays the Blender emotes (shared/BlenderAnims.luau) on every character on this client.
-- The server sets character attributes Emote (clip name, "" = none) + EmoteAt (server time); this
-- writes each joint's Motor6D.Transform right after Roblox's own Animator has run (PreSimulation),
-- blended in and out, so the walk/idle animations keep playing underneath. Works on R15 directly;
-- R6 gets the same clip folded onto its six joints.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Anims = require(ReplicatedStorage.Shared.BlenderAnims)

local CharAnims = {}

local FADE_IN, FADE_OUT = 0.12, 0.2
local LEG_JOINTS = { Root = true, RightHip = true, LeftHip = true, RightKnee = true, LeftKnee = true, RightAnkle = true, LeftAnkle = true }
local R6_NAMES = { Neck = "Neck", RootJoint = "RootJoint", RightShoulder = "Right Shoulder", LeftShoulder = "Left Shoulder", RightHip = "Right Hip", LeftHip = "Left Hip" }

type State = {
	character: Model,
	r6: boolean,
	motors: { [string]: Motor6D },
	clip: string?,
	t0: number,
	weight: number,
	stopping: boolean,
	localUntil: number,
}

local states: { [Model]: State } = {}

local function sample(clip, joint: string, t: number): CFrame?
	local data = clip.Joints[joint]
	if not data then
		return nil
	end
	local stride = if joint == "Root" then 6 else 3
	local n = clip.Frames
	local f = t * clip.Fps
	local f0, f1
	if clip.Loop then
		f = f % n
		f0 = math.floor(f)
		f1 = (f0 + 1) % n
	else
		f = math.clamp(f, 0, n - 1)
		f0 = math.floor(f)
		f1 = math.min(f0 + 1, n - 1)
	end
	local a = f - f0
	local function at(k: number): CFrame
		local i = k * stride + 1
		if stride == 6 then
			return CFrame.new(data[i], data[i + 1], data[i + 2]) * CFrame.Angles(data[i + 3], data[i + 4], data[i + 5])
		end
		return CFrame.Angles(data[i], data[i + 1], data[i + 2])
	end
	return at(f0):Lerp(at(f1), a)
end

local function track(character: Model)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		return
	end
	local r6 = humanoid.RigType == Enum.HumanoidRigType.R6
	local motors = {}
	for _, d in character:GetDescendants() do
		if d:IsA("Motor6D") then
			motors[d.Name] = d
		end
	end
	states[character] = { character = character, r6 = r6, motors = motors, clip = nil, t0 = 0, weight = 0, stopping = false, localUntil = 0 }
end

local function readAttr(s: State)
	if os.clock() < s.localUntil then
		return -- a local emote is playing (it was started here before the server echoed it)
	end
	local name = s.character:GetAttribute("Emote")
	if name and name ~= "" and Anims[name] then
		local at = s.character:GetAttribute("EmoteAt") or workspace:GetServerTimeNow()
		if s.clip ~= name or s.stopping then
			s.weight = if s.clip == name then s.weight else 0
		end
		s.clip = name
		s.t0 = os.clock() - math.max(0, workspace:GetServerTimeNow() - at)
		s.stopping = false
	elseif s.clip then
		s.stopping = true
	end
end

local function watch(character: Model)
	task.defer(function()
		if not character.Parent then
			return
		end
		character:WaitForChild("Humanoid", 10)
		if not character.Parent then
			return
		end
		track(character)
		local s = states[character]
		if not s then
			return
		end
		readAttr(s)
		character:GetAttributeChangedSignal("Emote"):Connect(function()
			readAttr(s)
		end)
		character:GetAttributeChangedSignal("EmoteAt"):Connect(function()
			readAttr(s)
		end)
		character.DescendantAdded:Connect(function(d)
			if d:IsA("Motor6D") then
				s.motors[d.Name] = d
			end
		end)
	end)
end

local function onPlayer(p: Player)
	if p.Character then
		watch(p.Character)
	end
	p.CharacterAdded:Connect(watch)
end
Players.PlayerAdded:Connect(onPlayer)
for _, p in Players:GetPlayers() do
	onPlayer(p)
end

-- Starts an emote on a character right away on this client (used for our own character so
-- it doesn't wait for the server round trip).
function CharAnims.playLocal(character: Model, name: string)
	local s = states[character]
	if not s or not Anims[name] then
		return
	end
	s.weight = if s.clip == name then s.weight else 0
	s.clip = name
	s.t0 = os.clock()
	s.stopping = false
	local clip = Anims[name]
	s.localUntil = os.clock() + (if clip.Loop then 0.5 else clip.Frames / clip.Fps)
end

local function apply(motor: Motor6D?, target: CFrame, w: number)
	if not motor then
		return
	end
	local q = motor.C0.Rotation
	local t = q:Inverse() * target * q
	motor.Transform = motor.Transform:Lerp(t, w)
end

RunService.PreSimulation:Connect(function(dt)
	local now = os.clock()
	for character, s in states do
		if not character.Parent then
			states[character] = nil
			continue
		end
		local name = s.clip
		if not name then
			continue
		end
		local clip = Anims[name]
		local t = now - s.t0
		local length = clip.Frames / clip.Fps
		if not clip.Loop and t >= length then
			s.stopping = true
		end
		if s.stopping then
			s.weight -= dt / FADE_OUT
			if s.weight <= 0 then
				s.weight = 0
				s.clip = nil
				s.stopping = false
				continue
			end
		else
			s.weight = math.min(1, s.weight + dt / FADE_IN)
		end
		local w = s.weight
		local tt = if clip.Loop then t else math.min(t, length)
		local m = s.motors
		if not s.r6 then
			for joint in clip.Joints do
				if clip.Upper and LEG_JOINTS[joint] then
					continue
				end
				local c = sample(clip, joint, tt)
				if c then
					apply(m[joint], c, w)
				end
			end
		else
			local root = sample(clip, "Root", tt) or CFrame.identity
			local waist = sample(clip, "Waist", tt) or CFrame.identity
			local neck = sample(clip, "Neck", tt)
			if not clip.Upper then
				apply(m[R6_NAMES.RootJoint], root * waist, w)
				local rh = sample(clip, "RightHip", tt)
				local lh = sample(clip, "LeftHip", tt)
				if rh then
					apply(m[R6_NAMES.RightHip], waist:Inverse() * rh, w)
				end
				if lh then
					apply(m[R6_NAMES.LeftHip], waist:Inverse() * lh, w)
				end
			end
			if neck then
				apply(m[R6_NAMES.Neck], neck, w)
			end
			local rs = sample(clip, "RightShoulder", tt)
			local ls = sample(clip, "LeftShoulder", tt)
			if rs then
				apply(m[R6_NAMES.RightShoulder], rs, w)
			end
			if ls then
				apply(m[R6_NAMES.LeftShoulder], ls, w)
			end
		end
	end
end)

return CharAnims
