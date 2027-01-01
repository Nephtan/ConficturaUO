using System;
using System.Collections.Generic;
using Server.Items;
using Server.Engines.Harvest;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        private static void RegisterEquipmentItems(Dictionary<Type, string> guidance)
        {
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ArmoroftheTitans), "Equip this artifact for defense. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ArmorofthefalseGods), "Equip this artifact for defense, weapon damage and health regeneration. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.DeathPenalty), "Equip this artifact for spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.DoomBlade), "Equip this artifact for spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.DreadMace), "Equip this artifact for spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ExodusArmor), "Equip this artifact for accuracy, a larger health pool and physical damage reflection. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ExodusHands), "Equip this artifact for accuracy, physical damage reflection and weapon damage. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ExodusHead), "Equip this artifact for physical damage reflection, a larger mana pool and weapon damage. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.ExodusMaul), "Equip this artifact for spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.GuardianShield), "Equip this artifact for reduced reagent use, defense and a larger health pool. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.HeartofFire), "Equip this artifact for spell damage, reduced reagent use and mana regeneration. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.LampofBadWishes), "Equip this artifact for a larger mana pool, reduced reagent use and luck. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.MindOverMatterTalisman), "Equip this artifact for a larger mana pool, reduced reagent use and faster recovery between spells. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.RobeoftheVoid), "Equip this artifact for a larger mana pool and reduced reagent use. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.RuneSword), "Equip this artifact for self repair. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.SwordofDarkness), "Equip this artifact for spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.SwordofLight), "Equip this artifact for self repair, spell channeling and accuracy. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.TridentofAtlantis), "Equip this artifact for self repair and spell channeling. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Custom.Confictura.Items.WolfgangSword), "Equip this artifact for spell channeling and health regeneration. Check its properties for the bonuses on this piece.");
            guidance.Add(typeof(global::Server.Items.AlchemyTub), "Secure the tub in your home, then drop an eligible potion or mixture onto it. The contents are discarded and the cleaned vessel goes into your backpack.");
            guidance.Add(typeof(global::Server.Items.Artifact_AcidProofRobe), "Wear the robe and carry an empty bottle. Double-click the robe when it is ready to squeeze a bottle of acid from the cloth.");
            guidance.Add(typeof(global::Server.Items.Artifact_BootsofHermes), "Wear the boots to move faster. Regions that suppress mounted movement also diminish their magic.");
            guidance.Add(typeof(global::Server.Items.Artifact_DaggerOfVenom), "This dagger can poison a creature it hits in combat.");
            guidance.Add(typeof(global::Server.Items.Artifact_GandalfsStaff), "Hold the staff and double-click it to call dragons. Give its magic time to recover before calling again.");
            guidance.Add(typeof(global::Server.Items.Artifact_HammerofThor), "Hold the hammer and double-click it to cast Lightning.");
            guidance.Add(typeof(global::Server.Items.Artifact_HelmOfBrilliance), "Wear the helm and double-click it to cast Fireball.");
            guidance.Add(typeof(global::Server.Items.Artifact_RobeOfTeleportation), "Wear the robe and double-click it to cast Teleport.");
            guidance.Add(typeof(global::Server.Items.Artifact_RodOfResurrection), "Hold the rod, double-click it and target a nearby ghost to offer resurrection.");
            guidance.Add(typeof(global::Server.Items.Artifact_SprintersSandals), "Wear the sandals to move faster. Regions that suppress mounted movement also diminish their magic.");
            guidance.Add(typeof(global::Server.Items.Artifact_StaffofSnakes), "Hold the staff and double-click it to summon snakes. Its magic needs time to recover between uses.");
            guidance.Add(typeof(global::Server.Items.AssemblyUpgradeKit), "Double-click the kit and target the eligible metal assembly you wish to upgrade.");
            guidance.Add(typeof(global::Server.Items.BallOfSummoning), "Link the crystal ball to your own pet from its context menu. Use the linked ball to summon that pet.");
            guidance.Add(typeof(global::Server.Items.BootsofHermes), "Wear the boots to move faster. Regions that suppress mounted movement also diminish their magic.");
            guidance.Add(typeof(global::Server.Items.BottleOil), "Drop this oil on a golem manual that still needs oil to assemble its golem.");
            guidance.Add(typeof(global::Server.Items.BraceletOfBinding), "Wear the Bracelet of Protection to gain physical resistance.");
            guidance.Add(typeof(global::Server.Items.BrokenGear), "A broken remnant of equipment, with no remaining equipment function.");
            guidance.Add(typeof(global::Server.Items.Chainsaw), "Keep the saw in your backpack. Double-click it and target logs to cut them into boards. The wood type and your skill affect the result.");
            guidance.Add(typeof(global::Server.Items.ChristmasRobe), "Wear the festive robe to change your character's coloring.");
            guidance.Add(typeof(global::Server.Items.ClockworkAssembly), "Carry the assembly and the required materials in your backpack. Double-click it to try to build a clockwork golem with Tinkering.");
            guidance.Add(typeof(global::Server.Items.ClothingBlessDeed), "Double-click the deed in your backpack and target an eligible garment you own. A successful blessing consumes the deed and protects the garment on death.");
            guidance.Add(typeof(global::Server.Items.ColoringBook), "Open the book in your backpack, choose a color and target an item in your backpack to recolor it.");
            guidance.Add(typeof(global::Server.Items.DarkCoreExodus), "Drop this core onto a golem manual that still needs its dark core.");
            guidance.Add(typeof(global::Server.Items.DataPad), "Double-click the datapad to read the stored record, including its title, author and subject.");
            guidance.Add(typeof(global::Server.Items.DragonEgg), "Double-click the egg to read its hatching requirements. Add gold to it and take it to a veterinarian with enough free follower slots.");
            guidance.Add(typeof(global::Server.Items.DrakkhenEggRed), "Double-click this crystal to read its requirements. Add gold and take it to a druid with room for the creature among your followers.");
            guidance.Add(typeof(global::Server.Items.DuctTape), "Double-click the tape and target damaged armor or a weapon in your backpack to repair it.");
            guidance.Add(typeof(global::Server.Items.DwarvenForge), "Secure the forge in your home and double-click it from nearby to light it for blacksmithing. Double-click again to extinguish it.");
            guidance.Add(typeof(global::Server.Items.EmbalmingFluid), "Use this fluid to replenish a reanimation's charges.");
            guidance.Add(typeof(global::Server.Items.FireGiantForge), "Double-click ore and target the smoldering cauldron to smelt it. Each use drains a charge, and the cauldron goes cold when empty.");
            guidance.Add(typeof(global::Server.Items.FireHorn), "Carry sulfurous ash. Double-click the horn and choose an area to strike with fire. Catch your breath before using it again.");
            guidance.Add(typeof(global::Server.Items.FireworksWand), "Double-click to launch a firework. Each launch uses one charge.");
            guidance.Add(typeof(global::Server.Items.FoodDyes), "Double-click the dyes, select an uncolored cake or cookie mixture and choose its new color.");
            guidance.Add(typeof(global::Server.Items.FrankenPorterItem), "Double-click your reanimation item from your backpack to call it. It needs embalming fluid and enough free follower slots.");
            guidance.Add(typeof(global::Server.Items.FukiyaDarts), "Load these darts into a fukiya to use its blowgun attack. The ammunition can carry poison.");
            guidance.Add(typeof(global::Server.Items.GemOfSeeing), "Double-click the charged gem and target an area to search for hidden creatures and traps.");
            guidance.Add(typeof(global::Server.Items.GiftLantern), "Double-click to equip or put away this handheld light.");
            guidance.Add(typeof(global::Server.Items.GolemManual), "Double-click to read the materials for this golem. Add the listed materials to the manual to progress toward building it.");
            guidance.Add(typeof(global::Server.Items.GolemPorterItem), "Double-click your charged golem item from your backpack to call your golem. You need enough free follower slots.");
            guidance.Add(typeof(global::Server.Items.GrapplingHook), "Double-click the hook in your pack and target a crew member on a ship you can board.");
            guidance.Add(typeof(global::Server.Items.HairDyeBottle), "Double-click the bottle in your backpack to color your hair and beard. Neutral dye restores their recorded colors.");
            guidance.Add(typeof(global::Server.Items.HalloweenCostume), "Equip the costume to take its themed appearance. Remove it to return to your usual appearance.");
            guidance.Add(typeof(global::Server.Items.Harpoon), "Equip the harpoon for ranged combat and keep harpoon rope in your backpack.");
            guidance.Add(typeof(global::Server.Items.HarpoonRope), "Carry rope in your backpack to supply a harpoon. The harpoon uses rope for its ranged attacks.");
            guidance.Add(typeof(global::Server.Items.HenchmanFamiliarItem), "With no other followers, double-click your charged crystal ball in your pack to summon your familiar. You need 50 base Magery, Elementalism or Necromancy.");
            guidance.Add(typeof(global::Server.Items.HenchmanItem),
                "Double-click the contract in your pack at your own home or an inn. You need a free follower slot. "
                + global::Server.Items.HenchmanItem.RevivalAdvice);
            guidance.Add(typeof(global::Server.Items.HikingBoots), "Worn by a character of a monster race, these boots increase movement speed where mounted movement is allowed.");
            guidance.Add(typeof(global::Server.Items.HorseArmor), "Double-click the barding in your backpack and target your own horse or riding zebra. The barding is consumed and its material changes the mount's appearance and combat attributes.");
            guidance.Add(typeof(global::Server.Items.KilrathiGun), "Equip this ranged weapon and carry krystals in your backpack as ammunition.");
            guidance.Add(typeof(global::Server.Items.KilrathiHeavyGun), "Equip this ranged weapon and carry krystals in your backpack as ammunition.");
            guidance.Add(typeof(global::Server.Items.Krystal), "Keep these crystals in your pack to supply a Kilrathi gun or heavy gun.");
            guidance.Add(typeof(global::Server.Items.LandmineSetup), "Use the mine in your backpack to place it at your character's feet where the game allows it.");
            guidance.Add(typeof(global::Server.Items.LeatherNinjaBelt), "Use the belt's Load and Unload menu entries to manage shuriken. Double-click the loaded belt when you want to throw one.");
            guidance.Add(typeof(global::Server.Items.LevelLantern), "Double-click to equip or put away this handheld light.");
            guidance.Add(typeof(global::Server.Items.MageEye), "Ammunition for wizard staves and sticks. Carry a supply in your backpack.");
            guidance.Add(typeof(global::Server.Items.MagicCandle), "Double-click to equip or put away this handheld light.");
            guidance.Add(typeof(global::Server.Items.MagicHat), "Double-click while wearing the hat, then target another eligible item you are wearing to match its color.");
            guidance.Add(typeof(global::Server.Items.MagicLantern), "Double-click to equip or put away this handheld light.");
            guidance.Add(typeof(global::Server.Items.MagicTorch), "Double-click to equip or put away this handheld light.");
            guidance.Add(typeof(global::Server.Items.MagicalDyes), "Double-click the bottle in your backpack and target an eligible nonstackable item in your pack, or your worn backpack itself. The dye is consumed.");
            guidance.Add(typeof(global::Server.Items.MaterialLiquifier), "Double-click to open the liquifier. Processing an eligible item destroys it to produce a vial of material.");
            guidance.Add(typeof(global::Server.Items.OrbOfTheAbyss), "Only the character the orb belongs to can equip it.");
            guidance.Add(typeof(global::Server.Items.PackBeastItem), "Double-click your pack-animal item to call your pack animal. You need enough free follower slots.");
            guidance.Add(typeof(global::Server.Items.PlasmaGrenade), "Double-click to arm the grenade, then target where to throw it before its timer expires.");
            guidance.Add(typeof(global::Server.Items.PlasmaTorch), "Double-click the torch in your pack and target a chest to melt eligible locks and traps. Some chests resist it.");
            guidance.Add(typeof(global::Server.Items.PortableSmelter), "Carry the smelter in your backpack. Double-click it and target ore to smelt into ingots.");
            guidance.Add(typeof(global::Server.Items.ProspectorsTool), "Double-click the tool in your backpack and target a mining spot to prospect its ore vein.");
            guidance.Add(typeof(global::Server.Items.RobotBatteries), "Double-click the battery in your backpack and target a robot item in your pack to restore one charge.");
            guidance.Add(typeof(global::Server.Items.RobotCircuitBoard), "Add this component to robot schematics that call for a circuit board.");
            guidance.Add(typeof(global::Server.Items.RobotItem), "With no other followers, double-click your charged robot item in your backpack to summon your robot. Robot batteries replenish its charges. Give logs to the summoned robot to cut them into boards using your Lumberjacking skill.");
            guidance.Add(typeof(global::Server.Items.RobotSchematics), "Double-click to see which parts the robot requires. Add the listed parts to the schematics and take the completed plans to a tinker.");
            guidance.Add(typeof(global::Server.Items.RobotSheetMetal), "Drop the plates onto robot schematics that need sheet metal. With 50 Blacksmithy, double-click the stack in your backpack within two tiles of a forge to smelt each plate into three iron ingots.");
            guidance.Add(typeof(global::Server.Items.RubyPickaxe), "A master miner can use this charged pickaxe to dig caddellite where its magic works.");
            guidance.Add(typeof(global::Server.Items.RuinedGems), "These spoiled gems have been reduced to a lump of rock.");
            guidance.Add(typeof(global::Server.Items.RuneOfVirtue), "Only its owner can wear this rune. Its alignment must also agree with the wearer's karma.");
            guidance.Add(typeof(global::Server.Items.RunicClockworkAssembly), "Double-click with the required supplies and Tinkering skill to build a runic golem invader.");
            guidance.Add(typeof(global::Server.Items.ShepherdsCrook), "Double-click the crook, select the creature you want to herd and then choose where it should go.");
            guidance.Add(typeof(global::Server.Items.Shuriken), "Load these into a ninja belt, then double-click the belt to throw a shuriken. The ammunition can carry poison.");
            guidance.Add(typeof(global::Server.Items.SlayerDeed), "Double-click the stone in your backpack and target a weapon, instrument or eligible spellbook you own to add the listed slayer to an empty slot. A successful application consumes the stone.");
            guidance.Add(typeof(global::Server.Items.SoulLantern), "Its owner can double-click the lantern to equip or put it away.");
            guidance.Add(typeof(global::Server.Items.SpaceDyes), "Double-click the dye in your backpack and target an eligible item in your pack to change its color.");
            guidance.Add(typeof(global::Server.Items.SpecialHairDye), "Double-click the dye, choose a shade and confirm to change your hair color. You must have hair to dye.");
            guidance.Add(typeof(global::Server.Items.TaintedBandage), "A ruined bandage. Use clean bandages for Healing or Veterinary treatment.");
            guidance.Add(typeof(global::Server.Items.TenFootPole), "Use the pole to check wall, floor or container traps from a distance.");
            guidance.Add(typeof(global::Server.Items.ThermalDetonator), "Double-click to arm the detonator, then target where to throw it before its timer expires.");
            guidance.Add(typeof(global::Server.Items.ThrowingGloves), "Equip these to fight with throwing ammunition. Double-click the gloves in your backpack to change the kind of weapon they throw.");
            guidance.Add(typeof(global::Server.Items.ThrowingWeapon), "Carry this ammunition for throwing gloves. Double-click the stack in your pack to change its ammunition type.");
            guidance.Add(typeof(global::Server.Items.TrapKit), "Use the kit in your backpack to prepare a trap where the area and your skills allow it.");
            guidance.Add(typeof(global::Server.Items.UnusualDyes), "Double-click the dye and target a recolorable dye tub or magic pigment to mix in its color.");
            guidance.Add(typeof(global::Server.Items.WeaponEngravingTool), "Double-click the tool, select a weapon and enter up to 64 characters to engrave it. Writing uses one charge. Submitting blank text removes an existing inscription for free.");
            RegisterFamily("Double-click the stone to take its creature form or to change back. While carrying it in your backpack, you can also say transform or untransform.",
                typeof(RatShapeShiftStone), typeof(FaerieShapeShiftStone), typeof(DragonShapeShiftStone), typeof(FelinusShapeShiftStone), typeof(WolvenShapeShiftStone));
            RegisterFamily("Drop this component onto robot schematics that still need it to build the robot.",
                typeof(RobotTransistor), typeof(RobotEngineParts), typeof(RobotOil), typeof(RobotGears), typeof(RobotBolt));
        }

        private static readonly Dictionary<Type, Type> EquipmentHandlers = new Dictionary<Type, Type>();

        // Append this only after specific item guidance and tool purposes have been resolved.
        private static string AddEquipmentUse(Item item, string purpose)
        {
            if (!(item is BaseSword || item is BaseKnife || item is BaseAxe || item is BasePoleArm
                || item is BaseHat || item is BaseArmor || item is BaseWizardStaff || item is BaseGiftStave || item is BaseLevelStave))
                return purpose;
            Type type = item.GetType();
            Type handler;
            if (!EquipmentHandlers.TryGetValue(type, out handler))
            {
                handler = type.GetMethod("OnDoubleClick", new Type[] { typeof(Mobile) }).DeclaringType;
                EquipmentHandlers.Add(type, handler);
            }

            string action = null;
            if (handler == typeof(BaseSword) || handler == typeof(BaseKnife))
                action = "Double-click the blade and target a carveable corpse to harvest its resources.";
            else if ((handler == typeof(BaseHat) || handler == typeof(BaseArmor)) && Server.Misc.MaterialInfo.IsCowlHood(item))
                action = "Wear the cowl, then double-click it and choose another eligible worn item to match its color.";
            else if (handler == typeof(BaseWizardStaff) || handler == typeof(BaseGiftStave) || handler == typeof(BaseLevelStave))
                action = "Double-click the staff while carrying it and target suitable gems in your backpack to turn them into mage eyes for ammunition.";
            else if (handler == typeof(BaseAxe) || handler == typeof(BasePoleArm))
            {
                BaseAxe axe = item as BaseAxe;
                HarvestSystem harvest = axe == null ? ((BasePoleArm)item).HarvestSystem : axe.HarvestSystem;
                if (harvest == Lumberjacking.System)
                    action = "Double-click it and target wood to use Lumberjacking.";
                else if (harvest == Mining.System)
                    action = "Double-click it and target a mining spot to gather ore.";
            }
            return action == null ? purpose : String.IsNullOrEmpty(purpose) ? action : purpose + " " + action;
        }
    }
}
