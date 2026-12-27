-- Written by assets/blender/fish_batch4.py (export). Puts the 32 rebuilt fish into the game.
-- Run in Studio (Edit) after inserting the uploaded FishBatch4.glb as ServerStorage.FishBatch4Import.
-- Every fish found there replaces the template of the same name in ReplicatedStorage.FishModels; the old
-- template moves to ServerStorage.FishModelsOld (nothing is deleted). A fish with a missing or misshapen
-- part is reported and left alone, so the script can be run again; a partial upload is fine too.
local KEEP_OLD_VIEW = true -- false = use the View each model was designed for, when the old one differs
-- name = { View, number of parts, checksum of the part names, { box size xyz, average part centre xyz,
-- average eye centre xyz (both from the middle of the box) }, part sizes in 1/100 stud, two base-36 digits each }
local FISH = {
	["Leviathan"] = { "side", 45, 202324, { 2.42,1.95,4.94,0.00,-0.13,-0.19,0.00,0.51,-1.64 }, "4i2411371917370x0t360l0e2m0h2d2m0h2d2z1y482j1e46401r691u0n2p340s0d2024241u1b10050x2d262f211z1u1905132j2a2h1u231v1r05191y241u231x172b051r1d280n0g1w1y1y1q191p052217210q0i1q1m1x1k0v1h3s0a18051l1y1t0m0l1f1g1v1b0o17051o2g131j1b0z111e0513190q0m1g0n0k1d062q1l050l15033r2727111z" },
	["Jade Leviathan"] = { "side", 44, 433006, { 2.13,2.27,4.94,0.00,-0.33,-0.18,0.00,0.16,-1.61 }, "4i2w1p391918390y0t380l0f270f24270f241a0a181a0a18321w412k16411005064w6b5z1v0k2k370s0e1x1t221q1f130a101h22211v1v1y1l0a0x1b261r1x1z192l0a1a112624241z1e1u0a1j1c201o2j1t0q160a18311t1x1v1n1g1i0a191h1i1e1l1d131y0a0t0s151c1e11181e0a0y120r191e0o16130a0y14061q1r032e2g290o1u" },
	["Rainbow Leviathan"] = { "side", 44, 917011, { 2.62,2.63,4.88,0.00,-0.39,-0.39,0.00,0.18,-1.77 }, "4a3036450v332v14343m1i1h3n140z3l0p0h2w0j2o2w0j2o3d223v2r163u120506322y3o210k2e3l0y0m1x1q231q1912070w242220201v1t1b07102b261w1u1z1t1t07101t261l1t1z172b071j18201y1p1t1b1p0720181t1l1w1n0x1g071j1z1i171v1d0p17071m2g151c1b11111e07111a0r0m1g0p0k1d070o18062u1q033x2c2f0q1n" },
	["Koi Dragon"] = { "side", 43, 659450, { 2.33,2.26,5.21,0.00,-0.35,-0.44,0.00,0.17,-1.80 }, "4o2b0t3z1z263b1e1c3c0z0v3b0m0g1t0c1v270d221t0c1v270d22331w3w2k163w5a5q5t1u0k2f3b0v0i1x1t1p1q1f131s1d1s221u1v1v1y1l1z1u2o261r1x1z192l262m1u261k221z1e1u262y1t201n251t0q161x2c3j1s1x1v1n1g1i401w2c1i1e1l1d131y1c1h12151c1911181e151x120r191d0o1613062m30033i3r290p1p" },
	["Celestial Dragon"] = { "side", 45, 650186, { 2.48,2.59,5.17,0.00,-0.39,-0.43,0.00,0.19,-1.70 }, "3v3j2r0u1y2b391a183a0x0t380l0e2p0i2e2p0i2e311y422k16415j3d661x0k2o360t0e1x1q231q1912070w241x150w2220201v1t1b070z2a2a1e0x261w1u1z1t1t070w1s290y1f261l1t1z172b071f17291c0w201y1p1t1b1p071v18220y1b1t1l1w1n0x1g071g1y1i171v1d0p17071j2d151c1b11111e070y170r0m1f0p0k1d07393e290r1u" },
	["Solar Leviathan"] = { "side", 45, 561212, { 2.55,2.55,4.99,0.00,-0.29,-0.43,0.00,0.29,-1.77 }, "57570q73730r331716330w0s320k0e2p0i2e2p0i2e2w1u3v2f183t2d26561s0m2g300r0c2024241u1b10090u1o050s1p262f211z1u19090y1t050s1o2a2h1u231v1r090q1e050l1b241u231x172b09130s0514101w1y1y1q191p09231c1q1m1x1k0v1h091m231f1g1v1b0o17091o2m131j1b0z111e090z1g0q0m1g0n0k1d092u2l033v32250v1r" },
	["Dream Eater Leviathan"] = { "side", 45, 962731, { 2.25,1.78,5.63,0.00,-0.10,0.06,0.00,0.41,-1.41 }, "3o1i1h3p150z3o0p0i2d0g272d0g273q2w5v2t1b3j43263r220q253o0r0o1x1t221q1f13080x1s22211v1v1y1l080u1q220x0x261r1x1z192l081j1d26140m2624241z1e1u081t1826110r201o2j1t0q16081d3a1z14101t1x1v1n1g1i08181s1r0v0o1i1e1l1d131y080t121e0r0d151c1e11181e0815110r191e0o1613082m340b1c1d2g0w1f" },
	["Fever Dream Dragon"] = { "side", 40, 935078, { 2.42,2.53,4.43,0.00,-0.36,-0.11,-0.00,0.31,-1.44 }, "3l1n1l0s0h0n3m140y3k120n2m0h2d2m0h2d3c1y3r2p1o3s3w393v230w291427223l160t1x1x261q1k111w1j2b2226221v241h231r2g261q211z1f2u242e1l2629291z1n1y272722201t2r1t0t151y1v391t231z1n1o1j1s1y2b1i1h1q1d17261h1j1b151l1i111i1d131h180r1i1c0o1f110j2i212d131l" },
	["Tidal Phoenix Fish"] = { "side", 41, 81097, { 2.68,2.84,5.67,-0.00,-0.31,-0.64,0.00,0.16,-2.08 }, "4k1s1z4c32493b1e1d3b110w3a0n0h2727372t2w3x2727372t2w3x301w2t2f0z2t3a0v0k1a1o1p1y1r261s1a13070u202323221x1v1c070x26281z1w201w1v070r1s281o1v201a2d071c1821201q1v1d1q071s1b1u1o1x1o0y1h071d201j191w1e0q17071g2e161d1c12121f070w190s0n1g0p0l1e0a5b580f4x3s" },
	["Hydra Serpent"] = { "side", 39, 99140, { 2.64,2.45,5.27,0.04,-0.40,-0.18,0.00,0.33,-2.02 }, "573t2z7b3a227b311q7c2s1g270f24270f24765k5e7345436w3g4g6u2n2s7b2w1g2m2g1p2d1215070s1r2p2e1k2g1d1r07181i2g241q28121r071c15281v1t21101o071i15201r1q1u0t1c071b1t1q1k1j1l0r1807171v1e1j1g190v1507191r1116180y0q1d070t100o0o170m0m14072f2p782o28" },
	["Nessie"] = { "side", 45, 125343, { 2.54,3.01,5.09,-0.00,-0.39,-0.36,0.00,0.84,-1.88 }, "35342f270c0g2p18162q0w0r2o0j0e1l0u2h1l0u2h2j10322j10322k1r3q230u3r1z0m232q0o0l1c1l1h151f0j0a140o1f1r1l181r0x0a11111p1w1s1h1v170a0y183122282m241z0a0q1k3p2d21361u270a0z1a3s191c360r0q3s2e27381k200a131v3w191a3c0t123d26202w1d1u0a1e1m2n0r0w2c1k1y200z220a151g120w1y0x0u1t0a1r2u" },
	["Endless Serpent"] = { "side", 45, 891099, { 1.91,2.27,4.73,-0.18,-0.20,-0.19,-0.12,0.06,-1.59 }, "0m1d2t331716330w0r320k0e1z0e1z1z0e1z2w1s3s2f153s4n215f1s0k2f310r0d222c2m1w1x220k1h2d151m29131j210z2f3f1x1j2o1s1b2w090y2g1x1n2n1r182z0d1g1j202k1t1u2z1r0e1q0y1y2d1z1t2q1w0e191o1v1e2q1q15350e151l1s2a221n2h270e1t111m2k1f1i2w160d1k1a1d1h2f191d2n0a0w22180y2g150r2j0h0s23250o1p" },
	["Oarfish"] = { "side", 44, 328923, { 1.58,3.34,5.06,-0.00,-0.51,-0.33,-0.00,-0.33,-1.85 }, "0a57662c17172d0w0u2d0k0g1t2j3j1u2j3k221x2r1e0x2r0p0q0e0g0h072d0n0m1h1t1w1c121a060w1r1g120v1i1v1v1d1g1p06101o1j180t1g1q1o1c171v0610141h180q1f1q1l1a0z1q0616151f150t1b1l1s170v1k06121k1b110t151a1l110s1f060x1p140x0s0z1a1m0w0s1a06191x0r141d0p0q1h0611160h0k1f0f0g1b061o2f" },
	["Lava Eel"] = { "side", 45, 176242, { 1.19,1.94,4.93,0.00,-0.12,-0.30,0.00,0.65,-1.79 }, "2k0y112j0n0o2e0e072l22402g223r291g3x3b1s1l24112x2b0j0d1x22221m190v0c0v1x1w1c0h222c211q1u140c0y25241g0i262e1v1u1u1n0c0t1p26130l201s231p15280c1a12241b0y1t201w1j121p0c1q171w0x1e1j1m1v1b0p1g0c1b1v1j0i15191e1t120o150c1e2a170t160y1g1b0t111c0c0y180n0n1f0j0i1c0c0l1806202a2h1o22" },
	["Black Hole Eel"] = { "side", 45, 602822, { 1.93,1.67,4.97,0.00,0.09,0.31,0.00,0.57,-1.21 }, "2k0z102j0n0n2e0e072l20402g273p291b3y2r233828241v241a2w2e0k0f1p1f1i1j0s11060i1n1s1h1k1m161d060p1r3y3f275d4n301t1h1f1n151f060s1i1t1c1e1n0x1k060v181t1w0d1n1a1e1h0s1b060v1h1l1n0j1f121c1a0o19060s1f1d1f0e150v1a120k15060s1i1214090u0q160r0g13060s1e0r0s0c0j0o170i0d13060o170o0q0o" },
	["Moray Eel"] = { "side", 45, 604936, { 0.93,1.75,4.42,-0.00,-0.21,-0.22,0.00,0.33,-1.58 }, "091a1v2l13122l0s0p2l0h0e2f1t3q1t1c2w200w3s2c0x3c1j0w2g2l0j0h1m1p1x1h1a12070z1e1m0z0x1o1s1u1i1n1j070x1e1o1c0v1n1k1l1i1a1s070v121p16171m1c1l1h0v1u070y0q1m15161j1p1l1e141j072r1z1i0z191d181s180m1b072k1v1b0x1k16171l120r16072h1z140h160w18180t0y1c07231l0k0q1c0i0n1a071v1t1n101k" },
	["Wolf Eel"] = { "side", 39, 987344, { 1.54,1.29,4.27,0.00,-0.06,-0.36,0.00,0.45,-1.83 }, "2v13102v0t0m2r0i0a1n0l2g1n0l2g3b2q322s1a2p2m123230141z290o242s0j0f1q1m1s1k0y151k1e1g1r1p1r1l1d1h1p181q1r1l1g1l171n1915131q1f1g1k0w1m1r1x111m1h1l1h0v1l1k1w1a1f1g1j1b0u1b181t1g18141m140n15111d1u0y111b0v0p1b0s1d160l0q1c0j0d170f1s1y280p0s" },
	["Boxfish"] = { "side", 16, 234658, { 2.05,1.85,2.37,-0.00,0.02,-0.39,0.00,0.25,-1.05 }, "3p1b143o0y0o3j0l0c071a1c171y0y171y0y071a1c3o2v4o3m0v4a3q333g0v0p080i0b052q0d0c3m0q0i13131c07291g" },
	["Spotted Boxfish"] = { "side", 17, 717237, { 2.06,1.86,2.70,-0.00,0.02,-0.20,0.00,0.19,-1.02 }, "3n1b153n0y0o3i0l0c071d1f192210192210071d1f3k2k4z3j0w4p3q2o4w0v0p080i0b053l0q0j2u396315151d071t12032d10" },
	["Ringed Planet Puffer"] = { "side", 21, 921220, { 2.85,1.93,2.96,0.04,0.07,0.00,0.00,0.28,-0.76 }, "3h1a103f0x0k360k08071a1c171y0y171y0y071a1c4g414k3i1d124f484j6j296o0t0u0t7x2q834h2u1z5m2p6z0q0k080e0a043a0p0f13131c071p1003290y" },
	["Prism Puffer"] = { "side", 22, 933015, { 2.19,2.26,2.25,0.01,-0.10,-0.29,0.01,-0.01,-1.01 }, "211y0s3b1b0z390y0i2z0l08071a1c171y0y171y0y071a1c3t40483c1e11443p483t40480q0k0a0e0905340p0e4q5l0n605g1c505h1f3m3o1b13131c071p1003290y" },
	["Leafy Seahorse"] = { "side", 38, 729880, { 1.23,3.64,1.83,0.00,-0.15,0.02,0.00,0.87,-0.08 }, "2c3f4h2m1c1a2n0z0v2n0j0k072u1i0x1n0v0x1n0v2c2b441n1h440j0k091q0b0e2n0q0n0r0w171n181o1f0l0h221h221s0r1d3f0q1h2b1i2b1z1a1m37070q261l251v1q1b350b0q1w1k1i1m1j100p141k1d1e1917140r2s0w110w1c170s0s0r0p0k1j0p0v1m0l0e12200v0m0i14120f0r0l" },
	["Starlight Seahorse"] = { "side", 40, 84558, { 1.13,3.63,1.92,0.00,-0.33,0.01,0.00,0.63,-0.12 }, "1g1c1n0i1j1f2m1c1a2n0z0v2n0j0k072p1d03381d0x1n0v0x1n0v2c2b441n1h440j0k092n0q0n0r0w171n181o1f0l0h1k0q0k221h221s0r1d1t0s0p2b1i2b1z1a1m2a0m0j261l251v1q1b270l0i1w1k1i1m1j101m0i0d1d1e1917140r150g0c0w1c170s0s0r0x0j0c0p0v1m0l0e120i14120f0r0l090o0p" },
	["Aurora Seahorse"] = { "side", 39, 770401, { 1.13,3.52,2.52,-0.00,-0.34,-0.29,0.00,0.69,-0.42 }, "1g26212m1c1a2n0z0v2n0j0k0n1q3i0o2j36071z0o0o1h2x0x1n0v0x1n0v2c2b441n1h440j0k091q0b0e2n0q0n0r0w171n181o1f0l0h221h221s0r1d2b1i2b1z1a1m261l251v1q1b1w1k1i1m1j101x0s1v1d1e1917140r170l170w1c170s0s0r0x0q0w0p0v1m0l0e120p0q0g0i14120f0r0l0g0h0g" },
	["Mismatched Seahorse"] = { "side", 39, 176984, { 1.13,3.45,1.87,0.00,-0.09,0.00,-0.04,0.71,-0.11 }, "1h1z1r2o1q1n0l19140d0s0p2p0p0p033218072k190x1n0v0x1n0v282b440u14141n1h44121n1g0p1p0j0j0k092p0y0u0r0w171o181o1f0l0h24100e241h231t0r1e2e1j2d221a1o1u0g0m291m271x1s1c220d0o1y1l1j1o1j111y0e0m1f1e1918140s0w1c170s0s0r0p0v1m0l0e120i14120f0r0l" },
	["Spider Crab King"] = { "front", 37, 925390, { 3.87,1.95,3.01,-0.00,0.10,0.29,0.00,0.42,-0.36 }, "7n1t397t1v1z281o251e141g2s1b0z2p0x0f2d0l053v25483v0n46240h211r1x1b1m1q160p2y0i241y0v1y1q0q0u2y0g241y111x1q0w0t2y0g1q1x1e1l1q190o2y0j1r1x1b1m1q160p2y0i241y0v1y1q0q0u2y0g241y111x1q0w0t2y0g1q1x1e1l1q190o2y0j190c0b2i0n093n172n" },
	["Crystal Crab"] = { "front", 26, 645400, { 2.87,1.88,2.59,-0.00,-0.23,0.37,0.00,0.10,-0.14 }, "6g0v1w7i252x2n2b1c313k262g2i252l170w2i0v0e280j054c253i4c163c3y1k341s121015290l1w120n17290i1o121612290q1s121015290l1w120n17290i1o121612290q0u07062b09092c0l09" },
	["Coral Golem"] = { "side", 42, 146389, { 2.28,1.94,3.47,0.00,-0.18,0.02,0.00,-0.11,-1.06 }, "6c1i39630z0j2l140o2k0y0d240i04360u0y3g1w333f182v4d200t4o0z0q1e0u0x12250t1e0u0w12240t1d0u1012240u1e0u0x12250t1e0u0w12240t1d0u1012240u150a07290l063w1o1l3v151i1k2a0x1u0u0l3d1i1k3c0z1h161s0w1f0r0k2v1d1k2t0t1h0v1j0s130o0l2e0c172d171j2b0n1g19190w30061a1f0t0g" },
	["Golden Kraken"] = { "front", 44, 20105, { 4.00,2.71,3.68,0.04,-0.52,-0.03,0.04,-0.01,-0.59 }, "202n2p1l1s2h1j1y2e0r1310382n1t2p1z1d2n231f170o0m2v2n232l1s1n2h1y1k13120r1o2n2u1a1z2h1c232g0l0o13202n2p1l1s2h1j1y2e0p1211312n1r2l1z1c2k231d130o0l322n252p1s1p2k1y1l12130s1o2n2u1a1z2h1c232g0k0o133g1g123a140h2x0p08232h1j262s1g232h1j262s1g3o5p3y2b1a0h3q3c2i2t0x080m0w0x" },
	["The Sleepwalker"] = { "front", 35, 622191, { 2.51,3.10,1.92,-0.10,-0.39,-0.06,-0.07,0.14,-0.81 }, "0n181j0i181g0j180t0q1i0n0j1g0k0k1l0l1a180w16180n0w180t0j1i0s0d1g0r0k1k0e0q181j0r18130k180z0j1i0p0l1g0k0i1l0s1o180o1c180h0w180i0j1i0p0o1g0d0j1l0o4g333b14120h3x1g403s0h0u592t534r2m4q2c202c5c0l5c6c5f580e0g063i0d0c" },
	["Big Bang Whale"] = { "side", 30, 639973, { 3.27,2.64,3.89,-0.00,-0.55,-0.34,0.00,-0.53,-1.36 }, "412s3f3m3y4o4e10104f0r0p4f0h0e2q0y262b10262q0y262b10264f2j474a1p453g0w2y4j1a1p430j1p4b0e0k4f0k0j4c2f23461u1z0a111c420q1a3k211s3f1i1u0a1b1l2j0i0y2h1g1n2e121q1m0f0t480z2s19111q5m0a2n" },
	["Starmaker Ray"] = { "top", 38, 159918, { 3.50,0.72,3.40,-0.00,-0.10,-0.46,0.00,-0.04,-1.07 }, "2l0v0w2m0l0m2k0c0a2h114g220g4g260t251f0o1d2d0m1m1208062l0g0g0b0d17090f18070817120e10130n39130g391c0r2r130i2u130f2u1d0n22130d27130d271f0j1v13081f130b1f140e10130n39130g391c0r2r130i2u130f2u1d0n22130d27130d271f0j1v13081f130b1f140e10" },
}
local SS, RS = game:GetService("ServerStorage"), game:GetService("ReplicatedStorage")
local src = SS:FindFirstChild("FishBatch4Import")
assert(src, "ServerStorage.FishBatch4Import is missing")
local folder = RS:FindFirstChild("FishModels")
assert(folder, "ReplicatedStorage.FishModels is missing")

