# Confictura · The Living World

[Read the expansion notes](release/Expansion-notes.md) · [Find an inherited fix](release/Fix-register.md) · [Trace changes from base](release/Technical-appendix.md) · [Check the operator handoff](release/Handoff.md)

**Independent QA accepted milestones 1–4 and phases 00–12 for the representative release on January 1, 2027.** Production requires Jeremy’s separate approval. Start with [the release checklist](M4-STATUS.md) for the player experience, current candidate and scope limits. The [study log](M4.md) links to each result. Follow [world continuity](CONTINUITY.md) to keep the isolated shard moving forward across tests.

**Current design.** [Shardfolk](RESIDENT-DIRECTION.md) arrive ready for a town role with a modest personal kit. They can work, trade, take a break and join a party. New residents no longer pursue home ownership. Keep [economic rules](ECONOMY.md) for real costs, custody, player rights and earned transactions. See the [player guide to conversation](../wiki/Talking_to_Shardfolk_and_Offline_Doubles.md) for example questions and the status of speech visibility.

**Earlier milestones.** M1 and M2 remain closed. [M3 passed under Jeremy’s combined evidence decision](EXPEDITIONS.md#m3-12--a-partner-fights-on-after-the-player-disconnects). The repeated expedition and the partnered combat were separate histories. Both reviewers verified the outcomes, including the player’s death and saved belongings. Keep the original stops and failed post-load comparison. [The separate solo retreat check](M4.md#m4-5--the-resident-left-combat-after-the-pursuer-closed-to-17-tiles-again) subsequently passed in the game.

**Branch authority.** Jeremy superseded the observation-only limit for local development, experiments, tests and commits on LivingWorld. See the [current plan](DEVELOPMENT.md), [ledger](Progress.json) and [journal](JOURNAL.md). The launch and observation decisions below describe their original scope. No deployment, original checkout changes or unapproved fundamental rules.

## Original review decision

**Jeremy approved Option A for isolated observation only.** Keep the current shard rules and compare survival decisions without giving the comparison any control. Both H48 smiths reached the supplier. The trial used a real remembered quote for the supply trip, bought iron and produced an unsold shield. The earlier 17 estimate, zero finished-item estimate and 37 subsequent zero checks do not establish a price change.

[Original brief](LAUNCH.md) · [Coverage, decisions and release gates](COVERAGE.md) · [Source review, two studies and receipts](EVIDENCE.md)

This proposal on LivingWorld is based on Shardfolk at `d08944ac2e3d2f0b1bafed9b5de2268011b17077`. Keep that snapshot and main at `4a549cf5dc08db817eb39f424c0ec8e9baabe149` intact. Shardfolk v2.4.4 supplies functional comparisons. Confictura owns the rules. The initial authorization covered disposable observation and read-only economic investigation.

## What the player should see

A tailor has sold the last dressings. A hunter can ask for more, buy elsewhere, use supplies or abandon the trip. A player can beat the tailor to the order, join the hunt, sell cloth, or go fishing. Later they can recognize the same people, their equipment, home and changed circumstances. Work still costs time and materials when nobody connects. Death, debt, wear, empty shelves and losing a sale matter. Ordinary downtime, friendships and choosing to do nothing are legitimate. Nobody gets production while the server is down.

One running world provides facts. Intelligence chooses a lawful next step. The economy records who gave up what. Civilization emerges when repeated exchanges and shared risks change personal plans, households, services and cities. A shortage can lead to an errand, a relationship or an empty shelf. It cannot create a buyer. No second economy, compulsory work rotation, simulated player count, hidden payout, instant travel or observer bonus.

## Smallest change worth making

Keeping the current design preserves specialized behavior and minimizes migration risk. It also leaves each routine to interpret progress, retry failures and discover opportunities differently. Replacing every controller would put combat timing, ownership and scripted encounters at risk. **Keep the controllers and introduce one shared vocabulary for decisions, one capability at a time.** Retain a change only when it improves a completed outcome or lowers measured cost without losing outcomes.

1. **Observe survival first.** On new disposable copies compare unchanged, instrumentation disabled, and recording enabled. Sample the same injuries, roles, resources, clocks, sectors and scripted interruptions on matched starts. At existing decision points copy only values the actor could know. Record native controller, legal choices, selected action, due time and subsequent actual result. Evaluate a short alternative ranking offline. No extra RNG draw, target, route, timer, treatment, world scan or save field. Bound sampling and count dropped records.
2. Compare real-time and turn-based play, idle and active sectors, zero humans, passive witness and active player. Include poison, bleeding, low skill, hunger, missing supplies, broken line of sight, lethal pressure, pending treatment, orders, death, logout and clock handoff. Distinguish timely cure, actual survival, consumed item, interruption, escape, wasted attempt and unresolved injury. Audit owner and action timestamps against native traces and normal-speed ClassicUO. A predicted preference proves no survival gain.
3. **Advance only to review** if every sampled decision has a unique owner and explained outcome or explicit open interval, zero unauthorized options, unchanged native decisions and logical deadlines under controlled inputs, bounded overhead within the [load gates](COVERAGE.md), and repeated actionable disagreement in two independent worlds. Reject on side effects or rights drift. Incomplete traces require better observation. Agreement favors keeping the path. Disable collection and discard the disposable overlay to roll back.
4. Only after another decision, try one reversible recommendation inside one existing executor, default off. Compare actual survival and opportunity costs. Expand only after regressions and exception checks. Keep native saves unchanged. Remove duplicated searches or obsolete observer-dependent paths only after caller inventory, equivalent outcomes, interruption, old-save and rollback proof. Never remove a specialist solely for sharing an action name.

### How decisions work

Define injuries independently before watching choices. Left join decisions to every need including actors who never decide. Distinguish confirmed legal means and timing, unknown eligibility, consideration, attempt, verified effect, survival or escape, missed eligible opportunity, lawful deferral, interruption, unresolved follow-up and dropped observations. Carry no-action cases forward. Never credit a hypothetical improvement.

At a due native opportunity the current controller checks orders, safety, legal access, commitments and available resources. Consider only a few feasible next steps. Rank by urgency, expected useful outcome, time, risk and individual experience. Keep a viable plan through minor score changes. The executor rechecks actor, target, ownership, range, map, funds and time on the game thread. A choice grants no rights. One owner commits once. Observe native callbacks before choosing again.

| Result | Evidence and next step |
|---|---|
| Completed | Verified cure, settled delivery or useful final state. Close only that goal. |
| Progressing | A native action is pending or a prerequisite actually changed. Wait for its deadline or event. |
| Temporarily blocked | Occupied door or stockout. Retain the need, try a legal alternative, retry on change or bounded expiry. |
| Failed | Attempt ended without effect. Charge real costs, record the specific cause and reconsider the method. |
| Invalidated | Need vanished, contract ended or target changed. Release claims and stale assumptions. |
| Interrupted | Combat, command or shutdown preempts. Let the owner cancel or finish, reconcile custody, then revalidate before resuming. |

Keep Jeremy’s approved optimization order separate from P1–P7.

1. Profile repeated unchanged failures first. Bound retries by actor, need, target and reason. Wake on relevant change and expire even without notification. Detect suppressed good opportunities.
2. Reuse an interruptible successful routine with fresh preconditions at each step.
3. Share stable public roads and geography only. Recheck doors, occupancy, equipment, access and the return journey locally.
4. Show occasional truthful intent through conduct or authored speech. Suppress repetition and private details.
5. Let personal preferences decide close lawful choices. Preserve competence.
6. Schedule optional thinking by urgency and activity with aging, per-actor cost limits and fair rotation. Never delay mandatory clocks, reactions or commands.
7. Learn a few useful specialties through actual outcomes. Cap entries, age stale observations, preserve a stable career and test forgetting. No global price feeds, private inventories or borrowed memories.

## Test the market as seriously as the worker

The following access comparison remains a control in the [current economic plan](ECONOMY.md). The approved sequence now includes vendor persistence, selective balance and timber. The original review stop below applied to the initial proposal.

Use the same people, opening goods, time and customers for each comparison. First measure **existing rules**. Next improve **access only** at unchanged terms, isolating one missed public opportunity or quote discrepancy. Then, only if real use repeatedly outruns supply, compare **local replenishment** against that access control. Start with one product at one shop. Cap the shortfall by verified local consumption, current shelf gap, ordinary capacity and authorized funding. Reduce it on delivery, native refill or expiry. Recheck at settlement, accept actual goods once, and prevent a second refill or payout for the same need. Preserve solo retail fallback. No new purchase obligation without approval.

- **Iron first.** Follow ordinary mining, smelting, wear, sale or physical counter delivery, actual smith purchase, forge trip, recipe failures, resulting item and real resale or equipment use. Reconcile leftovers, return trip and next tool. Compare the same finished item with its earlier bid and actual buyer eligibility before blaming price.
- **Textiles next.** Follow fiber, wheel, loom, cloth, scissors and bandages through a Dusk tailor and adventurer. Check counter depletion, real restock, seller payment, treatment, remaining supply, renewed shortage and a second independently funded order. Compare Umbra. Include no seller, human wins, refused parcel, late seller and intervening shelf refill. A prepared ten-unit transaction checks mechanics only.
- **Decide from the failure.** No feasible trip suggests access. Repeated negative realized margins despite ordinary buyers suggest recipe or terms review. Unsold surplus with no use favors less production or another product. Recurrent unmet use despite available goods suggests matching. Stop if ordinary shops, newcomers or player sellers lose access. See [distinct policy experiments](EVIDENCE.md).

## Progression and decisions

| Gate | Proof before widening |
|---|---|
| One competent resident | Prepare, act, interrupt, recover and finish a useful task without help. Check matched load early, including 400 when safe. |
| Repeat livelihood | Separate fresh and established workers. Show multiple paid cycles, replacement and positive repeat net after costs across restocks. Keep failures in the denominator. |
| Independent exchange | Independent supplier and customer each earn, spend and replenish. Show repeat consumption, alternate seller and an honest unfilled order. |
| Small town | Dusk supports several interacting trades, public services, leisure and a return route. Add a small settlement and frontier. Observe human choice and competition. |
| Adventurer | Acquire usable kit, fight actual opponents, lose or return with lawful spoils, recover and fund another outing. Prove the same rules without witnesses before counting unseen hunts. |
| Wider world | Cover all eleven specialties, 34 towns and eligible facets, migration, relationships, homes, citizenship, debt, companions and parties. Require all [final obligations](COVERAGE.md). |

**First choice resolved.** Jeremy approved A. See the [bounded study and economic recheck](OBSERVATION.md). Gameplay adoption remains outside this decision.

**Later decisions, only with evidence.** If access fails despite repeat use, choose unchanged supply, a capped one-line replenishment trial (preferred then), or a separate seller consignment trial. If real zero-human combat proves too costly, compare reducing supported population (preferred), optimizing the demonstrated bottleneck, or holding expansion. Preserve the real encounter requirement. Record effects, alternatives, recommendation and affected gates for Jeremy. Silence leaves the question open. Stop at review.
