using System;
using Server;
using Server.Mobiles;
using Server.Multis;
using Server.Regions;

namespace Server.Items
{
    public class CityContractOfEmployment : Item
    {
        [Constructable]
        public CityContractOfEmployment()
            : base(0x14F0)
        {
            Weight = 1.0;
            Name = "A City Vendor Contract";
        }

        public CityContractOfEmployment(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            writer.Write((int)0); //version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            int version = reader.ReadInt();
        }

        // Match the property used by CheckIfVendorInTownhouse, even for owners of several homes.
        internal static bool CanCheckProperty(CityManagementStone city, BaseHouse house)
        {
            return city != null && !city.Deleted && city.PCRegion != null && city.PCRegion.Registered
                && house != null && !house.Deleted && house.Sign != null && !house.Sign.Deleted
                && house.Sign.Map == house.Map && house.Map != null && house.Map != Map.Internal;
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (!IsChildOf(from.Backpack))
            {
                from.SendLocalizedMessage(1042001); // That must be in your pack for you to use it.
            }
            else
            {
                PlayerMobile pm = (PlayerMobile)from;
                CityManagementStone stone = (CityManagementStone)pm.City;

                if (stone == null)
                    from.SendMessage("You must be a citizen of a city to use this!");
                else
                {
                    BaseHouse house = BaseHouse.FindHouseAt(from);
                    HouseRegion home = from.Region as HouseRegion;
                    CityMarketRegion market = from.Region as CityMarketRegion;
                    if (house != null || home != null)
                    {
                        if (house == null || home == null || home.House != house || house.Owner != from)
                        {
                            from.SendMessage("You may not place vendors in a house you do not own!");
                            return;
                        }

                        if (!CanCheckProperty(stone, house)
                            || !PlayerGovernmentSystem.CheckIfSpecificHouseInCity(house, stone.PCRegion))
                        {
                            from.SendMessage("This house is not a townhouse in your city. Keep this contract for a city vendor.");
                            return;
                        }
                    }
                    else if (!PlayerGovernmentSystem.IsAtCity(from) && (market == null || market.Stone != stone))
                    {
                        from.SendMessage("You may only do this in a city you are a member of!");
                        return;
                    }

                    CityPlayerVendor vendor = new CityPlayerVendor(from, stone);
                    stone.Vendors.Add(vendor);
                    vendor.TaxRate = stone.IncomeTax;
                    vendor.Direction = from.Direction & Direction.Mask;
                    vendor.MoveToWorld(from.Location, from.Map);
                    vendor.SayTo(from, 503246); // Ah! it feels good to be working again.
                    Delete();
                }
            }
        }
    }
}
