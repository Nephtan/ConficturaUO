# Help Request System

## Overview
The Help Request System is the RunUO help-button and staff paging framework under `Server.Engines.Help`. Paperdoll Help and `[Help` raise the same Help request. Eligible players see the custom `HelpGump` or their existing page status. Staff paging uses the queue shared with the older `PagePrompt`/`PagePromptGump` page submission classes.

The live queue is memory-only. It stores `PageEntry` objects in static `PageQueue` collections, updates staff reporting through `Server.Engines.Reports.PageInfo` when reporting is loaded, and uses file-backed predefined staff responses from `Data/System/CFG/pageresponse.cfg`.

## Source Files
| File | Type | Purpose |
| --- | --- | --- |
| `Data/System/Source/Network/PacketHandlers.cs` | Core packet handler | Registers packet `0x9B` and invokes `EventSink.HelpRequest`. |
| `Data/System/Source/EventSink.cs` | Core event bus | Defines `HelpRequestEventArgs`, the `HelpRequest` event, and `InvokeHelpRequest`. |
| `Data/Scripts/System/Help/Gumps/HelpGump.cs` | Gump | Handles the help-button event, displays self-service help options, duplicate-page cancellation menu, and the stuck-menu entry point. |
| `Data/Scripts/System/Help/PageQueue.cs` | Static queue | Defines `PageType`, `PageEntry`, `[Pages]`, queue state, staff notifications, status timers, and speech-log email forwarding. |
| `Data/Scripts/System/Help/PagePrompt.cs` | Prompt | Text-prompt page submission path that enqueues a `PageEntry`. |
| `Data/Scripts/System/Help/Gumps/PagePromptGump.cs` | Gump | Text-entry page submission gump that enqueues a `PageEntry`. |
| `Data/Scripts/System/Help/Gumps/PageQueueGump.cs` | Gump set | Staff queue list, staff page detail gump, predefined responses, player response indicator, and message delivery. |
| `Data/Scripts/System/Help/Gumps/PageResponseGump.cs` | Gump | Player-facing staff response dialog. |
| `Data/Scripts/System/Help/SpeechLog.cs` | Command/helper | `[SpeechLog]` command plus short-lived player speech capture. |
| `Data/Scripts/System/Help/Gumps/SpeechLogGump.cs` | Gump | Staff speech-log viewer. |
| `Data/Scripts/System/Help/StuckMenu.cs` | Gump | Safe-location teleport menu used by the help gump's "Stuck in World" option. |

## Entry Points
| Entry point | Access | Compiled behavior |
| --- | --- | --- |
| Client help packet `0x9B` | Connected client | Calls `EventSink.InvokeHelpRequest(new HelpRequestEventArgs(state.Mobile))`. |
| `[Help` / `[Help commands` | `AccessLevel.Player` | Open Help, or list registered commands available to the caller. |
| `[SuppressSystemMessages` | `AccessLevel.Player` | Toggles compact system messages for this character and opens Preferences. |
| `HelpGump.Initialize()` | Script startup | Subscribes `EventSink_HelpRequest` to `EventSink.HelpRequest`. |
| `[Pages]` | `AccessLevel.Counselor` | Opens the current handled page, the queue list, or sends "The page queue is empty." |
| `[SpeechLog]` | `AccessLevel.GameMaster` | Targets a `PlayerMobile` and opens that player's speech log when access checks pass. |
| `PagePrompt` / `PagePromptGump` | No command registration found | Enqueues pages when invoked, but no source reference was found that opens either submission path from `HelpGump` or another command. |

## Player Help Flow
| Step | Compiled behavior |
| --- | --- |
| Help request event | `EventSink_HelpRequest` scans `e.Mobile.NetState.Gumps` and returns if a `HelpGump` is already open. |
| Paging eligibility | `PageQueue.CheckAllowedToPage` rejects `PlayerMobile` callers in `DesignContext` and players with `PagingSquelched`; non-`PlayerMobile` callers pass. |
| Existing queued page | If `PageQueue.Contains(e.Mobile)` is true, the player receives `ContainedMenu`. Choosing cancel removes only unhandled pages; handled pages remain unchanged. |
| No queued page | The player receives `new HelpGump(e.Mobile, 1)`. This gump is mostly a self-service command and settings hub. |
| Page submission | `PagePrompt.OnResponse` and `PagePromptGump.OnResponse` enqueue `new PageEntry(from, text, m_Type)`. The gump path rejects empty text; the prompt path does not. |

## Page Types
| `PageType` | Display name |
| --- | --- |
| `Bug` | `Bug` |
| `Stuck` | `Stuck` |
| `Account` | `Account` |
| `Question` | `Question` |
| `Suggestion` | `Suggestion` |
| `Other` | `Other` |
| `VerbalHarassment` | `Verbal Harassment` |
| `PhysicalHarassment` | `Physical Harassment` |

