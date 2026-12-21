using System;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class HuntChoice
    {
        internal const int Radius = 24;

        // A viewer around either end of a potential engagement rules out an unseen round.
        // Include observers who cannot currently be seen by a resident.
        internal static bool Watched(DungeonRoad road)
        {
            return Watched(road, Radius);
        }

        internal static bool Watched(DungeonRoad road, int radius)
        {
            Map map = road.Inward.To;
            IPooledEnumerable nearby = map.GetClientsInRange(road.Inward.Exit, radius + Core.GlobalMaxUpdateRange);
            try
            {
                foreach (NetState state in nearby)
                    if (state.Mobile != null && !state.Mobile.Deleted && state.Mobile.Map == map)
                        return true;
            }
            finally
            {
                nearby.Free();
            }
            return false;
        }

        internal static bool Within(DungeonRoad road, Mobile actor)
        {
            return actor != null && !actor.Deleted && actor.InRange(road.Inward.Exit, Radius) &&
                road.Contains(actor.Map, actor.Location) && !SiteScan.Guarded(actor.Map, actor.Location);
        }

        internal static bool Wild(BaseCreature foe)
        {
            return DungeonRoad.Hostile(foe) && Ordinary(foe);
        }

        // A party can explicitly engage a defensive creature. Solo hunters
        // additionally require a hostile disposition before choosing a target.
        internal static bool Ordinary(BaseCreature foe)
        {
            if (foe.Team != 0 || foe.BardPacified || foe.BardTarget != null ||
                foe.IsBonded || foe.IsPrisoner || foe.IsParagon || foe.InitialInnocent || foe.NoKillAwards ||
                foe.IsAnimatedDead || foe.IsNecroFamiliar || foe.EmoteHue == 123 || foe.Guild != null ||
                foe.Party != null || (foe.Owners != null && foe.Owners.Count != 0) ||
                (foe.Backpack != null && foe.Backpack.FindItemByType(typeof(SummonItems)) != null))
                return false;

            InvasionSite site;
            return InvasionWave.Owner(foe, out site) == null;
        }

        internal static bool Exclusive(ResidentMobile hunter, BaseCreature foe)
        {
            if (!ResidentDefense.Unshared(hunter, foe))
                return false;
            foreach (DamageEntry damage in foe.DamageEntries)
                if (!damage.HasExpired && (damage.Damager != hunter ||
                    (damage.Responsible != null && damage.Responsible.Count != 0)))
                    return false;

            // A player's turn or pet order may precede the first damage and aggression records.
            IPooledEnumerable nearby = foe.GetMobilesInRange(Core.GlobalMaxUpdateRange);
            try
            {
                foreach (Mobile other in nearby)
                {
                    if (other == hunter || other == foe || !other.Alive || other.Deleted)
                        continue;
                    BaseCreature follower = other as BaseCreature;
                    if (other.Combatant == foe || (follower != null &&
                        (follower.ControlTarget == foe || follower.BardTarget == foe)))
                        return false;
                }
            }
            finally
            {
                nearby.Free();
            }
            return true;
        }

        internal static bool Lawful(ResidentMobile hunter, BaseCreature foe)
        {
            int standing = Notoriety.Compute(hunter, foe);
            return (standing == Notoriety.CanBeAttacked || standing == Notoriety.Criminal ||
                standing == Notoriety.Enemy || standing == Notoriety.Murderer) &&
                !hunter.IsHarmfulCriminal(foe);
        }

        internal static bool Eligible(ResidentMobile hunter, BaseCreature foe, DungeonRoad road)
        {
            return Within(road, foe) && Wild(foe) && ResidentDefense.Opponent(hunter, foe) &&
                ActorRoutine.Perceives(hunter, foe, 16) && Exclusive(hunter, foe) && Lawful(hunter, foe);
        }

        // Visibility dormancy is distinct from stealth. Only a scheduled hunt may
        // consider one of these opponents. A search never reveals any of them.
        private static bool Dormant(ResidentMobile hunter, BaseCreature foe, DungeonRoad road)
        {
            return foe.CantWalk && !foe.NoWalker && !foe.Frozen && !foe.Paralyzed &&
                foe.WhisperHue != 999 && foe.WhisperHue != 666 && foe.AllowedStealthSteps <= 0 &&
                Server.Misc.MyServerSettings.LineOfSight(foe, true) && !Server.Misc.IntelligentAction.IsHiding(foe) &&
                Within(road, foe) && Wild(foe) && ResidentDefense.Ordinary(hunter, foe) &&
                Exclusive(hunter, foe) && Lawful(hunter, foe) && Utility.InUpdateRange(hunter, foe) &&
                hunter.InLOS(foe) && foe.InLOS(hunter) && foe.CanSee(hunter) && foe.CanBeHarmful(hunter, false);
        }

        internal static BaseCreature Nearest(ResidentMobile hunter, DungeonRoad road, bool scouting = false)
        {
            BaseCreature best = null;
            int distance = Int32.MaxValue;
            IPooledEnumerable area = road.Inward.To.GetMobilesInRange(road.Inward.Exit, Radius);
            try
            {
                foreach (Mobile mobile in area)
                {
                    BaseCreature foe = mobile as BaseCreature;
                    if (foe == null || foe.AIObject == null || foe.Hits != foe.HitsMax || foe.Combatant != null ||
                        TurnBasedCombatBridge.IsParticipant(foe) || !hunter.InRange(foe, 16) || ResidentDefense.Danger(hunter, foe) >= 1.0)
                        continue;
                    int range = RoadGraph.Distance(hunter.Location, foe.Location);
                    if (range > distance || (range == distance && best != null && foe.Serial.Value >= best.Serial.Value))
                        continue;
                    if (foe.Hidden ? !scouting || !Dormant(hunter, foe, road) :
                        !Eligible(hunter, foe, road) || !hunter.CheckAttack(foe))
                        continue;
                    if (DungeonRoad.Source(foe) == null || !hunter.WorldPermits(foe))
                        continue;
                    distance = range;
                    best = foe;
                }
            }
            finally
            {
                area.Free();
            }
            return best;
        }
    }
}
