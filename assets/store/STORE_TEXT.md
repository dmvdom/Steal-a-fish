# Steal a Fish: store text for the Creator Dashboard

Everything to paste or upload when you create the passes and products. Claude doesn't create, price or upload anything on Roblox: those steps are yours. When an item is created, send its ID back to the store chat, which puts it into `Config.Store` (`src/shared/Config.luau`). Until then, the in-game store shows that item as "SOON".

Design and fairness notes: Brain → `20 Plans/Game passes.md`.

## Game icon (512×512)
`GameIcon.png` (uploaded as image 139165630132331, approved 2026-12-07, but not yet set as the icon: set it on the Creator Dashboard; `GameIcon_1024.png` is the same at double size): a close square crop of the Great White scene with the STEAL A FISH title, the glowing egg and the shark's open jaws. Made by `make_game_icon.py`. Roblox rounds the icon's corners, so nothing important sits in them.

## Game thumbnail (1920×1080)
**Newest set (2026-12-27, real pixel fish; made by `render_actors.py` + `make_thumbs.py`, not uploaded yet):** `Thumbnail_6_Megalodon.png` first, then `Thumbnail_7_Hatch.png` and `Thumbnail_8_Kraken.png`. The ones below are older.

Your order (slot 1 first): `Thumbnail_1_Shore_BlueLegs.png`, then Shark Chase, Shell Square and Loch Ness. All of them:
- `Thumbnail_1_Shore.png` (or `Thumbnail_1_Shore_BlueLegs.png`, same shot with blue legs): the runner (a classic yellow, blue and green Roblox avatar) escapes under the coral arch with a glowing egg, with the Giant Sea Turtle right behind.
- `Thumbnail_2_ShellSquare.png`: Shell Square with the fountain egg, the runner and the turtle charging in from the sea.
- `Thumbnail_3_LochNess.png`: the Loch Ness Monster lunging through the coral arch.
- `Thumbnail_4_SharkChase.png`: underwater, the avatar swims up toward the light with the glowing egg while the giant Megalodon (charcoal, scarred, red glowing throat) lunges with its jaws wide open. The first, smaller-shark version is `Thumbnail_4_SharkChase_v1.png`; image 134772702235753 (uploaded for the game page) is that first version, while the Home page now uses the Megalodon version.
- `Thumbnail_5_GreatWhite.png` (on the Home page since 2026-12-07; not yet a game-page thumbnail): the Great White Shark guardian lunges at the avatar, jaws wide, as it swims off with the glowing egg (`THUMB_SHOT=greatwhite` in make_thumbnail_shark.py).

## Game passes (Creator Dashboard → your experience → Monetization → Passes)

| Icon | Name | Price | Description |
|---|---|---|---|
| `icons/VIP.png` | VIP | R$249 | A gold VIP chat tag, a gold trim on your base sign, entry to the VIP Cabana in Shell Square, and +10% cash from your fish. |
| `icons/FastHatch.png` | Fast Hatch | R$149 | Your eggs hatch twice as fast. Same fish, same odds, less waiting. |
| `icons/AutoCollect.png` | Auto-Collect | R$199 | Your cash collects itself every few seconds. No more walking back to the pad. |
| `icons/ExtraHatcheries.png` | +2 Hatcheries | R$249 | Two bonus hatchery spots at your base (14 in total), so you can hatch more eggs at once. |
| `icons/BigBackpack.png` | Big Backpack | R$99 | 30 more inventory slots for the fish you keep aside. |
| `icons/Radio.png` | Lagoon Radio | R$99 | A shell radio at your base that plays our beach tunes. Visitors can mute it. |
| `icons/Emotes.png` | Emote Pack | R$79 | Four extra emotes for the emote wheel: Dance, Flex, Fishing Cast and Belly Flop. |
| `icons/TideSkins.png` | Tide Glass Skins | R$299 | Three Big Tank skins you can only get here: Moonlit Pearl, Aurora Jelly and Sunset Koi. |
| `icons/SunsetDecor.png` | Sunset Decor Pack | R$199 | Six glowing decor pieces for your base that you can only get here: Lantern Arch, Koi Pond, Pearl Lamp, Sunset Gate, Jelly Lamp and Glow Shell Bench. |

### Effect sets (icons are shots of the real effects)

