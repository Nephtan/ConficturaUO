using System;
using System.Collections;
using Server;
using Server.Commands;
using Server.ContextMenus;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Prompts;
using Server.Regions;
using Server.Targeting;
using Server.Targets;

namespace Server.Mobiles
{
    public class CityVendorBackpack : VendorBackpack
    {
        public CityVendorBackpack()
            : base()
        {
            Layer = Layer.Backpack;
            Weight = 1.0;
        }

        public override bool CheckHold(
            Mobile m,
            Item item,
            bool message,
            bool checkItems,
            int plusItems,
            int plusWeight
        )
        {
            return true;
        }

        public CityVendorBackpack(Serial serial)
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

    public class CityPlayerVendor : PlayerVendor
    {
        private Mobile m_Owner;
        private CityManagementStone m_stone;
        private int m_IncomeTax;
        private int m_TaxRate;
        private DateTime m_Die;
        private CityManagementStone m_original;

        public static void Initialize()
        {
            CommandSystem.Register(
                "MoveVendor",
                AccessLevel.Player,
                new CommandEventHandler(MoveVendor_OnCommand)
            );
            CommandSystem.Register(
                "MoveBox",
                AccessLevel.Player,
                new CommandEventHandler(MoveVendor_OnCommand)
            );
        }

        [Usage("MoveVendor or MoveBox")]
        [Description("Moves a City Vendor or resource box")]
        private static void MoveVendor_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;
            PlayerMobile pm = from as PlayerMobile;
            if (pm == null || pm.City == null || pm.City.Mayor != from)
                from.SendMessage("You may only do this if you are the mayor of a city");
            else if (!MayDirect(from, pm.City))
                from.SendMessage("You may only do this if you are the mayor of this town!");
            else
            {
                from.SendMessage("Select the item you wish to move.");
                from.Target = new VendorMoveTarget(pm.City);
            }
        }

        // Elections, boundaries and membership can change between the two target selections.
        internal static bool MayDirect(Mobile from, CityManagementStone city)
        {
            PlayerMobile pm = from as PlayerMobile;
            if (pm == null || pm.Deleted || !pm.Alive || city == null || city.Deleted || pm.City != city
                || city.Mayor != pm || pm.Map == null || pm.Map == Map.Internal || pm.Region == null)
                return false;

            CityMarketRegion market = pm.Region as CityMarketRegion;
            return pm.Region == city.PCRegion || (market != null && market.Stone == city);
        }

        internal static bool MayMove(Mobile from, CityManagementStone city, object selected)
        {
            if (!MayDirect(from, city))
                return false;

            CityResourceBox box = selected as CityResourceBox;
            if (box != null)
                return !box.Deleted && box.Parent == null && box.Map == from.Map && box.Stone == city
                    && city.PCRegion != null && Region.Find(box.Location, box.Map) == city.PCRegion;

            CityPlayerVendor vendor = selected as CityPlayerVendor;
            return vendor != null && !vendor.Deleted && vendor.Map == from.Map && vendor.City == city
                && (PlayerGovernmentSystem.IsAtCity(from, vendor) || CityRentedVendor.IsLegitmateVendor(from, vendor));
        }

        private class VendorMoveTarget : Target
        {
            private readonly CityManagementStone m_City;

            public VendorMoveTarget(CityManagementStone city)
                : base(-1, false, TargetFlags.None)
            {
                m_City = city;
            }

            protected override void OnTarget(Mobile from, object o)
            {
                if (!MayDirect(from, m_City))
                    from.SendMessage("Only the current mayor in this town may move its vendors or boxes.");
                else if (MayMove(from, m_City, o))
                    from.Target = new MoveVendorTarget(o, m_City);
                else if (o is CityPlayerVendor && ((CityPlayerVendor)o).City == null)
                    from.SendMessage("You may not move a vendor that is scheduled for termination!");
                else if (o is CityPlayerVendor)
                    from.SendMessage("You may only move vendors that are in the public town areas.");
                else if (o is CityResourceBox)
                    from.SendMessage("You may only move boxes that are in the public town areas.");
                else
                    from.SendMessage("You may only use this to move City Vendors or Town Resource Boxes!");
            }
        }

        public CityPlayerVendor(Mobile owner, CityManagementStone stone)
            : base(owner, null)
        {
            Owner = owner;
            m_stone = stone;
            m_original = stone;
        }

