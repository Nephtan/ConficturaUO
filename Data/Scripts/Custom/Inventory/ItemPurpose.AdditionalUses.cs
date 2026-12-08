using System;
using Server.Items;

namespace Server.Custom.Confictura
{
    public static partial class ItemPurpose
    {
        internal const string ShrinePurpose = "A ghost can approach the shrine or use Resurrect on its menu to review the offer. Living adventurers can tithe here or use the menu to lock or unlock their karma.";

        private static void RegisterAdditionalUses()
        {
            RegisterFamily("Members of the Thieves' Guild can give this tomb artifact to a thief guildmaster for gold. Giving it away consumes it.",
                typeof(global::Server.Items.RockArtifact), typeof(global::Server.Items.SkullCandleArtifact), typeof(global::Server.Items.BottleArtifact),
                typeof(global::Server.Items.DamagedBooksArtifact), typeof(global::Server.Items.StretchedHideArtifact), typeof(global::Server.Items.BrazierArtifact),
                typeof(global::Server.Items.LampPostArtifact), typeof(global::Server.Items.BooksNorthArtifact), typeof(global::Server.Items.BooksWestArtifact),
                typeof(global::Server.Items.BooksFaceDownArtifact), typeof(global::Server.Items.StuddedLeggingsArtifact), typeof(global::Server.Items.EggCaseArtifact),
                typeof(global::Server.Items.SkinnedGoatArtifact), typeof(global::Server.Items.GruesomeStandardArtifact), typeof(global::Server.Items.BloodyWaterArtifact),
                typeof(global::Server.Items.TarotCardsArtifact), typeof(global::Server.Items.BackpackArtifact), typeof(global::Server.Items.StuddedTunicArtifact),
                typeof(global::Server.Items.CocoonArtifact), typeof(global::Server.Items.SkinnedDeerArtifact), typeof(global::Server.Items.SaddleArtifact),
                typeof(global::Server.Items.LeatherTunicArtifact), typeof(global::Server.Items.RuinedPaintingArtifact));
            RegisterFamily("Use scissors on this pile to recover 10 to 15 bones.",
                typeof(global::Server.Items.BonePile));
            RegisterFamily("Use scissors on this rib cage to recover three to five bones.",
                typeof(global::Server.Items.RibCage));
            RegisterFamily("A stack of bones can be packed into a commodity deed using an empty deed in your bank box or a secured commodity deed box.",
                typeof(global::Server.Items.Bone));
            RegisterFamily("Give the coal to a blacksmith in the Savaged Empire with an equal amount of iron ore loose in your main backpack. The smith turns each pair into a steel ingot.",
                typeof(global::Server.Items.DugUpCoal));
            RegisterFamily("Give the zinc to a blacksmith on the Island of Umber Veil with an equal amount of copper ore loose in your main backpack. The smith turns each pair into a brass ingot.",
                typeof(global::Server.Items.DugUpZinc));
            RegisterFamily("At a sky home with an installed rope, stand near its climb point and say 'climb' to use the passage. A loose rope on its own has no destination.",
                typeof(global::Server.Items.MagicalRope));
            RegisterFamily("The adventurer named on these feathers can offer them at the Golden Rangers' altar to bless eligible equipment. The ritual requires 90 base Camping or Tracking and consumes the feathers when it succeeds.",
                typeof(global::Server.Items.GoldenFeathers));
            RegisterFamily("Carry this reagent in your backpack. Research spells and scrolls that list it consume the required amount when their reagent cost is paid.",
                typeof(global::Server.Items.PegasusFeather), typeof(global::Server.Items.PhoenixFeather));
            RegisterFamily("Keep this core in your backpack with a runic clockwork assembly and the materials for its creature. Double-click the assembly to try construction. A successful build consumes the core.",
                typeof(global::Server.Items.RunicGolemInvaderPowerCore), typeof(global::Server.Items.GargoylePowerCore), typeof(global::Server.Items.DragonPowerCore),
                typeof(global::Server.Items.OverseerPowerCore), typeof(global::Server.Items.DaemonPowerCore));
            RegisterFamily("Give the obsidian to a stone crafter to sell it. Its properties show the base value before any merchant bonuses.",
                typeof(global::Server.Items.ObsidianStone));
            RegisterFamily("Keep this named quest item loose in your main backpack when a quest asks for it. If your Shinobi scroll names this item as a prize, drop it onto the scroll to learn that lesson. Turning it in consumes it.",
                typeof(global::Server.Items.SummonItems));
            RegisterFamily("A display relic awarded for a summoning quest. Its appearance and name come from the particular encounter.",
                typeof(global::Server.Items.SummonReward));
            RegisterFamily("If you find a matching champion skull brazier, double-click the empty brazier and select the skull in your backpack to offer it. A successful sacrifice takes it from your pack.",
                typeof(global::Server.Items.ChampionSkull));
            RegisterFamily("Carry these coins in your backpack when drinking from a magic pool. One possible pool effect turns lead coins into gold.",
                typeof(global::Server.Items.LeadCoin));
            RegisterFamily("Place the utensil within one pace when eating a dish that requires silverware. Keep the utensil on a nearby surface while you eat the dish from your backpack.",
                typeof(global::Server.Items.Fork), typeof(global::Server.Items.Knife), typeof(global::Server.Items.Spoon));
            RegisterFamily("This is table decoration. A merchant crate accepts it for sale. For dishes that call for silverware, place a usable silverware set beside the meal.",
                typeof(global::Server.Items.ForkLeft), typeof(global::Server.Items.ForkRight), typeof(global::Server.Items.KnifeLeft),
                typeof(global::Server.Items.KnifeRight), typeof(global::Server.Items.SpoonLeft), typeof(global::Server.Items.SpoonRight));
            RegisterFamily("Place the set within one pace of you to eat dishes that need silverware. Double-clicking a movable set separates it into a fork, knife and spoon.",
                typeof(global::Server.Items.Silverware));
            RegisterFamily("Stand within two paces of the placed anvil and a forge, then use a smithing tool to work metal.",
                typeof(global::Server.Items.RareAnvil), typeof(global::Server.Items.ColoredAnvil));
            RegisterFamily(ShrinePurpose,
                typeof(global::Server.Items.AltarGodsEast), typeof(global::Server.Items.AltarGodsSouth), typeof(global::Server.Items.AltarShrineEast),
                typeof(global::Server.Items.AltarShrineSouth), typeof(global::Server.Items.AltarStatue), typeof(global::Server.Items.AltarSea),
                typeof(global::Server.Items.AltarEvil), typeof(global::Server.Items.AltarDryad), typeof(global::Server.Items.AltarDaemon),
                typeof(global::Server.Items.AltarWizard), typeof(global::Server.Items.AltarDurama), typeof(global::Server.Items.AltarGargoyle),
                typeof(global::Server.Items.AnkhNorth), typeof(global::Server.Items.AnkhWest));
            RegisterFamily("Double-click the analyzer in your backpack and select a metal assembly to inspect. With less than 100 Tinkering, you can analyze only an assembly you made.",
                typeof(global::Server.Items.AssemblyAnalyzer));
            RegisterFamily("Carry the kit and iron ingots in your backpack. Double-click the kit and target an injured metal assembly to try to repair it with Tinkering.",
                typeof(global::Server.Items.AssemblyRepairKit));
            RegisterFamily("Double-click the civic deed in your backpack to choose a building site when its placement requirements are met. The city, site and building type govern placement.",
                typeof(global::Server.Items.CityDeed));
            RegisterFamily("Secure your shoppe in your home. Drop supported supplies onto it, then double-click it from nearby to review customers and orders. Its context menu lets you collect earned gold.",
                typeof(global::Server.Items.BaseShoppe));
            RegisterFamily("When the crop is ready, double-click it within two paces or walk onto it to pick its produce.",
                typeof(global::Server.Items.FarmableCrop));
            RegisterFamily("Double-click this label maker in your backpack. Target the tool itself to name your brewery, or target an eligible mead keg or bottle of your own make to label it.",
                typeof(global::Server.Items.BreweryLabelMaker));
            RegisterFamily("Double-click this label maker in your backpack. Target the tool itself to name your farm, or target an eligible juice keg or bottle of your own make to label it.",
                typeof(global::Server.Items.FarmLabelMaker));
            RegisterFamily("Double-click this label maker in your backpack. Target the tool itself to name your vineyard, or target an eligible wine keg or bottle of your own make to label it.",
                typeof(global::Server.Items.VinyardLabelMaker));
            RegisterFamily("Double-click this crystal to read its requirements. Add 50,000 gold and take it to a druid with two free follower slots to release the black drakkhen.",
                typeof(global::Server.Items.DrakkhenEggBlack));
            RegisterFamily("Double-click the skull to read the ritual and the four relics it calls for. A grandmaster necromancer can bring the gathered materials and payment to the Black Magic Guildmaster to raise a bonded dracolich.",
                typeof(global::Server.Items.DracolichSkull));
            RegisterFamily("Read the shard to see what it needs. Gather its listed components and gold and take it to the wizard with three free follower slots to release the bound daemon.",
                typeof(global::Server.Items.DemonPrison));
            RegisterFamily("Use your own ticket from your backpack and select another adventurer's new player ticket. Both owners can then choose a prize.",
                typeof(global::Server.Items.NewPlayerTicket));
            RegisterFamily("Double-click the package in your backpack to unwrap a Halloween costume.",
                typeof(global::Server.Items.PackedCostume));
            RegisterFamily("Use the trophy deed inside your house near a suitable wall to mount the trophy.",
                typeof(global::Server.Items.TrophyDeed));
            RegisterFamily("Double-click the rose from within two paces to pick the petals it has grown.",
                typeof(global::Server.Items.RoseOfMoon));
            RegisterFamily("Eat a petal from your backpack for 5 Strength for five minutes. Wait for the effect to wear off before eating another.",
                typeof(global::Server.Items.RoseOfMoonPetal));
            RegisterFamily("Double-click this terminal from nearby to review your medical record and choose hair and skin colors. Close the terminal to keep your current appearance.",
                typeof(global::Server.Items.ComputerDatabase));
            RegisterFamily("Double-click the kit in your backpack to unpack bandages and any medicines it contains. Opening consumes the kit.",
                typeof(global::Server.Items.FirstAidKit));
            RegisterFamily("Use the Load entry on the blowgun's menu and choose fukiya darts. With a free hand, double-click the loaded blowgun and select your target.",
                typeof(global::Server.Items.Fukiya));
            RegisterFamily("Double-click the bomb in your backpack to attempt Hiding during combat. You need 50 Ninjitsu and 10 mana. Using it consumes one bomb.",
                typeof(global::Server.Items.SmokeBomb), typeof(global::Server.Items.EggBomb));
            RegisterFamily("Double-click the kit in your backpack to select a temporary disguise. It requires 50 base Ninjitsu, Stealth, Hiding, Psychology or Snooping and a compatible form.",
                typeof(global::Server.Items.DisguiseKit));
            RegisterFamily("Double-click this deed in your backpack, then select an unbalanced ranged weapon in your pack to give it the Balanced property. Applying it uses the deed.",
                typeof(global::BalancingDeed));
            RegisterFamily("Double-click this deed in your backpack and select a ranged weapon to add 10 Velocity. Applying it consumes the deed.",
                typeof(global::Server.Items.VelocityDeed));
            RegisterFamily("Double-click the tool and select a weapon to enter a new name, up to 64 characters. Giving it a name consumes the tool. Submitting an empty name clears the custom name.",
                typeof(global::Server.Items.WeaponRenamingTool));
            RegisterFamily("Double-click the deed in your backpack and select your own unarmored swamp dragon to fit its barding. A bladed item can remove the armor.",
                typeof(global::Server.Items.DragonBardingDeed));
            RegisterFamily("Double-click the dye in your backpack to choose a shade for your existing beard. Confirm the shade to apply it and use the dye.",
                typeof(global::Server.Items.SpecialBeardDye));
            RegisterFamily("Double-click the deed in your backpack, choose a hairstyle and confirm. Applying a new style consumes the deed.",
                typeof(global::Server.Items.HairRestylingDeed));
            RegisterFamily("Double-click the contract in your backpack at a suitable location in your house to hire a barkeep. House permissions, available space and the barkeep limit apply.",
                typeof(global::Server.Items.BarkeepContract));
            RegisterFamily("Double-click the contract in your backpack while inside your own public, rental-enabled house. Choose the exact spot to rent out, then use the placed contract to set its terms.",
                typeof(global::Server.Items.VendorRentalContract));
            RegisterFamily("Double-click the egg to read its hatching requirements. Add the requested supplies and xormite, then take it to the animal expert named in the instructions with room for the new follower.",
                typeof(global::Server.Items.AlienEgg));
            RegisterFamily("Double-click the kit in your backpack and target an eligible corpse to make a trophy. You need Carpentry and boards, and a successful mount uses up the kit.",
                typeof(global::Server.Items.TaxidermyKit));
            RegisterFamily("Gather all five staff pieces in your pack. At the Moon's Core, the ritual can join them into a staff bound to its maker. It requires 80 base Magery, Necromancy or Elementalism.",
                typeof(global::Server.Items.StaffPartVenom), typeof(global::Server.Items.StaffPartCaddellite), typeof(global::Server.Items.StaffPartFire),
                typeof(global::Server.Items.StaffPartLight), typeof(global::Server.Items.StaffPartEnergy));
            RegisterFamily("This staff is bound to its maker. Equipping another adventurer's staff drains its magic and leaves broken gear. Its damage type can change as its owner strikes.",
                typeof(global::Server.Items.StaffFiveParts));
            RegisterFamily("Double-click the dye within one pace, select a shade and confirm to dye your hair and facial hair together. Applying the shade consumes the dye.",
                typeof(global::Server.Items.HairDye));
            RegisterFamily("Double-click the deed in your pack to set your character's title. Opening the text prompt consumes the deed, even if you cancel.",
                typeof(global::Server.Items.TitleChangeDeed));
            RegisterFamily("Carry this empty flask in your backpack when casting Magic Lock on an eligible creature. A successful capture fills the flask with its soul.",
                typeof(global::Server.Items.IronFlask));
            RegisterFamily("Double-click the flask in your pack outside a resting area with at least one free follower slot. Opening it breaks the flask and releases its captive as your follower.",
                typeof(global::Server.Items.IronFlaskFilled));
            RegisterFamily("Double-click the crystal to select Magery, Necromancy or Elementalism. Confirming the choice permanently resets that skill's base value to zero.",
                typeof(global::Server.Items.ForgetfulGem));
            RegisterFamily("Double-click the token in your pack to review the offer. Accepting redeems it for a soulstone fragment bound to your account and places the fragment in your bank box.",
                typeof(global::Server.Items.SoulstoneFragmentToken));
            RegisterFamily("Use the bola in your backpack while on foot to target an eligible mounted opponent and try to unseat them. In animal form you must change back first.",
                typeof(global::Server.Items.Bola));
            RegisterFamily("Equip the dagger, then double-click it and select a target to throw it. Look on the ground near the target to recover the dagger afterward.",
                typeof(global::Server.Items.ThrowingDagger));
            RegisterFamily("Double-click the firebomb in your backpack to light it, then choose a spot to throw it before the fuse runs out.",
                typeof(global::Server.Items.Firebomb));
            RegisterFamily("Wear this talisman to unlock its matching creature in the Ninjitsu Animal Form menu. Removing it ends an active animal form.",
                typeof(global::Server.Items.FerretFormTalisman), typeof(global::Server.Items.SquirrelFormTalisman), typeof(global::Server.Items.CuSidheFormTalisman),
                typeof(global::Server.Items.ReptalonFormTalisman));
            RegisterFamily("Use this rune in your pack to raise the maximum level of an eligible legendary artifact in your backpack. Follow the smith approval prompt if one is required. A successful enhancement consumes the rune.",
                typeof(global::Server.Items.LevelUpScroll));
            RegisterFamily("Double-click the tome to browse legendary artifacts. To summon one, you need 15,000 Fame, at least 15,000 positive or negative Karma, and 10,000 gold in your pack for the tribute. Summoning spends the gold and resets both Fame and Karma to zero.",
                typeof(global::Server.Items.LegendsBook));
            RegisterFamily("Use the illusionist stone from within two paces. Target the stone to cycle its color, a stack of 500 gold to add a charge, or eligible equipment in your pack to apply the color for one charge.",
                typeof(global::Server.Items.HueStone));
            RegisterFamily("With 90 base Blacksmithy, carry the oil and an oil cloth in your pack. Double-click the oil and select eligible metal equipment in your backpack. Applying the enhancement uses the oil and cloth.",
                typeof(global::Server.Items.OilAmethyst), typeof(global::Server.Items.OilEmerald), typeof(global::Server.Items.OilGarnet),
                typeof(global::Server.Items.OilIce), typeof(global::Server.Items.OilJade), typeof(global::Server.Items.OilMarble),
                typeof(global::Server.Items.OilOnyx), typeof(global::Server.Items.OilQuartz), typeof(global::Server.Items.OilRuby),
                typeof(global::Server.Items.OilSapphire), typeof(global::Server.Items.OilSilver), typeof(global::Server.Items.OilSpinel),
                typeof(global::Server.Items.OilStarRuby), typeof(global::Server.Items.OilTopaz));
            RegisterFamily("A hunting trophy. Its properties record where the creature fell and who slew it.",
                typeof(global::Server.Items.HeartOfIce), typeof(global::Server.Items.HeartOfFire), typeof(global::Server.Items.SkullMinotaur),
                typeof(global::Server.Items.SkullDinosaur), typeof(global::Server.Items.SkullWyrm), typeof(global::Server.Items.SkullGreatDragon),
                typeof(global::Server.Items.SkullDragon), typeof(global::Server.Items.SkullDemon), typeof(global::Server.Items.SkullGiant),
                typeof(global::Server.Items.DeamonHeadA), typeof(global::Server.Items.DeamonHeadB), typeof(global::Server.Items.DeamonHeadC),
                typeof(global::Server.Items.VampireHead));
        }
    }
}
