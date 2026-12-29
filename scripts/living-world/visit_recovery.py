"""One local partnered encounter. Keep the saved, closed expedition histories separate."""
from pathlib import Path
import re

import umbra
import visit_expedition as base

args = ['lw355', '--world', 'empty', '--probe', 'Visit', '--cold', '--seconds', '480', '--cpu', 'six',
        '--arch', 'x86', '--visit-display', '--visit-recovery']
extra = 'health|state|withdraw|ready|meeting|ap|rebase|advance|attempt|join|opener|panel'
safe = re.compile(r'(' + base.kinds + '|' + extra + r')(\t[-a-zA-Z0-9_./|,+:]{1,140}){1,44}')


def replace_section(body, start, end, new=''):
    assert body.count(start) == body.count(end) == 1
    a, b = body.index(start), body.index(end)
    assert a < b
    return body[:a] + new + body[b:]


def observer(body, label):
    # Reuse the existing private account, observation hooks, admission, equipment counter and custody.
    # Remove all portals, creature generators, solo hunt objectives, cash goals and travel.
    body = umbra.one(body, 'internal static class VisitDisplay', 'internal static partial class VisitDisplay')
    body = umbra.one(body, 'new Point3D(2662, 3309, 0)', 'new Point3D(957, 1028, 0)')
    body = umbra.one(body, 'for (int r = 5; r <= 12;', 'for (int r = 1; r <= 12;')
    body = umbra.one(body, 'if (!SiteScan.Home(Town, p)', 'if (!SafeGround(p)')
    assert body.count('"expedition"') == 2
    body = body.replace('"expedition"', '"party-recovery"')
    body = replace_section(body, '        private static Point3D Meeting, Entry, Gate;',
                           '        private static readonly Map Town', '        private static Point3D Meeting;\n')
    body = umbra.one(body, '        private static PremiumSpawner Nest;\n', '')
    body = umbra.one(body, 'p != Landing && p != Entry && p != Gate && p != Player.LogoutLocation &&',
                     'SafeGround(p) &&')
    body = replace_section(body, '        // A step gate changes', '        private static void SetUp(')
    body = replace_section(body, '            Check(PlanMeeting()', '        private static void Identify()', '''
            Check(!SiteScan.Guarded(Town, Hunter.Location) && Player.Map == Map.Internal, "outdoor admission");
            Point3D place = Place(Hunter.Location, 2, 5, false);
            Shop = new ExpeditionCounter();
            Shop.Home = place;
            Shop.RangeHome = 0;
            Shop.MoveToWorld(place, Town);
            Row("camp", Id(Hunter), Hunter.X, Hunter.Y, Hunter.Z, ExpeditionKit.Skill(Profile),
                Id(Shop), Shop.X, Shop.Y, Shop.Z);
            Flush();
        }

''')
    body = umbra.one(body, '            Row("cut", tag,', '            State(tag);\n            Row("cut", tag,')
    body = umbra.one(body, 'Check(bill.Hunt.Spawner == Id(Nest), "exchange source");',
                     'Check(false, "unexpected exchange");')
    body = replace_section(body, '        private static void Spawns()', '        private static void Road(')
    body = replace_section(body, '            if (Index == 0)\n            {\n                if (Returned',
                           '            Vitals(true);\n            Row("seal"', '''
            if (!Released() || (Index == 0 ? !Prepared() : !Exited))
                return false;
            State("quiet");
''')
    body = umbra.one(body, '            if (phase == "pulse" || phase == "started")\n                Spawns();',
                     '            State("sample-" + phase);')
    body = replace_section(body, '                foreach (Item item in World.Items.Values)\n                    if (item is PremiumSpawner)',
                           '            Check(Player.Account == account', '''                foreach (Mobile other in World.Mobiles.Values)
                    if (other is Ratman)
                    {
                        Check(Index == 2 && Last == null, "unexpected hostile");
                        Last = (BaseCreature)other;
                    }
                Check(Shop != null && ResidentRegistry.Paused && Released(), "restored authority");
            }
''')
    body = umbra.one(body, '                Spawns();', '                State("enabled");')
    body = umbra.one(body, '                Check(Index == 1 && e.Mobile == Player, "connection");',
                     '''                Check(!Exited && Index == 1 && e.Mobile == Player, "connection");
                Exited = true;
                State("disconnected");''')
    assert not any(token in body for token in ('new Teleporter', 'PremiumSpawner', 'PlanMeeting', 'Spawns()'))
    assert label in ('lw354', 'lw355')
    if label == 'lw355':
        # Only observation filters and the cold lookup. The dormant native foe is created in VisitRecovery.
        assert body.count(' is Ratman') == 6
        body = body.replace(' is Ratman', ' is SwampDragon')
    return body


