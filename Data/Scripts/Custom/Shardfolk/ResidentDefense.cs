using System;
using Server.Engines.PartySystem;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentDefense
    {
        private const Capability Protected = Capability.Clone | Capability.Contract | Capability.Familiar |
            Capability.Citizen | Capability.Guard | Capability.PlayerShop | Capability.Controlled |
            Capability.Summon | Capability.Bank | Capability.Heal | Capability.Trade;

        internal static bool Fighter(ResidentMobile actor, ResidentRecord person)
        {
            if (person.Job == "Adventurer" || person.Job == "Mage")
                return true;

            BaseWeapon held = actor.Weapon as BaseWeapon;
            return held != null && held.Parent == actor && !held.Deleted &&
                !(held is Fists) && !(held is IUsesRemaining) && !(held is Hatchet);
        }

        internal static double Martial(Mobile actor)
        {
            Skills skills = actor.Skills;
            return Math.Max(skills.FistFighting.Value, Math.Max(
                Math.Max(skills.Swords.Value, skills.Bludgeoning.Value),
                Math.Max(skills.Fencing.Value, skills.Marksmanship.Value)));
        }

        internal static double Power(Mobile actor)
        {
            Skills skills = actor.Skills;
            double martial = Martial(actor);
            double magic = skills.Magery.Value;
            double support = magic >= 30 && magic > martial ? skills.Psychology.Value : skills.Tactics.Value;
            return Math.Max(1.0, actor.HitsMax / 10.0 + (Math.Max(martial, magic) + support) / 4.0);
        }

        internal static double Threat(BaseCreature foe)
        {
            return Math.Max(0, foe.HitsMax / 10.0 + foe.DamageMin + foe.DamageMax + foe.Fame / 250.0);
        }

        internal static double Danger(ResidentMobile actor, BaseCreature foe)
        {
            return Threat(foe) / Power(actor);
        }

        // Even a disconnected player's damage or a newly controlled
        // creature's old engagement excludes a solo resident from the fight.
        internal static bool Unshared(ResidentMobile actor, BaseCreature foe)
        {
            if (foe.Combatant != null && foe.Combatant != actor)
                return false;
            foreach (DamageEntry damage in foe.DamageEntries)
                if (!damage.HasExpired && damage.Damager != actor && damage.Damager != foe)
                    return false;
            foreach (AggressorInfo attack in foe.Aggressors)
                if (!attack.Expired && attack.Attacker != actor && attack.Attacker != foe)
                    return false;
            foreach (AggressorInfo attack in foe.Aggressed)
                if (!attack.Expired && attack.Defender != actor && attack.Defender != foe)
                    return false;
            return true;
        }

        internal static bool Opponent(ResidentMobile actor, BaseCreature foe)
        {
            return foe != null && !foe.Hidden && Ordinary(actor, foe);
        }

        internal static bool Ordinary(ResidentMobile actor, BaseCreature foe)
        {
            return WildTarget(actor, foe) && Unshared(actor, foe);
        }

        internal static bool EncounterTarget(BaseCreature foe)
        {
            // Magical Prison uses the same emote marker on many different creature types.
            return foe is BaseChampion || foe.Spawner is QuestTome || foe.EmoteHue == 505 ||
                foe is TitanHydros || foe is TitanLithos || foe is TitanPyros || foe is TitanStratos ||
                foe is Shadowlord || foe is Vordo || foe is RuneGuardian ||
                foe is SerpentOfOrder || foe is SerpentOfChaos;
        }

        internal static bool WildTarget(Mobile actor, BaseCreature foe)
        {
            if (foe == null || foe.Deleted || !foe.Alive || foe.Map != actor.Map || foe.Blessed ||
                foe.AccessLevel != AccessLevel.Player || !foe.CanBeDamaged() || foe.IsStabled || foe.IsDeadBondedPet ||
                foe.BardProvoked || foe.BardMaster != null || foe is BaseFamiliar || foe is BasePerson ||
                foe is BaseVendor || EncounterTarget(foe))
                return false;

            long generation;
            Capability kind = WorldActors.Resolve(foe, out generation);
            return (kind & (Protected | Capability.Perception)) == Capability.Perception;
        }

        internal static bool Retreat(ResidentMobile actor, ResidentRecord person, BaseCreature foe)
        {
            return !Fighter(actor, person) || actor.Hits * 100L <= actor.HitsMax * 35L ||
                Danger(actor, foe) >= 1.5;
        }

        // AggressiveAction can select a target and dispatch retaliation immediately,
        // before the next resident decision. Repeat the ownership test on each hit.
        internal static bool Respond(ResidentMobile actor, Mobile other)
        {
            BaseCreature foe = other as BaseCreature;
            ResidentRecord person = ResidentRegistry.ActiveProfile(actor);
            if (person == null || ResidentRegistry.Paused || World.Loading || World.Saving ||
                !actor.Alive || actor.NoAutoAttack || actor.Blessed || actor.Hidden || actor.Frozen || actor.Paralyzed ||
                foe == null || !ActorRoutine.Perceives(actor, foe, 16))
                return false;

            if (person.Controller != 0)
                return CompanionParty.OrderFor(actor) == foe;
            if (!Opponent(actor, foe) || Retreat(actor, person, foe))
                return false;

            if (actor.Hunt != null && actor.Hunt.Foe == foe)
                return actor.Hunt.Allows();
            foreach (AggressorInfo attack in actor.Aggressors)
                if (!attack.Expired && attack.Attacker == foe && attack.Defender == actor &&
                    (foe.Combatant == actor || DateTime.Now - attack.LastCombatTime <= TimeSpan.FromSeconds(15)))
                    return true;
            return false;
        }

        internal static Mobile Attacker(ResidentMobile actor)
        {
            Mobile latest = null;
            DateTime mostRecent = DateTime.MinValue;
            DateTime since = DateTime.Now.AddSeconds(-15);
            foreach (AggressorInfo entry in actor.Aggressors)
            {
                Mobile other = entry.Attacker;
                if (entry.Expired || entry.Defender != actor || other == null ||
                    (entry.LastCombatTime < since && other.Combatant != actor) ||
                    !ActorRoutine.Perceives(actor, other, 16))
                    continue;

                if (latest == null || entry.LastCombatTime > mostRecent ||
                    (entry.LastCombatTime == mostRecent && other.Serial < latest.Serial))
                {
                    latest = other;
                    mostRecent = entry.LastCombatTime;
                }
            }
            // Mobile.AggressiveAction refreshes the original pair on retaliation.
            // A hunt that yielded to a player can still leave its former target in
            // Aggressed. Recognize active pursuit for escape only. Respond still
            // requires an exclusive hunt or an actual Aggressors entry.
            foreach (AggressorInfo entry in actor.Aggressed)
            {
                Mobile other = entry.Defender;
                if (entry.Expired || entry.Attacker != actor || other == null || other.Combatant != actor ||
                    !ActorRoutine.Perceives(actor, other, 16))
                    continue;

                if (latest == null || entry.LastCombatTime > mostRecent ||
                    (entry.LastCombatTime == mostRecent && other.Serial < latest.Serial))
                {
                    latest = other;
                    mostRecent = entry.LastCombatTime;
                }
            }
            return latest;
        }

        private static readonly int[] Angles = { 0, 1, -1, 2, -2 };

        internal static bool Step(ResidentMobile actor, Mobile other, bool flee)
        {
            Direction ideal = flee ? other.GetDirectionTo(actor) : actor.GetDirectionTo(other);
            Point3D start = actor.Location;
            bool moved = Step(actor, other.Location, ideal, flee);
            if (moved && flee)
                RoadDanger.Escaped(actor, other as BaseCreature, start);
            return moved;
        }

        internal static bool Approach(ResidentMobile actor, Point3D destination)
        {
            return Step(actor, destination, actor.GetDirectionTo(destination), false);
        }

        private static bool Step(ResidentMobile actor, Point3D destination, Direction ideal, bool flee)
        {
            Map map = actor.Map;
            RoadGraph road = RoadGraph.For(map);
            if (road == null || actor.CantWalk || actor.Mount != null || actor.Spell != null ||
                actor.Target != null || actor.Holding != null || actor.Frozen || actor.Paralyzed ||
                !ActorRoutine.OwnsClock(actor) || !RoadGraph.PublicFloor(map, actor.Location))
                return false;

            Point3D from = actor.Location;
            int distance = RoadGraph.Distance(from, destination);
            foreach (int offset in Angles)
            {
                Direction heading = (Direction)(((int)ideal + offset) & 7);
                RoadGraph.Link step = road.Probe(actor, from, heading, null);
                if (step == null || step.Door != null || !StandingSpots.Available(map, step.End, actor, DateTime.UtcNow))
                    continue;
                int after = RoadGraph.Distance(step.End, destination);
                if (flee ? after <= distance : after >= distance)
                    continue;

                actor.Direction = heading;
                return actor.Move(heading) && actor.Map == map && actor.Location == step.End;
            }

            // The only closer square may belong to a friend. Go around on
            // the normal combat clock, without changing a solo hunt or a post.
            if (!flee && distance > 1 && distance <= 3 && actor.Combatant != null &&
                actor.Combatant.Location == destination && actor.Combatant == CompanionParty.OrderFor(actor))
                return CompanionFormation.Flank(actor, actor.Combatant);

            // A wall can require one sideways step before we can gain distance.
            // Preview the way out, but only take (and pay for) one legal move.
            if (flee)
            {
                DateTime now = DateTime.UtcNow;
                foreach (int offset in Angles)
                {
                    Direction heading = (Direction)(((int)ideal + offset) & 7);
                    RoadGraph.Link side = road.Probe(actor, from, heading, null);
                    if (side == null || side.Door != null || RoadGraph.Distance(side.End, destination) != distance ||
                        !StandingSpots.Available(map, side.End, actor, now))
                        continue;

                    for (int i = 0; i < 8; ++i)
                    {
                        RoadGraph.Link exit = road.Probe(actor, side.End, (Direction)i, null);
                        if (exit == null || exit.Door != null || RoadGraph.Distance(exit.End, destination) <= distance ||
                            !StandingSpots.Available(map, exit.End, actor, now))
                            continue;

                        actor.Direction = heading;
                        return actor.Move(heading) && actor.Map == map && actor.Location == side.End;
                    }
                }
            }
            return false;
        }

        // Only use supplies already carried. Do not open access to the trade,
        // bank or work paths while there is a threat or a turn in progress.
        internal static bool Supplied(ResidentMobile body, ResidentRecord person)
        {
            return person != null && !World.Loading && !World.Saving && !ResidentRegistry.Paused &&
                ResidentRegistry.ActiveProfile(body) == person && body.Alive && !body.Deleted &&
                !body.Hidden && !body.Blessed && !body.Frozen && !body.Paralyzed && !body.TargetLocked &&
                body.Holding == null && body.Backpack != null && !body.Backpack.Deleted &&
                body.Backpack.Parent == body && !ResidentEconomy.Busy && ActorRoutine.OwnsClock(body) &&
                !FieldWork.Busy(body) && !CraftWork.Busy(body) && !ResidentPortal.Waiting(body) &&
                (person.Controller == 0 ? Party.Get(body) == null : CompanionParty.Assigned(body)) &&
                WorldActors.Playable(body.Map);
        }

        private static bool Tend(ResidentMobile body, bool fleeing, ref DateTime next)
        {
            if (body.Hits * 100L >= body.HitsMax * 80L && !body.Poisoned && !BleedAttack.IsBleeding(body))
                return false;

            DateTime now = TurnBasedCombatBridge.GetTime(body);
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            if (now < next || !Supplied(body, person) || body.Spell != null || body.Target != null ||
                BandageContext.GetClockContext(body) != null)
                return false;

            bool aid = false;
            if (person.Job == "Mage" && body.Skills.Magery.Value >= 30 &&
                (body.Hits * 100L < body.HitsMax * 60L || body.Poisoned) &&
                (!fleeing || body.Hits * 100L <= body.HitsMax * 35L || body.Poisoned))
                aid = MageCare.Treat(body, person, true);
            if (!aid && (person.Job == "Adventurer" || body.Skills.Healing.Value >= 30))
                aid = RoadCare.Treat(body, person, true);

            if (aid)
                next = now.AddSeconds(4);
            return aid;
        }

        internal static string EvadePursuit(ResidentMobile body, ref DateTime nextCare)
        {
            Mobile other = Attacker(body);
            if (other == null || other.Combatant != body || !Supplied(body, ResidentRegistry.ActiveProfile(body)) ||
                (!body.NoAutoAttack && ExpeditionKit.Stocked(body) && body.CanBeHarmful(other, false)))
                return null;

            if (body.Combatant != null)
                body.Combatant = null;
            body.Warmode = false;
            if (Tend(body, true, ref nextCare))
                return "aid";
            return Step(body, other, true) ? "flee" : "shelter";
        }

        // Remember only the point seen before a paid step out of sight.
        // No enemy reference, save field, timer or out-of-turn movement.
        internal sealed class RetreatLine
        {
            public Map Facet;
            public Point3D Seen, Here;
            public string Incarnation;
            public long Epoch, Group;
            public int Round;

            internal static TurnParticipant Solo(ResidentMobile body, ResidentRecord profile)
            {
                TurnBasedCombatManager manager = TurnBasedCombatManager.Instance;
                if (manager == null || !manager.OwnsAIPulse(body) || profile == null ||
                    profile.Controller != 0 || body.Party != null || body.Hunt != null ||
                    body.Combatant != null || !Supplied(body, profile))
                    return null;

                TurnParticipant turn = manager.GetParticipant(body);
                return turn != null && turn.Pending == null && turn.ActionPoints > 0 ? turn : null;
            }

            internal bool Current(ResidentMobile body)
            {
                ResidentRecord owner = ResidentRegistry.ActiveProfile(body);
                TurnParticipant turn = Solo(body, owner);
                return turn != null && body.Map == Facet && body.Location == Here &&
                    owner.Incarnation == Incarnation && owner.IntentEpoch == Epoch &&
                    turn.Group.ID == Group && (turn.Group.Round == Round || turn.Group.Round == Round + 1);
            }
        }

        private static bool FleeStep(ResidentMobile body, Mobile other, ref RetreatLine line)
        {
            // React has already selected a perceived aggressor for flight.
            // Retain a direction only on departure from its 16-tile boundary.
            if (body.Hunt != null || body.Party != null || !(other is BaseCreature) ||
                !TurnBasedCombatBridge.IsParticipant(body) || other.Combatant != body ||
                RoadGraph.Distance(body.Location, other.Location) != 16)
                return Step(body, other, true);

            ResidentRecord owner = ResidentRegistry.ActiveProfile(body);
            TurnParticipant turn = RetreatLine.Solo(body, owner);
            if (turn == null || TurnBasedCombatManager.Instance.GetGroup(other) != turn.Group ||
                !WildTarget(body, (BaseCreature)other))
                return Step(body, other, true);

            RetreatLine plan = new RetreatLine { Facet = body.Map, Seen = other.Location,
                Incarnation = owner.Incarnation, Epoch = owner.IntentEpoch,
                Group = turn.Group.ID, Round = turn.Group.Round };
            if (!Step(body, other, true))
                return false;
            if (body.Map == plan.Facet && RoadGraph.Distance(body.Location, plan.Seen) == 17)
            {
                plan.Here = body.Location;
                line = plan;
            }
            return true;
        }

        private static string FollowRetreat(ResidentMobile body, ref RetreatLine line, ref DateTime nextCare,
            out bool continueTurn)
        {
            continueTurn = false;
            RetreatLine plan = line;
            line = null;
            if (plan == null || !plan.Current(body))
                return null;

            if (Tend(body, true, ref nextCare))
            {
                continueTurn = true;
                return "aid";
            }
            if (!Step(body, plan.Seen, Utility.GetDirection(plan.Seen, body.Location), true))
                return "shelter";

            plan.Here = body.Location;
            line = plan;
            continueTurn = true;
            return "flee";
        }

        internal static void TryLeave(ResidentMobile body, RetreatLine line)
        {
            TurnBasedCombatManager manager = TurnBasedCombatManager.Instance;
            if (!line.Current(body) || RoadGraph.Distance(line.Here, line.Seen) <= manager.Configuration.EscapeRange)
                return;

            // Only the native gate can assess all actual hostile edges and release the clock.
            string reason;
            manager.TryEscape(body, out reason);
        }

        internal static string React(ResidentMobile body, ref DateTime nextCare, ref DateTime nextCast,
            ref RetreatLine retreat, out bool continueTurn)
        {
            continueTurn = false;
            Mobile other = CompanionParty.OrderFor(body);
            if (other == null)
                other = body.Hunt == null ? Attacker(body) : body.Hunt.Foe;
            if (other == null)
                return FollowRetreat(body, ref retreat, ref nextCare, out continueTurn);

            retreat = null;
            ResidentTravel.Cancel(body);
            bool fleeing = body.NoAutoAttack || !ExpeditionKit.Stocked(body) || !body.CanBeHarmful(other, false);
            if (fleeing)
            {
                if (body.Combatant != null)
                    body.Combatant = null;
                body.Warmode = false;
            }
            if (Tend(body, fleeing, ref nextCare))
            {
                continueTurn = true;
                return "aid";
            }

            if (fleeing)
            {
                if (CompanionParty.FallBack(body, other, out continueTurn))
                    return continueTurn ? "party-follow" : "party-wait";
                continueTurn = FleeStep(body, other, ref retreat);
                return continueTurn ? "flee" : "shelter";
            }

            if (body.Combatant != other)
                body.Combatant = other;
            if (body.Combatant != other || !body.CanBeHarmful(other, false))
                return "yield";

            continueTurn = true;
            string cast = BattleMagic.Fight(body, other, ref nextCast);
            if (cast == "cast")
                return cast;

            // A stocked archer stops within six paces, then stands still
            // to shoot. Between spells a supplied caster can close to the
            // same line. Never drag an exhausted caster along behind it.
            if (other == CompanionParty.OrderFor(body))
            {
                bool archer = body.Weapon is BaseRanged;
                bool mage = !archer && body.Skills.Magery.Value >= 30 &&
                    body.Skills.Magery.Value > Martial(body) &&
                    BattleMagic.ReadyForHunt(body, ResidentRegistry.ActiveProfile(body));
                if (archer || mage)
                {
                    int reach = archer ? Math.Min(6, body.Weapon.MaxRange) : 6;
                    if (!body.InRange(other, reach) && !CompanionParty.Finishing(body))
                        return Step(body, other, false) ? "approach" : "hold";
                    body.Direction = body.GetDirectionTo(other);
                    return mage ? "focus" : "defend";
                }
            }

            if (cast != null)
                return cast;
            if (!body.InRange(other, body.Weapon.MaxRange))
                return Step(body, other, false) ? "approach" : "hold";
            body.Direction = body.GetDirectionTo(other);
            return "defend";
        }
    }
}
