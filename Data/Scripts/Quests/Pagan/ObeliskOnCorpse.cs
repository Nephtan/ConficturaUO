using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Custom.Confictura.Shardfolk;
using System;
using System.Collections;
using Server;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class ObeliskOnCorpse : Item
    {
        [Constructable]
        public ObeliskOnCorpse()
            : base(0x185F)
        {
            Weight = 1.0;
            Name = "obelisk tip";
        }

        public override bool OnDragLift(Mobile from)
        {
            OnDoubleClick(from);
            return false;
        }

        public override void OnDoubleClick(Mobile from)
        {
            ResidentMobile companion = from as ResidentMobile;
            if (from == null || from.Deleted || Deleted ||
                (companion != null && !CompanionParty.DirectedCollection(companion, this)))
                return;

            if (from is PlayerMobile)
            {
                PlayerMobile pm = (PlayerMobile)from;

                bool HasObelisk = false;

                if (pm.SkillEther != 0 || pm.StatCap > 250) // THEY ARE ALREADY A TITAN
                {
                    HasObelisk = true;
                    from.SendMessage("Being a Titan of Ether, you have no use for that.");
                }
                else
                {
                    ArrayList targets = new ArrayList();
                    foreach (Item item in World.Items.Values)
                    {
                        if (item is ObeliskTip && !CloneThings.IsReplica(item))
                        {
                            if (((ObeliskTip)item).ObeliskOwner == from)
                            {
                                // Never recall a companion's existing property from elsewhere.
                                if (companion != null)
                                    return;
                                targets.Add(item);
                                HasObelisk = true;
                            }
                        }
                    }
                    for (int i = 0; i < targets.Count; ++i)
                    {
                        Item item = (Item)targets[i];

                        if (item is ObeliskTip)
                        {
                            from.AddToBackpack(item);
                            from.SendMessage("Your Obelisk Tip is already in your pack.");
                        }
                    }
                }

                if (!HasObelisk)
                {
                    if (!SetupObelisk(from))
                        return;
                    from.SendMessage("You take possession of the blackrock Obelisk Tip!");
                    from.SendSound(0x3D);
                    LoggingFunctions.LogGeneric(from, "has found the Obelisk Tip.");
                    this.Delete();
                }
            }
        }

        private bool SetupObelisk(Mobile from)
        {
            ObeliskTip tip = new ObeliskTip();

            tip.ObeliskOwner = from;

            tip.HasAir = 0;
            tip.WonAir = 0;
            tip.HasFire = 0;
            tip.WonFire = 0;
            tip.HasEarth = 0;
            tip.WonEarth = 0;
            tip.HasWater = 0;
            tip.WonWater = 0;

            ResidentMobile companion = from as ResidentMobile;
            if (companion == null)
            {
                from.AddToBackpack(tip);
                return true;
            }
            if (ResidentEconomy.CanCarry(companion, tip) && companion.Backpack.TryDropItem(companion, tip, false))
                return true;
            tip.Delete();
            return false;
        }

        public ObeliskOnCorpse(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }
    }
}