-- how much room a box takes along the axes of `cf`'s parent space
local function reach(cf: CFrame, size: Vector3): Vector3
	local x, y, z = cf.RightVector * size.X, cf.UpVector * size.Y, cf.LookVector * size.Z
	return Vector3.new(math.abs(x.X) + math.abs(y.X) + math.abs(z.X), math.abs(x.Y) + math.abs(y.Y) + math.abs(z.Y), math.abs(x.Z) + math.abs(y.Z) + math.abs(z.Z))
end

local function boxOf(items: { { cf: CFrame, size: Vector3 } }): (Vector3, Vector3)
	local lo, hi = Vector3.one * math.huge, Vector3.one * -math.huge
	for _, it in items do
		local h = reach(it.cf, it.size) / 2
		lo, hi = lo:Min(it.cf.Position - h), hi:Max(it.cf.Position + h)
	end
	return lo, hi
end

-- parts by fish; the importer sometimes adds a number to a repeated name, so only the known form counts
local found: { [string]: { [string]: MeshPart } } = {}
for _, d in src:GetDescendants() do
	if d:IsA("MeshPart") then
		local fish, piece = d.Name:match("^(.-)%-%-(.+)$")
		if fish then
			found[fish] = found[fish] or {}
			found[fish][piece] = d
		end
	end
