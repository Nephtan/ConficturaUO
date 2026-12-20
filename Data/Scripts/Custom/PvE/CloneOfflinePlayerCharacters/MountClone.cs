/*************************************************************
 * File: MountClone.cs
 * Description: Runtime clone of a mount ridden by an offline player.
 *************************************************************/
using Server.Mobiles;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    /// <summary>
    /// Copy of a <see cref="BaseMount"/> that keeps the clone's equipment
    /// layout consistent with the original player.
    /// </summary>
    public class MountClone : BaseMount
    {
        public MountClone(BaseMount original)
            : base(
                original.Name,
                original.BodyValue,
                original.ItemID,
                original.AI,
                original.FightMode,
                original.RangePerception,
                original.RangeFight,
                original.ActiveSpeed,
                original.PassiveSpeed
            )
        {
            // Only appearance belongs to the representation. Ownership and equipment stay with the rider.
            Hue = original.Hue;
            Direction = original.Direction;
            Female = original.Female;
            Tamable = false;
        }

        // Old copies inherited the rider's real horse ownership. Detach only the duplicate
        // after all mobile links and follower lists are loaded.
        internal void RestoreAppearance(CharacterClone clone)
        {
            PlayerMobile player = clone.Original as PlayerMobile;
            if (player == null || !player.Player || player.Deleted || player.AccessLevel != AccessLevel.Player
                || clone.Mount != this || Rider != clone || Deleted || IsStabled || Summoned || SummonMaster != null
                || !Controlled || ControlMaster != player || !player.AllFollowers.Contains(this)
                || player.Stabled.Contains(this) || player.AutoStabled.Contains(this))
                return;

            BaseMount real = player.Mount as BaseMount;
            if (real == null || real == this || real is MountClone || real.Deleted || real.Rider != player
                || !real.Controlled || real.ControlMaster != player)
                return;

            SetControlMaster(null);
            Tamable = false;
            IsBonded = false;
            BondingBegin = System.DateTime.MinValue;
            OwnerAbandonTime = System.DateTime.MinValue;
            if (Friends != null)
                Friends.Clear();
            if (Owners != null)
                Owners.Clear();
            StopDeleteTimer();
        }

        public MountClone(Serial serial)
            : base(serial)
        {
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write(0);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            reader.ReadInt();
        }
    }
}