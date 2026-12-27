-- Little pixel pictures that pop off a fish when it is caught (client/CatchMoves).
-- art = rows, the top one first; key = colours of the letters; neon = letters that glow; size = times bigger.
-- Rows that repeat become one block, so most of these are 3 to 8 parts.
local rgb = Color3.fromRGB

local YELLOW, ORANGE, RED = rgb(255, 214, 84), rgb(244, 146, 52), rgb(226, 70, 70)
local WHITE, ICE, BLUE = rgb(240, 244, 248), rgb(168, 218, 240), rgb(86, 146, 226)
local PINK, GREEN, BROWN, INK = rgb(248, 132, 176), rgb(112, 190, 92), rgb(150, 102, 64), rgb(44, 42, 60)

return {
	heart = { art = { "a.a", "aaa", ".a." }, key = { a = rgb(240, 84, 112) }, size = 1.3 },
	star = { art = { "..a..", "aabaa", ".aaa.", ".a.a." }, key = { a = YELLOW, b = rgb(255, 240, 180) } },
	note = { art = { ".aa", ".a.", "aa.", "aa." }, key = { a = INK }, size = 1.15 },
	zed = { art = { "aaa", "..a", ".a.", "aaa" }, key = { a = WHITE } },
	coin = { art = { ".a.", "aba", ".a." }, key = { a = YELLOW, b = rgb(214, 156, 46) }, size = 1.2 },
	bolt = { art = { ".aa", "aa.", ".aa", ".a." }, key = { a = rgb(214, 180, 60) }, neon = "a", size = 1.1 },
	crown = { art = { "a.a.a", "aaaaa", "abababa" }, key = { a = YELLOW, b = RED }, size = 0.9 },
	drop = { art = { ".a.", "aaa", "aba" }, key = { a = BLUE, b = ICE } },
	snow = { art = { "a.a", ".b.", "a.a" }, key = { a = ICE, b = WHITE }, size = 1.2 },
	leaf = { art = { ".aa", "aba", "ab." }, key = { a = GREEN, b = rgb(76, 146, 70) }, size = 1.1 },
	flame = { art = { ".a.", "aab", "bcb" }, key = { a = RED, b = ORANGE, c = YELLOW }, size = 1.2 },
	moon = { art = { ".aa", "aa.", "aa.", ".aa" }, key = { a = rgb(255, 236, 170) } },
	gear = { art = { "a.a.a", ".aaa.", "aabaa", ".aaa.", "a.a.a" }, key = { a = rgb(202, 160, 84), b = INK }, size = 0.8 },
	bubble = { art = { ".a.", "aba", ".a." }, key = { a = ICE, b = WHITE }, size = 1.2 },
	bone = { art = { "a...a", "aaaaa", "a...a" }, key = { a = rgb(238, 230, 206) } },
	gem = { art = { "aba", "bab", ".a." }, key = { a = rgb(120, 214, 226), b = WHITE }, size = 1.1 },
	flower = { art = { ".a.", "aba", ".a." }, key = { a = PINK, b = YELLOW }, size = 1.25 },
	wifi = { art = { ".aaa.", "a...a", ".aaa.", "..a.." }, key = { a = BLUE } },
	ring = { art = { ".aaa.", "a...a", ".aaa." }, key = { a = rgb(226, 190, 120) } },
	anchor = { art = { "..a..", ".aaa.", "a.a.a", ".aaa." }, key = { a = rgb(124, 140, 156) } },
	flag = { art = { "aab", "aab", "b..", "b.." }, key = { a = RED, b = WHITE } },
	book = { art = { "aabaa", "aabaa", "bbbbb" }, key = { a = rgb(255, 243, 214), b = rgb(178, 58, 72) } },
	rainbow = { art = { ".aaa.", "abbba", "bc.cb" }, key = { a = RED, b = YELLOW, c = BLUE } },
	bang = { art = { "a", "a", ".", "a" }, key = { a = RED }, size = 1.5 },
	what = { art = { "aa.", "..a", ".a.", "...", ".a." }, key = { a = WHITE } },
	dots = { art = { "a.a.a" }, key = { a = WHITE }, size = 1.2 },
	pop = { art = { "a.a.a", ".bbb.", "abbba", ".bbb.", "a.a.a" }, key = { a = YELLOW, b = WHITE }, size = 0.8 },
	pixel = { art = { "ab.", ".ab", "b.a" }, key = { a = rgb(232, 74, 196), b = rgb(92, 224, 132) }, size = 1.1 },
	glove = { art = { "aaa.", "aaab", "bbb." }, key = { a = RED, b = WHITE }, size = 1.2 },
	carrot = { art = { "b.", "aa", "aa", ".a" }, key = { a = ORANGE, b = GREEN } },
	candy = { art = { "b.a.b", "bacab", "b.a.b" }, key = { a = PINK, b = WHITE, c = RED }, size = 0.9 },
	egg = { art = { ".a.", "aba", "aaa" }, key = { a = rgb(255, 244, 220), b = BROWN }, size = 1.2 },
	eye = { art = { ".aaa.", "abcba", ".aaa." }, key = { a = WHITE, b = BLUE, c = INK } },
	paper = { art = { "aa.", "aab", "aaa" }, key = { a = WHITE, b = ICE }, size = 1.1 },
	planet = { art = { "..a..", "baaab", "..a.." }, key = { a = ORANGE, b = rgb(196, 160, 240) } },
	sword = { art = { "a", "a", "a", "b" }, key = { a = WHITE, b = BROWN }, size = 1.3 },
	bell = { art = { ".a.", "aaa", "aaa", ".b." }, key = { a = YELLOW, b = INK } },
	drum = { art = { "bbb", "aaa", "bbb" }, key = { a = RED, b = rgb(255, 243, 214) }, size = 1.1 },
	hourglass = { art = { "aaa", ".b.", "aaa" }, key = { a = rgb(202, 160, 84), b = YELLOW }, size = 1.2 },
	cloud = { art = { ".aa..", "aaaaa" }, key = { a = WHITE }, size = 1.1 },
	present = { art = { "aba", "bbb", "aba" }, key = { a = RED, b = YELLOW }, size = 1.2 },
	trident = { art = { "a.a.a", "aaaaa", "..a..", "..a.." }, key = { a = YELLOW } },
	kelp = { art = { "a.", ".a", "a.", ".a" }, key = { a = GREEN }, size = 1.1 },
	stone = { art = { "aab", "abb" }, key = { a = rgb(150, 140, 128), b = rgb(112, 104, 98) }, size = 1.1 },
}
