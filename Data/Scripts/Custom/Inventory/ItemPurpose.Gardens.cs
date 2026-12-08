using System;
using System.Collections.Generic;
using Server.Engines.Apiculture;
using Server.Engines.Plants;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static readonly Type[] SowingSeeds = {
            typeof(Server.Items.Crops.AlmondTreeSeed),
            typeof(Server.Items.Crops.AppleTreeSeed),
            typeof(Server.Items.Crops.ApricotTreeSeed),
            typeof(Server.Items.Crops.AsparagusSeed),
            typeof(Server.Items.Crops.AvocadoTreeSeed),
            typeof(Server.Items.Crops.BananaTreeSeed),
            typeof(Server.Items.Crops.BeetSeed),
            typeof(Server.Items.Crops.BitterHopsSeed),
            typeof(Server.Items.Crops.BlackRaspberryTreeSeed),
            typeof(Server.Items.Crops.BlackberryTreeSeed),
            typeof(Server.Items.Crops.BlueberryTreeSeed),
            typeof(Server.Items.Crops.BroccoliSeed),
            typeof(Server.Items.Crops.CabbageSeed),
            typeof(Server.Items.Crops.CantaloupeSeed),
            typeof(Server.Items.Crops.CarrotSeed),
            typeof(Server.Items.Crops.CauliflowerSeed),
            typeof(Server.Items.Crops.CelerySeed),
            typeof(Server.Items.Crops.CherryTreeSeed),
            typeof(Server.Items.Crops.ChiliPepperSeed),
            typeof(Server.Items.Crops.CocoaTreeSeed),
            typeof(Server.Items.Crops.CoconutTreeSeed),
            typeof(Server.Items.Crops.CoffeeSeed),
            typeof(Server.Items.Crops.CornSeed),
            typeof(Server.Items.Crops.CottonSeed),
            typeof(Server.Items.Crops.CranberryTreeSeed),
            typeof(Server.Items.Crops.CucumberSeed),
            typeof(Server.Items.Crops.DateTreeSeed),
            typeof(Server.Items.Crops.EggplantSeed),
            typeof(Server.Items.Crops.ElvenHopsSeed),
            typeof(Server.Items.Crops.FieldCornSeed),
            typeof(Server.Items.Crops.FlaxSeed),
            typeof(Server.Items.Crops.GarlicSeed),
            typeof(Server.Items.Crops.GingerSeed),
            typeof(Server.Items.Crops.GinsengSeed),
            typeof(Server.Items.Crops.GrapefruitTreeSeed),
            typeof(Server.Items.Crops.GreenBeanSeed),
            typeof(Server.Items.Crops.GreenPepperSeed),
            typeof(Server.Items.Crops.GreenSquashSeed),
            typeof(Server.Items.Crops.HaySeed),
            typeof(Server.Items.Crops.HoneydewMelonSeed),
            typeof(Server.Items.Crops.KiwiSeed),
            typeof(Server.Items.Crops.LemonTreeSeed),
            typeof(Server.Items.Crops.LettuceSeed),
            typeof(Server.Items.Crops.LimeTreeSeed),
            typeof(Server.Items.Crops.MandrakeSeed),
            typeof(Server.Items.Crops.MangoTreeSeed),
            typeof(Server.Items.Crops.NightshadeSeed),
            typeof(Server.Items.Crops.OatsSeed),
            typeof(Server.Items.Crops.OnionSeed),
            typeof(Server.Items.Crops.OrangePepperSeed),
            typeof(Server.Items.Crops.OrangeTreeSeed),
            typeof(Server.Items.Crops.PeachTreeSeed),
            typeof(Server.Items.Crops.PeanutSeed),
            typeof(Server.Items.Crops.PearTreeSeed),
            typeof(Server.Items.Crops.PeasSeed),
            typeof(Server.Items.Crops.PineappleTreeSeed),
            typeof(Server.Items.Crops.PistacioTreeSeed),
            typeof(Server.Items.Crops.PlumTreeSeed),
            typeof(Server.Items.Crops.PomegranateTreeSeed),
            typeof(Server.Items.Crops.PotatoSeed),
            typeof(Server.Items.Crops.PumpkinSeed),
            typeof(Server.Items.Crops.RadishSeed),
            typeof(Server.Items.Crops.RedPepperSeed),
            typeof(Server.Items.Crops.RedRaspberryTreeSeed),
            typeof(Server.Items.Crops.RiceSeed),
            typeof(Server.Items.Crops.SnowHopsSeed),
            typeof(Server.Items.Crops.SnowPeasSeed),
            typeof(Server.Items.Crops.SoySeed),
            typeof(Server.Items.Crops.SpinachSeed),
            typeof(Server.Items.Crops.SquashSeed),
            typeof(Server.Items.Crops.StrawberrySeed),
            typeof(Server.Items.Crops.SugarSeed),
            typeof(Server.Items.Crops.SunFlowerSeed),
            typeof(Server.Items.Crops.SweetHopsSeed),
            typeof(Server.Items.Crops.SweetPotatoSeed),
            typeof(Server.Items.Crops.TeaSeed),
            typeof(Server.Items.Crops.TomatoSeed),
            typeof(Server.Items.Crops.TurnipSeed),
            typeof(Server.Items.Crops.WatermelonSeed),
            typeof(Server.Items.Crops.WheatSeed),
        };

        private static readonly Type[] HarvestableCrops = {
            typeof(Server.Items.Crops.AlmondTree),
            typeof(Server.Items.Crops.AppleTree),
            typeof(Server.Items.Crops.ApricotTree),
            typeof(Server.Items.Crops.AsparagusCrop),
            typeof(Server.Items.Crops.AvocadoTree),
            typeof(Server.Items.Crops.BananaTree),
            typeof(Server.Items.Crops.BeetCrop),
            typeof(Server.Items.Crops.BitterHopsCrop),
            typeof(Server.Items.Crops.BlackRaspberryTree),
            typeof(Server.Items.Crops.BlackberryTree),
            typeof(Server.Items.Crops.BlueberryTree),
            typeof(Server.Items.Crops.BroccoliCrop),
            typeof(Server.Items.Crops.CabbageCrop),
            typeof(Server.Items.Crops.CantaloupeCrop),
            typeof(Server.Items.Crops.CarrotCrop),
            typeof(Server.Items.Crops.CauliflowerCrop),
            typeof(Server.Items.Crops.CeleryCrop),
            typeof(Server.Items.Crops.CherryTree),
            typeof(Server.Items.Crops.ChiliPepperCrop),
            typeof(Server.Items.Crops.CocoaTree),
            typeof(Server.Items.Crops.CoconutTree),
            typeof(Server.Items.Crops.CoffeeCrop),
            typeof(Server.Items.Crops.CornCrop),
            typeof(Server.Items.Crops.CottonCrop),
            typeof(Server.Items.Crops.CranberryTree),
            typeof(Server.Items.Crops.CucumberCrop),
            typeof(Server.Items.Crops.DateTree),
            typeof(Server.Items.Crops.EggplantCrop),
            typeof(Server.Items.Crops.ElvenHopsCrop),
            typeof(Server.Items.Crops.FieldCornCrop),
            typeof(Server.Items.Crops.FlaxCrop),
            typeof(Server.Items.Crops.GarlicCrop),
            typeof(Server.Items.Crops.GingerCrop),
            typeof(Server.Items.Crops.GinsengCrop),
            typeof(Server.Items.Crops.GrapefruitTree),
            typeof(Server.Items.Crops.GreenBeanCrop),
            typeof(Server.Items.Crops.GreenPepperCrop),
            typeof(Server.Items.Crops.GreenSquashCrop),
            typeof(Server.Items.Crops.HayCrop),
            typeof(Server.Items.Crops.HoneydewMelonCrop),
            typeof(Server.Items.Crops.KiwiCrop),
            typeof(Server.Items.Crops.LemonTree),
            typeof(Server.Items.Crops.LettuceCrop),
            typeof(Server.Items.Crops.LimeTree),
            typeof(Server.Items.Crops.MandrakeCrop),
            typeof(Server.Items.Crops.MangoTree),
            typeof(Server.Items.Crops.NightshadeCrop),
            typeof(Server.Items.Crops.OatsCrop),
            typeof(Server.Items.Crops.OnionCrop),
            typeof(Server.Items.Crops.OrangePepperCrop),
            typeof(Server.Items.Crops.OrangeTree),
            typeof(Server.Items.Crops.PeachTree),
            typeof(Server.Items.Crops.PeanutCrop),
            typeof(Server.Items.Crops.PearTree),
            typeof(Server.Items.Crops.PeasCrop),
            typeof(Server.Items.Crops.PineappleTree),
            typeof(Server.Items.Crops.PistacioTree),
            typeof(Server.Items.Crops.PlumTree),
            typeof(Server.Items.Crops.PomegranateTree),
            typeof(Server.Items.Crops.PotatoCrop),
            typeof(Server.Items.Crops.PumpkinCrop),
            typeof(Server.Items.Crops.RadishCrop),
            typeof(Server.Items.Crops.RedPepperCrop),
            typeof(Server.Items.Crops.RedRaspberryTree),
            typeof(Server.Items.Crops.RiceCrop),
            typeof(Server.Items.Crops.SnowHopsCrop),
            typeof(Server.Items.Crops.SnowPeasCrop),
            typeof(Server.Items.Crops.SoyCrop),
            typeof(Server.Items.Crops.SpinachCrop),
            typeof(Server.Items.Crops.SquashCrop),
            typeof(Server.Items.Crops.StrawberryCrop),
            typeof(Server.Items.Crops.SugarCrop),
            typeof(Server.Items.Crops.SunFlowerCrop),
            typeof(Server.Items.Crops.SweetHopsCrop),
            typeof(Server.Items.Crops.SweetPotatoCrop),
            typeof(Server.Items.Crops.TeaCrop),
            typeof(Server.Items.Crops.TomatoCrop),
            typeof(Server.Items.Crops.TurnipCrop),
            typeof(Server.Items.Crops.WatermelonCrop),
            typeof(Server.Items.Crops.WheatCrop),
        };

        private static readonly Type[] UprootablePlants = {
            typeof(Server.Items.Crops.GinsengPlant),
            typeof(Server.Items.Crops.MandrakePlant),
            typeof(Server.Items.Crops.NightshadePlant),
        };

        private static void RegisterGardenItems(Dictionary<Type, string> guidance)
        {
            foreach (Type seed in SowingSeeds)
                if (!guidance.ContainsKey(seed))
                    guidance.Add(seed, "Double-click the seed while standing on suitable planting ground. Leave room for the new plant to grow.");
            foreach (Type crop in HarvestableCrops)
                if (!guidance.ContainsKey(crop))
                    guidance.Add(crop, "Stand next to the grown crop and double-click it to harvest when its yield is ready.");
            foreach (Type plant in UprootablePlants)
                guidance[plant] = "Stand next to this plant and double-click to try to pull it up by its roots.";
            guidance[typeof(Server.Items.BaseCrop)] = "Double-click the wild crop when it is fully grown to gather its produce.";
            guidance[typeof(apiBeeHiveComponent)] = "Double-click the inhabited hive to inspect its colony and care for it. Carry a hive tool to harvest available honey or wax.";
        }

        // The context menu checks the shared visibility/access policy and same-facet, LOS and range.
        internal static bool CanExamineGardenInWorld(Mobile from, Item item)
        {
            if (item.Parent != null)
                return false;
            PlantItem plant = item as PlantItem;
            if (plant != null)
                return plant.PlantStatus < PlantStatus.DecorativePlant && plant.IsUsableBy(from);
            apiBeeHiveComponent part = item as apiBeeHiveComponent;
            if (part != null)
            {
                apiBeeHive hive = part.Addon as apiBeeHive;
                return hive != null && !hive.Deleted && hive.BeeHiveComponent == part
                    && hive.HiveStage != HiveStatus.Empty;
            }
            Server.Items.BaseCrop wild = item as Server.Items.BaseCrop;
            if (wild != null)
                return wild.Harvestable && wild.FullGrown;
            if (!(item is Server.Items.Crops.BaseCrop) && !(item is Server.Items.Crops.BaseTree))
                return false;
            return (Array.IndexOf(HarvestableCrops, item.GetType()) >= 0 || Array.IndexOf(UprootablePlants, item.GetType()) >= 0)
                && from.InRange(item.Location, 1);
        }
    }
}