Only `VerbalHarassment` attaches a speech-log snapshot to the page.

## `PageEntry` Data
| Field | Source |
| --- | --- |
| Sender | Constructor `Mobile sender`. |
| Sent time | `DateTime.Now` at construction. |
| Message | `Utility.FixHtml(message)`. |
| Type | Constructor `PageType type`. |
| Original location | `sender.Location`. |
| Original map | `sender.Map`. |
| Speech log | Copied from `PlayerMobile.SpeechLog` only when the page type is in `SpeechLogAttachment`. |
| Staff report info | `new PageInfo(this)` added to `Reports.Reports.StaffHistory` when that history object exists. |
| Status timer | Starts immediately, ticks after 1 second and then every 2 minutes. |

The status timer sends the sender their queue position while they remain online. If the sender logs out or the entry leaves the queue, it records `[Logout]` when applicable and removes the page. If the page handler disconnects, the timer clears the handler.

## Queue Mechanics
| Operation | Compiled behavior |
| --- | --- |
| Enqueue | Adds the `PageEntry` to `m_List` and sets `m_KeyedBySender[entry.Sender] = entry`. |
| Staff notification | Every connected `NetState.Mobile` with `AccessLevel >= Counselor`, `AutoPageNotify`, and no currently handled page receives "A new page has been placed in the queue." |
| Staff availability check | A staff member counts as available only when they are at least `Counselor`, have `AutoPageNotify`, and moved within the last 10 minutes. |
| No active staff | The sender is told no staff are currently available, but the page remains queued. |
| Speech-log email | If `Email.SpeechLogPageAddresses` is configured and the entry has a speech log, `SendEmail` asynchronously sends page details and captured speech. |
| Remove | Stops the page timer, removes the entry from `m_List`, clears the sender map, and clears the handler map when a handler exists. |

## Staff Queue Gumps
| Gump | Behavior |
| --- | --- |
| `PageQueueGump` | Cleans offline senders from the queue, renders five pages per gump page, labels entries as `Unhandled` or `Handling`, and opens `PageEntryGump` for the selected entry. |
| `PageEntryGump` | Shows sent time, sender, handler, original page location, page type, message, response text box, predefined response page, and speech-log button when present. |
| `MessageSentGump` | Small player notification gump. Clicking it opens `PageResponseGump`. |
| `PageResponseGump` | Shows the staff response. Pressing OK closes it; any other response reopens `MessageSentGump`. |
| `PredefGump` | Lists, edits, orders, creates, and removes predefined responses backed by `pageresponse.cfg`. |
| `SpeechLogGump` | Shows up to 30 speech entries per page, including speaker name, account, and fixed HTML speech text. |

## Staff Page Actions
| Button | Condition | Effect |
| --- | --- | --- |
| Close | Handler is not the responder | Returns to `PageQueueGump`. |
| Go to Sender | Sender exists and is in a valid map | Moves staff to `Sender.Location` / `Sender.Map` and records `[Go Sender]`. |
| Go to Handler | Handler exists and is in a valid map | Moves staff to the handler and records `[Go Handler]`. |
| Go to Page Location | `PageMap` is not null or internal | Moves staff to the saved page location and records `[Go PageLoc]`. |
| Handle Page | Entry has no handler | Records `[Handling]` and sets `entry.Handler = state.Mobile`. |
| Delete Page | Entry has no handler | Records `[Deleting]`, removes the page, and returns to the queue. |
| Abandon Page | Responder is the handler | Records `[Abandoning]` and clears `entry.Handler`. |
| Page Handled | Responder is the handler | Records `[Handled]`, removes the page, clears handler, and returns to the queue. |
| Send Message | Response text entry exists | Records `[Response] <text>` and sends `MessageSentGump` to the page sender. |
| Predefined Response | Selected response index exists | Records `[PreDef] <title>` and sends the configured response message to the page sender. |
| View Speech Log | Entry has a speech log | Reopens `PageEntryGump` and opens `SpeechLogGump`. |

## Self-Service Help Buttons

Open Help from the paperdoll or with `[Help`. Use `[Help commands` or **Actions → List available commands** for the commands your character can use.

