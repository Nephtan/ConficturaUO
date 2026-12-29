/*************************************************************
 * File: EtherealMountClone.cs
 * Description: Copy of an ethereal mount ridden by an offline player.
 *************************************************************/
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    /// <summary>
    /// Duplicates an <see cref="EtherealMount"/> so the clone inherits the
    /// owner's mount visuals without granting permanent access to players.
    /// </summary>
    public class EtherealMountClone : EtherealMount
    {
        public override int FollowerSlots
        {
            get { return 0; }
        }

        public EtherealMountClone(EtherealMount original)
            : base(original.RegularID, original.MountedID)
        {
            // Only appearance belongs to the representation. Ownership and equipment stay with the rider.
            Hue = original.Hue;
            Direction = original.Direction;
            Name = original.Name;
        }

        public EtherealMountClone(Serial serial)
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
