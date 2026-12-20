using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Engines.Harvest
{
    public class GraveRobbing : HarvestSystem
    {
        private static GraveRobbing m_System;

        public static GraveRobbing System
        {
            get
            {
                if (m_System == null)
                    m_System = new GraveRobbing();

                return m_System;
            }
        }

        private HarvestDefinition m_Definition;

        public HarvestDefinition Definition
        {
            get { return m_Definition; }
        }

        private GraveRobbing()
        {
            HarvestResource[] res;
            HarvestVein[] veins;

            #region GraveRobbing
            HarvestDefinition grave = new HarvestDefinition();
            grave.BankWidth = 1;
            grave.BankHeight = 1;
            grave.MinTotal = 1;
            grave.MaxTotal = 3;
            grave.MinRespawn = TimeSpan.FromMinutes(50.0);
            grave.MaxRespawn = TimeSpan.FromMinutes(70.0);
            grave.Skill = SkillName.Forensics;
            grave.Tiles = m_GraveTiles;
            grave.MaxRange = 1;
            grave.ConsumedPerHarvest = 1 * Server.Misc.MyServerSettings.Resources();
            grave.ConsumedPerIslesDreadHarvest =
                grave.ConsumedPerHarvest + (int)(grave.ConsumedPerHarvest / 2) + 2;
            grave.EffectActions = new int[] { 11 };
            grave.EffectSounds = new int[] { 0x125, 0x126 };
            grave.EffectCounts = new int[] { 1 };
            grave.EffectDelay = TimeSpan.FromSeconds(1.6);
            grave.EffectSoundDelay = TimeSpan.FromSeconds(0.9);
            grave.NoResourcesMessage = "There is nothing left to take from this grave.";
            grave.DoubleHarvestMessage = grave.NoResourcesMessage;
            grave.SuppressRepeatedFailures = true;
            grave.FailMessage = "You dig through the grave but find nothing worth taking this time.";
            grave.OutOfRangeMessage = "You must be closer to the grave.";
            grave.TimedOutOfRangeMessage = "You moved too far away to continue digging.";
            grave.PackFullMessage = "Your pack cannot hold the find. It falls at your feet.";
            grave.ToolBrokeMessage = "Your grave shovel has worn out.";

            res = new HarvestResource[]
            {
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put some bones in your backpack",
                    typeof(Bones)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rotted arm in your backpack",
                    typeof(LeftArm)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rotted arm in your backpack",
                    typeof(RightArm)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rotted torso in your backpack",
                    typeof(Torso)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rotted leg in your backpack",
                    typeof(LeftLeg)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rotted leg in your backpack",
                    typeof(RightLeg)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a bone in your backpack",
                    typeof(Bone)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a rib cage in your backpack",
                    typeof(RibCage)
                ),
                new HarvestResource(
                    000.0,
                    000.0,
                    150.0,
                    "You put a pile of bones in your backpack",
                    typeof(BonePile)
                ),
                new HarvestResource(
                    020.0,
                    010.0,
                    150.0,
                    "You put some grave dust in your backpack",
                    typeof(GraveDust)
                ),
                new HarvestResource(
                    020.0,
                    010.0,
                    150.0,
                    "You put some dirt in your backpack",
                    typeof(FertileDirt)
                ),
                new HarvestResource(
                    050.0,
                    040.0,
                    150.0,
                    "You put an unknown liquid in your backpack",
                    typeof(UnknownLiquid)
                ),
                new HarvestResource(
                    050.0,
                    040.0,
                    150.0,
                    "You put some unknown reagents in your backpack",
                    typeof(UnknownReagent)
                ),
                new HarvestResource(
                    050.0,
                    040.0,
                    150.0,
                    "You put an unknown scroll in your backpack",
                    typeof(UnknownScroll)
                )
            };

            veins = new HarvestVein[]
            {
                new HarvestVein(05.0, 0.0, res[0], res[0]),
                new HarvestVein(05.0, 0.0, res[1], res[0]),
                new HarvestVein(05.0, 0.0, res[2], res[0]),
                new HarvestVein(05.0, 0.0, res[3], res[0]),
                new HarvestVein(05.0, 0.0, res[4], res[0]),
                new HarvestVein(05.0, 0.0, res[5], res[0]),
                new HarvestVein(05.0, 0.0, res[6], res[0]),
                new HarvestVein(05.0, 0.5, res[7], res[0]),
                new HarvestVein(05.0, 0.5, res[8], res[0]),
                new HarvestVein(13.0, 0.5, res[9], res[0]),
                new HarvestVein(12.0, 0.5, res[10], res[0]),
                new HarvestVein(10.0, 0.5, res[11], res[0]),
                new HarvestVein(10.0, 0.5, res[12], res[0]),
                new HarvestVein(10.0, 0.5, res[13], res[0])
            };

            if (Core.ML)
            {
                grave.BonusResources = new BonusHarvestResource[] // cos this is mining after all
                {
                    new BonusHarvestResource(0, 78.0, null, null), //Nothing
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicVase)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicArts)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicStatue)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicWeapon)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicArmor)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicJewels)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicInstrument)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicScrolls)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicReagent)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicOrbs)),
                    new BonusHarvestResource(60, 2.0, 1074542, typeof(DDRelicBook))
                };
            }

            grave.RandomizeVeins = Core.ML;

            grave.Resources = res;
            grave.Veins = veins;

            m_Definition = grave;
            Definitions.Add(grave);
            #endregion
        }

        public override bool CheckHarvest(Mobile from, Item tool)
        {
            if (!base.CheckHarvest(from, tool))
                return false;

            if (from.Mounted)
            {
                from.SendMessage("You cannot dig graves while riding.");
                return false;
            }
            else if (from.IsBodyMod && !from.Body.IsHuman && from.RaceID < 1)
            {
                from.SendMessage("You cannot dig graves while polymorphed.");
                return false;
            }

            return true;
        }

        public override bool CheckHarvest(
            Mobile from,
            Item tool,
            HarvestDefinition def,
            object toHarvest
        )
        {
            if (!base.CheckHarvest(from, tool, def, toHarvest))
                return false;
            else if (from.Mounted)
            {
                from.SendMessage("You cannot dig graves while riding.");
                return false;
            }
            else if (from.IsBodyMod && !from.Body.IsHuman && from.RaceID < 1)
            {
                from.SendMessage("You cannot dig graves while polymorphed.");
                return false;
            }

            return true;
        }

        public override bool BeginHarvesting(Mobile from, Item tool)
        {
            if (!base.BeginHarvesting(from, tool))
                return false;

            from.SendMessage("Which grave do you want to dig up?");
            return true;
        }

        public override void OnBadHarvestTarget(Mobile from, Item tool, object toHarvest)
        {
            from.SendMessage("You cannot dig there.");
        }

        public override void OnHarvestStarted(
            Mobile from,
            Item tool,
            HarvestDefinition def,
            object toHarvest
        )
        {
            base.OnHarvestStarted(from, tool, def, toHarvest);

            if (Core.ML)
                from.RevealingAction();
        }

        private static int[] m_Offsets = new int[]
        {
            -1,
            -1,
            -1,
            0,
            -1,
            1,
            0,
            -1,
            0,
            1,
            1,
            -1,
            1,
            0,
            1,
            1
        };

        private static BaseCreature CreateGraveRaiser(int roll)
        {
            switch (roll)
            {
                case 1: return new Skeleton();
                case 2: return new Ghoul();
                case 3: return new Shade();
                case 4: return new Spectre();
                case 5: return new Wraith();
                case 6: return new BoneKnight();
                case 7: return new BoneMagi();
                case 8: return new Ghostly();
                case 9: return new Lich();
                case 10: return new LichLord();
                case 11: return new Mummy();
                case 12: return new RottingCorpse();
                case 13: return new Shade();
                case 14: return new SkeletalKnight();
                case 15: return new SkeletalWizard();
                case 16: return new SkeletalMage();
                case 17: return new Phantom();
                case 18: return new Vampire();
                case 19: return new Bodak();
                default: return new Zombie();
            }
        }

        public override void OnHarvestFinished(
            Mobile from,
            Item tool,
            HarvestDefinition def,
            HarvestVein vein,
            HarvestBank bank,
            HarvestResource resource,
            object harvested
        )
        {
            Map map = from.Map;
            Point3D loc = from.Location;

            HarvestResource res = vein.PrimaryResource;

            if (res == resource)
            {
                try
                {
                    if (from.Karma > -2459)
                    {
                        Titles.AwardKarma(from, -50, true);
                    }

                    if (Utility.RandomMinMax(1, 100) < 3) // CHECK TO SEE IF THEY WERE WITNESSED DIGGING UP A GRAVE 2%
                    {
                        int caught = 1;
                        if (from.Skills[SkillName.Hiding].Value >= 30)
                        {
                            from.SendMessage(
                                "Someone passed by, but your stealthiness has avoided you from being seen."
                            );
                            if (from.CheckSkill(SkillName.Stealth, 0, 100))
                            {
                                caught = 0;
                            }
                        }
                        if (caught > 0)
                        {
                            from.PrivateOverheadMessage(
                                MessageType.Regular,
                                1150,
                                false,
                                "Someone has spotted you in the distance!",
                                from.NetState
                            );
                            from.SendMessage("You have been reported as a criminal!");
                            from.Criminal = true;
                            Server.Items.DisguiseTimers.RemoveDisguise(from);
                        }
                    }

                    map = from.Map;

                    if (map == null)
                        return;

                    int nSpiritualism = (int)(from.Skills[SkillName.Spiritualism].Value / 10);

                    string sSaying = "";
                    switch (Utility.Random(9))
                    {
                        case 0:
                            sSaying = "Who has disturbed me!";
                            break;
                        case 1:
                            sSaying = "You dare steal from my grave?";
                            break;
                        case 2:
                            sSaying = "Those that take from me will join me!";
                            break;
                        case 3:
                            sSaying = "Your soul is now mine for the taking!";
                            break;
                        case 4:
                            sSaying = "Who dares waken me?";
                            break;
                        case 5:
                            sSaying = "Your life will be extinguished!";
                            break;
                        case 6:
                            sSaying = "Do you have no respect for the dead?";
                            break;
                        case 7:
                            sSaying = "I have been waiting to feast off the living!";
                            break;
                        case 8:
                            sSaying = "Soon you will join my legion of the dead!";
                            break;
                    }

                    if (Utility.Random(100) > nSpiritualism + 85)
                    {
                        BaseCreature spawned = CreateGraveRaiser(Utility.Random(20));
                        from.CheckSkill(SkillName.Spiritualism, 0, 100);
                        int offset = Utility.Random(8) * 2;

                        for (int i = 0; i < m_Offsets.Length; i += 2)
                        {
                            int x = from.X + m_Offsets[(offset + i) % m_Offsets.Length];
                            int y = from.Y + m_Offsets[(offset + i + 1) % m_Offsets.Length];

                            if (map.CanSpawnMobile(x, y, from.Z))
                            {
                                spawned.OnBeforeSpawn(new Point3D(x, y, from.Z), map);
                                spawned.Home = new Point3D(x, y, from.Z);
                                spawned.RangeHome = 5;
                                spawned.Title += " [Awakened]";
                                spawned.MoveToWorld(new Point3D(x, y, from.Z), map);
                                spawned.Say(sSaying);
                                spawned.ControlSlots = 666;
                                spawned.Combatant = from;
                                return;
                            }
                            else
                            {
                                int z = map.GetAverageZ(x, y);

                                if (map.CanSpawnMobile(x, y, z))
                                {
                                    spawned.OnBeforeSpawn(new Point3D(x, y, z), map);
                                    spawned.Home = new Point3D(x, y, z);
                                    spawned.RangeHome = 5;
                                    spawned.Title += " [Awakened]";
                                    spawned.MoveToWorld(new Point3D(x, y, z), map);
                                    spawned.Say(sSaying);
                                    spawned.ControlSlots = 666;
                                    spawned.Combatant = from;
                                    return;
                                }
                            }
                        }
                        spawned.OnBeforeSpawn(from.Location, from.Map);
                        spawned.Home = from.Location;
                        spawned.RangeHome = 5;
                        spawned.Title += " [Awakened]";
                        spawned.MoveToWorld(from.Location, from.Map);
                        spawned.Say(sSaying);
                        spawned.ControlSlots = 666;
                        spawned.Combatant = from;
                    }

                    int digger = (int)(from.Skills[SkillName.Forensics].Value / 10);
                    if ((2 + digger) > Utility.Random(100)) // chance to dig up a box
                    {
                        if (from.CheckSkill(SkillName.Forensics, 0, 125))
                        {
                            int roll = Utility.Random(10 + digger);
                            int level;
                            if (roll < 6)
                                level = 1;
                            else if (roll < 11)
                                level = 2;
                            else if (roll < 15)
                                level = 3;
                            else if (roll < 18)
                                level = 4;
                            else if (roll < 20)
                                level = 5;
                            else
                                level = 6;
                            GraveChest chest = new GraveChest(level, from);
                            chest.MoveToWorld(loc, map);
                            from.SendMessage("you dig up a graveyard chest.");
                        }
                    }
                }
                catch { }
            }
        }

        public static void Initialize()
        {
            Array.Sort(m_GraveTiles);
        }

        #region Tile lists
        private static int[] m_GraveTiles = new int[]
        {
            0x4ED2,
            0x4ED3,
            0x4ED4,
            0x4ED5,
            0x4ED6,
            0x4ED7,
            0x4ED8,
            0x4ED9,
            0x4EDA,
            0x4EDB,
            0x4EDC,
            0x4EDD,
            0x4EDE,
            0x4EDF,
            0x4EE0,
            0x4EE1,
            0x4EE7,
            0x5164,
            0x5165,
            0x5166,
            0x5167,
            0x5168,
            0x5169,
            0x516A,
            0x516B,
            0x516C,
            0x516D,
            0x516E,
            0x516F,
            0x5170,
            0x5171,
            0x5172,
            0x5173,
            0x5174,
            0x5175,
            0x5176,
            0x5177,
            0x5178,
            0x5170,
            0x517A,
            0x517B,
            0x517C,
            0x517D,
            0x517E,
            0x517F,
            0x5180,
            0x5181,
            0x5182,
            0x5183,
            0x2BEA,
            0x2BEB,
            0x2BEC,
            0x2BED,
            0x2BEE,
            0x2BEF,
            0x2BF0,
            0x2BF1,
            0x137A,
            0x137B,
            0x137C,
            0x137D,
            0x137F,
            0x1381,
            0x1387,
            0x1388,
            0x1389,
            0x138A,
            0x138B,
            0x138C,
            0x138D,
            0x138E
        };
        #endregion
    }
}