| Section | What you can do |
| --- | --- |
| Actions (`3001`) | Choose the loot, harvest and craft bags, organize your backpack, find a corpse or moongate, use emotes, list commands and reach the stuck menu when eligible. |
| Gumps (`3002`) | Configure autoloot, choose the container-sale window, open or filter the skill list, or open Chat, Conversations, Library, Message of the Day and Statistics. Closing Library, Conversations, Message of the Day or Statistics returns to Gumps when opened here. |
| Bars (`3003`) | Open Spell bars, Weapon abilities, Quick bar, Reagent bar and Wealth bar. Set weapon-ability names or whether the weapon bar opens at login. |
| Settings (`3004`) | Select a play style and Magery spell color. Ancient-book options appear for characters using that book. |
| Preferences (`12`) | Set personal choices such as auto sheathe, auto-attack, gump art, music and privacy. Artifact alerts and compact system messages each have their own toggle. Creature and custom-title choices appear when their conditions apply. |

Compact system messages replace system text, including warnings, with `!`. Talking players and NPCs keep their normal speech. Main, Quests and Version have their own sidebar buttons. The table below uses the response IDs from `HelpGump.OnResponse`.

| Section | Button ID | Label / comment | Result |
| --- | --- | --- | --- |
| Sidebar | `1` | Main | Reopens `HelpGump` page 1. |
| Actions | `2` | Away from keyboard | Invokes `[afk` and refreshes Actions. |
| Gumps | `3` | Chat | Invokes `[c]`. |
| Actions | `4` | Delete your corpses near boats | Deletes your boat-associated corpses and reports the count in your journal. Loot them first. Items inside can be lost. |
| Actions | `5` | Find a corpse | Invokes `[corpse]`. |
| Actions | `6` | Emote | Invokes `[emote]`. |
| Bars | `7` | Spell bars | Opens help page 7. |
| Actions | `8` | Find a moongate | Invokes `[magicgate]`. |
| Gumps | `9` | Message of the day | Opens `Joeku.MOTD.MOTD_Gump`. |
| Sidebar | `10` | Quests | Opens help page 10. |
| Bars | `11` | Quick Bar | Opens `QuickBar`. |
| Bars | `62` | Reagent Bar | Opens `RegBar`. |
| Sidebar | `12` | Preferences | Opens personal preferences (page `12`). |
| Gumps | `13` | Library | Opens `MyLibrary`. |
| Gumps | `14` | Statistics | Opens `Server.Statistics.StatisticsGump`. |
| Actions | `15` | Stuck | Runs the stuck-menu checks and may open `StuckMenu`. |
| Bars | `16` | Weapon Abilities | Invokes `[sad]`. |
| Bars | `17` | Wealth Bar | Opens `WealthBar`. |
| Gumps | `18` | Conversations | Opens `MyChat`. |
| Sidebar | `19` | Versions | Opens help page 19. |

## Stuck Menu
`HelpGump` only displays "Stuck in World" when the caller is outside immediate-logout regions, not in an owned house context, and not in prison, gargoyle, or safe regions. On response, the stuck action:

1. Moves the player to a house ban location when `BaseHouse.FindHouseAt(from)` returns an AoS-rules house.
2. Rejects jail regions with localized message `1041530`.
3. Otherwise requires `from.CanUseStuckMenu()`, `from.Region.CanUseStuckMenu(from)`, no combat within the last 30 seconds, not frozen, not criminal, and either AoS mode or fewer than 5 kills.
4. Opens `StuckMenu`, freezes the player, and starts a close timer.

`StuckMenu` chooses a safe destination list from `Worlds.GetMyWorld(...)`. Player-triggered use schedules a random delay from 10 to 120 seconds, records `UsedStuckMenu()`, freezes the player during the delay, teleports pets, and moves the player to the selected destination map and point.

## Speech Logs
`SpeechLog.Enabled` is hard-coded true. `PlayerMobile.OnSpeech` creates a `SpeechLog` while the player is online and records each speech event. Entries expire after 20 minutes; `MaxLength = 0` means there is no fixed entry count limit.

The `[SpeechLog]` command lets Game Masters target a `PlayerMobile`. Staff cannot inspect a target with equal or higher access unless the viewer is `Owner`. If the target has no log, the command reports that no speech log exists.

Speech logs are not RunUO world-save data. They are transient in-memory queues and are only copied into a page when a page type with `SpeechLogAttachment` is created.

## Serialization And Persistence
No class in `Data/Scripts/System/Help` overrides RunUO `Serialize` or `Deserialize`.

| State | Persistence model |
| --- | --- |
| Active page queue | Static runtime collections only; lost on server restart. |
| Page timers | Runtime `Timer` instances only. |
| Player speech logs | Runtime queues only. |
| Staff page history | Recorded through `Server.Engines.Reports.PageInfo` when `Reports.Reports.StaffHistory` exists. |
| Predefined staff responses | Plain text file `Data/System/CFG/pageresponse.cfg`, one tab-delimited title/message pair per line. |