end

local out, built, skipped = {}, 0, {}
local names = {}
for name in FISH do
	table.insert(names, name)
end
table.sort(names)
for _, name in names do
	local want = FISH[name]
	local view, count, sum, box, code = want[1], want[2], want[3], want[4], want[5]
	local parts = found[name]
	if not parts then
		table.insert(skipped, name)
		continue
	end
	local bad = {}
	local order = {}
	for piece in parts do
		table.insert(order, piece)
	end
	table.sort(order)
	local total, all = 0, table.concat(order, "|")
	for i = 1, #all do
		total = (total * 31 + all:byte(i)) % 1000003
	end
	if #order ~= count or total ~= sum then
		table.insert(out, ("%s: SKIPPED, %d parts here, %d expected%s (compare with FishBatch4_manifest.json)"):format(name, #order, count, if #order == count then " but the names differ" else ""))
		continue
	end

	-- Work out how the importer placed this fish: its size, and whether it was turned half round.
	local items = {}
	local mid, eye, eyes = Vector3.zero, Vector3.zero, 0
	for i, piece in order do
		local p = parts[piece]
		items[i] = { cf = p.CFrame, size = p.Size }
		mid += p.Position / count
		if piece:match("^Eye") then
			eye += p.Position
			eyes += 1
		end
	end
	local lo, hi = boxOf(items)
	local centre, size = (lo + hi) / 2, hi - lo
	local wantBox = Vector3.new(box[1], box[2], box[3])
	local scale = size.Magnitude / wantBox.Magnitude
	mid = (mid - centre) / scale
	eye = (eye / math.max(eyes, 1) - centre) / scale
	local wantMid, wantEye = Vector3.new(box[4], box[5], box[6]), Vector3.new(box[7], box[8], box[9])
	local place, best = CFrame.new(centre), math.huge
	for _, turn in { 0, math.pi } do
		local r = CFrame.Angles(0, turn, 0)
		local miss = (r * wantMid - mid).Magnitude + (r * wantEye - eye).Magnitude
		if miss < best then
			best, place = miss, CFrame.new(centre) * r
		end
	end
	if best > 0.12 then
		table.insert(bad, ("the parts are not where they should be (off by %.2f)"):format(best))
	end

	local model = Instance.new("Model")
	model.Name = name
	local inverse = place:Inverse()
	local worst = 0
	local built_items = {}
	for i, piece in order do
		local p = parts[piece]
		local np = p:Clone()
		np:ClearAllChildren()
		np.Name = piece
		local rel = inverse * p.CFrame
		np.CFrame = rel.Rotation + rel.Position / scale
		np.Size = p.Size / scale
		local got = reach(np.CFrame, np.Size)
		local axes = { got.X, got.Y, got.Z }
		for a = 1, 3 do
			local at = (i - 1) * 6 + (a - 1) * 2 + 1
			local need = (tonumber(code:sub(at, at + 1), 36) :: number) / 100
			local off = math.abs(axes[a] - need)
			if need >= 0.5 then
				worst = math.max(worst, off / need) -- (the list is rounded to 1/100, too coarse for tiny parts)
			end
			if off > math.max(need * 0.02, 0.012) and not (need < 0.06 and axes[a] < 0.07) then
				table.insert(bad, ("%s is %.2f along %s, should be %.2f"):format(piece, axes[a], ("XYZ"):sub(a, a), need))
			end
		end
		np.Color = Color3.fromHex(piece:match("__c(%x%x%x%x%x%x)") :: string)
		np.Material = if piece:find("__n", 1, true) then Enum.Material.Neon elseif piece:find("__g", 1, true) then Enum.Material.Glass else Enum.Material.SmoothPlastic
		np.Transparency = if piece:find("__g", 1, true) then 0.25 else 0
		np.TextureID = ""
		np.Anchored = true
		np.CanCollide, np.CanQuery, np.CanTouch, np.Massless, np.CastShadow = false, false, false, true, false
		pcall(function()
			np.CollisionFidelity = Enum.CollisionFidelity.Box
		end)
		np.Parent = model
		table.insert(built_items, { cf = np.CFrame, size = np.Size })
	end
	-- the nose has to point toward -Z
	local a, b = boxOf(built_items)
	local z, n = 0, 0
	for _, p in model:GetChildren() do
		if p.Name:match("^Eye") then
			z += (p :: BasePart).Position.Z - (a.Z + b.Z) / 2
			n += 1
		end
	end
	z /= math.max(n, 1)
	if n == 0 or z > 0 then
		table.insert(bad, ("it looks the wrong way (eyes at z %.2f)"):format(z))
	end
	if #bad > 0 then
		model:Destroy()
		table.insert(out, ("%s: SKIPPED, %d problems: %s"):format(name, #bad, table.concat(bad, "; ", 1, math.min(#bad, 4))))
		continue
	end

	local was = folder:FindFirstChild(name)
	local note = ""
	model.WorldPivot = CFrame.new()
	if was then
		for k, v in was:GetAttributes() do
			model:SetAttribute(k, v)
		end
		local had = was:GetAttribute("View")
		if had and had ~= view then
			note = (", View was %s, the model was made for %s"):format(tostring(had), view)
		end
		view = if KEEP_OLD_VIEW and had then had else view
	else
		note = ", there was no old template"
	end
	model:SetAttribute("View", view)
	model:SetAttribute("BaseSize", 6)
	if was then
		local old = SS:FindFirstChild("FishModelsOld") or Instance.new("Folder")
		old.Name = "FishModelsOld"
		old.Parent = SS
		local n2 = 2
		if old:FindFirstChild(name) then -- a second run: the original is already kept under its own name
			while old:FindFirstChild(name .. " " .. n2) do
				n2 += 1
			end
			was.Name = name .. " " .. n2
		end
		was.Parent = old
	end
	model.Parent = folder
	built += 1
	table.insert(out, ("%s: ok, %d parts, sizes within %.1f%%, View %s%s%s"):format(name, count, worst * 100, view, if math.abs(scale - 1) > 0.01 then (", import was scaled %.3f"):format(scale) else "", note))
end
if #skipped > 0 then
	table.insert(out, "Not in this upload: " .. table.concat(skipped, ", "))
end
game:GetService("ChangeHistoryService"):SetWaypoint("Import fish batch 4")
table.insert(out, 1, ("%d of %d fish replaced (the old ones are in ServerStorage.FishModelsOld)"):format(built, #names))
print(table.concat(out, "\n"))
return table.concat(out, "\n")
