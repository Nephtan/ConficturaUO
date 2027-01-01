using System;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Regions;
using Server.Custom.Confictura.Shardfolk;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentRescue
    {
        // The selected object establishes reach. Permission and costs still belong to the patient.
        internal static bool Offer(Mobile patient, Mobile helper, int range, Item marker = null)
        {
            if (!ResurrectionTarget.CanAid(patient, helper, range, marker))
                return false;

            ResidentMobile body = patient as ResidentMobile;
            if (body != null)
                return Aid(body, helper, range);

            CharacterClone copy = patient as CharacterClone;
            if (copy != null)
            {
                if (!copy.Fallen || copy.Memorial == null || !copy.RaiseAt(copy.Memorial))
                    return false;
                helper.SendMessage("The offline double has been restored.");
                return true;
            }

            if (!(patient is PlayerMobile) || !patient.Player || patient.NetState == null)
                return false;

            patient.SendGump(new ResurrectGump(patient, helper, range, marker as Corpse));
            return true;
        }

        internal static bool Aid(ResidentMobile body, Mobile helper, int range)
        {
            if (body != null && body.Memorial != null)
            {
                if (!body.RaiseAt(body.Memorial, helper, range))
                    return false;
                helper.SendMessage("The resident has been restored.");
                return true;
            }
            if (body == null || body.MemorialSerial != 0 || !ResidentLoss.Eligible(body, ResidentRegistry.ActiveProfile(body)) ||
                helper == null || helper == body || helper.Deleted || !helper.Alive ||
                helper.Map != body.Map || !helper.InRange(body, range) || !helper.InLOS(body) ||
                !body.Map.CanFit(body.Location, 16, false, false) || !helper.CanBeBeneficial(body, false, true))
                return false;

            body.Resurrect();
            if (!body.Alive)
                return false;
            Acquaintance.Help(body, helper, "revived", 1);
            return true;
        }

        // Staff and immediate movement effects have no offer to accept. A refusal
        // must not apply the space penalty or leave a resident unable to travel.
        internal static bool Immediate(ResidentMobile body, Mobile staff = null)
        {
            if (body == null || !ResidentLoss.Eligible(body, ResidentRegistry.ActiveProfile(body)))
                return false;

            if (staff != null)
                body.StaffResurrect(staff);
            else
                body.Resurrect();
            if (!body.Alive)
                return false;

            Server.Misc.Death.Penalty(body, false);
            body.PlaySound(0x214);
            body.FixedEffect(0x376A, 10, 16);
            return true;
        }

        internal static bool HasPotion(Mobile from, Item potion)
        {
            return potion != null && !potion.Deleted && potion.Movable && potion.Amount > 0 &&
                potion.Map == from.Map && from.InRange(potion.GetWorldLocation(), 1) &&
                (potion.IsChildOf(from.Backpack) || (potion.Parent == null && from.CanSee(potion) &&
                    from.InLOS(potion) && potion.IsAccessibleTo(from)));
        }
    }
}

// A player may aim at the ghost or its current remains. Never substitute another
// corpse owned by the same player, even if the newer corpse has been looted.
namespace Server
{
    internal static class ResurrectionTarget
    {
        internal static Item Site(object selected)
        {
            Corpse body = selected as Corpse;
            if (body != null && body.PlayerRemains)
                return body;
            return selected as DoubleTombstone;
        }

        internal static bool Subject(Mobile patient)
        {
            CharacterClone copy = patient as CharacterClone;
            return patient is PlayerMobile || (copy != null && copy.Fallen);
        }

        internal static DoubleTombstone Memorial(Mobile patient)
        {
            CharacterClone copy = patient as CharacterClone;
            ResidentMobile resident = patient as ResidentMobile;
            return resident != null ? resident.Memorial : copy == null ? null : copy.Memorial;
        }

        internal static bool Here(Mobile patient)
        {
            return patient != null && !patient.Deleted && !patient.Alive && patient.Map != null &&
                patient.Map != Map.Internal && patient.Map.CanFit(patient.Location, 16, false, false);
        }

        internal static bool Owns(Mobile patient, Corpse corpse)
        {
            return patient is PlayerMobile && patient.Player && !patient.Deleted && !patient.Alive &&
                corpse != null && !corpse.Deleted && corpse.Parent == null && !corpse.Movable &&
                corpse.Map != null && corpse.Map != Map.Internal && corpse.Owner == patient &&
                corpse == patient.Corpse && corpse.AwaitingClaim;
        }

        private static bool Confined(Region region)
        {
            return region.IsPartOf(typeof(Jail)) || region.IsPartOf(typeof(PrisonArea));
        }

