# itch.io Beta Kit — Age Evolution

Date: 2026-12-13. Scope: copy for the free public open-beta store page. This file is
the source copy for the itch.io page; every URL and form link is a clearly marked
placeholder until the release owner publishes the real page. Controls, eras, and the
era-advance rule below match the current build (`game/scripts/hud.gd`,
`game/scripts/battle.gd`, `game/data/*.json`, after PR #29). The full player guide
lives in `docs/PLAYER_GUIDE.md`; the in-package player readme is
`docs/release/PLAYER_README.txt`; the short announcement blurb is
`docs/release/BETA_ANNOUNCEMENT.md`.

---

## itch.io store page copy

### Page title

`[itch.io placeholder: page title — "Age Evolution - Open Beta v0.1"]`

### Short hook (store listing blurb)

**Command one lane through three ages of war. Train, advance on XP, and break the
enemy base before yours falls.**

### Full page draft

**Age Evolution** is a free, offline, single-player 2D lane-war game for Windows x64.
Two bases face each other across one battlefield: your blue base on the left, the
orange enemy on the right. Supplies trickle in, you choose which units to train, and
your soldiers march, fight, and die on their own. Victory belongs to the side that
reads the lane, times its era advance, and turns one push into a decisive rout.

This open beta contains the full first ladder — **Mythic Dawn**, **Arcane Empire**,
and **Orbital Sci-Fi**. Each era adds a Melee, a Ranged, and a Heavy unit, plus its
own turret and era special:

| Era | Melee | Ranged | Heavy | Turret | Era special |
|---|---|---|---|---|---|
| **Mythic Dawn** | Temple Guard | Sun Archer | Minotaur | Olympus Ballista | Wrath of the Sky |
| **Arcane Empire** | Aegis Paladin | Arcane Alchemist | War Automaton | Sunfire Obelisk | Solar Cataclysm |
| **Orbital Sci-Fi** | Plasma Blade Trooper | Railgun Marksman | Cyber-Colossus | Ion Defense Pod | Orbital Strike |

Five AI difficulty tiers are available — Initiate, Soldier, Veteran, Tactician, and
Grandmaster — and new matches default to Veteran. The enemy plays by the same economy
and era rules as you: it is meant to threaten a passive player and lose to an active
one, not to win through hidden tricks.

#### Feature bullets (for the store page's bullet list)

- Free, offline, single-player 2D lane-war for Windows x64 — no installer, no account, no network connection
- Three eras — Mythic Dawn, Arcane Empire, Orbital Sci-Fi — with nine units, turrets, base reinforcement, and era specials
- Era advance is XP-only: fighting earns experience, and `R` climbs when the threshold is met — gold is never spent on eras
- Five AI difficulty tiers, from Initiate to Grandmaster; matches default to Veteran
- Victory by base destruction, with symmetric attrition bringing stalemates to an end
- Original heavy-ink pixel art and a pixel HUD, with presentation settings for volume, fullscreen, effects, and reduced motion

#### How to run the beta (Windows)

1. Download the Windows `.zip` from the download button on this page:
   `[itch.io placeholder: download link to the Windows .zip]`.
2. Extract the whole archive into a new folder. Do not run the game from the ZIP
   preview window.
3. Open the extracted folder and run `AgeEvolution.exe`.

There is no installer and no network connection is needed at any point. The beta
executable is not commercially code-signed, so Windows SmartScreen may warn before
the first launch; if you trust the download source, choose **More info** and then
**Run anyway**. A correct first launch opens the main menu without asking for a
network connection or an account; pressing `Enter` starts a battle on the selected
difficulty. The open beta ships only as a Windows x64 `.zip` — there is no macOS,
Linux, or mobile build in this beta.

#### Goal of a match

Destroy the enemy base before yours falls. Units walk and fight on their own; you
decide what to train, when to defend, when to use the era special, and when to
advance the era. In a very long stalemate both bases suffer symmetric attrition, and
that attrition is tuned to destroy one base before the hard time limit, so beta
matches are decided by a destroyed base rather than the clock.

#### Controls

Everything important can also be clicked in the HUD.

| Input | Action |
|---|---|
| Left-click a unit card | Pay for that unit and place it in the training queue |
| `1`, `2`, `3` | Train the first three visible unit cards; later cards print their own shortcut |
| Left-click a filled queue slot | Cancel that order for a full refund |
| `A` / `D` or Left / Right arrows | Pan the camera along the lane |
| Mouse at the left or right window edge | Pan the camera |
| Drag the battlefield with a mouse button | Pan the camera |
| Click or drag the overview strip | Move the view along the whole lane |
| `Q` | Mount a defensive turret on your base tower |
| `E` | Sell a mounted turret for a partial refund |
| `B` | Reinforce the base |
| `R` | Advance to the next era when you have enough experience |
| `Space` | Fire the era special when it is charged and affordable |
| `V` | Toggle combat effects and damage numbers |
| `Esc` | Pause or resume; after the match, return to the main menu |
| `F11` | Toggle fullscreen |
| `Enter` | Start a match from the main menu |

The speed button beside the clock switches between normal and double playback speed.

#### Era advance: XP only

Experience (XP, shown in the HUD) is separate from supplies (GOLD). You earn it by
dealing damage and killing enemy units. Era advancement is an experience threshold
check, not a purchase: when your total reaches the next threshold, press `R`. **The
experience total is not deducted, and GOLD is not spent on era advancement** — save
gold for units, turrets, base reinforcement, and era specials. Advancing unlocks the
new era's units, turret, and special, raises your base health pool without repairing
damage already taken, and increases your supply trickle.

#### Known beta issues and limits

- Advancing eras currently keeps previous-era units trainable and does not clear
  survivors; this is a known difference from the beta design target.
- The reinforce button tooltip says it does not repair the base, but the purchase
  currently restores some health as well as raising the ceiling.
- Era specials can currently damage bases; the beta design target is for them to be
  devastating to units only.
- Art, animation, audio, balance, and interface details are still under active beta
  revision.
- No multiplayer, campaign, endless mode, fourth era, achievement system, mid-match
  save/load, or Steam build in this open beta.

#### Feedback and bug reports

Play two or three battles, then tell us what you think. The most useful feedback is
specific: which unit felt useless, which fight felt unreadable, which tier felt
unfair, and whether you wanted one more match after the first result.

- Official feedback form: `[INSERT GOOGLE FORM URL — not confirmed yet; do not
  invent one]`
- Otherwise use the comments on this page:
  `[itch.io placeholder: comments section enabled on the itch.io page]`, or the
  private testing channel through which you received the build.

Please include `Open Beta v0.1`, your Windows version, the difficulty tier, what you
expected, what happened instead, and whether it repeats; a screenshot or short video
helps. Never include passwords, account tokens, or other private information in a
report.

#### What is in / not in this beta

Included: single-player battle against the AI; the three-era ladder above with nine
units, turrets, base reinforcement, era specials, and five difficulty tiers; victory
and defeat by base destruction; original heavy-ink pixel art with a pixel HUD; local
presentation settings (volume, fullscreen, effects, reduced motion).

Not included yet: multiplayer, campaign or story structure, endless or challenge
modes, meta progression or mid-match save/load, a fourth era, achievements, a Steam
build, and non-Windows builds.

---

## Playtester survey

Use these ten questions verbatim in the beta feedback form. Questions marked `1-5` use labelled endpoints; do not present them as unlabelled stars.

1. **How much did you play?**  
   `One partial battle` / `One complete battle` / `Two or three battles` / `More than three battles`  
   Optional detail: approximate minutes played.

2. **Which difficulty tier did you spend the most time on?**  
   `1 - Initiate` / `2 - Soldier` / `3 - Veteran` / `4 - Tactician` / `5 - Grandmaster` / `I did not use or notice difficulty tiers`

3. **How did combat feel moment to moment?**  
   `1 - weightless or confusing` to `5 - punchy, readable, and satisfying`  
   Follow-up: name one hit, death, projectile, or base-damage moment that felt especially good or bad.

4. **Could you tell why your army was winning or losing?**  
   `1 - no, outcomes felt random` to `5 - yes, the important counters and timing were clear`  
   Follow-up: which unit interaction was least understandable?

5. **How fair did the enemy AI feel on your main tier?**  
   `1 - it seemed to cheat or overwhelm me arbitrarily` to `5 - it played by understandable rules`  
   Follow-up: what moment most shaped your answer?

6. **Rate the difficulty of the tier you played most.**  
   `Far too easy` / `Slightly too easy` / `About right` / `Slightly too hard` / `Far too hard`

7. **If you tried more than one tier, how smooth was the step between adjacent tiers?**  
   `1 - huge jump or no meaningful difference` to `5 - smooth and predictable step`  
   Also choose: `I only tried one tier`.  
   Follow-up: between which two tiers was the jump worst?

8. **How clear were the battle UI and controls?**  
   `1 - I often did not know what a button, number, or resource meant` to `5 - I could play without guessing`  
   Follow-up: specifically rate unit buttons, era advance, turret purchase, base health, supplies, experience, pause, restart, and damage numbers.

9. **After your first victory or defeat, did you want another battle?**  
   `No` / `Yes, immediately` / `Only if something new unlocked or changed`  
   Follow-up: what would most make you replay - harder tiers, endless mode, challenge modifiers, more eras, better balance, or something else?

10. **After playing the free beta, what price feels fair for the finished small offline release?**  
    `Free only` / `US$0.99-1.99` / `US$2.99` / `US$4.99` / `US$6.99 or more` / `I would not buy it`  
    Required follow-up: in one sentence, what is the main reason for that answer?

### Survey reading guide

- Treat question 3 as the combat-feel gate. A polished lane battler should trend toward 4 or higher before paid release.
- Treat questions 2, 5, 6, and 7 together. A tier can be numerically hard and still feel fair; the dangerous result is "far too hard" plus "it seemed to cheat".
- Treat question 8 as a usability gate. Do not explain UI away in the form; fix labels, layout, ordering, or feedback.
- Treat question 9 as the replay warning. If players want another battle only when new content is promised, the current loop is too thin.
- Treat question 10 as directional willingness to pay, not a commitment. The $4.99 case is strong only when players connect it to replayability, polish, and a complete offline package rather than to the beta slice alone.

---

## itch.io page placeholders (for the release owner)

The published page replaces or removes every marker below; this file is the source
copy.

- `[itch.io placeholder: page title — "Age Evolution - Open Beta v0.1"]`
- `[itch.io placeholder: download link to the Windows .zip]`
- `[itch.io placeholder: comments section enabled on the itch.io page]`
- `[INSERT GOOGLE FORM URL — not confirmed yet; do not invent one]`
- `[itch.io placeholder: attach or link the full player guide — docs/PLAYER_GUIDE.md,
  the in-repo guide, linked or attached on the itch.io page itself. Separately,
  docs/release/PLAYER_README.txt ships inside the Windows ZIP at the archive root as
  README.txt, not as docs/release/PLAYER_README.txt]`
