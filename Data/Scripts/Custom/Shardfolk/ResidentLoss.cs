using System;
using System.IO;
using System.Threading;
using Server.Engines.PartySystem;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentLoss
    {
        internal static void Validate(ResidentMobile body, ResidentRecord profile)
        {
            IssuedPiece.Validate(body, profile);
            if (profile.Shroud != 0 && !((Serial)profile.Shroud).IsItem ||
                profile.LastCorpse != 0 && !((Serial)profile.LastCorpse).IsItem ||
                profile.Deaths < 0 || profile.LostGold < 0 || profile.ForfeitedGold < 0 || profile.ReturnFees < 0 ||
                profile.DiedUtc < 0 || profile.ReturnUtc < profile.DiedUtc || profile.ReturnUtc > DateTime.MaxValue.Ticks ||
                (profile.DiedUtc == 0) != (profile.ReturnUtc == 0))
                throw new InvalidDataException("Invalid loss record.");
        }

        internal static int Purse(ResidentMobile body)
        {
            return body.Backpack == null ? 0 : body.Backpack.GetAmount(typeof(Gold));
        }

        internal static void Veto(ResidentMobile body, ResidentRecord profile, int before)
        {
            // Native sentencing can confiscate goods and move the living actor without a corpse.
            WorkLots.Reconcile(body, profile);
            profile.ForfeitedGold += Math.Max(0, before - Purse(body));
        }

        private static void Schedule(ResidentMobile body, ResidentRecord profile)
        {
            profile.DiedUtc = DateTime.UtcNow.Ticks;
            // Keep the historical field in the profile. New ghosts can seek aid immediately.
            profile.ReturnUtc = profile.DiedUtc;
        }

        internal static void Death(ResidentMobile body, ResidentRecord profile, Container remains)
        {
            ++profile.Deaths;
            ResidentStats.Add(ResidentEvent.Death);
            profile.LastCorpse = remains == null ? 0 : (int)remains.Serial;
            if (remains != null)
                profile.LostGold += remains.GetAmount(typeof(Gold));
            WorkLots.Reconcile(body, profile);
            Schedule(body, profile);
            body.MarkDeath(profile);
            body.Hidden = false;
            body.Warmode = true;
            DungeonRoad road = PassageIndex.Inside(body);
            RoadDanger.Record(profile, road == null ? body.Map : road.Inward.From,
                road == null ? DailyLife.LossSite(body) : road.Inward.Entrance, body.LastKiller,
                new DateTime(profile.DiedUtc, DateTimeKind.Utc));
            UnseenHunt.Cancel(body);
            body.DungeonEntry = null;
            body.HuntTrail = null;
            HuntingTrip.Lost(profile, profile.Controller == 0 && Party.Get(body) == null);
        }

        private static bool Wrap(ResidentMobile body, Item item)
        {
            return item != null && !item.Deleted && item.Parent == body && item.GetType() == typeof(Item) &&
                item.Layer == Layer.OuterTorso && item.ItemID == 0x204E && !item.Movable;
        }

        internal static bool Generated(ResidentMobile body, Item item)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            return profile != null && Wrap(body, item) && item.Serial == profile.Shroud;
        }

        internal static void Load(ResidentMobile body, ResidentRecord profile)
        {
            if (profile == null)
                return;
            if (body.Alive)
            {
                if (profile.DiedUtc != 0 || profile.Intent == "Ghost" || profile.Shroud != 0)
                    Returned(body, profile);
                return;
            }
            WorkLots.Reconcile(body, profile);
            if (profile.DiedUtc == 0)
            {
                // No serial was recorded for an old ghost. Preserve its possible shroud intact.
                if (profile.Shroud == 0 && body.Items.Count > 0 && Wrap(body, body.Items[0]))
                    body.Backpack.DropItem(body.Items[0]);
                Schedule(body, profile);
            }
        }

        internal static bool Eligible(ResidentMobile body, ResidentRecord profile)
        {
            return profile != null && !ResidentRegistry.Paused && !body.Alive && !World.Saving && !World.Loading &&
                Thread.CurrentThread == Core.Thread && WorldActors.Playable(body.Map) &&
                body.Backpack != null && body.Backpack.Parent == body && body.Backpack.Serial == profile.Gear[0] &&
                body.FindBankNoCreate() != null && body.FindBankNoCreate().Owner == body &&
                body.FindBankNoCreate().Parent == body && ResidentRegistry.ActiveProfile(body) == profile;
        }

        internal static void Returned(ResidentMobile body, ResidentRecord profile)
        {
            body.ReleaseMemorial();
            if (profile.Shroud != 0)
            {
                Item wrap = World.FindItem(profile.Shroud);
                if (Generated(body, wrap))
                    wrap.Delete();
            }
            if (body.GhostWalk != null)
            {
                ResidentPortal.Release(body);
                body.GhostWalk = null;
            }
            HuntingTrip.Rescued(body, profile);
            profile.Shroud = 0;
            profile.DiedUtc = profile.ReturnUtc = 0;
            WorkLots.Reconcile(body, profile);
            IssuedPiece.Restore(body, profile);
        }
    }
}
