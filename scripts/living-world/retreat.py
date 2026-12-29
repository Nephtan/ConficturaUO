"""Build the short-retreat candidate only on a disposable copy. No default activation."""
from pathlib import Path

from umbra import one


def candidate(routine, defense):
    line = Path(__file__).with_name('Retreat.cs.txt').read_text(encoding='utf-8-sig').rstrip()
    hook = '        internal static string React(ResidentMobile body, ref DateTime nextCare, ref DateTime nextCast,'
    defense = one(defense, hook, line + '\n\n' + hook)
    defense = one(defense, '            out bool continueTurn)\n        {\n            continueTurn = false;\n            Mobile other',
                  '            ref RetreatLine retreat, out bool continueTurn)\n        {\n            continueTurn = false;\n            Mobile other')
    defense = one(defense, '''            if (other == null)
                return null;

            ResidentTravel.Cancel(body);''', '''            if (other == null)
                return FollowRetreat(body, ref retreat, ref nextCare, out continueTurn);

            retreat = null;
            ResidentTravel.Cancel(body);''')
    defense = one(defense, 'continueTurn = Step(body, other, true);',
                  'continueTurn = FleeStep(body, other, ref retreat);')
    routine = one(routine, '            public DateTime NextCast;',
                  '            public DateTime NextCast;\n            public ResidentDefense.RetreatLine Retreat;')
    rebase = '                entry.Due = TurnBasedCombatManager.ComputeRebasedCooldown(entry.Due, logical, wall);'
    routine = one(routine, rebase, '                entry.Retreat = null;\n' + rebase)
    routine = one(routine, 'ref entry.NextCast, out continueTurn);',
                  'ref entry.NextCast, ref entry.Retreat, out continueTurn);')
    # Native escape synchronously rebases Due. Do not assign a logical deadline after it.
    trace = '                        Trace(actor, null, response);\n                        return continueTurn;'
    routine = one(routine, trace, '''                        Trace(actor, null, response);
                        if (turn && continueTurn && entry.Retreat != null)
                            ResidentDefense.TryLeave(resident, entry.Retreat);
                        return continueTurn;''')
    return routine, defense


def compile_inputs(lab, files):
    originals = [lab.root / lab.SCRIPT / 'Custom/Shardfolk' / name
                 for name in ('ActorRoutine.cs', 'ResidentDefense.cs')]
    for source, text in zip(originals, candidate(*(p.read_text('utf-8-sig') for p in originals)), strict=True):
        target = lab.safe(lab.stage / source.name)
        target.write_text(text, encoding='utf-8-sig', newline='\n')
        files[files.index(source)] = target
        print(source.name, lab.sha(target))
