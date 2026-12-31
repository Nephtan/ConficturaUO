using Server.Gumps;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentRescue
    {
        // Called at the existing offer point, after the source action's checks. Ordinary
        // characters still choose through their own gump, even if they are disconnected.
        internal static bool Offer(Mobile patient, Mobile helper, int range, DoubleTombstone marker = null)
        {
            if (marker != null)
                return marker.Patient(helper, range) == patient && marker.Rescue(helper, range);
            if (patient is CharacterClone && ((CharacterClone)patient).Fallen)
                return false;

            ResidentMobile body = patient as ResidentMobile;
            if (body == null)
            {
                patient.CloseGump(typeof(ResurrectGump));
                patient.SendGump(new ResurrectGump(patient, helper));
                return true;
            }

            return Aid(body, helper, range);
        }

        internal static bool Aid(ResidentMobile body, Mobile helper, int range)
        {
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