| Icon | Name | Price | Description |
|---|---|---|---|
| `icons/FxVault.png` | Effects Vault | R$999 | All ten effect sets in one pass, plus the freedom to swap whenever you like. Looks only: no speed, no luck. |
| `icons/FxDragon.png` | Sea Dragon | R$449 | A glowing dragon swims round you. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxWings.png` | Manta Wings | R$349 | Huge ray wings that really beat. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxKraken.png` | Kraken's Grasp | R$299 | Tentacles rise from a dark pool. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxGalaxy.png` | Galaxy Drift | R$249 | Stars, planets and a comet orbit you. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxTreasure.png` | Treasure King | R$199 | A floating crown and flying gold. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxStorm.png` | Storm Caller | R$149 | Your own thundercloud and lightning. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxJelly.png` | Jelly Rave | R$149 | Dancing jellies that change colour. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxMagma.png` | Magma Core | R$129 | A ring of fire and lava rocks. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxFrost.png` | Frost Tide | R$99 | A giant snowflake, ice and snow. Follows you on foot and on your boat, with its own trail and burst. Looks only. |
| `icons/FxBloom.png` | Coral Bloom | R$79 | Flowers open and petals swirl. Follows you on foot and on your boat, with its own trail and burst. Looks only. |

### Added 2026-12-27

| Icon | Name | Price | Description |
|---|---|---|---|
| `icons/StarterPack.png` | Starter Pack | R$99 | 400 Seashells to get you going, plus the Sunrise Captain boat skin you can only get here. The Seashells come once. |
| `icons/BoatSkins.png` | Boat Skin Pack | R$199 | Two glowing boat skins you can only get here: Neon Lagoon and Golden Galleon. They fit every boat. Looks only. |

## Developer products (Monetization → Developer Products)

| Icon | Name | Price | Description |
|---|---|---|---|
| `icons/Gems150.png` | 150 Seashells | R$49 | 150 Seashells for decor, Big Tank skins and hatching eggs sooner. |
| `icons/Gems650.png` | 650 Seashells | R$199 | 650 Seashells for decor, Big Tank skins and hatching eggs sooner. |
| `icons/Gems1400.png` | 1,400 Seashells | R$399 | 1,400 Seashells for decor, Big Tank skins and hatching eggs sooner. |
| `icons/Gems3600.png` | 3,600 Seashells | R$899 | 3,600 Seashells for decor, Big Tank skins and hatching eggs sooner. |
| `icons/HatchAll.png` | Hatch Everything | R$39 | Every egg in your hatchery is ready to open right now. Same fish, same odds, no waiting. |
| `icons/ShellShower.png` | Seashell Shower | R$79 | 150 Seashells for you and 50 for everyone else on your server. |
| `icons/GiantParade.png` | Giant Parade | R$49 | Giant fish swim across the sky over the beach under your name. The whole server sees it. |
| `icons/Fireworks.png` | Sunset Fireworks | R$25 | A fireworks show over your base that the whole server sees, with your name in the sky. |

Bought Seashells buy decor, Big Tank skins and hatch skips only. Potions (luck, treadmill and shark repellent) use the Seashells you earn, so nothing sold helps you outrun a guardian.

## After you create them
Send the store chat the IDs, for example "VIP 123456, Fast Hatch 234567, …". It will:
- put them in `Config.Store`;
- set each item's `icon` to the uploaded image's ID, if you want the in-game store cards to use the icons;
- test a real prompt in Studio.

Studio test purchases are free and don't charge you.

## Created on Roblox (2026-12-04, through Studio's Open Cloud access)
All in `Config.Store`. Game passes: VIP 2110611227, Fast Hatch 2110241307, Auto-Collect 2109486283, +2 Hatcheries 2111299186, Big Backpack 2111095191, Emote Pack 2108323287, Tide Glass Skins 2108323288, Sunset Decor Pack 2107945238, Lagoon Radio 2110893190 (**off sale**, and id 0 in Config, until it has music).
Developer products (renamed to Seashells to match the game): 150 Seashells 3739693584, 650 Seashells 3739693609, 1,400 Seashells 3739693637, 3,600 Seashells 3739693669, Sunset Fireworks 3739693692.
Thumbnails: as of 2026-12-07 the **Home page thumbnails** are Shore (blue legs), Shark Chase (the new Megalodon version, homepage id 41beb001…, asset 120121243119860, replacing the first-shark version), Great White (homepage id 75f4d304…, asset 118234348731985), Shell Square and Loch Ness: five, the most Roblox allows. All approved and active. The **game page** thumbnails still need adding on the Creator Dashboard (Places → your place → Thumbnails); the images are already uploaded to your account in this order: Shore blue legs 115679205890932, then (Shark Chase 134772702235753, Shore 101115353780346, Shell Square 132768112883194, Loch Ness 118552067913817).

## Created on Roblox (2026-12-27, through Studio's Open Cloud access)
Ids are in `Config.Store`: the 11 effect passes, Starter Pack 2134284267, Boat Skin Pack 2133823616; products Hatch Everything 3753691506, Seashell Shower 3753691534, Giant Parade 3753691565. Lagoon Radio (2110893190) is on sale: it plays the game's own songs from Roblox's library.