        internal static bool CanReturn(Mobile patient, Item site)
        {
            if (site == null || patient == null || patient.Deleted || patient.Alive ||
                patient.Map == null || patient.Map == Map.Internal)
                return false;

            DoubleTombstone marker = site as DoubleTombstone;
            if (marker != null)
            {
                if (!DoubleTombstone.Fits(patient, marker))
                    return false;
            }
            else if (!Owns(patient, site as Corpse) || !site.Map.CanFit(site.Location, 16, false, false))
                return false;

            Region to = Region.Find(site.Location, site.Map);
            if (to != patient.Region && (Confined(patient.Region) || Confined(to)))
                return false;

            BaseHouse house = BaseHouse.FindHouseAt(site.Location, site.Map, 16);
            if (house != null && (house.IsBanned(patient) || (!house.Public && !house.HasAccess(patient))))
                return false;
            return patient.Region.OnResurrect(patient) && (to == patient.Region || to.OnResurrect(patient));
        }


        // Move only a ghost that has just accepted this exact destination. A region
        // may refuse the return. Never leave a patient moved on a refused attempt.
        internal static bool Return(Mobile patient, Item site, Action revive)
        {
            if (patient == null || patient.Deleted || patient.Alive || revive == null)
                return false;
            if (site == null)
            {
                if (!Here(patient))
                    return false;
                revive();
                return !patient.Deleted && patient.Alive;
            }

            if (!CanReturn(patient, site))
                return false;
            Map map = site.Map;
            Point3D destination = site.Location;
            Map previous = patient.Map;
            Point3D origin = patient.Location;
            bool move = map != previous || destination != origin;
            if (move)
            {
                for (Region r = Region.Find(destination, map); r != null && r != patient.Region; r = r.Parent)
                    if (!r.OnMoveInto(patient, patient.Direction, destination, origin))
                        return false;
                if (patient.Map != previous || patient.Location != origin || site.Map != map ||
                    site.Location != destination || !CanReturn(patient, site))
                    return false;
            }

            try
            {
                if (move)
                    patient.MoveToWorld(destination, map);
                if (patient.Map != map || patient.Location != destination || site.Map != map ||
                    site.Location != destination || !CanReturn(patient, site))
                    return false;
                revive();
                return patient.Alive && !patient.Deleted;
            }
            finally
            {
                if (move && !patient.Deleted && !patient.Alive && patient.Map == map &&
                    patient.Location == destination)
                    patient.MoveToWorld(origin, previous);
            }
        }

        internal static bool Fits(Mobile patient, Item selected)
        {
            if (selected != null)
                return CanReturn(patient, selected);
            DoubleTombstone stone = Memorial(patient);
            if (stone != null)
                return CanReturn(patient, stone);
            ResidentMobile resident = patient as ResidentMobile;
            if ((resident != null && resident.MemorialSerial != 0) || patient is CharacterClone)
                return false;
            if (Here(patient) || CanReturn(patient, patient.Corpse))
                return true;
            // Bonded pets use the same cursors and have their own resurrection rules.
            return patient.IsDeadBondedPet && patient.Map != null &&
                patient.Map.CanFit(patient.Location, 16, false, false);
        }

        internal static bool InRange(Mobile helper, Mobile patient, int range, Item site)
        {
            return site == null ? helper.Map == patient.Map && helper.InRange(patient, range) :
                helper.Map == site.Map && helper.InRange(site, range);
        }

        internal static bool CanAid(Mobile patient, Mobile helper, int range, Item site)
        {
            if (helper == null || helper == patient || helper.Deleted || !helper.Alive ||
                !Subject(patient) || patient.Alive || patient.Deleted || !InRange(helper, patient, range, site) ||
                (helper.Player && helper.NetState == null) || (patient.Player && patient.NetState == null) ||
                !helper.CanBeBeneficial(patient, false, true))
                return false;

            if (site != null)
                return Patient(helper, range, site) == patient && CanReturn(patient, site);

            if (helper is EtherealWarrior)
                return !patient.Frozen && !patient.Criminal && patient.Kills < 5 && patient.Karma > 0 &&
                    helper.InLOS(patient) && Fits(patient, null);

            return helper.CanSee(patient) && helper.InLOS(patient) && Fits(patient, null);
        }

        internal static Mobile Patient(Mobile helper, int range, Item site)
        {
            DoubleTombstone stone = site as DoubleTombstone;
            if (stone != null)
                return stone.Patient(helper, range);

            Corpse corpse = site as Corpse;
            if (corpse == null || !Owns(corpse.Owner, corpse))
                return null;

            Mobile patient = corpse.Owner;
            if (helper == null || helper == patient || helper.Deleted || !helper.Alive ||
                helper.NetState == null || patient.NetState == null || !InRange(helper, patient, range, corpse) ||
                !helper.CanSee(corpse) || !helper.InLOS(corpse) || !helper.CanBeBeneficial(patient, false, true))
                return null;
            return patient;
        }

        internal static Mobile Aim(Mobile helper, int range, Item site)
        {
            Mobile patient = Patient(helper, range, site);
            if (patient != null && CanReturn(patient, site))
                return patient;

            TurnBasedCombatBridge.InvalidateTargetIntent(helper, site);
            helper.SendMessage("You cannot revive them here.");
            return null;
        }
    }
}
