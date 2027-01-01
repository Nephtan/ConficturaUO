# Which designs made the release?

[Expansion notes](Expansion-notes.md) · [Technical appendix](Technical-appendix.md) · [Formal requirements](Requirements.csv)

## What changed during development

The December base already had players, helpers, shops and a separate offline clone system. Early Shardfolk experiments asked whether simulated people could finance everything a player might earn. The final design starts from a different question. **Can a resident make a town more useful and believable without taking rights, opportunities or property away from the player?**

| Earlier direction | Final disposition |
| --- | --- |
| Progress from an unequipped newcomer to a self-sufficient profession and private house | A new resident starts with a role, a finite allocation and suitable skills. Work can still fail. Keep prior owners, paid rights and property intact. The new-house goal is superseded. |
| Paid control of an offline double | A voluntary party member with no follower slots. Paid henchmen remain separate. Unused legacy double time requires review. |
| Hidden dead companions and a limited rescue window | Visible ghosts, persistent markers for unresolved deaths and a return to the marker. A human retains consent, corpse contents and ordinary looting. |
| Private overhead replies | Public, audible answers use the speaker’s normal or whisper audience. Personal confirmations and sensitive information stay private. |
| Artificial test stops for trends, attempt counts and clocks | Historical stopped cases stay stopped. Subsequent isolated runs use observed service, real failure and integrity checks. No authority to weaken player or production protections. |
| Every viewer, every profession, every possible comparison and every earnings chain | Owner-deferred on January 1. Representative service, player rights, safety, fairness, continuation, recovery and responsiveness remain part of the accepted scope. |
| Independent blinded play and voluntary return before release | Owner-deferred on January 1. No recruitment, satisfaction finding or retention result. |
| Optional online wording | The Free demonstration passed with invented characters. The owner then approved an [optional installed helper](../README.md#optional-cloudflare-dialogue) with a separate supervised check. Authored local conversation works on its own. Live activation still needs an owner decision. |

The [acceptance record](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md), [current checklist data](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/Progress.json) and [resident direction](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/RESIDENT-DIRECTION.md) govern these distinctions. Historical open questions, stopped trials and prior comparisons describe their date. The original team’s design reference was Shardfolk v2.4.4. This release uses Confictura rules and its own local integration.

## Earlier owner decisions

The headings below paraphrase the pinned `Evidence/11/owner-choices.md`. The SHA-256 is `91cc5bce78477069eeba5ea15957b5648c7d768553ef52734acb13160f7fd362`. Source line numbers refer to that version. These are decisions and evidence boundaries. They do not add another 67 release gates. See [Coverage](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/COVERAGE.md) and the [original decisions reconciliation](https://github.com/Nephtan/ConficturaUO/blob/e93171b736647f66777f40915da7a9fb1aafc587/docs/living-world/M4-STATUS.md#scope-of-the-original-decisions).

### The original eleven

| Key | Notes | Treatment |
| --- | --- | --- |
| O1 | R15 | New acquisition through either a construction tool or deed ended. Preserve the old ownership and receipt paths. |
| O2 | R05 R07 | Collect actual banked products before selling them. A record alone cannot supply stock. |
| O3 | R05 | Five craft specialties have real recipes and sales evidence. No guarantee of available materials or profit. |
| O4 | R07 | Real shop or player supplies can fill an adventurer’s bandage shortage. M4-124 covers an actual player sale. |
| O5 | R12 | Exchange eligible hunt currency in whole units and keep the change. No permission to take a criminal lift. |
| O6 | R22 | Paid Knight’s Minne remains off. Ordinary songs remain available. |
| O7 | R10 | The paid double transfer design was retired. The earlier test describes that old feature only. |
| O8 | R13 R14 | Noble Sacrifice can aid the fallen human and eligible companion ghosts. It gives no automatic revival or credit to a hired contract. |
| O9 | R25 | Staff possession protects owned, hired and stabled followers. |
| O10 | R11 | Eligible party passage is checked at the source and destination. Preserve Stay and separate restrictions. |
| O11 | R17 | Leave BlackThorn’s broad provocation targets unchanged. Reinforcements, guard responses and awards are separate. |

### The seven amendments

| Key | Notes | Treatment |
| --- | --- | --- |
| P1 | R03 R05 | Continue useful work through the native harvest loop while resources, room, safety and equipment allow. The old fixed four-load objective expired. |
| P2 | R06 R07 | Consider eligible offers, price and suitability. The observed routes support meaningful choices without proving every theoretical seller comparison. |
| P3 | R01 R05 | Keep eleven configurable career opportunities. The census informs coherent builds. No claim of a fully demand-driven labor market. |
| P4 | R05 R07 | Permit worthwhile small sales, batches and combined stops. No universal five-unit minimum. |
| P5 | R03 R04 | Handle contention, depleted sites, unavailable shops and alternatives. Failed routes remain observable. |
| P6 | R03 R08 | Combine character preferences, circumstances and memory. Word choice never grants inventory, skills or command authority. |
| P7 | R02 R05 R20 | Start from native constraints and protect progression. The two opening skills are a grant. Later gains require actual activity. |

### Detailed history

| Key | Source line | Notes | Treatment |
| --- | --- | --- | --- |
| H1 | 48 | R12 | Uncapped hunt proceeds were a comparison. Keep the configured limits. |
| H2 | 54 | R02 R07 | Keep usable supplies first. Cloth and suitable scissors can help with an actual shortage. |
| H3 | 66 | R04 R07 | A safe same-facet bank search can extend beyond the immediate neighborhood. |
| H4 | 78 | R12 | Deeper dungeon exploration was a comparison. No general deep-hunt guarantee. |
| H5 | 90 | R04 R12 | The later Furnace round-trip decision H20 governs. |
| H6 | 102 | R05 R07 | P4 supersedes the fixed five-unit sale threshold. |
| H7 | 118 | R04 | The broad second-entrance experiment gave no permission to ignore legitimate access rules. |
| H8 | 130 | R15 | Secure existing private property before opening a shop. |
| H9 | 142 | R12 | H12 governs mage preparation. |
| H10 | 152 | R15 | Respect the city boundary around an established home shop. |
| H11 | 162 | R07 R15 | A home shop remains optional and depends on real opportunities. See H37. |
| H12 | 172 | R12 | Check the book and an available attack before a mage’s outing. Armor is a separate decision. |
| H13 | 182 | R04 R15 | Visits to public houses need a lawful purpose. |
| H14 | 194 | R15 R25 | Keep the actual secured box identity. Refuse ambiguous removal. |
| H15 | 206 | R05 | H21 governs practice spending. |
| H16 | 218 | R15 | A resident’s bank visit can settle arrears. |
| H17 | 228 | R15 | Retain the original city creditor after removal. |
| H18 | 238 | R15 | Distinguish confirmed dissolution from departure. The payment demonstration did not dissolve a city. |
| H19 | 248 | R15 | Searches for a reachable architect belonged to the retired acquisition design. |
| H20 | 258 | R04 R12 | Furnace travel depends on a lawful return route. |
| H21 | 272 | R05 | Allow affordable practice materials after productive opportunities. |
| H22 | 268 | R01 | Configurable career weights guide new admissions without converting established residents. |
| H23 | 286 | R05 | H28 adopted skill-appropriate practice. |
| H24 | 296 | R04 R05 | Longer tool journeys stayed experimental. |
| H25 | 306 | R13 | A solo ghost can seek a lawful exit. The new marker-return rule governs where recovery completes. |
| H26 | 320 | R01 | Preserve existing origins. Later role-ready starts supersede player-like onboarding. |
| H27 | 332 | R05 R24 | A stat at its individual cap cannot waste a donor point. |
| H28 | 342 | R05 | Allow affordable, appropriate practice after real work. |
| H29 | 352 | R05 | Useful work during wider search remained a comparison. |
| H30 | 362 | R24 | A Castle scroll requires room before payment. |
| H31 | 372 | R20 | A qualifying player party can support the resident’s own eligible Titan progression. No blanket victory credit. |
| H32 | 382 | R02 R05 | Prefer ordinary eligible tools and protect special gear. |
| H33 | 392 | R01 R18 | Seafarer was proposed for comparison. No twelfth default trade or automatic access to sea content. |
| H34 | 404 | R11 R20 | Qualified human leadership directs eligible extra collection after the leader’s own step. |
| H35 | 414 | R20 | Return a misplaced tip to a verified owner and keep the pedestal in place. |
| H36 | 424 | R05 | Broad long-distance tool shopping remains outside the adopted feature set. |
| H37 | 434 | R07 R15 | Existing home shops require real customer demand on separate occasions. Ordinary town payouts are distinct. |
| H38 | 452 | R04 R05 | Public workshop trips require usable equipment, legal access and a safe return. |
| H39 | 504 | R04 R07 | Respect the public vault’s four-tile rule, sight and access checks. |
| H40 | 514 | R04 | Clear a blocked landing and retry a valid local bank entrance. |
| H41 | 526 | R04 | After walking fails, a lawful same-map passage needs a return path. |
| H42 | 536 | R07 | Withhold early departure from a protected request. |
| H43 | 550 | R04 | Reject the trial that deferred work after the first route limit. |
| H44 | 546 | R04 | Native passing was a comparison leading to H45. |
| H45 | 562 | R04 | Keep the verified native passing fallback within its checked bounds. |
| H46 | 574 | R07 | Keep request protection and late seller opportunity. The early-exit comparison was withheld. |
| H47 | 604 | R07 | The remainder-request rule was an experiment. An actual supplier transaction proves the existing sale path. |
| H48 | 612 | R05 R06 | Withhold the proposed reliance on remembered prices as a substitute for a current offer. |
| H49 | 620 | R05 R07 | Keep existing deposit priority. The broader delayed-deposit proposal was withheld. |

## Reading the decisions against later evidence

The [requirements register](Requirements.csv) also maps every heading in the separately pinned `VERIFICATION.md`, SHA-256 `42f6cd90fcf4849c5d138c4ae095657c5118349295d11c5bdfea821c15c25189`. These 59 headings include procedure and experiment design. They are an index to the original questions. The final result comes from the 34 formal checks, 16 supplemental rows, six connected stories and the explicit revisions above.

The accepted scope keeps **service under load, consent, fair rewards, resource costs, persistent ownership, safe saving and recovery**. The owner deferred independent blinded play, voluntary return and the wider historical comparison. Long-term enjoyment remains unmeasured. The old project’s experiments with different hardware, admission ladders, watch conditions, worker threads, role counts and world resets give context. None silently changes the production configuration.