def install(lab, meta, edit):
    template = lab.safe(lab.stage/lab.SCRIPT/'LWVisitExpedition.cs')
    src = template.read_text('utf-8-sig')
    assert meta['args']['label'] == 'lw355'
    edit('LWVisitExpedition.cs', (src, observer(src, args[0])))
    lab.install(meta, 'VisitRecovery')
    meta['recovery'] = dict(driver=lab.sha(Path(__file__)), observer=meta['probes']['VisitExpedition'],
                            additions=meta['probes']['VisitRecovery'], base=meta['expedition']['observer'])
    joined = '                ActorRoutine.Wake(resident);\n            }\n        }\n\n        internal static void Retire('
    leave = '                ActorRoutine.Wake(resident);\n            }\n            return true;\n        }\n\n        // Clear a hire'
    edit(base.root + 'CompanionParty.cs',
         (joined, joined.replace('Wake(resident);', 'Wake(resident);\n                LW.VisitDisplay.Joined(body);')),
         (leave, leave.replace('Wake(resident);', '''Wake(resident);
                LW.VisitDisplay.LostSeat(body, seat.m_Joined, seat.m_Pick != null,
                    seat.m_OrderedFoe != null, seat.m_Automatic);''')))
    offline = '                CancelOffers(e.Mobile);\n                CompanionParty.Depart(e.Mobile);'
    edit('System/Misc/Party.cs', (offline, '                LW.VisitDisplay.ExitStage("departure");\n' +
                                offline + '\n                LW.VisitDisplay.ExitStage("departed");'))
    hold = '            m_PendingActions[lease.ID] = pending;'
    settle = '            participant.Pending = null;'
    first = '            DateTime wallTime = DateTime.Now;\n            BaseCreature creature = participant.Mobile as BaseCreature;'
    last = '                participant.Mobile.NextCombatTime,\n                participant.LogicalTime,\n                wallTime\n            );'
    step = '                next.LogicalTime += elapsed;'
    join = '            m_Participants[mobile] = participant;'
    attack = '        private TurnActionDecision BeginAttack(TurnActionRequest request)\n        {'
    panel = '                    mobile.SendGump(new TurnBasedCombatGump(mobile, group));'
    edit('Custom/Combat/TurnBased/TurnBasedCombatManager.cs',
         (hold, hold + '\n            LW.VisitDisplay.ActionRow(participant, pending, null);'),
         (settle, settle + '\n            LW.VisitDisplay.ActionRow(participant, pending, result);'),
         (first, first.replace('            BaseCreature', '            LW.VisitDisplay.Cooldown(participant, wallTime, false);\n            BaseCreature')),
         (last, last + '\n            LW.VisitDisplay.Cooldown(participant, wallTime, true);'),
         (step, step + '\n                LW.VisitDisplay.ClockEvent("advance", next, elapsed.Ticks);'),
         (join, join + '\n            LW.VisitDisplay.ClockEvent("join", participant, 0);'),
         (attack, attack + '\n            LW.VisitDisplay.Attempt(request);'),
         (panel, panel + '\n                    LW.VisitDisplay.Panel(mobile, group);'),
         ('            TurnParticipant participant = GetParticipant(e.Mobile);\n\n            if (participant != null)\n            {\n                participant.Disconnected = true;',
          '''            TurnParticipant participant = GetParticipant(e.Mobile);

            if (participant != null)
            {
                LW.VisitDisplay.ExitStage("clock-disconnect");
                participant.Disconnected = true;'''))


def opening(event, cuts):
    from check_first_expedition import rows, reconcile
    reconcile(event)
    assert not rows(event, 'door', 'road', 'round', 'foe', 'death', 'strike', 'ap', 'arm', 'join')
    assert cuts['end'] == cuts['saved'] and not event.get('incomplete')
    ready, = rows(event, 'ready')
    person, player, shop = ready[2:5]
    carried = cuts['saved']['gear']
    item, = [g for g in carried if g[2] == ready[12]]
    assert item[:2] == [person, person] and item[3] in ('Bow', 'Club', 'Kryss', 'Broadsword')
    assert int(ready[14]) > 0 and (item[3] != 'Bow' or int(ready[15]) > 0)
    assert any(g[0] == player and g[3] == 'Broadsword' and g[1] == player for g in carried)
    bills = cuts['saved']['bill']
    assert len(bills) == int(ready[13]) and bills[0][2] == 'Grant'
    assert bills[0][6] == '1000'
    # Join every purchase to the actual item still in custody, the counter and the stock delta.
    start = {r[2]: r for r in cuts['admission']['stock']}
    end = {r[2]: r for r in cuts['saved']['stock']}
    assert start.keys() == end.keys() and all(start[k][:4] == end[k][:4] for k in start)
    quantities = {k: 0 for k in start}
    for b in bills[1:]:
        assert b[2:4] == ['Purchase', shop] and b[7] == '0'
        owned, = [r for r in carried if r[2] == b[4] and r[0] == person]
        kind = owned[3]
        assert int(b[6]) == int(b[5]) * int(start[kind][3]) > 0
        quantities[kind] += int(b[5])
    assert [b[4] for b in bills[1:]].count(item[2]) == 1
    assert quantities['Bandage'] == int(ready[14]) and quantities['Arrow'] == int(ready[15])
    assert all(int(start[k][4]) - int(end[k][4]) == quantities[k] for k in start)
    assert all(r['clients'] == 0 for r in event['rows'])
