# Confictura • The Living World

## The expansion notes

**January 1, 2027 · Release candidate · Local integration · No live rollout**

A smith in Britain has a name, a set of tongs and a reason to visit the bank. A passing adventurer might buy the four bandages you have to spare. An archer you meet while the player is away might travel with you for a while. When the player returns, the archer steps out of your party and the player picks up their own character.

Those are three different promises. **Shardfolk** are persistent residents with belongings and plans of their own. **Offline doubles** are temporary companions based on characters whose players are away. **Your character** remains yours. You decide whether to trade, who joins your party and where to accept a resurrection.

These notes compare December 12 base Confictura with the January 1 release candidate, including the [optional dialogue update](../Verification.md). They include the earlier Shardfolk work that survived into this build. They also cover changes that matter even if there is never a resident in your town.

| What you want to know | Where to start |
| --- | --- |
| Who moved in, what they own and how their day works | [Meet the residents](#r01) |
| How to sell supplies, spot a good price or collect a stall payment | [Work and shopping](#r05) |
| How to get an answer, invite a companion or ask for aid | [Talk and travel](#r08) |
| What you can recover after dying | [Death and resurrection](#r13) |
| How towns, invasions, ships, dungeons and quests changed | [Life beyond the market](#r15) |
| Which fixes apply to your character, spells and fights | [Combat and magic](#r21) |
| What staff can set up, how saving works and what was tested | [Staff and server changes](#r25) |

**Try it on a public street.** Find a resident, read their full name and say `Nola, hello!` with that name. After the answer, try `Nola, what do you do?` Check the character’s context menu if they have something to buy or sell. You can do all of this with local conversation.

## Meet the residents

<a id="r01"></a>

### R01 · Eleven ways to make a living

The shard can now create a community of recognizable people alongside its normal townsfolk. The same resident can keep a name, appearance, occupation, skills, pack, bank balance and record of past transactions across saves. Existing shopkeepers and guards retain their own roles.

The town and its usable services influence the choice of profession. From there, grouped skill, equipment and stat patterns from the December 23 player census help vary the new faces. A bow user gets a coherent archer’s start. The generator does not take a real player’s name, unique equipment or rare collection. It varies the balance of 175 starting stat points and gives two appropriate skills a starting minimum of 50. That initial training is distinct from later gains through play.

| Resident | Starting skills | What they bring to town |
| --- | --- | --- |
| Miner | Mining, Blacksmith | A pickaxe or shovel, ore gathering and trips to a forge |
| Woodcutter | Lumberjacking, Carpentry | A hatchet and a supply of timber when a tree yields wood |
| Blacksmith | Blacksmith, Mining | Tongs, an interest in metal and work at a forge and anvil |
| Tinker | Tinkering, Mining | Tinker tools and work on practical goods |
| Tailor | Tailoring, Arms Lore | Scissors and a sewing kit for cloth work and useful supplies |
| Carpenter | Carpentry, Lumberjacking | A saw and a reason to collect and process lumber |
| Bowyer | Bowcraft, Lumberjacking | Fletcher’s tools and the ability to consider a plain bow request |
| Merchant | Mercantile, Arms Lore | Buying capital and an eye for a listing they can reasonably resell |
| Adventurer | Healing and a weapon skill | A sword, kryss, club or bow, appropriate ammunition and bandages |
| Mage | Magery, Meditation | A working spellbook and finite reagents |
| Socialite | Musicianship, Begging | A lute, a songbook and an interest in company |

A profession gives someone a place to start. A merchant can go a long time without finding a good deal. A craftsperson can have the skill and still lack the material. There is no new default fishing profession, and existing builders keep their history.

<a id="r02"></a>

### R02 · A real kit, paid for once

Clothes and build variations are chosen together when the resident arrives. The initial equipment comes out of a **single 1,000 gold allowance**. For example, a smith starts with 13 gold worth of tongs and 987 in cash. A tinker’s tools leave 993. A merchant can keep the full amount as capital.

- Personal equipment works and takes normal wear. Ammunition, wraps and reagents can run out. A restart, an invitation or a resurrection gives no free refill.
- Starter gear stays with its resident. It cannot be stripped for resale, stolen for materials, mixed into ordinary stacks or turned into a free supply of arrows at an archery target.
- A real item made with those tools can enter trade. Ordinary acquired gear can be used, repaired, replaced or upgraded under its own rules. A better weapon already in hand takes precedence over a stowed starter.
- Existing residents keep their assets. An upgrade does not hand every established resident another kit or purse.

<a id="r03"></a>

### R03 · What people do between jobs

Residents can travel, work, shop, make deposits, attend to injuries, perform, visit public meeting places and rest. Some routines continue with no connected client. Players arriving in town can meet someone already in the middle of an errand.

People stagger their outings. A commitment, injury, danger, the time of day and an available place to work can change what happens next. A tinker unable to do useful work can pause at the bench and explain the break. After it ends, the same question can get a different answer. A quiet activity creates no pretend product, money, experience or completed order.

A socialite may play when able. **Paid Knight’s Minne requests are off in the supplied settings.** A refusal takes no fee. Ordinary bard songs still work.

<a id="r04"></a>

### R04 · Streets, doorways and the way home

Automatic settlement looks for a public street near useful services and tries to spread arrivals. The point shown on the town list starts the search. It does not force everyone onto one tile or make a shop reachable through a wall. An established resident keeps their home.

- Walkers look for an actual place to stand, taking height, occupied tiles, entrances and access into account. They can give way, retry an opening, change a destination or abandon an outing.
- A resident can remember two distinct unreachable shop approaches for a short time. A new elevation, a changed destination or a closer approach can make it worth looking again. Traffic and a search that merely ran out of time are different problems.
- Bank doors, public workshops, eligible portals and dungeon routes have arrival and return checks. Some longer routes use known bends to help the search. A waypoint is a guide and grants no permission to cross a locked door.
- A route involving lunar entry checks the same qualification as the entrance itself. The existing requirement is a base skill of 80 in Elementalism, Magery or Necromancy.
- A clickable portal configured to reject combat now stops the trip after its warning. Leaving a dungeon no longer resets unrelated locks or creatures on another facet.

**Known rough spot.** Ravendark has places where a nearby counter is hard to reach from another elevation. In an earlier long run, 3,141 of 4,761 trips there found no route. All residents in that run reached somewhere. The cause was not traced to a particular door.

## Work and shopping

<a id="r05"></a>

### R05 · From raw material to a real sale

A miner can work a vein, carry the ore to a forge, smelt it and offer the result. A woodcutter can take logs to a mill. A smith or carpenter can gather some inputs personally. A tailor can use cloth and suitable scissors to meet a need for bandages. These activities depend on tools, skill, accessible resources and room to carry the result.

**At an optional public foundry counter**, the iron on sale comes from a physical delivery by a working resident. The counter holds up to 100 ordinary iron ingots in one stack. A player can buy from that stock at a base of 5g each, subject to local terms. This is a separate service from an ordinary shop’s restock. The counter refuses direct player drops and stays in place after an old save loads.

Work can continue through the native gathering loop. Depletion, a broken tool, full hands, danger or a better use of time can stop it. A worker may combine errands, make a worthwhile small sale, practice within a budget or collect finished goods from the bank. A recorded lot cannot be sold while the actual goods remain put away. A failed recipe or an unsold shield is no payday.

The initial skill grant is recorded separately from use. The normal skill and stat limits still apply. **For players too**, a stat that cannot rise past its own individual cap should no longer cost a point from a stat set to decrease.

<a id="r06"></a>

### R06 · Shop stock, condition and prices

**An empty shelf can matter after a restart.** The new shop records distinguish product, variant and quantity. The full assortment and buying interests are retained for the Blacksmith, Iron Worker, Miner, Weaponsmith, Armorer and Tinker profiles. The supported common lines include ordinary tools, raw and finished iron, daggers, assassin spikes and selected shields. Other shops can still roll a different selection. A carpenter’s counter, for example, can change its tools on reopening.

**A shop can need a delivery without wanting unlimited goods.** A missing shelf unit and an ongoing buying allowance are separate. An eligible sale can replace missing ordinary stock. Once that room and any standing allowance are spent, the next seller may hear no. One sale cannot spend the same opening through several menu rows. A seller can keep a parcel after the bid disappears. Ordinary service replenishes the supported lines in batches, ten for iron ingots or ore and one for other covered products, up to capacity.

**Check the actual tool.** A variable-use display sample can show a range. For instance, a smith hammer might advertise 25–75 uses. The one you receive has a specific number. On covered ordinary bids for a worn tool, the counter uses the remaining fraction, with a one-gold minimum for an otherwise payable worn item.

| Ordinary tool | Full-condition reference for this check |
| --- | --- |
| Shovel | 50 uses |
| Pickaxe | 50 uses or the current fraction of maximum durability, whichever gives the lower condition |
| Tongs or smith hammer | 25 uses |

A worn tool can still be worth something. It does **not** replace a new shelf unit. These thresholds concern buying back specific ordinary tool types. A premium valuation above the listed value bypasses this ordinary calculation. Equipment durability caps stay separate.

**A discount also matters when selling back.** For the covered ordinary goods the shop checks the local retail comparison, including the rounded discount. Where an old top bid could reach or exceed that comparison, the revised curve leaves a gap below it. Mercantile and guild terms still matter. A surcharge cannot push the protected bid upward. A covered supply with no room for a valid spread can be refused even after a preview. A price in another town is no guarantee here.

| Selected ordinary retail lines | Base | Living World | What the counter offers back |
| --- | ---: | ---: | --- |
| Sewing kit, four catalog entries | 3g | 9g | 1g on the covered line |
| Fletcher’s tools, one entry | 2g | 11g | 1g on the covered line |

Garlic, ginseng, mandrake root, ordinary nightshade and spider’s silk at 3g have neutral bids of 1–2g across the skill range. The 5g bloodmoss lines pay 1–4g or 2–4g depending on the book. The Assassin’s separate 4g nightshade line stays separate. Town terms and eligibility still apply. These are narrow changes, with no new fixed buying price between players.

Shop and bag-sale checks use the real item, available quantity and current bid. A counter can quote just the part of a stack it will buy without splitting your goods first. In a client check a visitor paid 9g for a sewing kit, sold the same kit for 1g, bought bowcraft tools with 33 uses for 11g, then sold eligible contents for 3g and kept the bag.

<a id="r07"></a>

### R07 · Three different ways to trade

| Where you trade | What you do | Who receives payment |
| --- | --- | --- |
| A resident on the street | Ask about trade, check **Buy** or **Sell**, inspect the lot and confirm. | The actual trading party pays or receives the quoted backpack gold. |
| A player-owned stall | Set an individual price. A resident can find an eligible public listing and buy while you are away. | The stall holds the seller’s proceeds. Use its normal owner service to collect. |
| An ordinary NPC shop | Review stock, sell a valid lot or use the ordinary bag-sale route. | The shop settles under its own bid, stock and tax rules. |

**A request for four bandages really means four.** In the checked visit, an adventurer with six needed four more. A short stack was refused. The seller could review the correct parcel and cancel without losing it. Confirming the next offer moved exactly four wraps for 8g. Residents can also trade with one another. When buying from a resident, stand within two tiles in view and at peace. Check the exact goods, price, condition and quantity before confirming.

**A request is different from a sale.** A bowyer can give a public estimate, then check your eligibility privately. Enter a maximum you can afford from your pack, at least the estimate. You can back out. No deposit changes hands and no bow is promised. Stay nearby and check **Buy** again if the bowyer finishes one. You have no exclusive hold on the sale. The estimate reveals nothing about what you can afford.

**Stall owners keep control of pricing.** A second delivery of matching goods receives its own listing even if dropped directly on a stack. A price still being entered stays unavailable to buyers. Whole bulk order books no longer offer customers an owner-only pricing button. In a prepared stall check a resident paid 6g for ten ingots while the owner was offline. The returning seller collected the 6g once. A second request paid nothing. A withdrawal is a transfer of proceeds, never another sale.

Merchants consider the listing, a reachable buyer, likely margin and available capital. They can pass on everything. The long-running private town ledger showed many sales across other residents and **none by the 36 Merchants**. The prepared stall purchase demonstrated that a valid opportunity can work. It gave no reason to promise a customer on every street.


## Talk and travel

<a id="r08"></a>

### R08 · Conversation that carries across the street

**Use the name in the world.** A full name works best. You can address a group with `Hello, folks!` A greeting, a question about work and a question about a personal preference are three different exchanges. The local system recognizes 102 phrase forms across the two kinds of speakers. It can use the person’s occupation, present activity, neighborhood and memories to answer.

| Try this | What to expect |
| --- | --- |
| `Nola, hello!` then `Nola, what do you do?` | Wait for the greeting to land. One substantive follow-up can then go through straight away. |
| `Nola, how's your day?` | A current activity or a more general reply if the activity has ended. |
| `Nola, do you like rain?` then `Why?` | A personal answer can open a 45-second follow-up. `How so?` also works. |
| `Mira, status` after joining a party | A companion report. It uses the party order rules. |

**If someone answers once and then goes quiet**, give the same person about seven seconds before asking another valid named question. There is one immediate exception during the normal six-second pause. Using it for a personal question means waiting before asking why. A valid but early question can get a single private reminder. The question is never queued for later. A busy, interrupted or absent character may have to leave a conversation unfinished.

Stand within six tiles, in view on public ground, out of combat and War mode. A doorway can separate regions. Existing pet orders, service keywords and other speech handlers can take precedence. A double normally pauses for about a second and a quarter before replying.

- **Normal answers carry up to 15 tiles from the speaker.** Anyone who could normally hear and see the speaker can hear them. A passerby need not see both participants. The same rule applies to a spoken exchange between residents.
- **Whispers carry one tile.** Someone next to the speaker can still hear them. A delayed answer keeps its channel. Saying `Why?` aloud after a whispered answer does not widen the conversation.
- Personal recognition, lesson eligibility, payments, orders and account notices have separate private or party audiences. A resident can advertise the price of a bow without telling the street what is in your pack.
- A resident can remember a meeting, medical help, a song or a shared fight. A double can remember a recent contact across appearances. Each type can hold up to 12 recent relationship records, normally for up to 12 hours. Those memories grant no control over the character.
- The tooltip identifies an **Offline Double**. Its normal speech, journal lines and whispers use the character’s own name without a clone label on every line. The absent player is not speaking.

The [conversation and party guide](../../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md) lists the supported questions, all 42 order forms, timing, audiences and troubleshooting.

<a id="r09"></a>

### R09 · Local by default, optional assistance for wording

Written local answers work without an online account or an outside service. You can change your own conversation preference for the current login.

| Command | Effect |
| --- | --- |
| `[FolkTalk` or `[FolkTalk status` | Check your current preference. |
| `[FolkTalk local` | Use local replies, clear mute and end the current exchange. |
| `[FolkTalk mute` | Silence personal conversations for this login. Other people’s conversations and party orders are separate. |
| `[FolkTalk forget` | Drop the current topic and pending answer. This preserves shared history, mute and the ordinary pause. |
| `[FolkTalk on` | Request assistance when a permitted service is already running. With no service, local answers remain available. |
| `[FolkTalk share` | Unavailable with the installed helper. Questions about a specific detail stay local. |

**What was demonstrated.** In an isolated, opted-in test with invented characters, the operator switched the Cloudflare Free service off, on and off. The client received local answers on either side of a generated answer, “I enjoy the warm tea.” Neither local turn sent a request. The request carried a small set of approved facts without a transcript, account name or saved world. A filter can reject a result and use an authored answer. A separate failure check showed a late reply being discarded when the session ended.

**What the switch can do.** Assistance supplies words only. It cannot award loot, authorize a payment, issue an order, make someone join, change memory or alter the rules of a fight. The optional Cloudflare helper ships **off**. It requires [private setup](../README.md#optional-cloudflare-dialogue), an Administrator switching it on for that server session and your own opt-in for this login.

When all three are in place, a general social question in ordinary English speech can use an invented role, setting and topic for the reply. Your actual words, identity, private memories and inventory stay here. Whispers, “Why?” and “How so?” always use local answers. If you’ve opted in, a new social question right after a named greeting can still use assistance. Switch back with `[FolkTalk local`. If staff turn the service off, you would need to opt in again after it returns.

<a id="r10"></a>

### R10 · What an offline double actually borrows

Base Confictura could already make offline copies. The expansion changes how these characters live, how players interact with them and how the original is protected.

A double can look at its actual skills and equipped items, weigh a second interest and make a short local outing. An archer might walk a patrol and drill. A crafter might visit the carpenter or tailor. A mage might study. They can seek company or rest, try a short detour and turn to something else when blocked. A lawful displaced double can use a fixed local starting point instead of failing every decision because the old logout square is too far away. A quiet drill creates no profit for the absent player.

- Eligible offline characters keep their proper racial body. At startup the copy can take the correct form while the original remains safely stored. A repaired double also returns to its own form after revival.
- The copy has its own limited gear, supplies and mount representation. Combat uses real available ammunition, wraps and other applicable costs. Some copied objects are visual only. There is no public inventory of duplicate tools, companion contracts, quest authority or bank holdings.
- An administrator’s clone check must leave an online player in place. When the original returns, its double leaves the party, pending answers end and any unresolved double marker retires with it.
- A double has no new house-buying career or independent accumulating fortune. It cannot be sold, hired by the hour or transferred like a pet. Ordinary paid hires remain available.

<a id="r11"></a>

### R11 · Ask someone to come along

Invite a prospective companion as the party leader. Stand within **12 tiles** where you can see each other. Give them a moment to decide. The normal ten places include outstanding invitations. Up to three Shardfolk can be with you or considering invitations. An offline double takes one party seat and zero follower slots.

A resident needs enough martial or magical ability and must be free to leave. A double can refuse while badly hurt, poisoned, threatened or already occupied. Even one recorded kill on the inviter can matter. A party offer is never a purchase. Someone who refuses owes you no fee or service.

| What to say once they join | What the leader is asking for |
| --- | --- |
| `Mira, follow me`, `Mira, stay` or `all, come here` | Follow, hold a position or regroup. |
| `Mira, status` or `Mira, help` | Inspect condition, supplies and stance or get a reminder. |
| `Mira, heal me` or `Mira, cure me` | Ask a suitable helper to use a real treatment if safe and possible. |
| `Mira, guard me`, `Mira, hold fire` or `Mira, aggressive` | Change the rules of engagement. |
| `Mira, attack` | Choose a legal target. A serious danger warning can require a second order on the same foe within 20 seconds. |
| `Mira, leave` | Release the companion’s seat. |

Orders can also use party chat and a private party recipient. Public conversation still belongs on the street. Companions can follow a formation, ask for room, wait, regroup and try supported doors, gates, stairs and Recall routes. Distance, height, the particular crossing, a safe landing and the order to stay can prevent passage. A ladder crossing was observed with a companion following its leader across a 17-level change.

Rejected, expired and disconnected invitations release their places. If a leader disconnects during a formation check, an invalidated seat cannot authorize another step. Party departure does not transfer or cancel somebody else’s paid follower.

<a id="r12"></a>

### R12 · Help in a fight, with limits

A resident can prepare for a trip, look for prey, retreat, use an available attack, seek care or return with lawful spoils. A mage needs a usable book and the means to cast. A hunter can exchange eligible copper and silver at the bank and keep the remainder. A full pack, an unsafe route and somebody else’s loot rights still count.

A double can assist a fight the party is actually engaged in. An order alone does not buy the first strike or take another player’s claim. In a prepared encounter the double refused before player damage, joined after a warning and confirmation, then stopped attacking when an outsider took the lead. That check measured participation and withdrawal. The separate reward checks covered completed kills.

**A resident can learn from a real party fight.** Recent weapon or spell use, actual damage, proximity and danger matter. Skills such as Tactics or Healing can reflect what the companion just did. A different party cannot inherit the old lesson. A double cannot train the original player this way. For Ether progress, the resident’s own Obelisk Tip, the leader’s progress and the particular Titan matter. Following through the Obsidian route has its own entry checks.

Player protections follow controlled pets and summons through the relevant harmful-action checks. Party participation, credit for a quest, a direct damage claim and permission to lift an item are distinct checks. A companion gives no right to strip another player’s property.


## Death and recovery

<a id="r13"></a>

### R13 · Your ghost can go for help

**You can leave your body behind.** Walk to a healer or shrine, or ask someone to help. War mode makes your ghost visible for direct aid. A friend who stays with the body can target your current corpse even when your ghost is some distance away.

| The offer | What happens |
| --- | --- |
| **Rise here** | Return where your ghost stands if that form of aid permits it. |
| **Rise at my body** | Return at the valid corpse from this death. Take your belongings back yourself. |
| **Stay a ghost** | Decline the return. You can seek another offer. |

A cast at the body offers a return there only. If the body moves, the landing becomes unsafe, someone finishes looting it or the terms change, you may need a fresh offer. A previous corpse can hold your property for a long time, but it cannot bring you back from a later death.

**Read the price before you accept.** A return with loss can cost 5% of eligible skills and stats before rounding. A shrine tribute and a city fee can both apply. Costs, authority, the current death and the chosen location are checked again. Opening a Life Fountain offer or declining it no longer inflicts the return penalty. The helper can still spend their bandage, spell resources or charge on the attempt, even if the ghost declines.

**Your belongings stay where you left them.** Player corpses, including surviving old remains, stay while unclaimed. Taking one dagger leaves the hammer behind. A last item on the cursor can still bounce back. A corpse is eligible for cleanup when the contents have actually been taken or the empty remains have been claimed. Rising does not collect gear. Permission to loot, including lawful permission for another player, still matters. Ordinary monster corpses retain their timers. Already decayed property is never recreated.

**Ways to help.** The shared targeting rules cover bandages, Resurrection, Vampire Blood Draught, Jar of Magical Mud, Elemental Soul, Rebirth and both the ordinary and customizable Rod of Resurrection. Noble Sacrifice can reach several patients, counting a ghost and its own marker once. The methods retain their own skill, position, cost and equipment rules. Paid healers, shrines, automatic aids, city offers and staff help retain their separate eligibility checks. A stale staff window cannot revive someone after the operator loses authority.

**Where the tombstones come in.** A Shardfolk or offline double leaves a persistent upright stone with no public loot. The ghost can walk away to seek help. Aid can reach the visible ghost or the stone. Successful revival brings the same person back to the stone with the remaining gear, uses and supplies. A failed attempt, a blocked return or a restart leaves the unresolved death in place. When an original player returns, the temporary double and its stone retire together. The earlier invisible ghosts and timed marker expiry are gone.

See [Death and resurrection](../../wiki/Death_and_Resurrection.md) for the quick reference.

<a id="r14"></a>

### R14 · Lessons, hires, mounts and the stable

- **Ask for a lesson first.** A double needs at least 60.0 in the skill to teach it. Check the quote within sight and three tiles. You can offer fewer coins for a shorter lesson. The price follows what the trainer can teach now and excess payment is returned. During a checked lesson the pupil gained 20.0 Anatomy for 196 gold from the pack and four from the bank. Handing over an unsolicited coin bought no skill and left the coin with the player.
- **Keep track of the contract.** An employee’s available pay and supplies stay with that employee across recall and restart. Contracts stay with the original character when a double appears. A second owner cannot inherit your paid follower by becoming the party leader. An old departure timer cannot silently erase a newly reclaimed hire.
- **Deployment needs room.** Mobile companions need the available follower capacity and a legal landing. The two-active-henchman limit also applies at the stable. A missing contract type or depleted construct charges prevent deployment. A recalled mount and an ethereal mount have different dismount handling.
- **Care uses real supplies.** A hire can use a valid potion dose without swallowing the whole stack. Bandaging uses combat turns where applicable. A contract revival needs the right target, healer or item at the time of use. Noble Sacrifice on the owner gives no group revival of fallen contracts.
- **Returning pets need space.** Nearby legal squares are tried before the owner’s square. Dead bonded pets are recognized by the applicable resurrection items and spells, with the owner nearby for the offer. Veterinary keeps its own rules for owners and friends. Expired flask creatures and timed minions stop occupying stable places.

## Life beyond the market

<a id="r15"></a>

### R15 · Residents can belong to a town without running it

Eligible residents can appear in a city’s membership and removal lists. Player authority over elections, appointments and market terms remains with the entitled characters. A resident cannot take the assistant mayor’s seat. A ballot survives a restart. A second vote is refused. An old market window cannot let the previous mayor alter a term once the office changes hands.

A resident’s outstanding tax belongs to the original creditor after removal. In a checked case the resident took 37 gold from the bank on a visit, the city gained exactly 37 and the next visit collected nothing more. For players, the bill is reduced by the amount actually collected. The older human tax record does not gain the new resident creditor field.

- Market leases bind the token to the buyer. A valid purchase consumes the rent. A refused placement cannot use two missing house references as proof of ownership. Ending a vendor’s service settles the outstanding city share once.
- Property placement checks the actual city boundary. An ordinary deed can still have a place outside that city. City guard dispatch respects the city’s setting and qualification. Succession looks through eligible account slots, including gaps. Leaving office clears the assistant role.
- **Residents no longer shop for a house.** Newcomers have a neighborhood base. People who already have a title, paid paper, tools, banked savings, a secured box or other property retain them. Existing owners can tend a home. Only the proper paid deed for its assigned site can still proceed through the old construction path. An unassigned paper or old placement tool buys nothing automatically. This leaves player house purchases alone.

<a id="r16"></a>

### R16 · Who you meet at a counter or tavern

A citizen’s offered item, price and room to deliver are checked again before taking payment. The eligible leather workers can make their advertised repairs while on duty. A mage’s recharge offer now explains that identification wands are excluded. An old saved version of the offer is recognized.

A tavern table can lose its own visitor assignment when moved or taken out of service. A bard checks the hand actually in use and whether there is room for another line. A resident asking for alms must still be pursuing that request when it finishes. Daily cleanup and workstation refresh distinguish their own visitors from players, stored followers, owned creatures, working hires and offline doubles.

The shard can prepare its gardens with a much shorter planting routine while keeping the crop rolls. Counting wealth no longer has to create an empty bank box. These changes apply behind the scenes and do not replant an existing town on installation.


<a id="r17"></a>

### R17 · Settlement invasions

There are **30 registered invasion sites**. The selection ranges from the docks at Dusk to Britain, Kuldara, Furnace and the Cimmeran Hold. Each entry defines its own world, approaches, forces and announcement. This replaces the old collection of town switches, some of which could announce one place and start a fight in another.

- An administrator can use `[Invasion` to visit a settlement, review the forces and start or end its event. An obstructed assembly area can prevent the start. Starting an event does not switch the guards where the administrator happens to be standing.
- The active event keeps track of its own attackers, routes and equipment through a restart. Ending it cleans up its own forces. A boss or a reinforcement callback cannot take over unrelated patrols to finish the job.
- Guards can engage legal targets. Civilians may run or fail to find a step. In one prepared defense three residents each escaped the first threat, made 76 successful escape steps between them, failed 74 more attempts and ultimately died. Their three stones remained. A guard patrol is no promise of safety.
- **Watching is different from fighting.** In a checked mechanical invasion, a bystander and someone merely threatened earned nothing. An existing rule can give an attacker fame and karma for starting aggression even before doing damage. That alone puts no damage claim on the corpse. A party share, the automatic award and direct loot rights are separate.

<a id="r18"></a>

### R18 · Ships, pirates and passengers

A pirate captain has to keep track of a valid quarry and a crewed ship. Retaliation checks the captain, ship, target, sight, distance and permission to attack again. Reinforcements need a legal place to appear. A grappling hook must still be in reach and lead to the selected pirate’s own hatch.

A sinking ship starts its loss sequence once. The ship keeps track of its own crew so sinking one invasion vessel does not wipe the deck of another. Fleet cleanup spares players, pets and unrelated bystanders. Dry-dock returns account for the actual boat and passengers, including a craft with no cabin door.

Placing a boat or carpet, rejecting a pirate berth and choosing a wreck leave fewer unwanted hulls and components behind. Nearby NPC vessels still matter for separation. The captain’s existing damage scaling stays in place.

<a id="r19"></a>

### R19 · Dungeons, wilderness and champions

- **Encounters leave less behind.** Reduced difficulty, wildlife replacement, nest defense, treasure maps, coffins and graves keep track of the result actually chosen. A replacement counts toward the right limit. Removed controllers stop their timers. Expiring encounters recheck ownership, tags and combat before removing a creature. They leave protected followers, carried items and locked property alone.
- **In Atlantis**, four encounters in the Hall of Ktulu can use the verified indoor floor there. This is a deliberate placement change for that hall. The map and its decorations stay the same.
- **Where things appear matters.** Spawners keep separate creature groups, check room and current membership, and search the whole intended ring. Reinforcements look around the fight. A champion wave can skip an impossible spawn instead of putting it on an unchecked controller tile. Three encounter lists in Wrong on Lodor lose a Revenant choice that could never be constructed.
- **Crossing a trigger twice should not buy two encounters.** Queued XML movement checks revalidate the spawner, facet, destination and eligible player. Player speed calculations use the player records and the configured batch limit holds at the boundary.
- **Credit goes to the contributor.** Champion Valor notices go to the right character. Weighted artifact selection includes the last eligible point in the draw, disregards nonpositive contributions and handles large totals. A shortened map-sector list can no longer strand the same loop during departure or a reward scatter.

<a id="r20"></a>

### R20 · Quests, bosses and individual credit

A quest tome now follows its own encounter. Two enemies with the same name need not have anything to do with one another. Finishing one book cannot clear somebody else’s target across the world. An eligible XML quest counts a kill once even when party sharing and direct damage both apply.

- Old and corrected spellings of the Air Titan’s victory record count as the same win. First-win treasure cannot be claimed again through a party member. The affected forge, Vordo and prison rewards check the actual world as well as distance.
- A living prisoner protects the linked prison from replacement. Prison, egg and skull collections require the complete hand-in. A hatchling needs the slots for the creature being released. A daemon shard must still belong to the payer when the target resolves. The ritual refund uses the best of the three applicable magic skills.
- A misplaced Obelisk Tip can return to a verified owner. The world pedestal stays protected. A Chest of Virtue must match the rune and still be in the user’s pack. Order and Chaos statues stay fixed through their events.
- A missing quest destination no longer sends you to an invented dungeon. A first journal can explain why no valid helpers are available. Standard and fishing boards check whether a quest is still active before warning that a paid-out job will be abandoned.
- Quest items, courier mail and journal records on a double cannot be used as the original player’s proof. The same protection follows quest recovery and the help menu. Timed checks such as Rat’s Rent recheck proof, including items inside containers.

## Combat, magic and character fixes

<a id="r21"></a>

### R21 · Creature decisions and turn-based combat

Base Confictura already offered turn combat. The changes here focus on **who can act, what the action cost and whether it finished**.

- A creature that changes its thinking routine or is provoked should have one active controller. A weapon swap waits for its cooldown and verifies the actual weapon, pack, owner and action. A creature that already acted cannot take a free follow-up attack on the same decision.
- An interrupted treatment stops at the right point. A rejected bandage attempt is no heal. A hired fighter’s combat bandage follows its turns, with the remaining time restored on exit. A passerby cannot make the hire waste a wrap during the fight.
- A pending target stays with its turn. Canceling or refunding the action prevents a late cursor from completing it again. A refused drop returns the item and frees the next lift. An attack or dispel that removes the last enemy still counts as an action.
- Ranged readiness is checked after movement, including the Moving Shot exception. An archer can keep a valid target. A hired caster drops an abandoned hostile cursor between fights. Revealing a double cancels its pending Shadowjump. Hiding again does not revive that request.
- Creature spells, some timed effects and retreat costs follow the acting creature’s permission to act. The server checks the exact set of scripts against the combat compatibility register at startup. A matching register says which code was reviewed. It gives no assurance that every monster or special attack was fought by a player.

<a id="r22"></a>

### R22 · Spells, prayers, music and summoning

**More spells can be found by number.** The registry reaches ID 813. This restores access to 49 existing declarations beyond the old limit. It leaves unused numbers empty. An open book and the shortcut path both check that the player still has the right book, can use it and knows the spell.

| Family | What changed |
| --- | --- |
| Summons, staves and prepared research | Check usable ground and actual follower capacity at the point of commitment. A prepared Blood Elemental needs five free slots. A failed start should not spend a staff charge or set its delay. |
| Animate Dead and Vengeful Spirit | Apply the casting sequence and costs. Require lawful access to the remains where needed and a place for the creature to appear. Animated poison and immunity levels can survive a save. |
| Death Knight and Death magic | Devil Pact checks town restrictions and room for four slots. It no longer demands a second resource hurdle after payment. Its own caster can dismiss the enchanted creature. |
| Images and body effects | Mirage and Projection use one crystal payment on valid casting. Image removal updates the remaining status and releases the right slots. Ghostly Images needs an actual decoy before concealment. Clone Body and Replicate check mana and finish their spell sequences. |
| Spirit forms | Séance and Astral Projection keep a temporary appearance separate from the underlying saved body. A failed projection clears its sequence. The existing Mystic cost discrepancy remains. |
| Prayer and song | Holy Man prayers take piety once, and the book reflects the prayer definitions. A failed untargeted song ends cleanly if the book or instrument vanishes. Knight’s Minne checks the request before collecting. A magic word cannot spend a second charge just because another speech handler also heard it. |
| Familiars and mixed creations | A departing familiar clears only its own link. A temporary familiar retired on restart releases its pack. Runic assemblies require their actual three or four slots before payment. A slime mixture or Can of Snakes cannot exceed remaining capacity. |
| Artefacts and tricks | Recheck cage animals, statuettes, mixture targets and Jester tricks before release. An iron flask needs possession, three spare slots and legal adjacent ground. Magic Lock must pass the casting sequence and cannot capture protected quest serpents, the rune guardian or a tome-bound boss. |

The [fix register](Fix-register.md) breaks down the other individual effects, including Tiger Strength, the special summon paths, Nartor and Santor, image status text and the remaining limits of the shared client icon.

<a id="r23"></a>

### R23 · Arena games and challenges

A Capture the Flag game uses the selected court, facet and valid team bases. A saved challenge region is restored after loading. A delayed recovery belongs to the participant, current death and matching corpse. An old duel timer cannot move someone who has already been rescued or bring them back from a different death. A solo King of the Hill result can still say “Active” for the winner.

<a id="r24"></a>

### R24 · Everyday items and your character

- **Character switching.** The swap is checked before either character moves. Both ends of the account link must agree. A resident cannot become a player character through a saved slot or a new connection.
- **Statues and containers.** A packed statue’s deed keeps its likeness, clothes and material over restart. Lost house authority or a stale kit can stop packing and completion. Weight-reducing bags and sacks restore the appropriate bag art.
- **Fishing nets.** The four net families check possession and casting conditions again. The Seafaring checks use 30 for ordinary nets, 60 for special, 90 for fabled and 100 for Neptune’s. A chosen sea threat is created once. Shore fishing keeps its separate skill rule.
- **Castle of Knowledge.** Its 250 scroll choices require actual pack delivery. A full pack cannot result in paying for a scroll dropped on the ground.
- **Search and recovery.** Corpse and moon searches use the actual destination and bounded directions. They no longer leave temporary locator creatures behind. Cleanup on a boat protects unclaimed or unsettled player remains.
- **Leveled equipment.** The level table is ready before a helm or another leveled item needs it during startup. This fixes a failure when taking an equipment copy early in world loading. The progression thresholds are unchanged.

The register also records where a reported problem remains. For example, a prison chest can still lose its prisoner-name caption on reload, and an old city maintenance letter can show a balance reduced twice. The letter alone does not show two withdrawals.


## Staff and server changes

<a id="r25"></a>

### R25 · A desk for the people already in the world

Start with `[Bots` as a Game Master or higher. Inspect the directory, nearby people, work, supplies, activity and recent decisions. Look at where a resident is going before deciding a quiet character is stuck. A pending path, a failed approach, an occupied doorway and an intentional break need different responses.

| Staff role | Starting points |
| --- | --- |
| Game Master | `[BotList`, `[BotWatch`, `[BotStats`, `[BotOutfit` and `[BotOrphans` for inspection and support. Visit from the desk uses ordinary Go permission. |
| Game Master in development only | `[GoBot`, `[BotChatTest` and `[BotLootTest` require development settings. The loot check is restricted to a fresh synthetic world. |
| Game Master, with additional checks for changes | `[BotRoads`, `[BotUnstick`, local spawn and waypoint tools. Automatic surveys, rebuilding roads and some repairs require Administrator. |
| Administrator | The desk’s Admin page, `[Shardfolk status`, named and local creation, population controls, pause, resume, drain and a counts export. |
| Administrator | Reviewed retirement, protected property checks, facet surveys and invasion controls. `[BotLlm` reports the dialogue mode. `[BotLlm on` and `[BotLlm off` control the prepared service for this run. |

**Adding two and aiming for two are different requests.** `[BotPopulate 2 here` asks to add two nearby. `[Shardfolk populate 2` asks for a total of two and leaves a larger population alone. Canceling a review makes no change. A stale confirmation can expire or fail after another admission. Removing a resident requires review of the actual person and protected belongings.

**The package begins with automatic recruitment off.** The stock population limit is 32. The 34 settlement search centers, local limits, profession weights and occupation rules are configuration data. They create no community by themselves. The separate 400-person test used deliberate settings and kept its existing people and property. Its world and accounts are absent from the package.

<a id="r26"></a>

### R26 · A save has to include the town

The shard now keeps the ordinary world and resident records together. Each completed generation connects the native characters and objects to the right residents, goods, assignments and transactions. A previous generation and six rotating automatic backups give an operator a way to check and recover a matching set.

- A background save can return control while the last data is still being written. A finishing message is not proof that the new save is ready. The server checks for write failure before publishing the new generation.
- Required-save exits check that a new save actually completed. A refusal can cancel the exit. A backup rotation failure is reported separately, even if the active save succeeded.
- Upgrading preserves the earlier world and checks existing links. It does not populate an empty town on your behalf. Reverting to software from before the new format requires the matching **older program and complete older world**. Keep a separate protected copy before any change.

For the actual filenames, restrictions, compatibility checks and recovery sequence, use the [operator handoff](Handoff.md).

<a id="r27"></a>

### R27 · What a busy shard felt like to the test clients

The selected server runs as a 64-bit Windows program. It can use more address space for a populated world. Path searches, planning and companion turns share limited time. The parallel save can finish closing its output files away from the game thread while keeping the durability checks.

The table describes **one local comparison** with three automated clients on a test copy, 400 residents and 1,504 linked doubles. Of the doubles, 871 came from the existing population and 633 were synthetic additions. Only a fraction were active in the sampled sectors. This was a nighttime session. The results belong to the earlier connected candidate. Later focused checks covered a party correction and the optional dialogue change.

| What was measured | Result |
| --- | --- |
| 30 warm saves | The save action took 328 ms at the 95th percentile. The whole game update containing it took 343 ms. The slowest such update took 493 ms. |
| Completion including backup work | About 1.24 seconds at the 95th percentile. Players could receive service before this finished. |
| Player inputs in the common 220-second window | Of 2,267 scheduled requests, one ping was skipped while waiting. All 2,266 sent were answered. |
| From scheduled input to reply | 17.71 ms at the 95th percentile, 140.09 ms at the 99th. The longest answered request took 478.69 ms. All 20 delays of at least 150 ms overlapped a save. |

For comparison, the earlier base run had a 5.6-second warm save action and 44.85 ms scheduled response at the 95th percentile. That run had a different population, storage history and instrumentation. The improvement cannot all be assigned to a single change. Ordinary ping after sending was close, 7.31 ms versus 7.26 ms. One client walked. Two received movement refusals. These results cannot predict internet latency, rendering or the experience of three players walking together.

**Remaining costs.** The gap between complete updates, including waiting, missed the older 18.36 ms reference at 33.50 ms. The team retained this as a diagnostic. A separate first save on the continuing test world took 630 ms, over the half-second goal. A new start can still pause longer than the warm results suggest.

## What this release covers

- **Included.** The resident and companion changes, shop and gameplay fixes, local conversations, administration, paired saving and recovery support described here. The [technical appendix](Technical-appendix.md) distinguishes observations in ClassicUO, scripted cases, earlier compatible results and source changes.
- **Optional or separate.** Automatic population, local tuning and staff-directed events require operator choices. The installed Cloudflare helper starts off. A supervised test used invented characters.
- **Superseded.** No new requirement to earn an entire life from scratch, buy a private house or become a human-equivalent player. No new paid hiring of offline doubles. No timer that discards an unresolved player corpse or companion tombstone.
- **Deferred by the owner.** Independent blinded human play, voluntary return visits and the earlier exhaustive comparison with human players. These were not counted as passes. The accepted scope is representative residents with real player protections, fair participation, service, saving and recovery.
- **Still worth watching.** Ravendark routes, opportunities for Merchants, the first save after startup and replies delayed by saves. A test world is not a population forecast.

For the complete list of reported base problems and their outcomes, see the [fix register](Fix-register.md). The [policy index](Policy-index.md) explains which older ideas changed during development. The underlying expansion passed the agreed technical review. See [the current integration record](../Verification.md) for the additional distribution checks. A public rollout is a separate decision.