## Known Issues
| Issue | Impact |
| --- | --- |
| `PagePrompt` and `PagePromptGump` enqueue pages, but no command or `HelpGump` button was found that opens either class. | The staff queue exists, but player-facing page submission appears unreachable through the traced C# help-button path. |
| `PageQueue.Enqueue` does not reject an existing sender entry before adding to `m_List`. | Any direct invocation path can create duplicate queue rows while only the newest entry is keyed by sender. |
| `PagePrompt.OnResponse` does not trim or validate empty text, unlike `PagePromptGump.OnResponse`. | Prompt-based pages can enter blank or whitespace-only messages if that prompt path is used. |
| `PredefGump` shows edit controls to `GameMaster` access, but `OnResponse` immediately returns unless the user is `Administrator`. | Game Masters can see predefined-response edit controls that do nothing. |
| `PageQueueGump` and `PageEntryGump` do not re-check access level in `OnResponse`. | The normal `[Pages]` command gate is `Counselor`, but the gump handlers rely on that entry path rather than validating staff access again. |

## Source Trace

POST-BATCH-T reviewed this page on 2026-06-14T21:09:11.0049244-05:00 against current source and audit registers.

- Canonical status: Canonical.
- Queue rows: PBN-0095.
- Backlog rows: RB-06703.
- Audit registers used: documentation-truth-table.csv, runtime-hook-map.csv, serialization-register.csv, and project-truth-register.csv.

### Source Files Reviewed

- Data/System/Source/Network/PacketHandlers.cs (CurrentFile)
- Data/System/Source/EventSink.cs (CurrentFile)
- Data/Scripts/System/Help/Gumps/HelpGump.cs (CurrentFile)
- Data/Scripts/System/Help/PageQueue.cs (CurrentFile)
- Data/Scripts/System/Help/PagePrompt.cs (CurrentFile)
- Data/Scripts/System/Help/Gumps/PagePromptGump.cs (CurrentFile)
- Data/Scripts/System/Help/Gumps/PageQueueGump.cs (CurrentFile)
- Data/Scripts/System/Help/Gumps/PageResponseGump.cs (CurrentFile)
- Data/Scripts/System/Help/SpeechLog.cs (CurrentFile)
- Data/Scripts/System/Help/Gumps/SpeechLogGump.cs (CurrentFile)
- Data/Scripts/System/Help/StuckMenu.cs (CurrentFile)
- Data/Scripts/System/Help (CurrentDirectory)

### Runtime Evidence

- Hook summary: Command=2; Event=30; Gump=114; Initialize=3; Timer=4; WorldLoad=4; WorldSave=4.
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L42 Gump OnResponse access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L69 Initialize Initialize access=GlobalOrInternal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L71 Event EventSink access=GlobalOrInternal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L96 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2162 Gump OnResponse access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2173 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2177 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2367 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2373 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2384 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2399 Gump SendGump access=Internal
- Data/Scripts/System/Help/Gumps/HelpGump.cs:L2410 Gump SendGump access=Internal
- Additional hook rows are recorded in runtime-hook-map.csv for this source set.

### Serialization Evidence

- Serialized rows matched: 1.
- Data/System/Source/Network/PacketHandlers.cs:Unknown version=Unknown serialize=L deserialize=L alignment=AlignedByCountAndKnownTypes

### Project And Runtime Coverage

- Data/Scripts/System/Help/Gumps/HelpGump.cs=Keep
- Data/Scripts/System/Help/Gumps/HelpGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PagePromptGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PagePromptGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PageQueueGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PageQueueGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PageResponseGump.cs=Keep
- Data/Scripts/System/Help/Gumps/PageResponseGump.cs=Keep
- Data/Scripts/System/Help/Gumps/SpeechLogGump.cs=Keep
- Data/Scripts/System/Help/Gumps/SpeechLogGump.cs=Keep
- Data/Scripts/System/Help/PagePrompt.cs=Keep
- Data/Scripts/System/Help/PagePrompt.cs=Keep
- Data/Scripts/System/Help/PageQueue.cs=Keep
- Data/Scripts/System/Help/PageQueue.cs=Keep
- Data/Scripts/System/Help/ServerSettings.cs=Keep
- Data/Scripts/System/Help/ServerSettings.cs=Keep
- Data/Scripts/System/Help/SpeechLog.cs=Keep
- Data/Scripts/System/Help/SpeechLog.cs=Keep
- Data/Scripts/System/Help/StuckMenu.cs=Keep
- Data/Scripts/System/Help/StuckMenu.cs=Keep

No C# source, project files, XML/config/data files, namespaces, serializers, gameplay behavior, or migration policy were changed in POST-BATCH-T.
