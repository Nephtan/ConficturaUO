using System;
using System.Collections.Generic;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static readonly Type[] SeedlingTypes =
        {
            typeof(Server.Items.Crops.AsparagusSeedling),
            typeof(Server.Items.Crops.BeetSeedling),
            typeof(Server.Items.Crops.BitterHopsSeedling),
            typeof(Server.Items.Crops.BroccoliSeedling),
            typeof(Server.Items.Crops.CabbageSeedling),
            typeof(Server.Items.Crops.CarrotSeedling),
            typeof(Server.Items.Crops.CauliflowerSeedling),
            typeof(Server.Items.Crops.CelerySeedling),
            typeof(Server.Items.Crops.ChiliPepperSeedling),
            typeof(Server.Items.Crops.CoffeeSeedling),
            typeof(Server.Items.Crops.CornSeedling),
            typeof(Server.Items.Crops.CottonSeedling),
            typeof(Server.Items.Crops.EggplantSeedling),
            typeof(Server.Items.Crops.ElvenHopsSeedling),
            typeof(Server.Items.Crops.FieldCornSeedling),
            typeof(Server.Items.Crops.FlaxSeedling),
            typeof(Server.Items.Crops.GarlicSeedling),
            typeof(Server.Items.Crops.GingerSeedling),
            typeof(Server.Items.Crops.GinsengSeedling),
            typeof(Server.Items.Crops.GreenBeanSeedling),
            typeof(Server.Items.Crops.GreenPepperSeedling),
            typeof(Server.Items.Crops.HaySeedling),
            typeof(Server.Items.Crops.KiwiSeedling),
            typeof(Server.Items.Crops.LettuceSeedling),
            typeof(Server.Items.Crops.MandrakeSeedling),
            typeof(Server.Items.Crops.NightshadeSeedling),
            typeof(Server.Items.Crops.OatsSeedling),
            typeof(Server.Items.Crops.OnionSeedling),
            typeof(Server.Items.Crops.OrangePepperSeedling),
            typeof(Server.Items.Crops.PeanutSeedling),
            typeof(Server.Items.Crops.PeasSeedling),
            typeof(Server.Items.Crops.PotatoSeedling),
            typeof(Server.Items.Crops.RadishSeedling),
            typeof(Server.Items.Crops.RedPepperSeedling),
            typeof(Server.Items.Crops.RiceSeedling),
            typeof(Server.Items.Crops.SnowHopsSeedling),
            typeof(Server.Items.Crops.SnowPeasSeedling),
            typeof(Server.Items.Crops.SoySeedling),
            typeof(Server.Items.Crops.SpinachSeedling),
            typeof(Server.Items.Crops.StrawberrySeedling),
            typeof(Server.Items.Crops.SugarSeedling),
            typeof(Server.Items.Crops.SunFlowerSeedling),
            typeof(Server.Items.Crops.SweetHopsSeedling),
            typeof(Server.Items.Crops.SweetPotatoSeedling),
            typeof(Server.Items.Crops.TeaSeedling),
            typeof(Server.Items.Crops.TomatoSeedling),
            typeof(Server.Items.Crops.TurnipSeedling),
            typeof(Server.Items.Crops.WheatSeedling),
        };

        private static readonly Type[] SaplingTypes =
        {
            typeof(Server.Items.Crops.AlmondSapling),
            typeof(Server.Items.Crops.AppleSapling),
            typeof(Server.Items.Crops.ApricotSapling),
            typeof(Server.Items.Crops.AvocadoSapling),
            typeof(Server.Items.Crops.BananaSapling),
            typeof(Server.Items.Crops.BlackRaspberrySapling),
            typeof(Server.Items.Crops.BlackberrySapling),
            typeof(Server.Items.Crops.BlueberrySapling),
            typeof(Server.Items.Crops.CantaloupeSeedling),
            typeof(Server.Items.Crops.CherrySapling),
            typeof(Server.Items.Crops.CocoaSapling),
            typeof(Server.Items.Crops.CoconutSapling),
            typeof(Server.Items.Crops.CranberrySapling),
            typeof(Server.Items.Crops.CucumberSeedling),
            typeof(Server.Items.Crops.DateSapling),
            typeof(Server.Items.Crops.GrapefruitSapling),
            typeof(Server.Items.Crops.GreenSquashSeedling),
            typeof(Server.Items.Crops.HoneydewMelonSeedling),
            typeof(Server.Items.Crops.LemonSapling),
            typeof(Server.Items.Crops.LimeSapling),
            typeof(Server.Items.Crops.MangoSapling),
            typeof(Server.Items.Crops.OrangeSapling),
            typeof(Server.Items.Crops.PeachSapling),
            typeof(Server.Items.Crops.PearSapling),
            typeof(Server.Items.Crops.PineappleSapling),
            typeof(Server.Items.Crops.PistacioSapling),
            typeof(Server.Items.Crops.PlumSapling),
            typeof(Server.Items.Crops.PomegranateSapling),
            typeof(Server.Items.Crops.PumpkinSeedling),
            typeof(Server.Items.Crops.RedRaspberrySapling),
            typeof(Server.Items.Crops.SquashSeedling),
            typeof(Server.Items.Crops.WatermelonSeedling),
        };

        private static readonly Dictionary<Type, string> CraftedDecorations = new Dictionary<Type, string>
        {
            { typeof(Server.Items.AniLargeVioletFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.AniRedRibbedFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.AniSmallBlueFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.BambooChair), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.BambooScreen), "A freestanding screen for dividing or decorating a room." },
            { typeof(Server.Items.CurvedFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.Dressform), "A tailor's display form for furnishing a workshop." },
            { typeof(Server.Items.Easle), "An artist's easel for furnishing a studio or displaying alongside artwork." },
            { typeof(Server.Items.ElegantLowTable), "A table for furnishing a room or arranging display pieces." },
            { typeof(Server.Items.EmptyVialsWRack), "A rack of glass vials for a laboratory or shop display." },
            { typeof(Server.Items.FancyWoodenChairCushion), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.FootStool), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.FruitJam), "The finished mixed-fruit jam is a stackable display jar." },
            { typeof(Server.Items.FullVialsWRack), "A rack of glass vials for a laboratory or shop display." },
            { typeof(Server.Items.Globe), "A decorative globe for furnishing a study or navigator's room." },
            { typeof(Server.Items.LargeFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.LargeTable), "A table for furnishing a room or arranging display pieces." },
            { typeof(Server.Items.LongFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.MediumFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.Nightstand), "A small bedside table for furnishing a home." },
            { typeof(Server.Items.PlainLowTable), "A table for furnishing a room or arranging display pieces." },
            { typeof(Server.Items.ShojiScreen), "A freestanding screen for dividing or decorating a room." },
            { typeof(Server.Items.ShortMusicStand), "A freestanding music stand for furnishing a performance or practice area." },
            { typeof(Server.Items.SmallFlask), "A blown-glass display flask for furnishing an alchemist's work area." },
            { typeof(Server.Items.SpinningHourglass), "An animated glass hourglass for display." },
            { typeof(Server.Items.Stool), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.TallMusicStand), "A freestanding music stand for furnishing a performance or practice area." },
            { typeof(Server.Items.Throne), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.WaxSculptorsD), "A finished wax figure of an angel for display." },
            { typeof(Server.Items.WaxSculptorsE), "A finished wax figure of a dragon for display." },
            { typeof(Server.Items.WoodenBench), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.WoodenChair), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.WoodenChairCushion), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.WoodenThrone), "A piece of seating furniture for furnishing a house." },
            { typeof(Server.Items.WritingTable), "A writing table for furnishing a study or scribe's room." },
            { typeof(Server.Items.YewWoodTable), "A table for furnishing a room or arranging display pieces." },
        };

        internal static string CraftedDecorationPurpose(Type type)
        {
            string purpose;
            return CraftedDecorations.TryGetValue(type, out purpose) ? purpose : null;
        }

        private static void RegisterHomesteadItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(Server.Items.AleKeg), "Once the keg is ready, carry an empty ale bottle and double-click the keg from within two tiles to draw a serving of ale.");
            guidance.Add(typeof(Server.Items.BaseCraftAle), "Double-click this drink when thirsty. Drinking it satisfies thirst and increases intoxication.");
            guidance.Add(typeof(Server.Items.BaseCraftCider), "Double-click this drink when thirsty. Drinking it satisfies thirst and increases intoxication.");
            guidance.Add(typeof(Server.Items.BaseCraftJuice), "Double-click this juice when thirsty to drink it and receive its empty bottle.");
            guidance.Add(typeof(Server.Items.BaseCraftMead), "Double-click this drink when thirsty. Drinking it satisfies thirst and increases intoxication.");
            guidance.Add(typeof(Server.Items.BaseCraftWine), "Double-click this drink when thirsty. Drinking it satisfies thirst and increases intoxication.");
            guidance.Add(typeof(Server.Items.BaseLiquid), "Double-click this jar in your backpack to aim, then choose a visible spot within eight tiles to spill its contents. Readying it costs karma.");
            guidance.Add(typeof(Server.Items.BasePlayerBB), "Lock the bulletin board down in a house, then double-click it nearby to read or post messages if you have access.");
            guidance.Add(typeof(Server.Items.CakeMix), "Double-click the mix and choose a heat source to bake it, or add a supported flavoring such as carrots or grapes.");
            guidance.Add(typeof(Server.Items.CheeseWedge), "Eat the cheese or use a bladed tool on the wedge to cut it into three smaller pieces.");
            guidance.Add(typeof(Server.Items.CheeseWheel), "Eat the cheese or use a bladed tool on a single wheel to cut a wedge from it.");
            guidance.Add(typeof(Server.Items.CiderKeg), "Once the keg is ready, carry an empty jug and double-click the keg from within two tiles to draw a serving of cider.");
            guidance.Add(typeof(Server.Items.CommunityBeeHive), "Stand beside this community hive and double-click it to gather the honey and beeswax it has produced.");
            guidance.Add(typeof(Server.Items.CommunityBeeHiveDeed), "Use the deed to place a community hive. Stand beside its hive component and double-click to gather honey and beeswax as they accumulate.");
            guidance.Add(typeof(Server.Items.Dough), "Double-click the dough and target a heat source to bake it, or choose a suitable filling such as cheese to prepare another recipe.");
            guidance.Add(typeof(Server.Items.DurabilityPotion), "Use the potion on armor or a weapon in your backpack with less than 50 maximum durability. It adds ten points to the maximum.");
            guidance.Add(typeof(Server.Items.EmptyAleBottle), "Carry this empty bottle and double-click a ready ale keg nearby to fill it.");
            guidance.Add(typeof(Server.Items.EmptyJug), "Carry this empty jug and double-click a ready cider keg nearby to fill it.");
            guidance.Add(typeof(Server.Items.EmptyJuiceBottle), "Carry this empty bottle and double-click a ready juice keg nearby to fill it.");
            guidance.Add(typeof(Server.Items.EmptyMeadBottle), "Carry this empty bottle and double-click a ready mead keg nearby to fill it.");
            guidance.Add(typeof(Server.Items.EmptyWineBottle), "Carry this empty bottle and double-click a ready wine keg nearby to fill it.");
            guidance.Add(typeof(Server.Items.FromageDeBrebis), "Eat the cheese or use a bladed tool on a single wheel to cut a wedge from it.");
            guidance.Add(typeof(Server.Items.FromageDeBrebisMagic), "Eat this cheese from your backpack to gain five Dexterity for five minutes if a similar effect allows it.");
            guidance.Add(typeof(Server.Items.FromageDeBrebisWedge), "Eat the cheese or use a bladed tool on the wedge to cut it into three smaller pieces.");
            guidance.Add(typeof(Server.Items.FromageDeChevre), "Eat the cheese or use a bladed tool on a single wheel to cut a wedge from it.");
            guidance.Add(typeof(Server.Items.FromageDeChevreMagic), "Eat this cheese from your backpack to gain five Strength for five minutes if a similar effect allows it.");
            guidance.Add(typeof(Server.Items.FromageDeChevreWedge), "Eat the cheese or use a bladed tool on the wedge to cut it into three smaller pieces.");
            guidance.Add(typeof(Server.Items.FromageDeVache), "Eat the cheese or use a bladed tool on a single wheel to cut a wedge from it.");
            guidance.Add(typeof(Server.Items.FromageDeVacheMagic), "Eat this cheese from your backpack to gain five Intelligence for five minutes if a similar effect allows it.");
            guidance.Add(typeof(Server.Items.FromageDeVacheWedge), "Eat the cheese or use a bladed tool on the wedge to cut it into three smaller pieces.");
            guidance.Add(typeof(Server.Items.HairDyePotion), "Use this dye in your backpack to color your hair and beard with the potion's hue. A colorless potion restores their recorded colors.");
            guidance.Add(typeof(Server.Items.HairOilPotion), "Use this oil in your backpack to choose a new hairstyle for an eligible character.");
            guidance.Add(typeof(Server.Items.JuiceKeg), "Once the keg is ready, carry an empty juice bottle and double-click the keg from within two tiles to draw a serving of juice.");
            guidance.Add(typeof(Server.Items.MeadKeg), "Once the keg is ready, carry an empty mead bottle and double-click the keg from within two tiles to draw a serving of mead.");
            guidance.Add(typeof(Server.Items.MilkBottle), "Double-click this milk when thirsty to drink it. An empty container is returned when the bottle supplies one.");
            guidance.Add(typeof(Server.Items.NecroSkinPotion), "Use the skull dust in your backpack. An eligible character with 100 base Necromancy can turn ghostly white. Using it with the ghostly complexion restores a living skin tone.");
            guidance.Add(typeof(Server.Items.NightSightPotion), "Drink this potion to see more clearly in darkness while its effect lasts.");
            guidance.Add(typeof(Server.Items.RepairPotion), "Use the potion and select damaged armor or a weapon in your backpack. A successful repair costs one point of maximum durability and restores condition to that new maximum.");
            guidance.Add(typeof(Server.Items.ResurrectPotion), "Use this potion on a nearby ghost to offer resurrection. It can also revive eligible henchmen or offer resurrection to the owner of a dead pet.");
            guidance.Add(typeof(Server.Items.SackFlour), "Double-click a closed, movable sack to open it. Its flour is used in cooking recipes.");
            guidance.Add(typeof(Server.Items.Crops.BaseGrapeVine), "Dismount and double-click a fruiting vine within two tiles to pick grapes. Planted vines can be harvested by their grower.");
            guidance.Add(typeof(Server.Items.SuperPotion), "Drink this potion to gain 10 Strength, Dexterity and Intelligence for five minutes when the effect can be applied.");
            guidance.Add(typeof(Server.Items.SweetDough), "Double-click the sweet dough and choose a heat source to bake it, or target a bowl of flour or honey to prepare a different recipe.");
            guidance.Add(typeof(Server.Items.UncookedPizza), "Double-click the pizza and choose a heat source to bake it. You can also target a topping such as garlic, cheese or onion.");
            guidance.Add(typeof(Server.Items.WaxPainting), "Double-click the painting in your backpack and choose a person it can represent. Choose the painting itself to name a fictional subject.");
            guidance.Add(typeof(Server.Items.WaxSculptors), "Double-click the wax figure in your backpack and choose a person it can represent. Choose the figure itself to name a fictional subject.");
            guidance.Add(typeof(Server.Items.WineKeg), "Once the keg is ready, carry an empty wine bottle and double-click the keg from within two tiles to draw a serving of wine.");
            foreach (Type type in SeedlingTypes)
                guidance.Add(type, "Leave this seedling to grow. Trying to harvest it early can uproot and destroy it.");
            foreach (Type type in SaplingTypes)
                guidance.Add(type, "This young plant grows over time. Wait until it bears a crop before gathering it.");
        }

        internal static bool CanExamineHomesteadInWorld(Mobile from, Item item)
        {
            if (item.Parent != null)
                return false;
            Server.Items.Crops.BaseGrapeVine vine = item as Server.Items.Crops.BaseGrapeVine;
            if (vine != null)
                return vine.Placer == null || vine.Placer == from || from.AccessLevel >= AccessLevel.GameMaster;
            if (item is CommunityBeeHive)
                return from.InRange(item.Location, 1);
            if (item is WineKeg || item is AleKeg || item is MeadKeg || item is CiderKeg || item is JuiceKeg)
                return true;
            BasePlayerBB board = item as BasePlayerBB;
            if (board != null)
            {
                Server.Multis.BaseHouse house = Server.Multis.BaseHouse.FindHouseAt(board);
                return house != null && house.IsLockedDown(board) && BasePlayerBB.CheckAccess(house, from);
            }
            if (!(item is Server.Items.Crops.BaseCrop) && !(item is Server.Items.Crops.BaseTree))
                return false;
            Type type = item.GetType();
            return from.InRange(item.Location, 1) &&
                (Array.IndexOf(SeedlingTypes, type) >= 0 || Array.IndexOf(SaplingTypes, type) >= 0);
        }
    }
}
