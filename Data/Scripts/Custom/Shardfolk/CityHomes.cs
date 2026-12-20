using System;
using System.Collections.Generic;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class CityHomes
    {
        internal static bool PlayerOffice(Mobile mobile)
        {
            return mobile != null && mobile.Player && mobile is PlayerMobile &&
                !(mobile is ResidentMobile) && !mobile.Deleted;
        }

        private static bool Established(CityManagementStone city)
        {
            return city != null && !city.Deleted && city.PCRegion != null &&
                city.PCRegion.Registered && city.PCRegion.Stone == city && city.Map == city.PCRegion.Map &&
                city.Banned != null && city.Citizens != null && PlayerOffice(city.Mayor) &&
                PlayerGovernmentSystem.AllCityStones.Contains(city);
        }

        private static bool Opening(CityManagementStone city, ResidentMobile resident)
        {
            if (!Established(city) || city.Citizens.Count >= PlayerGovernmentSystem.MaxCitizensPerCity)
                return false;
            if (resident == null)
                return true;
            if (!ResidentRegistry.IsResident(resident) || resident.City != null ||
                city.Banned.Contains(resident) || PlayerGovernmentSystem.AreThereVendors(resident))
                return false;
            foreach (CityManagementStone other in PlayerGovernmentSystem.AllCityStones)
                if (other != null && !other.Deleted && (other.Mayor == resident || other.AssistMayor == resident ||
                    (other.Citizens != null && other.Citizens.Contains(resident))))
                    return false;
            return true;
        }

        internal static bool Allows(PlayerCityRegion region, ResidentMobile body)
        {
            CityManagementStone city = region.Stone;
            return Opening(city, body) && city.PCRegion == region && city.AllowHousing;
        }

        private static ResidentRecord Profile(ResidentMobile body)
        {
            return ResidentRegistry.ActiveProfile(body) ?? ResidentRegistry.HeldProfile(body);
        }

        internal static bool MayJoin(CityManagementStone city, Mobile mobile)
        {
            ResidentMobile body = mobile as ResidentMobile;
            if (body == null)
                return true;
            ResidentRecord person = Profile(body);
            return person != null && person.House != 0 && Opening(city, body) &&
                BuilderWork.Title(body, person) && person.MapIndex == city.Map.MapIndex &&
                PlayerGovernmentSystem.CheckIfHouseInCity(body, city.PCRegion);
        }

        private static void Join(CityManagementStone city, ResidentMobile body)
        {
            if (!MayJoin(city, body))
                return;
            city.DoJoin(city.Mayor, body);
        }

        // Run only after the normal deed target creates and verifies the title.
        internal static void Built(ResidentMobile body)
        {
            foreach (CityManagementStone city in PlayerGovernmentSystem.AllCityStones)
                if (city != null && city.Map == body.Map && Established(city) &&
                    PlayerGovernmentSystem.CheckIfHouseInCity(body, city.PCRegion))
                {
                    Join(city, body);
                    return;
                }
        }

        private static List<ResidentMobile> Owners(CityManagementStone city)
        {
            List<ResidentMobile> people = ResidentRegistry.DirectoryBodies();
            people.AddRange(ResidentRegistry.HeldBodies());
            people.RemoveAll(delegate(ResidentMobile body)
            {
                ResidentRecord person = Profile(body);
                return person == null || person.House == 0 || person.MapIndex != city.Map.MapIndex ||
                    !BuilderWork.Title(body, person);
            });
            return people;
        }

        // Compare ownership before and after a change of boundaries. An
        // ordinary visit, save, reload or repeated update cannot undo expulsion.
        internal static Dictionary<ResidentMobile, bool> Before(CityManagementStone city)
        {
            if (World.Loading || World.Saving || !ResidentRegistry.Healthy || ResidentRegistry.Count == 0 ||
                !WorldActors.Playable(city.Map))
                return null;
            Dictionary<ResidentMobile, bool> former = new Dictionary<ResidentMobile, bool>();
            if (city.PCRegion != null && city.PCRegion.Registered)
                foreach (ResidentMobile body in Owners(city))
                    if (PlayerGovernmentSystem.CheckIfHouseInCity(body, city.PCRegion))
                        former.Add(body, true);
            return former;
        }

        internal static void Founded(CityManagementStone city)
        {
            if (!World.Loading && !World.Saving && ResidentRegistry.Healthy && ResidentRegistry.Count != 0 &&
                Established(city))
                Changed(city, new Dictionary<ResidentMobile, bool>());
        }

        internal static void Changed(CityManagementStone city, Dictionary<ResidentMobile, bool> former)
        {
            if (former == null || !Established(city))
                return;
            List<ResidentMobile> owners = Owners(city);
            foreach (ResidentMobile body in owners)
                if (body.City == city && former.ContainsKey(body) &&
                    !PlayerGovernmentSystem.CheckIfHouseInCity(body, city.PCRegion))
                    Leave(body);
            foreach (ResidentMobile body in owners)
                if (body.City == null && !former.ContainsKey(body))
                    Join(city, body);
        }

        internal static void Leave(ResidentMobile body)
        {
            CityManagementStone city = body.City;
            if (city == null)
                return;
            if (city.Citizens != null)
                city.Citizens.Remove(body);
            body.City = null;
            body.CityTitle = null;
            body.ShowCityTitle = false;
        }
    }
}
