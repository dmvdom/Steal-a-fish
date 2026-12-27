-- Makes every fish swim. Each model is read once into a "rig": a chain of joints down the body (or
-- out along the wings, arms and legs) plus the parts that ride on each piece. How it moves is worked
-- out from its limb names and proportions, and from shared/FishMoves for the special ones:
--   fish, shark, burst     - a wave runs from nose to tail and grows on the way (sharks slow with a still
--                            head, sailfish quick and stiff); the head swings a little against it
--   eel, serpent, drake    - long bodies: the whole body waves; dragons go up and down with it as well
--   ring                   - a serpent with its tail in its mouth: the wave leaves both ends alone
--   coil, snail            - pieces slide into each other and out again: a spring, a creeping foot
--   whale, flat, steed     - the same wave, up and down ("SpineV" limbs); steeds gallop with their forelegs
--   plesio                 - a long neck over a quiet body, flippers row
--   stiff                  - puffers and boxfish: the body holds still, a quick little tail and fins do the work
--   upright, stand         - seahorses: a gentle curl in the tail, the back fin flutters; shrimp that stand up
--   ray, moth, keeper      - wings: a wave runs out to the tip; a moth's whole wings beat
--   turtle, penguin        - big front flippers row or beat, the back ones paddle
--   crab / lobster / walker / golem / shrimp / axolotl - legs patter, stomp, flutter or paddle
--   octopus / jelly / squid / cape / star - arms gather and spread in pulses, the body goes with each push
--   roller, cart, float, sit, twin, ... - stiff bodies that live by what FishMoves gives them:
--   RIDES (something the whole body does all the time) and ACTS (a trick now and then).
--   sway     - old front-view pixel models without limbs
-- Turning opens gaps between chunky pieces, so every joint also pulls its piece in a little ("tuck").
--
-- In the world: tag a model "TankFish" or "FollowerFish", or call Animator.register(model). The parts
-- are anchored and unwelded locally and posed around the model's PrimaryPart every frame.
--   Attributes read each frame: SwimSpeed (tail beats; 1 = asleep, 3.2 = calm, 7.5 = chasing) and
--   SwimTurn (radians a second, + = turning left). Without SwimSpeed both come from how the root moves.
-- In a menu (ViewportFrame): local p = Animator.poser(model); then every frame
--   p:step(dt, baseCFrame, speed?, turn?)   -- same units; speed defaults to a calm 3.2
-- BigTankView drives its own fish: Animator.rig, Animator.pose, Animator.act, Animator.flush.
local RunService = game:GetService("RunService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FishMoves = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("FishMoves")) :: any
local FishSize = require(ReplicatedStorage.Shared.FishSize)

local Animator = {}

local RANGE = 140 -- models further away than this hold still
local CALM = 3.2 -- the default SwimSpeed

local sin, cos, abs, atan, atan2, exp, sqrt = math.sin, math.cos, math.abs, math.atan, math.atan2, math.exp, math.sqrt
local clamp, max, min, floor = math.clamp, math.max, math.min, math.floor
local angles, orient, axisAngle = CFrame.Angles, CFrame.fromOrientation, CFrame.fromAxisAngle
local vec = Vector3.new
local PI, TAU = math.pi, 2 * math.pi

-- rate = tail beats per unit of SwimSpeed, fin = how busy the small fins are.
-- Travelling wave: the body line at s (0 nose .. 1 tail tip) swings (a0 + a1 s + a2 s^2) body lengths,
-- k radians behind the nose per body length. `direct` gaits set each piece's angle instead:
-- (b0 + b1 s^p) radians.
--   rise    - a wave up and down on top (body lengths), at half the beat
--   squash  - pieces slide into each other by this share of their length, front to back
--   glide   - every few strokes it rests, swinging this much less
--   closed  - the wave dies away at both ends        bow - how much it bends into turns (else 1)
local GAITS: { [string]: { [string]: any } } = {
	fish = { rate = 1.35, fin = 1, glide = 0.25, k = 5, a0 = 0.024, a1 = -0.09, a2 = 0.2 },
	shark = { rate = 1, fin = 0.45, glide = 0.4, k = 4.4, a0 = 0.013, a1 = -0.07, a2 = 0.175 },
	burst = { rate = 1.7, fin = 0.6, glide = 0.6, k = 4.4, a0 = 0.008, a1 = -0.07, a2 = 0.165 },
	eel = { rate = 0.95, fin = 1, k = 8.2, a0 = 0.02, a1 = -0.015, a2 = 0.09 },
	serpent = { rate = 0.8, fin = 0.8, k = 7, a0 = 0.022, a1 = -0.01, a2 = 0.07, rise = 0.02 },
	drake = { rate = 1, fin = 1, k = 5.5, a0 = 0.014, a1 = -0.05, a2 = 0.13, rise = 0.012 },
	axolotl = { rate = 1.05, fin = 1, k = 6, a0 = 0.02, a1 = -0.06, a2 = 0.15 },
	ring = { rate = 0.6, fin = 0.6, k = 6.3, a0 = 0.024, a1 = 0, a2 = 0, closed = true, bow = 0 },
	plesio = { rate = 0.75, fin = 0.6, glide = 0.3, k = 4, a0 = 0.03, a1 = -0.1, a2 = 0.13 },
	coil = { rate = 1, fin = 1, k = 5.5, a0 = 0.012, a1 = -0.02, a2 = 0.05, squash = 0.3 },
	portal = { rate = 0.9, fin = 1, k = 5, a0 = 0.012, a1 = 0, a2 = 0, bow = 0 },
	coaster = { rate = 1, fin = 1, k = 3, direct = true, b0 = 0, b1 = 0.16, p = 4, bow = 0 },
	whale = { rate = 0.8, fin = 0.6, glide = 0.55, k = 3.6, a0 = 0.014, a1 = -0.075, a2 = 0.165, vertical = true },
	flat = { rate = 1, fin = 1.4, k = 6, a0 = 0.012, a1 = -0.02, a2 = 0.09, vertical = true },
	steed = { rate = 0.9, fin = 0.8, glide = 0.2, k = 4, a0 = 0.012, a1 = -0.05, a2 = 0.12, vertical = true },
	seal = { rate = 0.8, fin = 0.7, glide = 0.5, k = 3.6, a0 = 0.008, a1 = -0.05, a2 = 0.12, vertical = true },
	stiff = { rate = 2.3, fin = 2.2, k = 1.6, direct = true, b0 = -0.05, b1 = 0.5, p = 3 },
	saucer = { rate = 1.4, fin = 1.4, k = 1.6, direct = true, b0 = 0, b1 = 0.24, p = 3 },
	dancer = { rate = 0.9, fin = 1, k = 2.4, direct = true, b0 = 0.05, b1 = 0.2, p = 1 },
	roller = { rate = 1, fin = 1, k = 1, direct = true, b0 = 0, b1 = 0.2, p = 4 },
	snail = { rate = 0.75, fin = 1, k = 4.6, direct = true, b0 = 0, b1 = 0, p = 1, squash = 0.3 },
	upright = { rate = 0.9, fin = 2.6, k = 2.6, direct = true, b0 = 0.03, b1 = 0.3, p = 2, vertical = true },
	carousel = { rate = 0.7, fin = 2, k = 2.2, direct = true, b0 = 0, b1 = 0.16, p = 3, vertical = true },
	stand = { rate = 0.9, fin = 1, k = 2, direct = true, b0 = 0.02, b1 = 0.16, p = 1.5, vertical = true },
	cart = { rate = 1, fin = 1, k = 1, direct = true, b0 = 0.035, b1 = -0.035, p = 1, vertical = true },
	lobster = { rate = 1, fin = 1, k = 1.2, direct = true, b0 = 0, b1 = 0.26, p = 2, vertical = true },
	walker = { rate = 1.1, fin = 0.8 },
	golem = { rate = 0.55, fin = 0.7, k = 1, direct = true, b0 = 0, b1 = 0.1, p = 2, vertical = true },
	shrimp = { rate = 2.2, fin = 1.4, k = 1.6, direct = true, b0 = 0.02, b1 = 0.2, p = 1.6, vertical = true },
	ray = { rate = 0.85, fin = 0.8, glide = 0.35 },
	moth = { rate = 1.5, fin = 1 },
	keeper = { rate = 0.5, fin = 0.8 },
	turtle = { rate = 0.7, fin = 0.8, glide = 0.4 },
	penguin = { rate = 1.1, fin = 1, glide = 0.5 },
	crab = { rate = 1.7, fin = 0.8 },
	octopus = { rate = 0.75, fin = 1 },
	jelly = { rate = 0.7, fin = 1 },
	cape = { rate = 0.75, fin = 1.4 },
	squid = { rate = 0.9, fin = 1.6, k = 3, a0 = 0.004, a1 = -0.015, a2 = 0.045 },
	monster = { rate = 0.6, fin = 0.8 },
	star = { rate = 0.5, fin = 0.6 },
	spinner = { rate = 0.6, fin = 0.8 },
	otter = { rate = 0.8, fin = 0.9 },
	sit = { rate = 0.6, fin = 0.7 },
	float = { rate = 0.6, fin = 1.6 },
	twin = { rate = 0.8, fin = 1 },
	sway = { rate = 1, fin = 1 },
	still = { rate = 1, fin = 1 },
}
-- which way the arms of these creatures move, whatever their shape says
local ARM_STYLE = { squid = "jelly", cape = "jelly", spinner = "star", monster = "claw", stand = "claw", roller = "claw", crab = "claw", walker = "claw", lobster = "claw", star = "star" }

type Box = { c: Vector3, h: Vector3 }
type Info = { part: BasePart, rel: CFrame, c: Vector3, h: Vector3, name: string, limb: string?, seg: number, w: number }
export type Rig = { [string]: any }

-- small ones are quick, giants take their time: how fast everything goes for a fish this many studs long
local function tempoOf(studs: number, mv: any): number
	return clamp((3.2 / max(studs, 0.1)) ^ 0.35, 0.5, 1.35) * (mv.pace or 1)
end

---------------------------------------------------------------------------
-- Whole-body movement. Both kinds write numbers into the rig, which `solve` turns into a pose:
--   mX, mY, mZ - shift, in body lengths (+x its right, +y up, +z back)
--   mP, mW, mR - nose up, turn left, lean left (radians)
--   hP, hW     - the same for the head alone (fish with a neck joint; others use the whole body)
--   flare      - side fins up and out              wag   - times the usual swing
--   lift       - arms out (+) or together (-)      aL, aR - first two arms up (radians)
--   puff       - 0..1 blown up (tanks only)
--   curl       - pieces pushed into each other     beat  - how much faster it beats
---------------------------------------------------------------------------
type Motion = (r: Rig, t: number, bump: number) -> ()

-- all the time; t = seconds, slower for big ones
local RIDES: { [string]: Motion } = {
	ghost = function(r, t)
		r.mX, r.mY, r.mR = 0.035 * sin(t * 0.7), 0.035 * sin(t * 1.4), 0.09 * sin(t * 0.7 + 0.6)
	end,
	float = function(r, t)
		r.mY, r.mP, r.mR = 0.03 * sin(t * 1.1), 0.05 * sin(t * 0.8), 0.06 * sin(t * 0.63)
	end,
	hover = function(r, t)
		r.mY, r.mR = 0.022 * sin(t * 1.3), 0.03 * sin(t * 0.7)
	end,
	swell = function(r, t) -- a ship on the waves
		r.mY, r.mP, r.mR = 0.018 * sin(t * 1.2), 0.05 * sin(t * 1.2 - 1.2), 0.07 * sin(t * 0.9)
	end,
	doze = function(r, t) -- breathing slowly, sinking a little, coming up
		r.mY, r.mP, r.mR = 0.02 * sin(t * 0.8), 0.05 * sin(t * 0.8 + 1) - 0.03, 0.05 * sin(t * 0.4)
	end,
	wobble = function(r, t)
		r.mR, r.mP = 0.1 * sin(t * 2.3), 0.04 * sin(t * 1.7)
	end,
	coin = function(r, t) -- a plate that never quite settles
		r.mP, r.mR = 0.08 * cos(t * 1.7), 0.08 * sin(t * 1.7)
	end,
	waddle = function(r)
		r.mR, r.mY = 0.09 * r.amp * sin(r.phase), 0.012 * abs(cos(r.phase))
	end,
	dance = function(r, t)
		r.mR, r.mX, r.mW = 0.07 * sin(t * 2.4), 0.02 * sin(t * 2.4), 0.14 * sin(t * 1.2)
	end,
	bounce = function(r, t) -- light on its feet
		local up = abs(sin(t * 3.4))
		r.mY, r.mR, r.mX = 0.035 * up, 0.05 * sin(t * 3.4), 0.025 * sin(t * 1.7)
	end,
	carousel = function(r, t)
		r.mY = 0.055 * sin(t * 1.5)
	end,
	rattle = function(r, t) -- wheels over pebbles, more when it drives fast
		local k = clamp(r.speed / 5, 0.15, 1)
		r.mY, r.mR, r.mP = 0.006 * k * (1 + sin(t * 21)), 0.016 * k * sin(t * 13), 0.014 * k * sin(t * 17)
	end,
	coaster = function(r, t) -- slowly up, quickly down
		local a = t * 1.1 + 0.6 * sin(t * 1.1)
		r.mP, r.mY = 0.1 * sin(a), 0.03 * sin(a - 1)
	end,
	balance = function(r, t)
		r.mR, r.mX, r.hP = 0.045 * sin(t * 1.9), -0.02 * sin(t * 1.9), 0.05 * sin(t * 2.7)
	end,
	cradle = function(r, t)
		r.mR, r.mY = 0.045 * sin(t * 0.9), 0.008 * sin(t * 1.8)
	end,
	sleepwalk = function(r, t)
		r.mP, r.mR, r.mY = 0.05 * sin(t * 0.7) - 0.04, 0.09 * sin(t * 0.9), 0.014 * sin(t * 1.8)
	end,
	rock = function(r, t)
		r.mR, r.mY = 0.2 * sin(t * 0.8), 0.015 * sin(t * 1.6)
	end,
	orbit = function(r, t) -- two fish round one another, nose to tail, for ever
		r.mR = -t * 0.9
	end,
}

-- one full turn that starts and ends softly
local function turn(u: number): number
	return TAU * u * u * (3 - 2 * u)
end

-- now and then; u = 0..1 through the trick, b = a smooth 0-1-0. `big` ones need room and are left out in menus.
local ACTS: { [string]: { dur: number, big: boolean?, run: Motion } } = {
	-- small things everybody does
	look = { dur = 2.2, run = function(r, u, b)
		r.hW += 0.17 * sin(TAU * u) * (0.4 + 0.6 * b)
		r.hP += 0.04 * b
	end },
	flick = { dur = 0.7, run = function(r, u, b)
		r.flare += 0.9 * b * abs(sin(TAU * u))
		r.mR += 0.05 * sin(TAU * u)
	end },
	-- happy and shy
	wiggle = { dur = 1.3, run = function(r, u, b)
		r.wag += 0.5 * b
		r.beat += 1.2 * b
		r.mR += 0.12 * sin(TAU * 2 * u) * b
	end },
	nod = { dur = 1.4, run = function(r, u, b)
		r.hP += 0.13 * sin(TAU * 2 * u) * b
	end },
	shake = { dur = 1, run = function(r, u, b)
		r.hW += 0.13 * sin(TAU * 3 * u) * b
	end },
	peek = { dur = 2.6, run = function(r, u, b) -- ducks away, then comes up for a look
		local d = if u < 0.45 then sin(PI * u / 0.45) else 0
		local k = if u > 0.45 then sin(PI * (u - 0.45) / 0.55) else 0
		r.mY += -0.035 * d + 0.03 * k
		r.curl += 0.5 * d
		r.lift -= 0.8 * d
		r.hP += 0.1 * k - 0.05 * d
		r.hW += 0.12 * k * sin(TAU * 2 * u)
	end },
	yawn = { dur = 3, run = function(r, _u, b)
		r.hP += 0.16 * b
		r.mP += 0.07 * b
		r.flare += 0.5 * b
		r.wag -= 0.5 * b
	end },
	hop = { dur = 0.9, run = function(r, u, b)
		r.mY += 0.12 * sin(PI * u) - 0.03 * sin(PI * min(u * 4, 1))
		r.mP += 0.14 * sin(TAU * u)
		r.flare += 0.8 * b
	end },
	bow = { dur = 2.4, run = function(r, _u, b)
		r.mP -= 0.24 * b
		r.hP -= 0.08 * b
		r.flare += 0.5 * b
		r.aL += 0.35 * b
	end },
	salute = { dur = 2, run = function(r, _u, b)
		r.mP += 0.22 * b
		r.flare += 0.9 * b
		r.lift += 0.5 * b
		r.aR += 0.4 * b
	end },
	wave = { dur = 2.2, run = function(r, u, b)
		r.aR += (0.3 + 0.16 * sin(TAU * 4 * u)) * b
		r.mR += 0.05 * b
	end },
	puff = { dur = 2.6, run = function(r, u, b)
		local k = clamp(min(u * 6, (1 - u) * 2.5), 0, 1)
		r.puff = k * k * (3 - 2 * k)
		r.flare += 0.9 * k
		r.mR += 0.05 * sin(TAU * 3 * u) * b
		r.wag -= 0.4 * k
	end },
	flare = { dur = 2, run = function(r, u, b)
		r.flare += b + 0.15 * sin(TAU * 5 * u) * b
		r.lift += 0.7 * b
		r.hP += 0.06 * b
	end },
	dance = { dur = 2.4, run = function(r, u, b)
		r.mR += 0.14 * sin(TAU * 3 * u) * b
		r.mY += 0.025 * abs(sin(TAU * 3 * u)) * b
		r.aL += 0.3 * max(0, sin(TAU * 3 * u)) * b
		r.aR += 0.3 * max(0, -sin(TAU * 3 * u)) * b
	end },
	preen = { dur = 3.4, run = function(r, u, b) -- turns this way and that before the mirror
		r.mW += 0.3 * sin(TAU * u) * b
		r.mR += 0.07 * sin(TAU * u + 1) * b
		r.mP += 0.04 * b
	end },
	-- hunters
	bite = { dur = 1.3, run = function(r, u, b)
		local back, go = sin(PI * min(u / 0.4, 1)), sin(PI * clamp((u - 0.32) / 0.5, 0, 1))
		r.mZ += 0.035 * back - 0.11 * go
		r.hP += 0.16 * back - 0.1 * go
		r.wag += 0.35 * b
		r.beat += 1.4 * go
	end },
	gulp = { dur = 2.6, run = function(r, u, b)
		r.hP += 0.15 * sin(PI * min(u * 1.6, 1)) - 0.07 * sin(PI * clamp(u * 1.6 - 0.6, 0, 1))
		r.mZ -= 0.05 * b
		r.wag -= 0.3 * b
	end },
	strike = { dur = 1.6, run = function(r, u) -- draws itself together like a spring, then shoots out
		local back, go = sin(PI / 2 * min(u / 0.5, 1)) * (1 - clamp((u - 0.5) / 0.12, 0, 1)), sin(PI * clamp((u - 0.5) / 0.5, 0, 1))
		r.curl += 0.9 * back
		r.mZ += -0.12 * go
		r.hP += 0.12 * back - 0.05 * go
		r.wag += 0.3 * back
	end },
	roar = { dur = 2.2, run = function(r, u, b)
		r.hP += 0.17 * b
		r.mP += 0.09 * b
		r.hW += 0.03 * sin(TAU * 9 * u) * b
		r.flare += 0.9 * b
		r.lift += 0.7 * b
		r.aL += 0.35 * b
		r.aR += 0.35 * b
	end },
	joust = { dur = 1.8, run = function(r, u) -- lifts its spear, lowers it, charges
		local up, go = sin(PI * min(u / 0.45, 1)), sin(PI * clamp((u - 0.4) / 0.6, 0, 1))
		r.mP += 0.13 * up
		r.mZ += 0.03 * up - 0.13 * go
		r.beat += 2 * go
		r.wag += 0.25 * go
	end },
	surge = { dur = 1.6, run = function(r, u)
		local go = sin(PI * clamp((u - 0.2) / 0.8, 0, 1))
		r.mZ += 0.03 * sin(PI * min(u / 0.3, 1)) - 0.12 * go
		r.beat += 2.4 * go
		r.flare -= 0.4 * go
		r.mR += 0.03 * sin(TAU * 8 * u) * go
	end },
	sweep = { dur = 2.4, run = function(r, u, b) -- nose to the ground, left and right
		r.mP -= 0.07 * b
		r.hW += 0.2 * sin(TAU * 1.5 * u) * b
	end },
	search = { dur = 2.8, run = function(r, u, b) -- looks in steps: here, there, up
		local k = floor(u * 5)
		local e = min((u * 5 - k) * 3, 1)
		e = e * e * (3 - 2 * e)
		local from, to = sin(k * 2.4), sin((k + 1) * 2.4)
		r.hW += 0.18 * (from + (to - from) * e) * b
		r.hP += 0.07 * sin(k * 1.7) * b
	end },
	quarrel = { dur = 2, run = function(r, u, b) -- two heads that want different things
		r.mW += 0.2 * sin(TAU * 3 * u) * b
		r.hW -= 0.15 * sin(TAU * 3 * u + 0.8) * b
		r.wag += 0.3 * b
	end },
	-- electric, cold, broken
	zap = { dur = 1.2, run = function(r, u, b)
		r.mR += 0.05 * sin(TAU * 11 * u) * b
		r.mX += 0.008 * sin(TAU * 13 * u) * b
		r.flare += 0.7 * b
		r.lift += 0.9 * b
		r.beat += 1.5 * b
	end },
	shiver = { dur = 1.3, run = function(r, u, b)
		r.mR += 0.045 * sin(TAU * 10 * u) * b
		r.curl += 0.35 * b
		r.flare -= 0.4 * b
	end },
	rattle = { dur = 1.5, run = function(r, u, b)
		r.hW += 0.07 * sin(TAU * 7 * u) * b
		r.mR += 0.06 * sin(TAU * 6 * u) * b
		r.wag += 0.35 * b
	end },
	shakeoff = { dur = 1.8, run = function(r, u, b) -- a wet dog
		r.mR += 0.17 * sin(TAU * 5 * u) * b
		r.hW += 0.06 * sin(TAU * 5 * u + 1) * b
	end },
	glitch = { dur = 0.8, run = function(r, u) -- jumps about in steps
		local k = floor(u * 8)
		if k < 7 then
			r.mX += 0.05 * sin(k * 5.1)
			r.mY += 0.035 * sin(k * 7.7)
			r.mZ += 0.05 * sin(k * 3.3)
			r.mR += 0.12 * sin(k * 2.9)
		end
	end },
	haunt = { dur = 3, run = function(r, u, b)
		r.mX += 0.07 * sin(TAU * u) * b
		r.mR += 0.22 * sin(TAU * u) * b
		r.hP += 0.1 * b
		r.flare += 0.6 * b
	end },
	tick = { dur = 2, run = function(r, u, b) -- winds down, then goes on
		r.mR += 0.07 * (floor(u * 8) % 2 * 2 - 1) * b
		r.beat -= 0.9 * b
	end },
	rewind = { dur = 2.4, run = function(r, u, b) -- time runs backwards for a moment
		r.beat -= 4 * b
		r.mZ += 0.08 * b
		r.mR += 0.05 * (floor(u * 12) % 2 * 2 - 1) * b
	end },
	-- giants
	slap = { dur = 2, run = function(r, u, b)
		local up, down = sin(PI * min(u / 0.55, 1)), sin(PI * clamp((u - 0.5) / 0.5, 0, 1))
		r.mP += -0.13 * up + 0.09 * down
		r.wag += 0.5 * b
	end },
	breach = { dur = 2.8, run = function(r, u, b) -- a leap out of deep water, on the spot
		r.mP += 0.3 * sin(PI * min(u * 1.5, 1)) - 0.2 * sin(PI * clamp(u * 1.6 - 0.6, 0, 1))
		r.mY += 0.09 * b
		r.mR += 0.12 * b
		r.flare += 0.8 * b
		r.wag += 0.25 * b
	end },
	sing = { dur = 3.6, run = function(r, u, b)
		r.mP += 0.13 * b
		r.hP += (0.05 + 0.02 * sin(TAU * 8 * u)) * b
		r.flare += 0.5 * b
		r.wag -= 0.5 * b
	end },
	headstand = { dur = 5, run = function(r, u) -- real coelacanths do this
		local k = clamp(min(u, 1 - u) * 4, 0, 1)
		r.mP -= 0.95 * k * k * (3 - 2 * k)
		r.flare += 0.4 * k
	end },
	sunbathe = { dur = 4.6, run = function(r, u, b)
		local k = clamp(min(u, 1 - u) * 3.5, 0, 1)
		k = k * k * (3 - 2 * k)
		r.mR += 0.42 * k
		r.mP += 0.08 * k
		r.wag -= 0.6 * k
		r.flare += 0.35 * b
	end },
	stargaze = { dur = 3.6, run = function(r, u)
		local k = clamp(min(u, 1 - u) * 4, 0, 1)
		k = k * k * (3 - 2 * k)
		r.mP += 0.4 * k
		r.wag -= 0.6 * k
	end },
	beam = { dur = 5, run = function(r, u, b) -- the lighthouse looks once round the sea
		local k = min(b * 1.6, 1)
		r.mP += 0.05 * k
		r.mW += 0.18 * sin(TAU * u) * k
		r.hW += 0.14 * sin(TAU * u - 0.4) * k
	end },
	periscope = { dur = 3.4, run = function(r, u)
		local k = clamp(min(u, 1 - u) * 4, 0, 1)
		k = k * k * (3 - 2 * k)
		r.mP += 0.17 * k
		r.mY += 0.03 * k
		r.hP += 0.08 * k
		r.hW += 0.16 * sin(TAU * 1.5 * u) * k
	end },
	swish = { dur = 2.2, run = function(r, u, b) -- shows off its tails
		r.wag += 0.5 * b
		r.mW -= 0.16 * sin(TAU * 1.5 * u) * b
		r.hW += 0.14 * sin(TAU * 1.5 * u) * b
	end },
	leap = { dur = 1.8, run = function(r, u, b)
		r.mP += 0.3 * cos(PI * u) * b
		r.mY += 0.1 * b
		r.mZ -= 0.07 * b
		r.flare += 0.8 * b
		r.beat += 1.2 * b
	end },
	-- arms
	pulse = { dur = 2, run = function(r, u)
		local shut, open = sin(PI * clamp((u - 0.3) / 0.35, 0, 1)), sin(PI * min(u / 0.4, 1))
		r.lift += 0.9 * open - 1.1 * shut
		r.mY += -0.03 * open + 0.08 * sin(PI * clamp((u - 0.35) / 0.65, 0, 1))
	end },
	grab = { dur = 1.8, run = function(r, u)
		local open, shut = sin(PI * min(u / 0.5, 1)), sin(PI * clamp((u - 0.45) / 0.55, 0, 1))
		r.lift += 1.1 * open - shut
		r.mZ += 0.05 * open - 0.1 * shut
	end },
	slam = { dur = 2, run = function(r, u)
		local up, down = sin(PI * min(u / 0.6, 1)), sin(PI * clamp((u - 0.55) / 0.45, 0, 1))
		r.lift += 1.1 * up - 0.9 * down
		r.mY += 0.06 * up - 0.05 * down
		r.aL += 0.4 * up
		r.aR += 0.4 * up
	end },
	show = { dur = 3, run = function(r, u, b) -- holds up what it has, one hand, then the other
		r.aL += 0.34 * max(0, sin(TAU * u))
		r.aR += 0.34 * max(0, -sin(TAU * u))
		r.mR += 0.07 * sin(TAU * u)
		r.mY += 0.02 * b
	end },
	juggle = { dur = 3, run = function(r, u, b)
		r.aL += 0.3 * max(0, sin(TAU * 4 * u)) * b
		r.aR += 0.3 * max(0, -sin(TAU * 4 * u)) * b
		r.mR += 0.05 * sin(TAU * 4 * u + 0.5) * b
	end },
	drum = { dur = 2.4, run = function(r, u, b) -- left, right, left, right, both
		local beat = TAU * 5 * u
		local both = u > 0.8
		r.aL += 0.45 * (if both then abs(sin(beat)) else max(0, sin(beat))) * min(b * 3, 1)
		r.aR += 0.45 * (if both then abs(sin(beat)) else max(0, -sin(beat))) * min(b * 3, 1)
		r.mY += 0.014 * abs(sin(beat)) * b
	end },
	punch = { dur = 1.6, run = function(r, u) -- one, two
		local one, two = sin(PI * clamp(u / 0.35, 0, 1)), sin(PI * clamp((u - 0.35) / 0.35, 0, 1))
		r.aL += 0.7 * one
		r.aR += 0.7 * two
		r.mW += 0.24 * two - 0.24 * one
		r.mZ -= 0.05 * (one + two)
	end },
	command = { dur = 2.6, run = function(r, u, b)
		r.aL += 0.3 * min(b * 1.5, 1)
		r.mY += 0.04 * b
		r.lift += 0.5 * b
		r.mP += 0.04 * b
		r.mR += 0.012 * sin(TAU * 9 * u) * b
	end },
	crack = { dur = 1.8, run = function(r, u, b) -- knock, knock, knock on its shell
		r.mP += 0.09 * max(0, sin(TAU * 3 * u)) * min(b * 3, 1)
		r.mY -= 0.02 * max(0, sin(TAU * 3 * u)) * min(b * 3, 1)
	end },
	boo = { dur = 2.4, run = function(r, u) -- hides, then grabs
		local hide, out = sin(PI * min(u / 0.5, 1)), sin(PI * clamp((u - 0.42) / 0.58, 0, 1))
		r.mY += -0.02 * hide + 0.06 * out
		r.lift += out - 0.6 * hide
		r.aL += 0.5 * out
		r.aR += 0.5 * out
		r.mR += 0.05 * sin(TAU * 4 * u) * out
	end },
	jolt = { dur = 1.6, run = function(r, u) -- a start in its sleep
		local k = exp(-u * 4) * min(u * 14, 1)
		r.mY += 0.09 * k
		r.lift += 1.1 * k
		r.mR += 0.1 * sin(TAU * 4 * u) * k
	end },
	jet = { dur = 2.2, run = function(r, u)
		local open, shut = sin(PI * min(u / 0.4, 1)), sin(PI * clamp((u - 0.35) / 0.65, 0, 1))
		r.lift += 0.8 * open - shut
		r.mZ += -0.04 * open + 0.1 * shut
		r.mP += 0.12 * shut
	end },
	swoop = { dur = 2.2, run = function(r, u, b) -- throws its cape open
		r.lift += 1.1 * b
		r.mP -= 0.12 * b
		r.mY += 0.05 * sin(TAU * u)
		r.flare += b
	end },
	stare = { dur = 3, run = function(r, u, b)
		local k = min(b * 1.8, 1)
		r.mZ -= 0.07 * k
		r.mR += 0.16 * sin(TAU * u) * k
		r.beat -= 0.8 * k
	end },
	-- legs, wheels, wings
	stomp = { dur = 1.8, run = function(r, u, b)
		local k = max(0, sin(TAU * 2 * u))
		r.mY += 0.045 * k
		r.mR += 0.07 * sin(TAU * u) * b
		r.aL += 0.25 * k
		r.aR += 0.25 * k
	end },
	rear = { dur = 2.4, run = function(r, u, b)
		r.mP += 0.32 * b
		r.mY += 0.04 * b
		r.lift += b
		r.beat += 1.4 * b
	end },
	halt = { dur = 1.5, run = function(r, u) -- the cart brakes and the horse rocks on it
		local k = exp(-u * 3) * (1 - u)
		r.mP -= 0.16 * sin(TAU * 2 * u) * k
		r.hP -= 0.1 * sin(TAU * 2 * u - 0.7) * k
	end },
	honk = { dur = 1.4, run = function(r, u)
		local breath, blow = sin(PI * min(u / 0.45, 1)), sin(PI * clamp((u - 0.4) / 0.6, 0, 1))
		r.mZ += -0.03 * breath + 0.08 * blow
		r.mP += 0.1 * breath + 0.05 * blow
		r.mR += 0.02 * sin(TAU * 12 * u) * blow
	end },
	boing = { dur = 2, run = function(r, u) -- squeezed flat, let go, and it rings
		local press = if u < 0.35 then sin(PI / 2 * u / 0.35) else 0
		local ring = if u >= 0.35 then exp(-(u - 0.35) * 5) * cos(TAU * 4 * (u - 0.35)) else 0
		r.curl += 1.5 * press + 0.75 * max(ring, 0)
		r.mZ -= 0.08 * (if u >= 0.35 then exp(-(u - 0.35) * 5) * sin(TAU * 2 * (u - 0.35)) else 0)
		r.beat -= 0.8 * press
	end },
	flap = { dur = 2, run = function(r, u, b)
		r.wag += 0.45 * b
		r.beat += 1.2 * b
		r.flare += (0.5 + 0.5 * sin(TAU * 4 * u)) * b
		r.mY += 0.05 * b
	end },
	flutter = { dur = 2.6, run = function(r, u, b)
		r.wag += 0.35 * b
		r.beat += 2 * b
		r.mY += 0.07 * b
		r.mR += 0.09 * sin(TAU * 2 * u) * b
	end },
	page = { dur = 2, run = function(r, u, b) -- one page turns over
		r.page = 0.75 * b
		r.mR += 0.05 * b
		r.wag -= 0.5 * b
	end },
	ridedown = { dur = 3, run = function(r, u)
		local up, down = sin(PI * min(u / 0.6, 1)), sin(PI * clamp((u - 0.5) / 0.5, 0, 1))
		r.mP += 0.16 * up - 0.24 * down
		r.mY += 0.05 * up - 0.03 * down
		r.mR += 0.02 * sin(TAU * 10 * u) * down
		r.wag += down
	end },
	toss = { dur = 1.8, run = function(r, u) -- a dip and a push, and the worlds stay on its nose
		local dip, push = sin(PI * min(u / 0.45, 1)), sin(PI * clamp((u - 0.4) / 0.6, 0, 1))
		r.hP += -0.08 * dip + 0.09 * push
		r.mY += -0.025 * dip + 0.05 * push
		r.mR += 0.05 * sin(TAU * 2 * u) * push
	end },
	hourglass = { dur = 6, big = true, run = function(r, u) -- time is up: over it goes, and back again later
		local k = clamp(min(u, 1 - u) * 5, 0, 1)
		r.mR += PI * k * k * (3 - 2 * k)
		r.wag -= 0.4 * k
	end },
	-- over and round: these need room
	roll = { dur = 1.5, big = true, run = function(r, u, b)
		r.mR += turn(u)
		r.wag += 0.2 * b
		r.beat += 0.8 * b
		r.flare -= 0.3 * b
	end },
	loop = { dur = 2.2, big = true, run = function(r, u, b)
		r.mP += turn(u)
		r.mY += 0.3 * b
		r.beat += 1.2 * b
	end },
	twirl = { dur = 2, big = true, run = function(r, u, b)
		r.mW += turn(u)
		r.lift += 0.7 * b
		r.flare += 0.6 * b
	end },
	whirl = { dur = 2.4, big = true, run = function(r, u, b)
		r.mR -= turn(u)
		r.lift += 0.4 * b
	end },
	chasetail = { dur = 5, big = true, run = function(r, u)
		r.mP -= turn(u)
	end },
}
-- what a trick that needs room becomes in a menu
local TAME: { [string]: string } = { roll = "flick", loop = "flap", twirl = "dance", whirl = "wiggle", hourglass = "bow", chasetail = "look" }

---------------------------------------------------------------------------
-- Reading a model
---------------------------------------------------------------------------
-- half size of a part's box along the model's own axes
local function halfIn(rel: CFrame, size: Vector3): Vector3
	local x, y, z = rel.XVector * size.X, rel.YVector * size.Y, rel.ZVector * size.Z
	return vec(abs(x.X) + abs(y.X) + abs(z.X), abs(x.Y) + abs(y.Y) + abs(z.Y), abs(x.Z) + abs(y.Z) + abs(z.Z)) / 2
end

local function volume(h: Vector3): number
	return h.X * h.Y * h.Z
end

-- the box round the big pieces of a group (thin fins riding on a body piece don't count)
local function boxOf(infos: { Info }): Box
	local big = 0
	for _, f in infos do
		big = max(big, volume(f.h))
	end
	local lo, hi = vec(math.huge, math.huge, math.huge), vec(-math.huge, -math.huge, -math.huge)
	for _, f in infos do
		if volume(f.h) >= big * 0.4 then
			lo, hi = lo:Min(f.c - f.h), hi:Max(f.c + f.h)
		end
	end
	return { c = (lo + hi) / 2, h = (hi - lo) / 2 }
end

-- where two neighbouring pieces meet: the middle of their overlap (or of the gap between them)
local function meet(a: Box, b: Box): Vector3
	return ((a.c - a.h):Max(b.c - b.h) + (a.c + a.h):Min(b.c + b.h)) / 2
end

local function into(p: Vector3, b: Box): Vector3
	return p:Max(b.c - b.h):Min(b.c + b.h)
end

-- where a limb grows out of `on`: in the middle of their overlap; along an axis where the whole first piece lies
-- inside the other box that says little, so there it goes halfway to `far`, the end away from the next piece
local function rootOf(first: Box, on: Box, far: Vector3): Vector3
	local m = into(meet(on, first), first)
	local over = (first.c + first.h):Min(on.c + on.h) - (first.c - first.h):Max(on.c - on.h)
	local size = first.h * 1.7
	return vec(if over.X >= size.X then (m.X + far.X) / 2 else m.X, if over.Y >= size.Y then (m.Y + far.Y) / 2 else m.Y, if over.Z >= size.Z then (m.Z + far.Z) / 2 else m.Z)
end

-- how thick a joint between two pieces is, across the way `dir` the limb goes
local function thick(a: Vector3, b: Vector3, dir: Vector3): number
	local m = a:Min(b)
	local d = vec(abs(dir.X), abs(dir.Y), abs(dir.Z))
	return max(m.X * (1 - d.X), m.Y * (1 - d.Y), m.Z * (1 - d.Z))
end

-- joints of a limb from the body out: #boxes + 1 points, the last one is the tip
local function jointsOf(boxes: { Box }, body: Box, spine: boolean): { Vector3 }
	local J = {}
	for i = 2, #boxes do
		J[i] = meet(boxes[i - 1], boxes[i])
	end
	local first = boxes[1]
	if spine then
		J[1] = meet(body, first)
	else
		J[1] = rootOf(first, body, into(if #boxes > 1 then first.c * 2 - J[2] else body.c, first))
	end
	local last = boxes[#boxes]
	J[#boxes + 1] = into(last.c * 2 - J[#boxes], last)
	return J
end

-- distance from p to the stretch between two joints
local function offLine(p: Vector3, a: Vector3, b: Vector3): number
	local ab = b - a
	local t = clamp((p - a):Dot(ab) / max(ab:Dot(ab), 1e-6), 0, 1)
	return (p - a - ab * t).Magnitude
end

-- pieces that always ride on the head, even when they reach back over the neck
local HEADISH = { "^Head", "^Eye", "^Pupil", "^Horn", "^Whisker", "^Mouth", "^Antenna", "^Snout", "^Sword", "^Hammer", "^Teeth", "^Crown", "^Jewel", "^Lure", "^Lips", "^Crest", "^Claw", "^Neck" }
local function isHead(name: string): boolean
	for _, pat in HEADISH do
		if name:match(pat) then
			return true
		end
	end
	return false
end

-- limbs that aren't arms or tentacles
local LEG_STYLE = { golem = "stomp", shrimp = "row", axolotl = "paddle", steed = "gallop" }
local NOT_ARMS = { Leg = true, Flip = true, Wing = true, Lure = true, Tail = true, Spine = true, SpineV = true, Wheel = true, Jaw = true }

local function build(model: Model): Rig
	local root = model.PrimaryPart
	local at = if root then root.CFrame else model:GetPivot()
	local infos: { Info } = {}
	local limbs: { [string]: { [number]: { Info } } } = {}
	local loose: { Info } = {}
	local lo, hi = vec(math.huge, math.huge, math.huge), vec(-math.huge, -math.huge, -math.huge)
	local marks: { Info } = {} -- a fish's own markings (FishLook): no say in the rig, they ride on their piece
	for _, p in model:GetDescendants() do
		if p:IsA("BasePart") and p ~= root then
			local rel = at:ToObjectSpace(p.CFrame)
			if p.Name == "Mark" and p:GetAttribute("On") then
				table.insert(marks, { part = p, rel = rel, name = p:GetAttribute("On") } :: any)
				continue
			end
			local f: Info = {
				part = p,
				rel = rel,
				c = rel.Position,
				h = halfIn(rel, p.Size),
				name = p:GetAttribute("Piece") or p.Name,
				limb = p:GetAttribute("Arm"),
				seg = p:GetAttribute("Seg") or 0,
				w = p:GetAttribute("Bend") or p:GetAttribute("Flap") or p:GetAttribute("Sway") or 0,
			}
			table.insert(infos, f)
			lo, hi = lo:Min(f.c - f.h), hi:Max(f.c + f.h)
			if f.limb then
				local l = limbs[f.limb] or {}
				limbs[f.limb] = l
				l[f.seg] = l[f.seg] or {}
				table.insert(l[f.seg], f)
			else
				table.insert(loose, f)
			end
		end
	end
	if #infos == 0 then
		lo, hi = Vector3.zero, Vector3.zero
	end
	local size = (hi - lo):Max(vec(0.01, 0.01, 0.01))
	local kind = model:GetAttribute("AnimKind") or "side"
	local species = tostring(model:GetAttribute("FishName") or model.Name)
	local fishName = species:lower()
	local mv = FishMoves.of(species) or {}
	local roots = mv.roots or {}
	-- the body proper: the head pieces if they are named, else the biggest loose parts
	local heads = {}
	for _, f in loose do
		if f.name == "Head" or f.name == "Head_belly" then
			table.insert(heads, f)
		end
	end
	local body: Box = if #heads > 0 then boxOf(heads) elseif #loose > 0 then boxOf(loose) else { c = (lo + hi) / 2, h = size / 4 }

	-- limbs in a steady order, with their pieces sorted from the body out
	local names = {}
	for name in limbs do
		table.insert(names, name)
	end
	table.sort(names)
	local list = {}
	local spine: { [string]: any }? = nil
	for _, name in names do
		local order = {}
		for k in limbs[name] do
			table.insert(order, k)
		end
		table.sort(order)
		local boxes, segs = {}, {}
		for i, k in order do
			segs[i] = limbs[name][k]
			boxes[i] = boxOf(segs[i])
		end
		local isSpine = name:match("^Spine") ~= nil
		local l: any = { name = name, n = #order, segs = segs, boxes = boxes }
		if isSpine and (not spine or l.n > (spine :: any).n) then
			if spine then
				table.insert(list, spine)
			end
			spine = l
		else
			table.insert(list, l)
		end
	end
	if spine then
		spine.J = jointsOf(spine.boxes, body, true)
	end
	-- the piece something sits on: 1 = the head or body, i + 1 = piece i of the spine
	local function sitsOn(name: string, b: Box): (number, Box)
		local want = roots[name]
		local best, bestBox, bestCost = 1, body, math.huge
		for i = 0, if spine then (spine :: any).n else 0 do
			local o: Box = if i == 0 then body else (spine :: any).boxes[i]
			if want then
				if want == (if i == 0 then "Head" else (spine :: any).name .. "_" .. (spine :: any).segs[i][1].seg) then
					return i + 1, o
				end
				continue
			end
			local over = (b.c + b.h):Min(o.c + o.h) - (b.c - b.h):Max(o.c - o.h)
			local gap = (-over):Max(Vector3.zero).Magnitude
			local slack = size.Magnitude * 0.012
			local both = (over + vec(slack, slack, slack)):Max(Vector3.zero)
			local cost = if gap > slack * 1.5 then gap else -both.X * both.Y * both.Z
			if cost < bestCost then
				best, bestBox, bestCost = i + 1, o, cost
			end
		end
		return best, bestBox
	end
	for _, l in list do
		l.on, l.onBox = sitsOn(l.name, l.boxes[1])
		l.J = jointsOf(l.boxes, l.onBox, false)
	end
	local has: { [string]: boolean } = {}
	local armed, flaps = false, false
	for _, l in list do
		local word = l.name:match("^%a+") or ""
		has[word] = true
		armed = armed or not NOT_ARMS[word]
	end
	for _, f in loose do
		flaps = flaps or f.w > 0.01
	end

	local r: Rig = {
		model = model,
		root = root,
		parts = {},
		rest = {},
		bone = {},
		B = {}, -- this frame's placement of every bone
		size = size,
		L = size.Z,
		mv = mv,
		species = species,
		long = max(size.X, size.Y, size.Z),
		tempo = tempoOf(max(size.X, size.Y, size.Z), mv),
		phase = math.random() * 6.28,
		fin = math.random() * 6.28,
		clock = math.random() * 60,
		mX = 0,
		mY = 0,
		mZ = 0,
		mP = 0,
		mW = 0,
		mR = 0,
		hP = 0,
		hW = 0,
		flare = 0,
		wag = 1,
		lift = 0,
		aL = 0,
		aR = 0,
		curl = 0,
		beat = 1,
		page = 0,
		ride = RIDES[mv.ride or ""],
		act = nil,
		actAt = 0,
		nextAct = 1.5 + math.random() * 5,
		tricks = 0,
		room = false, -- true: tricks that need room are fine (BigTankView, followers)
		calm = false, -- true: no tricks of its own
		free = 1, -- how much of its shifts it may make (less by a wall), and what that is on its way to
		wantFree = 1,
		wheel = 0,
		puff = 0,
		puffAt = 0,
		swing = 0.9,
		wide = mv.amp or 1,
		snap = mv.snap,
		ph = 0,
		fn = 0,
		speed = CALM,
		amp = 0.9,
		bend = 0,
		finAmp = 0.7,
		fresh = true,
		limbs = {},
		fins = {},
		wings = {},
		gait = "still",
	}
	r.finTempo = sqrt(r.tempo)
	if mv.blink and not model:GetAttribute("Rainbow") then
		for _, f in infos do
			if f.part.Material == Enum.Material.Neon then
				r.lights, r.lit, r.dim = r.lights or {}, r.lit or {}, r.dim or {}
				table.insert(r.lights, f.part)
				table.insert(r.lit, f.part.Color)
				table.insert(r.dim, f.part.Color:Lerp(Color3.new(), 0.6))
			end
		end
	end
	local nb = 1 -- bone 1 is the head (or the whole body)
	local function put(f: Info, bone: number)
		table.insert(r.parts, f.part)
		table.insert(r.rest, f.rel)
		table.insert(r.bone, bone)
	end

	-- the body line: joints J[1] (nose) .. J[n + 1] (tail tip); bone i is the piece J[i] .. J[i + 1]
	local gait = "still"
	local J: { Vector3 }? = nil
	local chords = false
	if spine then
		local l = spine :: any
		J = {}
		local dir = l.J[l.n + 1] - l.J[1]
		local upright = l.name:match("^SpineV") ~= nil and abs(dir.Y) > abs(dir.Z)
		local nose = if upright then vec(body.c.X, body.c.Y + body.h.Y, body.c.Z) else vec(l.J[1].X, l.J[1].Y, min(body.c.Z - body.h.Z, l.J[1].Z - 0.01))
		table.insert(J :: any, nose)
		for _, p in l.J do
			table.insert(J :: any, p)
		end
		if has.Leg then
			gait = "lobster"
		elseif upright then
			gait = "upright"
		elseif l.name:match("^SpineV") then
			gait = "whale"
		elseif l.n >= 7 then
			gait = "eel"
		elseif l.n <= 1 or body.h.X * 2 > size.Z * 0.55 or fishName:find("puffer") or fishName:find("boxfish") then
			gait = "stiff"
		elseif fishName:find("shark") then
			gait = "shark"
		else
			gait = "fish"
		end
		r.halves = {}
		for i = 1, l.n do
			local b, a = l.boxes[i], (if i > 1 then l.boxes[i - 1] else body)
			r.halves[i + 1] = vec(min(a.h.X, b.h.X), min(a.h.Y, b.h.Y), min(a.h.Z, b.h.Z))
		end
	elseif has.Wing then
		gait = "ray"
	elseif has.Flip then
		gait = "turtle"
	elseif has.Leg then
		gait = if kind == "side" then "walker" else "crab"
	elseif kind == "top" and flaps then
		gait = "ray"
	elseif armed then
		gait = "arms" -- settled below, once we know which way the arms hang
	elseif kind == "front" then
		gait = "sway"
	elseif #loose > 1 then
		-- pixel fish: no limbs, so lay an even row of joints down the body
		if fishName:find("whale") or fishName:find("orca") or fishName:find("narwhal") or fishName:find("dolphin") or fishName:find("beluga") then
			gait = "whale"
		elseif size.Z > size.Y * 3.6 then
			gait = "eel"
		elseif fishName:find("puffer") or fishName:find("boxfish") or fishName:find("blobfish") or size.Y > size.Z * 1.25 then
			gait = "stiff"
		else
			gait = "fish"
		end
		chords = true
		J = {}
		local mid = (lo + hi) / 2
		for i = 0, 8 do
			(J :: any)[i + 1] = vec(mid.X, mid.Y, lo.Z + size.Z * i / 8)
		end
		r.halves = {}
		for i = 2, 8 do
			r.halves[i] = Vector3.zero -- the pixel rows overlap enough by themselves
		end
	end

	-- FishMoves knows better, as long as this body can do it (the old models of a kind may be built differently)
	local wish = mv.gait
	if wish and GAITS[wish] and (GAITS[wish].k ~= nil) == (J ~= nil) then
		gait = wish
	elseif not J and #loose > 0 and #list == 0 and kind == "front" and model:GetAttribute("Mesh") then
		gait = "float"
	end

	local function boneAlong(f: Info): number
		local joints = J :: { Vector3 }
		if isHead(f.name) then
			return 1
		end
		local best, bestD = 1, math.huge
		for i = 1, #joints - 1 do
			local d = offLine(f.c, joints[i], joints[i + 1])
			if d < bestD - 1e-3 then
				best, bestD = i, d
			end
		end
		return best
	end

	if J then
		local g = GAITS[gait]
		local n = #J - 1
		local L = 0
		local len, unit = {}, {}
		for i = 1, n do
			local d = J[i + 1] - J[i]
			len[i] = max(d.Magnitude, 1e-3)
			unit[i] = d / len[i]
			L += len[i]
		end
		-- everything that doesn't change from frame to frame
		local amps, lags, tucks, lifts, bends, axes = {}, {}, {}, {}, {}, {}
		local s = 0
		for i = 1, n + 1 do
			if not g.direct then
				amps[i] = (g.a0 + (g.a1 + g.a2 * s) * s) * L * (if g.closed then sin(PI * min(s, 1)) else 1)
				lags[i] = g.k * s
			end
			if i <= n then
				local midS = s + len[i] / L / 2
				if g.direct then
					amps[i] = g.b0 + g.b1 * midS ^ g.p
					lags[i] = g.k * midS
				end
				bends[i] = (0.35 - midS) * (g.bow or 1)
				local side = unit[i]:Cross(Vector3.xAxis)
				axes[i] = if side.Magnitude > 0.01 then side.Unit else Vector3.yAxis
				local h = if i > 1 then r.halves[i] else Vector3.zero
				-- how far a piece slides toward the one before it, per radian of bend, so the
				-- outside of the bend doesn't open up
				tucks[i], lifts[i] = h.X * 0.95, (if abs(unit[i].Y) > 0.7 then h.Z else h.Y) * 0.95
				s += len[i] / L
			end
		end
		r.n, r.J, r.L, r.len, r.unit = n, J, L, len, unit
		r.amps, r.lags, r.tucks, r.lifts, r.bends, r.axes, r.Q = amps, lags, tucks, lifts, bends, axes, table.create(n + 1, Vector3.zero)
		if g.rise and not chords then
			r.rise, r.riseLag = g.rise * L / n, 4.2 / n
		end
		nb = n
	end

	-- small fins and trailing bits get a bone of their own, hinged where they grow out
	local finBones: { [string]: number } = {}
	local function addFin(f: Info, parent: number, on: Box?): boolean
		local nm = f.name:gsub("_glow$", ""):gsub("_clear$", "")
		local known = finBones[nm]
		if known and on then
			put(f, known) -- the shining or see-through part of a fin moves with it
			return true
		end
		local fin: any = nil
		if nm:match("^Fin_dorsal") then
			fin = { mode = 3, pivot = f.c - vec(0, 0, f.h.Z), amp = 0.2, mul = 2 }
		elseif nm:match("^Fin") then
			if abs(f.c.X) > f.h.X * 0.5 then
				local side = if f.c.X > 0 then 1 else -1
				fin = { mode = 2, side = side, pivot = f.c - vec(side * f.h.X, 0, f.h.Z * 0.6), amp = 0.3, mul = 1 }
			elseif f.part:GetAttribute("Piece") then
				-- both fins in one mesh: they can only row together. Big stiff fins (sharks) move less
				local wide = f.h.X * 2 / max(size.Z, size.Y)
				fin = { mode = 1, pivot = f.c - vec(0, 0, f.h.Z * 0.7), amp = 0.28 * clamp(1.6 - 2.5 * wide, 0.25, 1), mul = 1 }
			end
		elseif nm == "Claw" then
			fin = { mode = 1, pivot = f.c + vec(0, 0, f.h.Z), amp = 0.11, mul = 0.45, lag = 1 }
		elseif nm == "Tail" then
			fin = { mode = 4, pivot = f.c - vec(0, 0, f.h.Z), amp = 0.14, mul = 1 }
		elseif nm == "Cape" then
			fin = { mode = 6, pivot = f.c + vec(0, f.h.Y, -f.h.Z), amp = 0.1, mul = 0.8 }
		end
		if not fin then
			return false
		end
		fin.lag = fin.lag or 0
		fin.pull = Vector3.zero
		if on and fin.mode <= 3 then
			local box = { c = f.c, h = f.h }
			local p = into(meet(on, box), box)
			local way = f.c - p
			way = if way.Magnitude > 1e-3 then way.Unit else Vector3.zero
			fin.pivot, fin.pull = p, way * (thick(f.h, on.h, way) * 0.85)
			fin.amp *= clamp(0.6 / (0.2 + 1.6 * f.h.Magnitude * 2 / size.Magnitude), 0.45, 1) -- big ones wave less
		end
		nb += 1
		fin.bone, fin.parent = nb, parent
		finBones[nm] = nb
		table.insert(r.fins, fin)
		put(f, nb)
		return true
	end

	-- limbs other than the spine
	local function addLimb(l: any, what: string, parent: number, extra: { [string]: any }): any
		local tip, base = l.J[l.n + 1], l.J[1]
		local side = if (tip.X + base.X) / 2 >= body.c.X then 1 else -1
		local limb: any = { what = what, name = l.name, first = nb + 1, n = l.n, J = l.J, parent = parent, phase = #r.limbs * 0.9, side = side, hand = 0, pull = {}, tip = tip }
		-- turning about `raise` lifts it
		local way = tip - base
		way = if way.Magnitude > 1e-3 then way.Unit else -Vector3.yAxis
		local raise = way:Cross(Vector3.yAxis) + vec(0, 0, side * 0.4 * abs(way.Y))
		limb.raise = if raise.Magnitude > 0.05 then raise.Unit else vec(0, 0, side)
		if way.Y > 0.55 and what ~= "claw" then
			limb.raise = -limb.raise -- held up already: it reaches out instead, not into the head
		end
		-- arms held up carry something: they don't fold in with the rest
		limb.ease = clamp(1.15 - 1.5 * way.Y, 0.25, 1)
		for i = 1, l.n do
			local d = l.J[i + 1] - l.J[i]
			d = if d.Magnitude > 1e-3 then d.Unit else way
			limb.pull[i] = if what == "fan" or what == "flapper" then Vector3.zero else d * (thick(l.boxes[i].h, (if i > 1 then l.boxes[i - 1] else l.onBox).h, d) * 1)
		end
		for k, v in extra do
			limb[k] = v
		end
		for i, seg in l.segs do
			for _, f in seg do
				put(f, nb + i)
			end
		end
		nb += l.n
		table.insert(r.limbs, limb)
		return limb
	end

	local arms, sum, reach = {}, Vector3.zero, 0
	for _, l in list do
		local word = l.name:match("^%a+") or ""
		local tip, base = l.J[l.n + 1], l.J[1]
		local side = if (tip.X + base.X) / 2 >= body.c.X then 1 else -1
		if word == "Leg" or (word == "Lure" and gait == "steed") then
			addLimb(l, LEG_STYLE[gait] or "leg", l.on, { z = base.Z })
		elseif word == "Flip" and gait == "penguin" then
			addLimb(l, "flapper", l.on, {})
		elseif word == "Flip" then
			local front = base.Z < body.c.Z
			addLimb(l, "flip", l.on, if gait == "plesio" then { front = true, phase = if front then 0 else 2.4 } else { front = front, phase = 0 })
		elseif word == "Wing" and gait ~= "ray" then
			local flat = l.n > 1
			if flat then
				for i, b in l.boxes do
					l.J[i] = rootOf(b, body, into(body.c, b))
				end
			end
			for i = 1, if flat then l.n else 1 do -- hinged at the outside of the body, so no gap shows beside it
				local p, b = l.J[i], l.boxes[i]
				l.J[i] = vec(side * min(abs(body.c.X) + body.h.X, abs(b.c.X) + b.h.X * 0.4), p.Y, p.Z)
			end
			addLimb(l, "fan", l.on, { flat = flat, reach = if gait == "keeper" then 0.42 else 0.6 })
		elseif word == "Wheel" or word == "Jaw" then
			l.J[1] = if word == "Wheel" then l.boxes[1].c else l.boxes[1].c + vec(0, l.boxes[1].h.Y, l.boxes[1].h.Z)
			addLimb(l, if word == "Wheel" then "wheel" else "jaw", l.on, {})
		elseif NOT_ARMS[word] and word ~= "Wing" then
			addLimb(l, "lure", l.on, { axis = if word == "Tail" then Vector3.yAxis else Vector3.xAxis })
		elseif word == "Wing" and gait == "ray" then
			-- wings are solved like a spine laid sideways
			local w: any = { side = side, n = l.n, J = l.J, first = nb + 1, lag = 0, boxes = l.boxes }
			for i, seg in l.segs do
				for _, f in seg do
					put(f, nb + i)
				end
			end
			nb += l.n
			table.insert(r.wings, w)
		else
			table.insert(arms, l)
			sum += tip - base
			reach += (tip - base).Magnitude
		end
	end
	-- legs step in turn: neighbours, and the two sides, are half a step apart
	do
		local legs = {}
		for _, limb in r.limbs do
			if limb.z then
				table.insert(legs, limb)
			end
		end
		table.sort(legs, function(a, b)
			return a.z < b.z
		end)
		local count = { [1] = 0, [-1] = 0 }
		for _, limb in legs do
			local k = count[limb.side]
			count[limb.side] = k + 1
			limb.phase = (k + (if limb.side > 0 then 1 else 0)) % 2 * math.pi + (if limb.what == "stomp" then 0 else k * 0.35)
			limb.row = k
		end
	end
	if #arms > 0 then
		-- arms that hang together (jellies, squid) trail; arms all round (octopus) gather and spread;
		-- arms flat on the ground (starfish) only curl their tips
		local hang = sum.Magnitude / max(reach, 1e-3)
		local style = if hang < 0.2 and size.Y < 0.4 * max(size.X, size.Z) then "star" elseif hang < 0.65 then "octopus" else "jelly"
		if gait == "arms" then
			gait = style
		end
		local down = if hang < 0.2 then -Vector3.yAxis else sum.Unit
		local middle = Vector3.zero
		for _, l in arms do
			middle += l.J[1] / #arms
		end
		for _, l in arms do
			-- spread axis: + swings the arm away from the middle
			local out = l.J[1] - middle
			out -= down * out:Dot(down)
			if out.Magnitude < 0.02 * size.Magnitude then
				out = l.J[l.n + 1] - middle
				out -= down * out:Dot(down)
			end
			local axis = if out.Magnitude > 1e-3 then down:Cross(out.Unit) else Vector3.xAxis
			addLimb(l, ARM_STYLE[gait] or style, l.on, { axis = axis })
		end
		-- its hands: the highest arm on each side, the front one of two
		for _, side in { 1, -1 } do
			local best, top = nil, -math.huge
			for _, limb in r.limbs do
				local score = if limb.side == side then limb.tip.Y - limb.tip.Z * 0.5 else -math.huge
				if score > top and not NOT_ARMS[limb.name:match("^%a+") or ""] then
					best, top = limb, score
				end
			end
			if best then
				best.hand = side
			end
		end
	end
	if gait == "arms" then
		gait = "still"
	end
	r.gait, r.g = gait, GAITS[gait]

	-- wings: joint heights and lags; pixel rays get a row of joints down each side
	if gait == "ray" then
		local span = max(abs(lo.X), abs(hi.X))
		local pixel = #r.wings == 0
		if pixel then
			local x1 = span * 0.15
			for _, side in { 1, -1 } do
				for zbin = -1, 1 do
					local w: any = { side = side, n = 5, J = {}, first = nb + 1, lag = zbin * 0.3, zbin = zbin, ca = {}, cb = {}, keys = {}, Q = table.create(6, Vector3.zero) }
					for i = 0, 5 do
						w.J[i + 1] = vec(side * (x1 + (span - x1) * i / 5), 0, 0)
					end
					nb += 5
					table.insert(r.wings, w)
				end
			end
			for _, f in loose do
				local inner = abs(f.c.X) - f.h.X
				if f.w <= 0.01 or inner < 0 then
					put(f, 1)
				else
					local side = if f.c.X > 0 then 1 else -1
					local zbin = clamp(math.round((f.c.Z - (lo.Z + hi.Z) / 2) / size.Z * 3), -1, 1)
					for _, w in r.wings do
						if w.side == side and w.zbin == zbin then
							local step = (span - x1) / 5
							local a = clamp(math.floor((inner - x1) / step + 0.5), 0, 4) + 1
							local b = clamp(math.floor((abs(f.c.X) + f.h.X - x1) / step + 0.5), a, 5) + 1
							local key = a * 10 + b
							if b == a + 1 then
								put(f, w.first + a - 1)
							else
								if not w.keys[key] then
									nb += 1
									w.keys[key] = nb
									table.insert(w.ca, { a, b, nb })
								end
								put(f, w.keys[key])
							end
							break
						end
					end
				end
			end
		end
		for _, w in r.wings do
			w.len, w.amps, w.lags, w.twist, w.mids, w.tucks, w.last = {}, {}, {}, {}, {}, {}, 0
			local x0, x1 = abs(w.J[1].X), abs(w.J[w.n + 1].X)
			for i = 1, w.n + 1 do
				local u = clamp((abs(w.J[i].X) - x0) / max(x1 - x0, 1e-3), 0, 1)
				w.amps[i] = 0.34 * span * u ^ 1.5
				w.lags[i] = 1.3 * u + w.lag
				if i <= w.n then
					local u2 = clamp((abs(w.J[i + 1].X) - x0) / max(x1 - x0, 1e-3), 0, 1)
					w.len[i] = max((w.J[i + 1] - w.J[i]).Magnitude, 1e-3)
					w.tucks[i] = if w.boxes then min(w.boxes[i].h.Y, (if i > 1 then w.boxes[i - 1] else body).h.Y) * 0.8 else 0
					w.mids[i] = 1.3 * (u + u2) / 2 + w.lag
					-- the back edge follows the front edge a little later
					w.twist[i] = if pixel then 0 else 0.16 * ((u + u2) / 2) ^ 1.4
				end
			end
		end
		r.span = span
		r.pixel = pixel
	end

	-- everything that isn't a limb rides on the piece it sits on
	if spine then
		for i, seg in (spine :: any).segs do
			for _, f in seg do
				put(f, if roots[f.name] then (sitsOn(f.name, { c = f.c, h = f.h })) else i + 1)
			end
		end
	end
	if chords then
		local joints = J :: { Vector3 }
		local n = #joints - 1
		local keys = {}
		r.chords = {}
		for _, f in loose do
			local a = clamp(math.floor((f.c.Z - f.h.Z - lo.Z) / size.Z * n + 0.5), 0, n - 1) + 1
			local b = clamp(math.floor((f.c.Z + f.h.Z - lo.Z) / size.Z * n + 0.5) + 1, a + 1, n + 1)
			if abs(f.c.X) > f.h.X * 0.5 and addFin(f, a) then
				continue -- a side fin
			elseif b == a + 1 then
				put(f, a)
			else
				local key = a * 100 + b
				if not keys[key] then
					nb += 1
					keys[key] = nb
					table.insert(r.chords, { a, b, nb, math.floor((a + b) / 2), math.ceil((a + b) / 2) })
				end
				put(f, keys[key])
			end
		end
	elseif gait == "sway" then
		r.sway = {}
		for _, f in loose do
			put(f, 1)
			r.sway[#r.parts] = f.w
		end
	elseif not r.pixel then
		for _, f in loose do
			local parent = if J then boneAlong(f) else 1
			-- markings named after a limb ("Arm3_dots") ride on the piece of it they sit on
			local on = f.name:match("^(%a+%d+)_")
			for _, limb in r.limbs do
				if limb.name == on then
					local best = math.huge
					for i = 1, limb.n do
						local d = offLine(f.c, limb.J[i], limb.J[i + 1])
						if d < best - 1e-3 then
							best, parent = d, limb.first + i - 1
						end
					end
				end
			end
			local onBone, onBox = parent, nil
			if f.name:match("^Fin") and f.part:GetAttribute("Piece") then
				local sits
				sits, onBox = sitsOn(f.name, { c = f.c, h = f.h })
				if J or sits == 1 then
					onBone = sits
				end
			end
			if addFin(f, onBone, onBox) then
				continue
			elseif kind == "front" and parent == 1 and f.w > 0.01 then
				-- a loose piece the model says should sway
				nb += 1
				table.insert(r.fins, { mode = 5, bone = nb, parent = 1, w = f.w * 0.05 * max(size.X, size.Y), lag = f.c.Y * 3.6 / max(size.X, size.Y) })
				put(f, nb)
			else
				put(f, parent)
			end
		end
	end
	if #marks > 0 then
		local on: { [string]: number } = {}
		for i, p in r.parts do
			on[p:GetAttribute("Piece") or p.Name] = i
		end
		for _, f in marks do
			local i = on[f.name]
			put(f, if i then r.bone[i] else 1)
			if r.sway then
				r.sway[#r.parts] = if i then r.sway[i] else 0
			end
		end
	end
	for b = 1, nb do
		r.B[b] = CFrame.identity
	end
	return r
end

---------------------------------------------------------------------------
-- Posing
---------------------------------------------------------------------------
local SMALL = { "look", "flick", "look", "wiggle" }

-- starts a trick (a name from ACTS). A running one is only cut short with `now`.
function Animator.act(r: Rig, name: string, now: boolean?): boolean
	local act = ACTS[name]
	if not act or (r.act and not now) then
		return false
	end
	if act.big and not r.room then
		act = ACTS[TAME[name] or "look"]
	end
	r.act, r.actAt = act, 0
	return true
end

-- what the whole body is up to: its ride, its trick, and when the next trick comes
local function mood(r: Rig, dt: number)
	r.mX, r.mY, r.mZ, r.mP, r.mW, r.mR, r.hP, r.hW = 0, 0, 0, 0, 0, 0, 0, 0
	r.flare, r.wag, r.lift, r.aL, r.aR, r.curl, r.beat, r.page, r.puff = 0, 1, 0, 0, 0, 0, 1, 0, 0
	local slow = min(0.4 + 0.6 * r.tempo, 1.1)
	r.clock += dt * slow
	local ride, act = r.ride, r.act
	if ride then
		ride(r, r.clock, 0)
	end
	if act then
		r.actAt += dt * slow / act.dur
		local u = r.actAt
		if u >= 1 then
			r.act = nil
		else
			local b = sin(PI * u)
			act.run(r, u, b * b)
		end
	elseif not r.calm then
		r.nextAct -= dt
		if r.nextAct <= 0 then
			local mv = r.mv
			r.tricks += 1
			r.nextAct = (mv.every or 9) * (0.35 + 0.35 * math.random())
			-- a small thing, then its own trick, and so on
			local name = SMALL[math.random(#SMALL)]
			if r.tricks % 2 == 0 then
				if mv.play and r.room and math.random() < 0.35 then
					name = if math.random() < 0.7 then "roll" else "loop"
				elseif mv.sig then
					name = mv.sig
				end
			end
			Animator.act(r, name)
		end
	end
	r.free += (r.wantFree - r.free) * (1 - exp(-dt * 4))
	local free = r.free
	if free < 0.999 then -- close to a wall: smaller moves
		r.mX *= free
		r.mY *= free
		r.mZ *= free
		local reach = 0.35 + 0.65 * free
		r.lift *= reach
		r.flare *= reach
		r.aL *= reach
		r.aR *= reach
		if abs(r.mP) < 1 then
			r.mP *= free
		end
	end
end

-- time in small steps, for machines: most of a step stands still
local function stepped(x: number, size: number): number
	local k = floor(x / size)
	local f = min((x / size - k) * 2.2, 1)
	return (k + f * f * (3 - 2 * f)) * size
end

-- lights that go on and off: a new colour only when the step changes
local function twinkle(r: Rig)
	local lights = r.lights
	local k = max(0, sin(r.clock * 1.6)) * (0.8 + 0.2 * sin(r.clock * 5))
	local at = floor(k * 4 + 0.5)
	if at == r.litAt then
		return
	end
	r.litAt = at
	for i, p in lights do
		p.Color = r.lit[i]:Lerp(r.dim[i], 0.75 - at * 0.1875)
	end
end

-- Beats run on a clock of their own that speeds up and slows down, so the pose never jumps.
local function advance(r: Rig, dt: number, speed: number, amp: number?, turning: number)
	speed = max(speed, 0)
	local a = amp or clamp(0.25 + 0.2 * speed, 0.35, 1.2)
	local bend = clamp(turning * 0.35, -0.7, 0.7)
	if r.fresh then
		r.fresh = false
		r.speed, r.amp, r.bend = speed, a, bend
	else
		local k = 1 - exp(-dt * 6)
		r.speed += (speed - r.speed) * k
		r.amp += (a - r.amp) * k
		r.bend += (bend - r.bend) * k
	end
	mood(r, dt)
	local g = r.g
	r.phase += dt * r.speed * g.rate * r.tempo * r.beat
	r.fin += dt * (2.6 + 0.85 * r.speed) * g.fin * r.finTempo
	r.finAmp = 1.2 - 0.55 * r.amp -- fins scull when it idles and fold when it hurries
	r.wheel += dt * r.speed * 0.9
	-- a few strokes, then it lets itself glide (less when it is in a hurry)
	local swing = r.amp * r.wag * r.wide
	if g.glide then
		local w = 0.5 - 0.5 * sin(r.phase / 4.5)
		swing *= 1 - g.glide * clamp(1.7 - r.speed / 6, 0.2, 1) * w * w * w
	end
	r.swing = clamp(swing, 0, 1.4)
	if r.snap then
		r.ph, r.fn = stepped(r.phase, PI / 4), stepped(r.fin, PI / 3)
	else
		r.ph, r.fn = r.phase, r.fin
	end
	if r.lights then
		twinkle(r)
	end
end

-- 0 = arms together, 1 = spread. Opens slowly, snaps shut fast.
local function spread(x: number): number
	return 0.5 - 0.5 * cos(x + 0.5 * cos(x))
end

-- a bend of `d` radians between two pieces, without a corner at zero
local function soft(d: number): number
	return d * d / (abs(d) + 0.03)
end

local function solveSpine(r: Rig, base: CFrame)
	local J, B, Q, len, unit = r.J, r.B, r.Q, r.len, r.unit
	local amps, lags, tucks, lifts, bends = r.amps, r.lags, r.tucks, r.lifts, r.bends
	local g = r.g
	local direct, vertical = g.direct, g.vertical
	local ph, amp, bend = r.ph, r.swing, r.bend
	if g.closed then
		-- tail in mouth: every piece turns about its own joint, so both ends stay where they are
		local y0 = 0
		for i = 1, r.n do
			local y1 = amps[i + 1] * amp * sin(ph - lags[i + 1])
			local R = axisAngle(r.axes[i], atan((y1 - y0) / len[i]))
			B[i] = base * (R + (J[i] + vec(y0, 0, 0) - R * J[i]))
			y0 = y1
		end
		return
	end
	local hP, hW = r.hP, r.hW
	local rise, squash, curl = r.rise, g.squash or 0, r.curl
	local P: Vector3 = J[1]
	local y0, v0 = 0, 0
	if not direct then
		y0 = amps[1] * amp * sin(ph)
		P += if vertical then vec(0, y0, 0) else vec(y0, 0, 0)
	end
	if hP ~= 0 or hW ~= 0 then
		local neck = J[2] - J[1]
		P += neck - orient(hP, hW, 0) * neck -- the head turns on its neck
	end
	local lastPitch, lastYaw = 0, 0
	for i = 1, r.n do
		local wave
		if direct then
			wave = amps[i] * amp * sin(ph - lags[i])
		else
			local y1 = amps[i + 1] * amp * sin(ph - lags[i + 1])
			wave = atan((y1 - y0) / len[i])
			y0 = y1
		end
		local yaw, pitch = bend * bends[i], 0
		if vertical then
			pitch = -wave
		else
			yaw += wave
			if rise then
				local v1 = rise * amp * i * sin(ph * 0.5 - i * r.riseLag)
				pitch = atan((v0 - v1) / len[i])
				v0 = v1
			end
		end
		if i == 1 then
			pitch += hP
			yaw += hW
		elseif i == 2 then
			pitch += hP * 0.35
			yaw += hW * 0.35
		end
		local R = orient(pitch, yaw, 0)
		if i > 1 then
			local pull = tucks[i] * soft(yaw - lastYaw) + lifts[i] * soft(pitch - lastPitch)
			if squash > 0 then
				-- (a snail's house stays nearly put, the foot does the work)
				pull += len[i] * (if i == 2 and direct then 0.25 * squash else squash) * amp * (0.5 - 0.5 * cos(ph - lags[i]))
			end
			if curl > 0 then
				pull += len[i] * 0.28 * curl
			end
			P -= (R * unit[i]) * min(pull, len[i] * 0.6)
		end
		lastPitch, lastYaw = pitch, yaw
		local M = R + (P - R * J[i])
		Q[i] = P
		B[i] = base * M
		P = M * J[i + 1]
	end
	Q[r.n + 1] = P
	local chords = r.chords
	if chords then
		for _, c in chords do
			local a, b = c[1], c[2]
			local d = Q[b] - Q[a]
			local R = orient(atan2(-d.Y, sqrt(d.X * d.X + d.Z * d.Z)), atan2(d.X, d.Z), 0)
			-- a long straight piece sits halfway between the ends and the middle of its stretch of the
			-- curve, so the rows above and below it stay close
			local at = (Q[a] + Q[b] + Q[c[4]] + Q[c[5]]) / 4
			B[c[3]] = base * (R + (at - R * ((J[a] + J[b]) / 2)))
		end
	end
end

local function solveWings(r: Rig)
	local B = r.B
	local body = B[1]
	local ph, amp, page = r.ph, r.swing, r.page
	for _, w in r.wings do
		local J, len, amps, lags = w.J, w.len, w.amps, w.lags
		local side, first, Q = w.side, w.first, w.Q
		local P: Vector3 = J[1]
		local h0 = amps[1] * amp * sin(ph - lags[1])
		local fold = if side > 0 then page else 0
		for i = 1, w.n do
			local h1 = amps[i + 1] * amp * (sin(ph - lags[i + 1]) + 0.12)
			local up = atan((h1 - h0) / len[i]) + fold
			local R = angles(0, 0, side * up)
			local twist = w.twist[i]
			if twist > 0 then
				R *= angles(twist * amp * cos(ph - w.mids[i]), 0, 0)
			end
			h0 = h1
			P -= R * vec(side * w.tucks[i] * abs(up - (if i > 1 then w.last else 0)), 0, 0)
			w.last = up
			local M = R + (P - R * J[i])
			if Q then
				Q[i] = P
			end
			B[first + i - 1] = body * M
			P = M * J[i + 1]
		end
		if Q then
			Q[w.n + 1] = P
			for _, c in w.ca do
				local a, b = c[1], c[2]
				local d = Q[b] - Q[a]
				local R = angles(0, 0, side * atan2(d.Y, abs(d.X)))
				B[c[3]] = body * (R + ((Q[a] + Q[b]) / 2 - R * ((J[a] + J[b]) / 2)))
			end
		end
	end
end

local function solveLimbs(r: Rig)
	local B = r.B
	local ph, fin, amp = r.ph, r.fn, r.swing
	local lift = clamp(r.lift, -0.6, 1.3) * (if r.gait == "cape" then 1.7 else 1)
	for _, l in r.limbs do
		local what, J, first, n = l.what, l.J, l.first, l.n
		local side = l.side
		local up = if l.hand == 0 then 0 elseif l.hand < 0 then r.aL else r.aR
		local parent: CFrame = B[l.parent]
		local M = parent
		for i = 1, n do
			local R
			local ang -- about how far it turns here, for the tuck
			if what == "octopus" then
				local shut = 1 - spread(ph - (i - 1) * 0.55)
				ang = (if i == 1 then -0.5 else -0.26) * shut * amp * l.ease + 0.06 * sin(fin * 0.4 + i * 0.8 + l.phase) + (if i == 1 then 0.3 else 0.12) * lift * l.ease
				R = axisAngle(l.axis, ang)
			elseif what == "jelly" then
				local open = spread(ph - (i - 1) * 0.7)
				ang = (if i == 1 then 0.2 * open - 0.14 else 0.2 * open - 0.1) * amp * l.ease + 0.07 * sin(fin * 0.35 - i * 0.8 + l.phase) + (if i == 1 then 0.3 else 0.12) * lift * l.ease
				R = axisAngle(l.axis, ang)
			elseif what == "star" then
				ang = 0.1 * sin(fin * 0.3 - i * 0.6 + l.phase) * (0.5 + i / n) + 0.15 * lift
				R = axisAngle(l.axis, ang)
			elseif what == "claw" then -- arms that belong to something with legs: a slow, idle gesture
				ang = 0.07 * sin(fin * 0.32 + l.phase * 2 - i * 0.6) + 0.12 * max(lift, -0.3)
				R = axisAngle(l.raise, ang)
			elseif what == "leg" then
				local a = ph + l.phase
				local high = 0.5 + 0.5 * sin(a)
				high *= high * amp
				ang = 0.3 * high
				if i == 1 then
					R = angles(0, -side * 0.2 * amp * cos(a), side * (0.28 * high - 0.03 + 0.12 * max(lift, 0)))
				else
					R = angles(0, 0, -side * ang)
				end
			elseif what == "stomp" then -- up slowly, down with a thump
				local a = (ph + l.phase) / TAU % 1
				local high = (if a < 0.7 then sin(PI / 2 * a / 0.7) else 1 - ((a - 0.7) / 0.3) ^ 2) * amp
				ang = if i == 1 then 0.32 * high else -0.3 * high
				R = angles(ang, 0, 0)
			elseif what == "row" then -- little swimming legs, one after the other
				ang = 0.4 * amp * sin(ph - l.row * 0.8 - (i - 1) * 0.7)
				R = angles(ang, 0, 0)
			elseif what == "paddle" then -- an axolotl's: reach, push, tuck
				local a = ph + l.phase
				ang = 0.4 * amp
				R = angles(0, -side * ang * sin(a), side * 0.18 * amp * cos(a))
			elseif what == "gallop" then
				local a = ph + (if side > 0 then 0.7 else 0)
				if i == 1 then
					ang = 0.42 * amp * sin(a) + 0.4 * max(lift, 0)
				else
					ang = -0.5 * amp * (0.5 + 0.5 * cos(a)) - 0.3 * max(lift, 0)
				end
				R = angles(ang, 0, 0)
			elseif what == "flip" then
				local a = ph - (i - 1) * 0.6
				if l.front then
					local k = if i == 1 then amp else amp * 0.5
					-- the front edge leads on the way down; the stroke sweeps back as it goes
					ang = 0.48 * k
					R = angles(0, side * 0.2 * k * sin(a - 0.6), side * (ang * sin(a + l.phase) + 0.06 + 0.3 * r.flare)) * angles(0.32 * k * cos(a), 0, 0)
				else
					ang = 0.24 * amp
					R = angles(0, side * ang * sin(a + (if side > 0 then 0 else PI)), side * 0.14 * amp * sin(a + 2))
				end
			elseif what == "flapper" then -- penguin wings hang by its sides: out and back, never into the belly
				ang = 0.1 + 0.55 * amp * (0.5 - 0.5 * cos(ph)) + 0.35 * r.flare
				R = angles(0.2 * amp * sin(ph), 0, side * ang)
			elseif what == "fan" then -- a moth's wings stand upright: they beat backwards and open again
				ang = l.reach * amp * (0.5 - 0.5 * cos(ph - (i - 1) * 0.5)) - 0.12 * r.flare
				R = angles(0, -side * ang, side * 0.08 * amp * sin(ph - 0.8))
			elseif what == "wheel" then
				ang = 0
				R = angles(-r.wheel, 0, 0)
			elseif what == "jaw" then
				ang = 0.05 + 0.05 * sin(fin * 0.4) + max(0, 1.6 * r.hP)
				R = angles(-ang, 0, 0)
			else -- a lure or a spare chain: a loose dangle that trails behind turns
				ang = 0.11 * sin(fin * 0.5 - i * 0.7 + l.phase) - 0.5 * r.hP / i
				R = axisAngle(l.axis, ang)
			end
			if up ~= 0 then
				local a = up * (if i == 1 then 1 else 0.4)
				R = axisAngle(l.raise, a) * R
				ang = abs(ang) + abs(a)
			end
			local j = J[i]
			if l.flat then
				M = parent -- its pieces all grow out of the body
			end
			M *= R + (j - R * j - l.pull[i] * abs(ang))
			B[first + i - 1] = M
		end
	end
end

local function solveFins(r: Rig)
	local B = r.B
	local fin, amp, flare = r.fn, r.finAmp, clamp(r.flare, -0.6, 1.3)
	for _, f in r.fins do
		local mode = f.mode
		if mode == 5 then -- a loose piece that sways
			local a, k = r.ph + f.lag, f.w * r.swing
			B[f.bone] = B[f.parent] * CFrame.new(sin(a) * k, 0, cos(a * 0.8) * k * 0.6)
			continue
		end
		local a = fin * f.mul + f.lag
		local R
		local ang = f.amp * amp * sin(a)
		if mode == 1 then -- both fins in one mesh, rowing together
			ang += 0.2 * f.amp / 0.28 * flare
			R = angles(ang, 0, 0)
		elseif mode == 2 then -- one fin: flaps and feathers
			ang += 0.24 * flare
			R = angles(0.5 * f.amp * amp * cos(a), 0, f.side * ang)
		elseif mode == 3 then -- a seahorse's back fin
			ang = f.amp * sin(a)
			R = angles(0, ang, 0)
		elseif mode == 6 then -- a cape: hangs from the shoulders, lifts when it moves
			ang = 0.12 + 0.08 * sin(a) + 0.05 * r.speed + 0.3 * flare
			R = angles(-ang, 0, 0.05 * sin(a * 0.7))
		else -- a ray's tail, trailing behind the wing beat
			ang = f.amp * r.swing
			R = orient(ang * sin(r.ph - 1.8), 0.1 * sin(a * 0.6) - r.bend * 0.6, 0)
		end
		local p = f.pivot
		B[f.bone] = B[f.parent] * (R + (p - R * p - f.pull * abs(ang)))
	end
end

-- what the body itself does with each beat of its limbs
local function carried(r: Rig): CFrame
	local gait = r.gait
	local ph, amp, size = r.ph, r.swing, r.size
	if gait == "ray" then
		-- the body rides against the wings
		return angles(0.04 * amp * cos(ph), 0, 0) + vec(0, -0.05 * r.span * amp * sin(ph - 0.5), 0)
	elseif gait == "turtle" then
		return angles(0.05 * amp * cos(ph), 0, 0) + vec(0, -0.03 * size.X * amp * sin(ph - 0.4), 0)
	elseif gait == "octopus" or gait == "jelly" or gait == "cape" then
		return CFrame.new(0, 0.05 * size.Y * amp * cos(ph - 0.5), 0)
	elseif gait == "crab" or gait == "walker" then
		return angles(0, 0, 0.03 * amp * sin(ph)) + vec(0, 0.012 * size.X * amp * (1 + cos(ph * 2)), 0)
	elseif gait == "monster" then
		return angles(0, 0.05 * amp * sin(ph), 0.05 * amp * sin(ph)) + vec(0, 0.012 * size.Y * amp * (1 + cos(ph * 2)), 0)
	elseif gait == "penguin" then
		return CFrame.new(0, -0.025 * size.Y * amp * cos(ph - 0.6), 0)
	elseif gait == "moth" then
		return CFrame.new(0, 0.035 * size.Y * amp * sin(ph - 0.4), 0)
	elseif gait == "keeper" then
		return CFrame.new(0, 0.008 * size.Y * amp * sin(ph - 0.4), 0)
	elseif gait == "otter" or gait == "sit" then
		return angles(0.03 * sin(ph), 0, 0.04 * sin(ph * 0.5))
	elseif gait == "float" then
		return angles(0.04 * sin(ph * 0.7), 0.06 * sin(ph * 0.4), 0.05 * sin(ph))
	elseif gait == "spinner" then
		return angles(0.05 * sin(ph * 0.6), 0.1 * sin(ph * 0.5), 0.06 * sin(ph))
	end
	return CFrame.identity
end

-- works out where every bone goes for a model whose root is at `base`
local function solve(r: Rig, base: CFrame)
	local long = r.long
	base *= orient(r.mP, r.mW, r.mR) + vec(r.mX * long, r.mY * long, r.mZ * long)
	if r.J then
		solveSpine(r, base)
	else
		if r.hP ~= 0 or r.hW ~= 0 then -- no neck: it looks with its whole body
			base *= orient(r.hP * 0.6, r.hW * 0.8, 0)
		end
		r.B[1] = base * carried(r)
		if r.gait == "ray" then
			solveWings(r)
		end
	end
	if #r.limbs > 0 then
		solveLimbs(r)
	end
	if #r.fins > 0 then
		solveFins(r)
	end
end

-- front-view pixel models: every pixel row slides a little, more toward the bottom
local function swayed(r: Rig, i: number): CFrame
	local rest = r.rest[i]
	local w = r.sway[i]
	if not w or w <= 0.01 then
		return r.B[r.bone[i]] * rest
	end
	local p = rest.Position
	local big = max(r.size.X, r.size.Y)
	local ph = r.phase
	local squeeze = -0.1 * (1 - spread(ph * 0.8)) * w * r.amp
	return r.B[1] * (rest + vec(sin(ph + p.Y * 3.6 / big) * 0.05 * big * w * r.amp + p.X * squeeze, 0, cos(ph * 0.8 + p.X * 6 / big) * 0.03 * big * w * r.amp))
end

---------------------------------------------------------------------------
-- Moving parts in the world: collected over a frame, then moved in one go
---------------------------------------------------------------------------
local moveParts: { BasePart } = {}
local moveCfs: { CFrame } = {}
local moves = 0

local function queue(r: Rig)
	local B, bone, rest = r.B, r.bone, r.rest
	local n = moves
	if r.sway then
		for i, p in r.parts do
			n += 1
			moveParts[n] = p
			moveCfs[n] = swayed(r, i)
		end
	else
		for i, p in r.parts do
			n += 1
			moveParts[n] = p
			moveCfs[n] = B[bone[i]] * rest[i]
		end
	end
	moves = n
end

-- Blows a fish up a little (its parts really get bigger), in steps so the parts change size only a few times.
-- `first` = where its parts start in the list of moves. Not in menus: those copy the pose, not the sizes.
local function blowUp(r: Rig, base: CFrame, first: number)
	local at = floor(r.puff * 6 + 0.5)
	if at ~= r.puffAt then
		if not r.sizes then
			r.sizes = {}
			for i, p in r.parts do
				r.sizes[i] = p.Size
			end
		end
		r.puffAt = at
		for i, p in r.parts do
			p.Size = r.sizes[i] * (1 + at * 0.025)
		end
	end
	if at > 0 then
		local mid, k = base.Position, at * 0.025
		for i = first, moves do
			local cf = moveCfs[i]
			moveCfs[i] = cf + (cf.Position - mid) * k
		end
	end
end

function Animator.flush()
	if moves == 0 then
		return
	end
	local ok = pcall(workspace.BulkMoveTo, workspace, moveParts, moveCfs, Enum.BulkMoveMode.FireCFrameChanged)
	if not ok then
		for i, p in moveParts do
			p.CFrame = moveCfs[i]
		end
	end
	table.clear(moveParts)
	table.clear(moveCfs)
	moves = 0
end

---------------------------------------------------------------------------
-- Taking a model over
---------------------------------------------------------------------------
-- Reads the rig, then unwelds and anchors the parts (locally). Returns the rig and whether the root is
-- held by a weld to something outside the model (a follower fish riding on its owner).
local function takeOver(model: Model): (Rig, boolean)
	local r = build(model)
	local root = r.root
	-- Read every part's pose BEFORE removing the welds, and pin it back once anchored. Right after a
	-- PivotTo, welded unanchored parts only catch up with the root on the next physics step; destroying
	-- the welds first stranded them where the model was built (the world origin, by the beach dock),
	-- while the root alone went to the nest: every voxel guardian was drawn at the dock in pieces.
	local poses: { [BasePart]: CFrame } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			poses[d] = d.CFrame
		end
	end
	-- a weld from the root to something outside the model stays, and the root stays unanchored so it
	-- keeps riding along; only the inner welds go
	local heldByOutside = false
	for _, d in model:GetDescendants() do
		if d:IsA("WeldConstraint") then
			local a0, a1 = d.Part0, d.Part1
			local outside = not a0 or not a1 or not a0:IsDescendantOf(model) or not a1:IsDescendantOf(model)
			if outside then
				heldByOutside = true
			else
				d:Destroy() -- local only; lets us pose each part ourselves
			end
		end
	end
	for p, cf in poses do
		if not (heldByOutside and p == root) then
			p.Anchored = true
			p.CFrame = cf
		end
	end
	return r, heldByOutside
end

-- For menus and the egg reveal: poses a model that isn't in the world (a ViewportFrame's), exactly
-- like the ones that are. The rest pose is read now, so call this before moving any parts by hand.
function Animator.poser(model: Model): any
	local r = takeOver(model)
	local root, parts, rest, bone = r.root, r.parts, r.rest, r.bone
	-- models in menus are all about as big: go by how big this kind really is
	local mv = r.mv
	r.tempo = tempoOf(FishSize.tankStuds(r.species), mv)
	r.finTempo = sqrt(r.tempo)
	local poser = { gait = r.gait }
	-- base = where the model's PrimaryPart goes; speed in SwimSpeed units; turn in radians a second
	function poser.step(_self: any, dt: number, base: CFrame, speed: number?, turn: number?)
		advance(r, clamp(dt or 0, 0, 0.1), speed or model:GetAttribute("SwimSpeed") or CALM, nil, turn or 0)
		solve(r, base)
		if root then
			root.CFrame = base
		end
		if r.sway then
			for i, p in parts do
				p.CFrame = swayed(r, i)
			end
		else
			local B = r.B
			for i, p in parts do
				p.CFrame = B[bone[i]] * rest[i]
			end
		end
	end
	return poser
end

-- For BigTankView, which moves its fish itself: take a model over, pose it, then flush once a frame.
function Animator.rig(model: Model): Rig
	return (takeOver(model))
end

-- speed in SwimSpeed units; amp 0..1.2 = how wide it swings (worked out from the speed if left out)
-- fold < 1 draws its pieces closer together along `axis`: a giant that turns round in a tank it is too long for
function Animator.pose(r: Rig, dt: number, base: CFrame, speed: number, amp: number?, turn: number?, axis: Vector3?, fold: number?)
	advance(r, dt, speed, amp, turn or 0)
	solve(r, base)
	if r.root then
		moves += 1
		moveParts[moves] = r.root
		moveCfs[moves] = base
	end
	local first = moves + 1
	queue(r)
	if r.puff > 0 or r.puffAt > 0 then
		blowUp(r, base, first)
	end
	if axis and fold and fold < 1 then
		local p0, k = base.Position, fold - 1
		for i = first, moves do
			local cf = moveCfs[i]
			moveCfs[i] = cf + axis * ((cf.Position - p0):Dot(axis) * k)
		end
	end
end

---------------------------------------------------------------------------
-- Models that somebody else moves (guardians, hatchery fish, followers)
---------------------------------------------------------------------------
type Entry = { rig: Rig, held: boolean, wait: number, skip: number, pos: Vector3, yaw: number, vel: number, rot: CFrame }
local entries: { [Model]: Entry } = {}

local function yawOf(cf: CFrame): number
	local look = cf.LookVector
	return atan2(-look.X, -look.Z)
end

function Animator.register(model: Model): boolean
	if entries[model] then
		return true
	end
	local root = model.PrimaryPart
	if not root then
		return false
	end
	local r, held = takeOver(model)
	r.room = held -- a follower has the whole sea to loop in
	entries[model] = {
		rig = r,
		held = held,
		wait = 0,
		skip = math.random(1, 3),
		pos = root.Position,
		yaw = yawOf(root.CFrame),
		vel = 0,
		rot = root.CFrame.Rotation,
	}
	return true
end

local function onTagged(m: Instance)
	if m:IsA("Model") then
		task.defer(function()
			-- with streaming, the root can arrive long after the model (or come back after a far trip)
			while m:IsDescendantOf(workspace) and not Animator.register(m) do
				task.wait(0.5)
			end
		end)
	end
end
for _, tag in { "TankFish", "FollowerFish" } do
	CollectionService:GetInstanceAddedSignal(tag):Connect(onTagged)
	for _, m in CollectionService:GetTagged(tag) do
		onTagged(m)
	end
end

-- Is a ball at `p` inside the camera's view? (call Animator.look once a frame first)
local camPos, camLook, camRight, camUp = Vector3.zero, -Vector3.zAxis, Vector3.xAxis, Vector3.yAxis
local edgeX, edgeY, slackX, slackY = 1, 1, 1, 1
function Animator.look()
	local cam = workspace.CurrentCamera
	if not cam then
		return
	end
	local cf = cam.CFrame
	camPos, camLook, camRight, camUp = cf.Position, cf.LookVector, cf.RightVector, cf.UpVector
	local view = cam.ViewportSize
	edgeY = math.tan(math.rad(cam.FieldOfView) / 2)
	edgeX = edgeY * (if view.Y > 1 then view.X / view.Y else 2)
	slackX, slackY = sqrt(1 + edgeX * edgeX), sqrt(1 + edgeY * edgeY)
end

-- distance to the camera, and whether it can be seen
function Animator.seen(p: Vector3, radius: number): (number, boolean)
	local d = p - camPos
	local ahead = d:Dot(camLook)
	local dist = d.Magnitude
	if dist < radius * 2 then
		return dist, true
	end
	return dist, ahead > -radius and abs(d:Dot(camRight)) < ahead * edgeX + radius * slackX and abs(d:Dot(camUp)) < ahead * edgeY + radius * slackY
end

RunService.RenderStepped:Connect(function(dt)
	Animator.look()
	for model, e in entries do
		local root = model.PrimaryPart
		if not model.Parent or not root then
			entries[model] = nil
			if model.Parent then
				onTagged(model) -- its root streamed out: pick it up again when it comes back
			end
			continue
		end
		e.wait += dt
		e.skip -= 1
		if e.skip > 0 then
			continue
		end
		local r = e.rig
		local base = root.CFrame
		local pos = base.Position
		local dist, seen = Animator.seen(pos, r.size.Magnitude * 0.6 + 1)
		if e.held then
			-- a follower's parts are on their own once unwelded, so even a far one has to keep up
			e.skip = if dist > 400 then 20 elseif dist > RANGE then 6 elseif not seen then 3 elseif dist > 70 then 2 else 1
		elseif dist > RANGE or not seen then
			e.skip = 1
			e.wait = min(e.wait, 0.1)
			e.pos, e.yaw = pos, yawOf(base)
			continue
		else
			e.skip = if dist > 100 then 3 elseif dist > 60 then 2 else 1
		end
		local step = max(e.wait, 1e-3)
		e.wait = 0
		local speed, turn = model:GetAttribute("SwimSpeed"), model:GetAttribute("SwimTurn")
		local yaw = yawOf(base)
		if not speed then
			-- nobody says how fast it swims: go by how fast it really moves, in body lengths a second
			local v = (pos - e.pos).Magnitude / step
			if v < 150 then -- (anything faster is a teleport)
				e.vel += (v - e.vel) * (1 - exp(-step * 5))
			end
			speed = 2.6 + 6.5 * (1 - exp(-e.vel / max(r.L, 1) / 2.5))
			if not turn then
				turn = clamp(((yaw - e.yaw + math.pi) % (2 * math.pi) - math.pi) / step, -3, 3)
			end
		end
		e.pos, e.yaw = pos, yaw
		advance(r, min(step, 0.1), speed :: number, nil, turn or 0)
		if e.held then
			-- followers come round a moment after their owner, bob and lean into the turn
			e.rot = if step > 0.25 then base.Rotation else e.rot:Lerp(base.Rotation, 1 - exp(-step * 9))
			base = e.rot * angles(0, 0, r.bend * 0.35) + pos + vec(0, sin(r.fin * 0.45) * 0.05 * r.L, 0)
		end
		solve(r, base)
		queue(r)
	end
	Animator.flush()
end)

return Animator