        public CityPlayerVendor(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            writer.Write((int)1); // version

            writer.Write((Item)m_original);
            writer.WriteDeltaTime(m_Die);
            writer.Write((Item)m_stone);
            writer.Write((int)m_IncomeTax);
            writer.Write((int)m_TaxRate);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            int version = reader.ReadInt();

            switch (version)
            {
                case 1:
                {
                    m_original = (CityManagementStone)reader.ReadItem();
                    goto case 0;
                }

                case 0:
                {
                    m_Die = reader.ReadDeltaTime();
                    m_stone = (CityManagementStone)reader.ReadItem();
                    m_IncomeTax = reader.ReadInt();
                    m_TaxRate = reader.ReadInt();

                    if (m_stone == null)
                    {
                        Timer t = new CityVendorDismiss(this, m_Die);
                        t.Start();
                    }

                    break;
                }
            }

            if (m_original == null)
                m_original = m_stone;
        }

        public override void InitOutfit()
        {
            Item item = new FancyShirt(Utility.RandomNeutralHue());
            item.Layer = Layer.InnerTorso;
            AddItem(item);
            AddItem(new LongPants(Utility.RandomNeutralHue()));
            AddItem(new BodySash(Utility.RandomNeutralHue()));
            AddItem(new Boots(Utility.RandomNeutralHue()));
            AddItem(new Cloak(Utility.RandomNeutralHue()));

            Utility.AssignRandomHair(this);

            Container pack = new CityVendorBackpack();
            pack.Movable = false;
            AddItem(pack);
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int IncomeTax
        {
            get { return m_IncomeTax; }
            set { m_IncomeTax = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int TaxRate
        {
            get { return m_TaxRate; }
            set { m_TaxRate = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public CityManagementStone City
        {
            get { return m_stone; }
            set { m_stone = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public DateTime Die
        {
            get { return m_Die; }
            set { m_Die = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public CityManagementStone OriginalStone
        {
            get { return m_original; }
            set { m_original = value; }
        }

        public override int ChargePerDay
        {
            get // Line 245
            { return 0; }
        }

        public override int ChargePerRealWorldDay
        {
            get // Line 253
            { return 0; }
        }

        public override bool IsOwner(Mobile m)
        {
            if (m.AccessLevel >= AccessLevel.GameMaster)
                return true;
            else
            {
                return m == Owner;
            }
        }

        public bool IsVendorInTown()
        {
            Region cityreg = Region.Find(this.Location, this.Map);

            if (cityreg != null && City != null)
            {
                if (cityreg == City.PCRegion)
                    return true;
            }

            return false;
        }

        public void Dismiss(Mobile from)
        {
            if (Deleted || from == null || from.Deleted)
                return;

            Container pack = this.Backpack;

            if (pack != null && pack.Items.Count > 0)
            {
                SayTo(from, 1038325); // You cannot dismiss me while I am holding your goods.
                return;
            }

            if (HoldGold > 0)
            {
                GiveGold(from, HoldGold);

                if (HoldGold > 0)
                    return;
            }

            bool depositing = IncomeTax > 0 && m_original != null && !m_original.Deleted;
            Destroy(true);
            if (depositing && Deleted && IncomeTax == 0)
                from.SendMessage("I have deposited your income tax into the town treasury.");
        }

        public void Dismiss()
        {
            if (!Deleted)
                Destroy(true);
        }

        public override void OnAfterDelete()
        {
            // Direct dismissal, rental expiry and deletion all release the same city entry.
            CityManagementStone stone = m_original ?? m_stone;
            if (stone != null && !stone.Deleted && stone.Vendors != null && stone.Vendors.Contains(this))
            {
                if (IncomeTax > 0)
                {
                    stone.CityTreasury += IncomeTax;
                    IncomeTax = 0;
                }

                stone.Vendors.Remove(this);
            }

            base.OnAfterDelete();
        }

        public override void OnSpeech(SpeechEventArgs e)
        {
            Mobile from = e.Mobile;

            if (e.Handled || !from.Alive || from.GetDistanceToSqrt(this) > 3)
                return;

            if (e.HasKeyword(0x40) || (e.HasKeyword(0x175) && WasNamed(e.Speech))) // vendor dismiss, *dismiss
            {
                if (IsOwner(from))
                {
                    this.Dismiss(from);

                    e.Handled = true;
                }
            }
            else
                base.OnSpeech(e);
        }
    }
}
