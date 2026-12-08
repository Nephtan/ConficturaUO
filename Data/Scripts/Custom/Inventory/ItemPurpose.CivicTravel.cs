using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterCivicTravel()
        {
            RegisterFamily("Use the board's menu to request work from the townsfolk. Read your active bounty or retrieval task with [quests. Return to an adventurers' board to report completion.", typeof(StandardQuestBoard));
            RegisterFamily("Use the board's menu to request work at sea. Check [quests for your pirate, sea creature or retrieval assignment. Return to a sailors' board to report completion.", typeof(FishingQuestBoard));
            RegisterFamily("Double-click to claim your personal quest journal. If you already have one, it returns to your backpack. Claiming consumes the book you found.", typeof(QuestTake));
            RegisterFamily("Double-click the passage from within two paces. Its response depends on your quest progress and whether the passage is open.", typeof(QuestTeleporter));
            RegisterFamily("Walk over the passage to travel. Some passages require a discovery recorded by your character before you can cross.", typeof(QuestTransporter));
            RegisterFamily("Walk into the portal to travel to its landing. The matching return portal leads back to the entrance.", typeof(StrangePortal));
            RegisterFamily("Walk into the return portal to travel back to its entrance.", typeof(Strange_Portal));
            RegisterFamily("Use the stain in your pack and choose a boat deed or docked ship in your pack to restore its standard color. The stain can be used again.", typeof(BoatStain));
            RegisterFamily("The owner can double-click the tiller or carpet lamp while aboard to open its controls. From shore this starts dry docking when eligible. Ordinary ships need a nearby dock. Drop a map with course pins onto the tiller while aboard to set the navigation chart.", typeof(TillerMan));
            RegisterFamily("Open the hold while aboard a stationary vessel to store or retrieve cargo. The size of the vessel determines the hold's weight limit.", typeof(Hold));
            RegisterFamily("Double-click the plank from aboard to open or close it. From shore, open an unlocked plank, then double-click the open plank to board.", typeof(Plank));
            RegisterFamily("Double-click the hatch from an adjacent tile to go below deck. You cannot go below during nearby combat. The deck door is your way back.", typeof(BoatDoor));
            RegisterFamily("Double-click the door from an adjacent tile to return to the vessel you entered. If it can no longer be reached, you are taken to safety.", typeof(DeckDoor));
            RegisterFamily("Stand near this stone and say bank to open your bank box, or balance to hear how much gold it contains.", typeof(CityBankStone));
            RegisterFamily("Use the stone's context menu to stable an eligible pet or claim a stabled pet. Stabling uses your normal slots and the applicable stable charges.", typeof(CityStableStone));
            RegisterFamily("Double-click from within two paces. The mayor can manage the city here, and citizens can open their citizen menu.", typeof(CityManagementStone));
            RegisterFamily("Citizens and the mayor can double-click this stone from within two paces to review the city election and voting choices.", typeof(CityVotingStone));
            RegisterFamily("Ghosts can seek resurrection here. Living citizens can ask the stone to retrieve their corpse. The city may charge for either service.", typeof(CityResurrectionStone));
            RegisterFamily("A city citizen can use this contract from their pack to place a vendor at an eligible site. Inside a house you must own it. Successful placement uses the contract.", typeof(CityContractOfEmployment));
            RegisterFamily("Use this token from your backpack in the city market where the spot was purchased. Its marketkeeper must be available. Redemption places the rented vendor and consumes the token.", typeof(CityMallToken));
        }

        internal static bool CanExamineCivicTravelInWorld(Mobile from, Item item)
        {
            if (item.GetType() == typeof(HueStone) || item.GetType() == typeof(ForgetfulGem) || item.GetType() == typeof(LegendsBook))
                return !item.Movable;

            if (item is QuestTake || item is StandardQuestBoard || item is FishingQuestBoard || item is CityBankStone)
                return true;
            if (item is CityStableStone)
                return from.Alive;

            CityVotingStone vote = item as CityVotingStone;
            CityManagementStone city = vote == null ? item as CityManagementStone : vote.Stone;
            if (city != null && !city.Deleted)
                return city.Mayor == from || (city.Citizens != null && city.Citizens.Contains(from)) ||
                    from.AccessLevel >= AccessLevel.GameMaster;

            CityResurrectionStone shrine = item as CityResurrectionStone;
            if (shrine != null)
            {
                CivicSign sign = shrine.Sign;
                return sign != null && !sign.Deleted && sign.Stone != null && !sign.Stone.Deleted &&
                    (!from.Alive || (from is PlayerMobile && ((PlayerMobile)from).City == sign.Stone));
            }

            if (item is TillerMan || item is BoatDoor || item is Hold || item is Plank)
            {
                BaseBoat boat = BaseBoat.FindBoatAt(item.Location, item.Map);
                if (boat == null || boat.Deleted)
                    return false;
                if (item == boat.TillerMan)
                    return boat.Owner == from || from.AccessLevel >= AccessLevel.Administrator ||
                        (boat.Contains(from) && boat.CanCommand(from));
                if (item == boat.BoatDoor)
                    return from.InRange(item.Location, 1) && (!from.Alive || from.Combatant == null ||
                        !from.InRange(from.Combatant.Location, 20) || !from.Combatant.InLOS(from));
                if (item == boat.Hold)
                    return boat.Contains(from) && !boat.IsMoving;
                Plank plank = item as Plank;
                return plank != null && (plank == boat.PPlank || plank == boat.SPlank) &&
                    (boat.Contains(from) || !plank.Locked || from.AccessLevel >= AccessLevel.GameMaster);
            }
            if (item is DeckDoor)
                return from.InRange(item.Location, 1) && Worlds.GetRegionName(item.Map, item.Location) == "the Ship's Lower Deck";

            QuestTeleporter passage = item as QuestTeleporter;
            if (passage != null)
                return passage.MapDest != null && passage.MapDest != Map.Internal && passage.PointDest != Point3D.Zero;
            QuestTransporter step = item as QuestTransporter;
            if (step != null)
                return step.Active && (step.PointDest != Point3D.Zero || (step.MapDest != null && step.MapDest != Map.Internal && step.MapDest != item.Map));
            StrangePortal entrance = item as StrangePortal;
            if (entrance != null)
                return entrance.GateLocation >= 0 && entrance.GateLocation <= 64;
            Strange_Portal exit = item as Strange_Portal;
            return exit != null && exit.CanUseReturn;
        }
    }
}
