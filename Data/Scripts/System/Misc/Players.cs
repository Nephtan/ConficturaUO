using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Accounting;
using Server.Commands;
using Server.Commands.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Spells.Seventh;
using Server.Targeting;

namespace Server.Misc
{
    class GetPlayerInfo
    {
        public static string GetSkillTitle(Mobile m)
        {
            bool isOriental = Server.Misc.GetPlayerInfo.OrientalPlay(m);
            bool isEvil = Server.Misc.GetPlayerInfo.EvilPlay(m);
            int isBarbaric = Server.Misc.GetPlayerInfo.BarbaricPlay(m);

            if (((PlayerMobile)m).CharacterSkill == 66)
            {
                return "Titan of Ether";
            }
            else if (m.SkillsTotal > 0)
            {
                Skill highest = GetShowingSkill(m);

                if (highest != null)
                {
                    if (highest.Value < 0.1)
                    {
                        return "Village Idiot";
                    }
                    else
                    {
                        string skillLevel = null;
                        if (highest.Value < 29.1)
                        {
                            skillLevel = "Aspiring";
                        }
                        else
                        {
                            skillLevel = GetSkillLevel(highest);
                        }

                        string skillTitle = highest.Info.Title;

                        skillTitle = Skill.CharacterTitle(
                            skillTitle,
                            m.Female,
                            m.Karma,
                            m.Skills[SkillName.Knightship].Value,
                            m.Skills[SkillName.Seafaring].Value,
                            m.Skills[SkillName.Magery].Base,
                            m.Skills[SkillName.Necromancy].Base,
                            m.Skills[SkillName.Healing].Base,
                            m.Skills[SkillName.Spiritualism].Base,
                            isBarbaric,
                            isOriental,
                            isMonk(m),
                            isSyth(m, false),
                            isJedi(m, false),
                            isJester(m),
                            isEvil
                        );

                        return String.Concat(skillLevel, " ", skillTitle);
                    }
                }
            }

            return "Village Idiot";
        }

        public static bool isMonk(Mobile m)
        {
            int points = 0;

            Spellbook book = Spellbook.FindMystic(m);
            if (book is MysticSpellbook)
            {
                MysticSpellbook tome = (MysticSpellbook)book;
                if (tome.owner == m)
                {
                    points++;
                }
            }

            if (Server.Spells.Mystic.MysticSpell.MonkNotIllegal(m))
            {
                points++;
            }

            if (points > 1)
                return true;

            return false;
        }

        public static bool isFromSpace(Mobile m)
        {
            if (((PlayerMobile)m).SkillStart == 40000)
                return true;

            return false;
        }

        public static bool isSyth(Mobile m, bool checkSword)
        {
            int points = 0;

            Spellbook book = Spellbook.FindSyth(m);
            if (book is SythSpellbook)
            {
                SythSpellbook tome = (SythSpellbook)book;
                if (tome.owner == m)
                {
                    points++;
                }
            }

            if (Server.Spells.Syth.SythSpell.SythNotIllegal(m, checkSword))
            {
                points++;
            }

            if (points > 1)
                return true;

            return false;
        }

        public static bool isJedi(Mobile m, bool checkSword)
        {
            int points = 0;

            Spellbook book = Spellbook.FindJedi(m);
            if (book is JediSpellbook)
            {
                JediSpellbook tome = (JediSpellbook)book;
                if (tome.owner == m)
                {
                    points++;
                }
            }

            if (Server.Spells.Jedi.JediSpell.JediNotIllegal(m, checkSword))
            {
                points++;
            }

            if (points > 1)
                return true;

            return false;
        }

        public static bool isJester(Mobile from)
        {
            int points = 0;

            if (from is PlayerMobile && from != null && from.Backpack != null)
            {
                foreach (Item i in from.Backpack.FindItemsByType(typeof(BagOfTricks), true))
                {
                    if (i != null)
                    {
                        points = 1;
                    }
                }

                if (
                    from.Skills[SkillName.Begging].Value > 10
                    || from.Skills[SkillName.Psychology].Value > 10
                )
                {
                    points++;
                }

                if (from.FindItemOnLayer(Layer.OuterTorso) != null)
                {
                    Item robe = from.FindItemOnLayer(Layer.OuterTorso);
                    if (
                        robe.ItemID == 0x1f9f
                        || robe.ItemID == 0x1fa0
                        || robe.ItemID == 0x4C16
                        || robe.ItemID == 0x4C17
                        || robe.ItemID == 0x2B6B
                        || robe.ItemID == 0x3162
                    )
                        points++;
                }
                if (from.FindItemOnLayer(Layer.MiddleTorso) != null)
                {
                    Item shirt = from.FindItemOnLayer(Layer.MiddleTorso);
                    if (
                        shirt.ItemID == 0x1f9f
                        || shirt.ItemID == 0x1fa0
                        || shirt.ItemID == 0x4C16
                        || shirt.ItemID == 0x4C17
                        || shirt.ItemID == 0x2B6B
                        || shirt.ItemID == 0x3162
                    )
                        points++;
                }
                if (from.FindItemOnLayer(Layer.Helm) != null)
                {
                    Item hat = from.FindItemOnLayer(Layer.Helm);
                    if (hat.ItemID == 0x171C || hat.ItemID == 0x4C15)
                        points++;
                }
                if (from.FindItemOnLayer(Layer.Shoes) != null)
                {
                    Item feet = from.FindItemOnLayer(Layer.Shoes);
                    if (feet.ItemID == 0x4C27)
                        points++;
                }
            }

            if (points > 2)
                return true;

            return false;
        }

        private static Skill GetHighestSkill(Mobile m)
        {
            Skills skills = m.Skills;

            if (!Core.AOS)
                return skills.Highest;

            Skill highest = m.Skills[SkillName.FistFighting];

            for (int i = 0; i < m.Skills.Length; ++i)
            {
                Skill check = m.Skills[i];

                if (highest == null || check.Value > highest.Value)
                    highest = check;
                else if (
                    highest != null
                    && highest.Lock != SkillLock.Up
                    && check.Lock == SkillLock.Up
                    && check.Value == highest.Value
                )
                    highest = check;
            }

            return highest;
        }

        private static string[,] m_Levels = new string[,]
        {
            { "Neophyte", "Neophyte", "Neophyte" },
            { "Novice", "Novice", "Novice" },
            { "Apprentice", "Apprentice", "Apprentice" },
            { "Journeyman", "Journeyman", "Journeyman" },
            { "Expert", "Expert", "Expert" },
            { "Adept", "Adept", "Adept" },
            { "Master", "Master", "Master" },
            { "Grandmaster", "Grandmaster", "Grandmaster" },
            { "Elder", "Tatsujin", "Shinobi" },
            { "Legendary", "Kengo", "Ka-ge" }
        };

        private static string GetSkillLevel(Skill skill)
        {
            return m_Levels[GetTableIndex(skill), GetTableType(skill)];
        }

        private static int GetTableType(Skill skill)
        {
            switch (skill.SkillName)
            {
                default:
                    return 0;
                case SkillName.Bushido:
                    return 1;
                case SkillName.Ninjitsu:
                    return 2;
            }
        }

        private static int GetTableIndex(Skill skill)
        {
            int fp = 0; // Math.Min( skill.BaseFixedPoint, 1200 );

            if (skill.Value >= 120)
            {
                fp = 9;
            }
            else if (skill.Value >= 110)
            {
                fp = 8;
            }
            else if (skill.Value >= 100)
            {
                fp = 7;
            }
            else if (skill.Value >= 90)
            {
                fp = 6;
            }
            else if (skill.Value >= 80)
            {
                fp = 5;
            }
            else if (skill.Value >= 70)
            {
                fp = 4;
            }
            else if (skill.Value >= 60)
            {
                fp = 3;
            }
            else if (skill.Value >= 50)
            {
                fp = 2;
            }
            else if (skill.Value >= 40)
            {
                fp = 1;
            }
            else
            {
                fp = 0;
            }

            return fp;

            // return (fp - 300) / 100;
        }

        private static Skill GetShowingSkill(Mobile m)
        {
            Skill skill = GetHighestSkill(m);

            int NskillShow = ((PlayerMobile)m).CharacterSkill;

            if (NskillShow > 0)
            {
                if (NskillShow == 1)
                {
                    skill = m.Skills[SkillName.Alchemy];
                }
                else if (NskillShow == 2)
                {
                    skill = m.Skills[SkillName.Anatomy];
                }
                else if (NskillShow == 3)
                {
                    skill = m.Skills[SkillName.Druidism];
                }
                else if (NskillShow == 4)
                {
                    skill = m.Skills[SkillName.Taming];
                }
                else if (NskillShow == 5)
                {
                    skill = m.Skills[SkillName.Marksmanship];
                }
                else if (NskillShow == 6)
                {
                    skill = m.Skills[SkillName.ArmsLore];
                }
                else if (NskillShow == 7)
                {
                    skill = m.Skills[SkillName.Begging];
                }
                else if (NskillShow == 8)
                {
                    skill = m.Skills[SkillName.Blacksmith];
                }
                else if (NskillShow == 9)
                {
                    skill = m.Skills[SkillName.Bushido];
                }
                else if (NskillShow == 10)
                {
                    skill = m.Skills[SkillName.Camping];
                }
                else if (NskillShow == 11)
                {
                    skill = m.Skills[SkillName.Carpentry];
                }
                else if (NskillShow == 12)
                {
                    skill = m.Skills[SkillName.Cartography];
                }
                else if (NskillShow == 13)
                {
                    skill = m.Skills[SkillName.Knightship];
                }
                else if (NskillShow == 14)
                {
                    skill = m.Skills[SkillName.Cooking];
                }
                else if (NskillShow == 15)
                {
                    skill = m.Skills[SkillName.Searching];
                }
                else if (NskillShow == 16)
                {
                    skill = m.Skills[SkillName.Discordance];
                }
                else if (NskillShow == 17)
                {
                    skill = m.Skills[SkillName.Psychology];
                }
                else if (NskillShow == 18)
                {
                    skill = m.Skills[SkillName.Fencing];
                }
                else if (NskillShow == 19)
                {
                    skill = m.Skills[SkillName.Seafaring];
                }
                else if (NskillShow == 20)
                {
                    skill = m.Skills[SkillName.Bowcraft];
                }
                else if (NskillShow == 21)
                {
                    skill = m.Skills[SkillName.Focus];
                }
                else if (NskillShow == 22)
                {
                    skill = m.Skills[SkillName.Forensics];
                }
                else if (NskillShow == 23)
                {
                    skill = m.Skills[SkillName.Healing];
                }
                else if (NskillShow == 24)
                {
                    skill = m.Skills[SkillName.Herding];
                }
                else if (NskillShow == 25)
                {
                    skill = m.Skills[SkillName.Hiding];
                }
                else if (NskillShow == 26)
                {
                    skill = m.Skills[SkillName.Inscribe];
                }
                else if (NskillShow == 27)
                {
                    skill = m.Skills[SkillName.Mercantile];
                }
                else if (NskillShow == 28)
                {
                    skill = m.Skills[SkillName.Lockpicking];
                }
                else if (NskillShow == 29)
                {
                    skill = m.Skills[SkillName.Lumberjacking];
                }
                else if (NskillShow == 30)
                {
                    skill = m.Skills[SkillName.Bludgeoning];
                }
                else if (NskillShow == 31)
                {
                    skill = m.Skills[SkillName.Magery];
                }
                else if (NskillShow == 32)
                {
                    skill = m.Skills[SkillName.MagicResist];
                }
                else if (NskillShow == 33)
                {
                    skill = m.Skills[SkillName.Meditation];
                }
                else if (NskillShow == 34)
                {
                    skill = m.Skills[SkillName.Mining];
                }
                else if (NskillShow == 35)
                {
                    skill = m.Skills[SkillName.Musicianship];
                }
                else if (NskillShow == 36)
                {
                    skill = m.Skills[SkillName.Necromancy];
                }
                else if (NskillShow == 37)
                {
                    skill = m.Skills[SkillName.Ninjitsu];
                }
                else if (NskillShow == 38)
                {
                    skill = m.Skills[SkillName.Parry];
                }
                else if (NskillShow == 39)
                {
                    skill = m.Skills[SkillName.Peacemaking];
                }
                else if (NskillShow == 40)
                {
                    skill = m.Skills[SkillName.Poisoning];
                }
                else if (NskillShow == 41)
                {
                    skill = m.Skills[SkillName.Provocation];
                }
                else if (NskillShow == 42)
                {
                    skill = m.Skills[SkillName.RemoveTrap];
                }
                else if (NskillShow == 43)
                {
                    skill = m.Skills[SkillName.Snooping];
                }
                else if (NskillShow == 44)
                {
                    skill = m.Skills[SkillName.Spiritualism];
                }
                else if (NskillShow == 45)
                {
                    skill = m.Skills[SkillName.Stealing];
                }
                else if (NskillShow == 46)
                {
                    skill = m.Skills[SkillName.Stealth];
                }
                else if (NskillShow == 47)
                {
                    skill = m.Skills[SkillName.Swords];
                }
                else if (NskillShow == 48)
                {
                    skill = m.Skills[SkillName.Tactics];
                }
                else if (NskillShow == 49)
                {
                    skill = m.Skills[SkillName.Tailoring];
                }
                else if (NskillShow == 50)
                {
                    skill = m.Skills[SkillName.Tasting];
                }
                else if (NskillShow == 51)
                {
                    skill = m.Skills[SkillName.Tinkering];
                }
                else if (NskillShow == 52)
                {
                    skill = m.Skills[SkillName.Tracking];
                }
                else if (NskillShow == 53)
                {
                    skill = m.Skills[SkillName.Veterinary];
                }
                else if (NskillShow == 54)
                {
                    skill = m.Skills[SkillName.FistFighting];
                }
                else if (NskillShow == 55)
                {
                    skill = m.Skills[SkillName.Elementalism];
                }
                else
                {
                    skill = GetHighestSkill(m);
                }
            }

            return skill;
        }

        public static string GetNPCGuild(Mobile m)
        {
            string GuildTitle = "";

            if (m is PlayerMobile)
            {
                PlayerMobile pm = (PlayerMobile)m;

                if (pm.Profession == 1 && m.RaceID < 1)
                {
                    GuildTitle = " & Fugitive";
                }
                else if (pm.NpcGuild == NpcGuild.MagesGuild)
                {
                    GuildTitle = " of the Wizards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.WarriorsGuild)
                {
                    GuildTitle = " of the Warriors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ThievesGuild)
                {
                    GuildTitle = " of the Thieves Guild";
                }
                else if (pm.NpcGuild == NpcGuild.RangersGuild)
                {
                    GuildTitle = " of the Rangers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.HealersGuild)
                {
                    GuildTitle = " of the Healers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MinersGuild)
                {
                    GuildTitle = " of the Miners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MerchantsGuild)
                {
                    GuildTitle = " of the Merchants Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TinkersGuild)
                {
                    GuildTitle = " of the Tinkers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TailorsGuild)
                {
                    GuildTitle = " of the Tailors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.FishermensGuild)
                {
                    GuildTitle = " of the Mariners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BardsGuild)
                {
                    GuildTitle = " of the Bards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BlacksmithsGuild)
                {
                    GuildTitle = " of the Blacksmiths Guild";
                }
                else if (pm.NpcGuild == NpcGuild.NecromancersGuild)
                {
                    GuildTitle = " of the Black Magic Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AlchemistsGuild)
                {
                    GuildTitle = " of the Alchemists Guild";
                }
                else if (pm.NpcGuild == NpcGuild.DruidsGuild)
                {
                    GuildTitle = " of the Druids Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ArchersGuild)
                {
                    GuildTitle = " of the Archers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CarpentersGuild)
                {
                    GuildTitle = " of the Carpenters Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CartographersGuild)
                {
                    GuildTitle = " of the Cartographers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.LibrariansGuild)
                {
                    GuildTitle = " of the Librarians Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CulinariansGuild)
                {
                    GuildTitle = " of the Culinary Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AssassinsGuild)
                {
                    GuildTitle = " of the Assassins Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ElementalGuild)
                {
                    GuildTitle = " of the Elemental Guild";
                }
                else if (pm.NpcGuild == NpcGuild.JestersGuild)
                {
                    GuildTitle = " of the Jesters Guild";
                }
            }
            else if (m is BaseVendor)
            {
                BaseVendor pm = (BaseVendor)m;

                if (pm.NpcGuild == NpcGuild.MagesGuild)
                {
                    GuildTitle = "Wizards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.WarriorsGuild)
                {
                    GuildTitle = "Warriors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ThievesGuild)
                {
                    GuildTitle = "Thieves Guild";
                }
                else if (pm.NpcGuild == NpcGuild.RangersGuild)
                {
                    GuildTitle = "Rangers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.HealersGuild)
                {
                    GuildTitle = "Healers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MinersGuild)
                {
                    GuildTitle = "Miners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MerchantsGuild)
                {
                    GuildTitle = "Merchants Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TinkersGuild)
                {
                    GuildTitle = "Tinkers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TailorsGuild)
                {
                    GuildTitle = "Tailors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.FishermensGuild)
                {
                    GuildTitle = "Mariners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BardsGuild)
                {
                    GuildTitle = "Bards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BlacksmithsGuild)
                {
                    GuildTitle = "Blacksmiths Guild";
                }
                else if (pm.NpcGuild == NpcGuild.NecromancersGuild)
                {
                    GuildTitle = "Black Magic Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AlchemistsGuild)
                {
                    GuildTitle = "Alchemists Guild";
                }
                else if (pm.NpcGuild == NpcGuild.DruidsGuild)
                {
                    GuildTitle = "Druids Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ArchersGuild)
                {
                    GuildTitle = "Archers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CarpentersGuild)
                {
                    GuildTitle = "Carpenters Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CartographersGuild)
                {
                    GuildTitle = "Cartographers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.LibrariansGuild)
                {
                    GuildTitle = "Librarians Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CulinariansGuild)
                {
                    GuildTitle = "Culinary Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AssassinsGuild)
                {
                    GuildTitle = "Assassins Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ElementalGuild)
                {
                    GuildTitle = "Elemental Guild";
                }
                else if (pm.NpcGuild == NpcGuild.JestersGuild)
                {
                    GuildTitle = " of the Jesters Guild";
                }
            }
            return GuildTitle;
        }

        public static string GetStatusGuild(Mobile m)
        {
            string GuildTitle = "";

            if (m is PlayerMobile)
            {
                PlayerMobile pm = (PlayerMobile)m;

                if (pm.Profession == 1)
                {
                    GuildTitle = "The Fugitive";
                }
                else if (pm.NpcGuild == NpcGuild.MagesGuild)
                {
                    GuildTitle = "The Wizards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.WarriorsGuild)
                {
                    GuildTitle = "The Warriors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ThievesGuild)
                {
                    GuildTitle = "The Thieves Guild";
                }
                else if (pm.NpcGuild == NpcGuild.RangersGuild)
                {
                    GuildTitle = "The Rangers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.HealersGuild)
                {
                    GuildTitle = "The Healers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MinersGuild)
                {
                    GuildTitle = "The Miners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.MerchantsGuild)
                {
                    GuildTitle = "The Merchants Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TinkersGuild)
                {
                    GuildTitle = "The Tinkers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.TailorsGuild)
                {
                    GuildTitle = "The Tailors Guild";
                }
                else if (pm.NpcGuild == NpcGuild.FishermensGuild)
                {
                    GuildTitle = "The Mariners Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BardsGuild)
                {
                    GuildTitle = "The Bards Guild";
                }
                else if (pm.NpcGuild == NpcGuild.BlacksmithsGuild)
                {
                    GuildTitle = "The Blacksmiths Guild";
                }
                else if (pm.NpcGuild == NpcGuild.NecromancersGuild)
                {
                    GuildTitle = "The Black Magic Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AlchemistsGuild)
                {
                    GuildTitle = "The Alchemists Guild";
                }
                else if (pm.NpcGuild == NpcGuild.DruidsGuild)
                {
                    GuildTitle = "The Druids Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ArchersGuild)
                {
                    GuildTitle = "The Archers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CarpentersGuild)
                {
                    GuildTitle = "The Carpenters Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CartographersGuild)
                {
                    GuildTitle = "The Cartographers Guild";
                }
                else if (pm.NpcGuild == NpcGuild.LibrariansGuild)
                {
                    GuildTitle = "The Librarians Guild";
                }
                else if (pm.NpcGuild == NpcGuild.CulinariansGuild)
                {
                    GuildTitle = "The Culinary Guild";
                }
                else if (pm.NpcGuild == NpcGuild.AssassinsGuild)
                {
                    GuildTitle = "The Assassins Guild";
                }
                else if (pm.NpcGuild == NpcGuild.ElementalGuild)
                {
                    GuildTitle = "The Elemental Guild";
                }
                else if (pm.NpcGuild == NpcGuild.JestersGuild)
                {
                    GuildTitle = " of the Jesters Guild";
                }
            }
            return GuildTitle;
        }

        public static int GetPlayerLevel(Mobile m)
        {
            return CharacterLevelService.GetOverallLevel(m);
        }

        public static int GetPlayerDifficulty(Mobile m)
        {
            int difficulty = 0;
            int level = GetPlayerLevel(m);

            if (level >= 95)
            {
                difficulty = 4;
            }
            else if (level >= 75)
            {
                difficulty = 3;
            }
            else if (level >= 50)
            {
                difficulty = 2;
            }
            else if (level >= 25)
            {
                difficulty = 1;
            }

            return difficulty;
        }

        public static int GetResurrectCost(Mobile m)
        {
            int fame = m.Fame;
            if (fame > 15000)
            {
                fame = 15000;
            }
            int karma = m.Karma * -1;
            if (karma > 15000)
            {
                karma = 15000;
            }

            int skills = m.Skills.Total;
            if (skills > 10000)
            {
                skills = 10000;
            }
            skills = (int)(1.5 * skills); // UP TO 15,000

            int stats = m.RawStr + m.RawDex + m.RawInt;
            if (stats > 250)
            {
                stats = 250;
            }
            stats = 60 * stats; // UP TO 15,000

            int level = (int)((fame + karma + skills + stats) / 600);
            level = (int)((level - 10) * 1.12);

            if (level < 1)
            {
                level = 1;
            }
            if (level > 100)
            {
                level = 100;
            }

            level = (level * 20);

            if (m.Skills.Total <= 2000)
            {
                level = 0;
            }
            if ((m.RawStr + m.RawDex + m.RawInt) <= 90)
            {
                level = 0;
            }

            if (((PlayerMobile)m).Profession == 1)
            {
                level = level * 2;
            }
            else if (GetPlayerInfo.isFromSpace(m))
            {
                level = level * 3;
            }

            return level;
        }

        public static string GetTodaysDate()
        {
            string sYear = DateTime.Now.Year.ToString();
            string sMonth = DateTime.Now.Month.ToString();
            string sMonthName = "January";
            if (sMonth == "2")
            {
                sMonthName = "February";
            }
            else if (sMonth == "3")
            {
                sMonthName = "March";
            }
            else if (sMonth == "4")
            {
                sMonthName = "April";
            }
            else if (sMonth == "5")
            {
                sMonthName = "May";
            }
            else if (sMonth == "6")
            {
                sMonthName = "June";
            }
            else if (sMonth == "7")
            {
                sMonthName = "July";
            }
            else if (sMonth == "8")
            {
                sMonthName = "August";
            }
            else if (sMonth == "9")
            {
                sMonthName = "September";
            }
            else if (sMonth == "10")
            {
                sMonthName = "October";
            }
            else if (sMonth == "11")
            {
                sMonthName = "November";
            }
            else if (sMonth == "12")
            {
                sMonthName = "December";
            }
            string sDay = DateTime.Now.Day.ToString();
            string sHour = DateTime.Now.Hour.ToString();
            string sMinute = DateTime.Now.Minute.ToString();
            string sSecond = DateTime.Now.Second.ToString();

            if (sHour.Length == 1)
            {
                sHour = "0" + sHour;
            }
            if (sMinute.Length == 1)
            {
                sMinute = "0" + sMinute;
            }
            if (sSecond.Length == 1)
            {
                sSecond = "0" + sSecond;
            }

            string sDateString =
                sMonthName + " " + sDay + ", " + sYear + " at " + sHour + ":" + sMinute;

            return sDateString;
        }

        public static bool LuckyPlayer(int luck)
        {
            if (luck <= 0)
                return false;

            if (luck > 2000)
                luck = 2000;

            int clover = (int)(luck * 0.04); // RETURNS A MAX OF 80%

            if (clover >= Utility.RandomMinMax(1, 100))
                return true;

            return false;
        }

        public static bool LuckyKiller(int luck)
        {
            if (luck <= 0)
                return false;

            if (luck > 2000)
                luck = 2000;

            int clover = (int)(luck * 0.02) + 10; // RETURNS A MAX OF 50%

            if (clover >= Utility.RandomMinMax(1, 100))
                return true;

            return false;
        }

        public static bool EvilPlayer(Mobile m)
        {
            if (m is BaseCreature)
                m = ((BaseCreature)m).GetMaster();

            if (m is PlayerMobile)
            {
                if (m.AccessLevel > AccessLevel.Player)
                    return true;

                if (m.Skills[SkillName.Necromancy].Base >= 50.0 && m.Karma < 0) // NECROMANCERS
                    return true;

                if (m.Skills[SkillName.Forensics].Base >= 80.0 && m.Karma < 0) // UNDERTAKERS
                    return true;

                if (m.Skills[SkillName.Knightship].Base >= 50.0 && m.Karma <= -5000) // DEATH KNIGHTS
                    return true;

                if (
                    m.Skills[SkillName.Psychology].Base >= 50.0
                    && m.Skills[SkillName.Swords].Base >= 50.0
                    && m.Karma <= -5000
                    && Server.Misc.GetPlayerInfo.isSyth(m, false)
                ) // SYTH
                    return true;

                if (Server.Items.BaseRace.IsRavendarkCreature(m)) // EVIL UNDEAD CREATURE PLAYERS
                    return true;
            }

            return false;
        }

        public static string GetWantedStatus(Mobile m)
        {
            string warning = "";
            string safe = "";
            bool umbra = true;

            if (m is PlayerMobile)
            {
                if (((PlayerMobile)m).Profession == 1 || m.Kills > 0)
                {
                    warning = warning + "You are wanted for your murderous deeds! ";
                    umbra = false;
                }
                else if (m.Criminal)
                {
                    warning = warning + "You are being sought as a criminal right now. ";
                    umbra = false;
                }
                if (
                    m is PlayerMobile
                    && (m.Karma < 2500 || m.Fame < 2500)
                    && Server.Items.BaseRace.IsEvil(m)
                )
                {
                    warning =
                        warning
                        + "You are considered by most to be a vile creature and not welcome in many settlements. ";
                }
                if (
                    m is PlayerMobile
                    && m.Karma <= -5000
                    && m.Skills[SkillName.Knightship].Base >= 50
                )
                {
                    warning =
                        warning + "You are a death knight, which is feared amongst the land. ";
                }
                if (
                    m is PlayerMobile
                    && m.Karma <= -5000
                    && m.Skills[SkillName.Psychology].Base >= 50
                    && Server.Misc.GetPlayerInfo.isSyth(m, false)
                )
                {
                    warning = warning + "You are a syth, and are not welcome in most settlements. ";
                }

                if (DisguiseTimers.IsDisguised(m) && warning != "")
                    warning =
                        warning
                        + "You could probably sneak into settlements, however, since you will not be recognized.";
                else if (!m.CanBeginAction(typeof(PolymorphSpell)) && warning != "")
                    warning =
                        warning
                        + "You could probably sneak into settlements, however, since you will not be recognized.";

                safe = "<BR><BR>SAFE PLACES:<BR>";
                safe = safe + "<BR>Anchor Rock Port";
                safe = safe + "<BR>Bank";
                safe = safe + "<BR>Black Magic Guild";
                safe = safe + "<BR>Dojo";
                safe = safe + "<BR>Druid Glade";
                safe = safe + "<BR>Forgotten Lighthouse";
                safe = safe + "<BR>Inn";
                safe = safe + "<BR>Kraken Reef Port";
                safe = safe + "<BR>Lankhmar Lighthouse";
                safe = safe + "<BR>Lyceum";
                safe = safe + "<BR>Nightwood Fort";
                safe = safe + "<BR>Port of Shadows";
                safe = safe + "<BR>Ravendark Village";
                safe = safe + "<BR>Savage Sea Port";
                safe = safe + "<BR>Serpent Sail Port";
                safe = safe + "<BR>Stonewall Fort";
                safe = safe + "<BR>Tavern";
                safe = safe + "<BR>Tenebrae Fort";
                safe = safe + "<BR>Thieves Guild";
                if (umbra)
                {
                    safe = safe + "<BR>Umbra Undercity";
                }
                safe = safe + "<BR>Wizards Guild";
                safe = safe + "<BR>Xardok's Castle";

                if (warning != "")
                {
                    warning = warning + safe;
                }
            }

            if (warning == "")
            {
                warning = "You are not wanted for any crimes.";
            }

            return warning;
        }

        public static bool IsWanted(Mobile m)
        {
            bool wanted = false;

            if (m is PlayerMobile)
            {
                if (((PlayerMobile)m).Profession == 1 || m.Kills > 0)
                    wanted = true;
                else if (
                    m is PlayerMobile
                    && (m.Karma < 2500 || m.Fame < 2500)
                    && Server.Items.BaseRace.IsEvil(m)
                )
                    wanted = true;
                else if (
                    m is PlayerMobile
                    && m.Karma <= -5000
                    && m.Skills[SkillName.Knightship].Base >= 50
                )
                    wanted = true;
                else if (
                    m is PlayerMobile
                    && m.Karma <= -5000
                    && m.Skills[SkillName.Psychology].Base >= 50
                    && Server.Misc.GetPlayerInfo.isSyth(m, false)
                )
                    wanted = true;
                else if (m.Criminal)
                    wanted = true;
            }
            return wanted;
        }

        public static int LuckyPlayerArtifacts(int luck)
        {
            if (luck > 2000)
                luck = 2000;

            int clover = (int)(luck * 0.005); // RETURNS A MAX OF 10

            return clover;
        }

        public static bool OrientalPlay(Mobile m)
        {
            if (m != null && m is PlayerMobile)
            {
                if (((PlayerMobile)m).CharacterOriental == 1)
                    return true;
            }
            else if (m != null && m is BaseCreature)
            {
                Mobile killer = m.LastKiller;
                if (killer is BaseCreature)
                {
                    BaseCreature bc_killer = (BaseCreature)killer;
                    if (bc_killer.Summoned)
                    {
                        if (bc_killer.SummonMaster != null)
                            killer = bc_killer.SummonMaster;
                    }
                    else if (bc_killer.Controlled)
                    {
                        if (bc_killer.ControlMaster != null)
                            killer = bc_killer.ControlMaster;
                    }
                    else if (bc_killer.BardProvoked)
                    {
                        if (bc_killer.BardMaster != null)
                            killer = bc_killer.BardMaster;
                    }
                }

                if (killer != null && killer is PlayerMobile)
                {
                    if (((PlayerMobile)killer).CharacterOriental == 1)
                        return true;
                }
                else
                {
                    Mobile hitter = m.FindMostRecentDamager(true);
                    if (hitter is BaseCreature)
                    {
                        BaseCreature bc_killer = (BaseCreature)hitter;
                        if (bc_killer.Summoned)
                        {
                            if (bc_killer.SummonMaster != null)
                                hitter = bc_killer.SummonMaster;
                        }
                        else if (bc_killer.Controlled)
                        {
                            if (bc_killer.ControlMaster != null)
                                hitter = bc_killer.ControlMaster;
                        }
                        else if (bc_killer.BardProvoked)
                        {
                            if (bc_killer.BardMaster != null)
                                hitter = bc_killer.BardMaster;
                        }
                    }

                    if (hitter != null && hitter is PlayerMobile)
                    {
                        if (((PlayerMobile)hitter).CharacterOriental == 1)
                            return true;
                    }
                }
            }

            return false;
        }

        public static int BarbaricPlay(Mobile m)
        {
            if (m != null && m is PlayerMobile)
            {
                if (((PlayerMobile)m).CharacterBarbaric > 0)
                    return ((PlayerMobile)m).CharacterBarbaric;
            }

            return 0;
        }

        public static bool EvilPlay(Mobile m)
        {
            if (m != null && m is PlayerMobile)
            {
                if (((PlayerMobile)m).CharacterEvil == 1)
                    return true;
            }
            else if (m != null && m is BaseCreature)
            {
                Mobile killer = m.LastKiller;
                if (killer is BaseCreature)
                {
                    BaseCreature bc_killer = (BaseCreature)killer;
                    if (bc_killer.Summoned)
                    {
                        if (bc_killer.SummonMaster != null)
                            killer = bc_killer.SummonMaster;
                    }
                    else if (bc_killer.Controlled)
                    {
                        if (bc_killer.ControlMaster != null)
                            killer = bc_killer.ControlMaster;
                    }
                    else if (bc_killer.BardProvoked)
                    {
                        if (bc_killer.BardMaster != null)
                            killer = bc_killer.BardMaster;
                    }
                }

                if (killer != null && killer is PlayerMobile)
                {
                    if (((PlayerMobile)killer).CharacterEvil == 1)
                        return true;
                }
                else
                {
                    Mobile hitter = m.FindMostRecentDamager(true);
                    if (hitter is BaseCreature)
                    {
                        BaseCreature bc_killer = (BaseCreature)hitter;
                        if (bc_killer.Summoned)
                        {
                            if (bc_killer.SummonMaster != null)
                                hitter = bc_killer.SummonMaster;
                        }
                        else if (bc_killer.Controlled)
                        {
                            if (bc_killer.ControlMaster != null)
                                hitter = bc_killer.ControlMaster;
                        }
                        else if (bc_killer.BardProvoked)
                        {
                            if (bc_killer.BardMaster != null)
                                hitter = bc_killer.BardMaster;
                        }
                    }

                    if (hitter != null && hitter is PlayerMobile)
                    {
                        if (((PlayerMobile)hitter).CharacterEvil == 1)
                            return true;
                    }
                }
            }

            return false;
        }

        public static int GetWealth(Mobile from, int pack)
        {
            int wealth = 0;

            Container bank = from.FindBankNoCreate();
            if (pack > 0)
            {
                bank = from.Backpack;
            }

            if (bank != null)
            {
                Item[] gold = bank.FindItemsByType(typeof(Gold));
                Item[] checks = bank.FindItemsByType(typeof(BankCheck));
                Item[] silver = bank.FindItemsByType(typeof(DDSilver));
                Item[] copper = bank.FindItemsByType(typeof(DDCopper));
                Item[] xormite = bank.FindItemsByType(typeof(DDXormite));
                Item[] jewels = bank.FindItemsByType(typeof(DDJewels));
                Item[] crystals = bank.FindItemsByType(typeof(Crystals));
                Item[] gems = bank.FindItemsByType(typeof(DDGemstones));
                Item[] nuggets = bank.FindItemsByType(typeof(DDGoldNuggets));

                for (int i = 0; i < gold.Length; ++i)
                    wealth += gold[i].Amount;

                for (int i = 0; i < checks.Length; ++i)
                    wealth += ((BankCheck)checks[i]).Worth;

                for (int i = 0; i < silver.Length; ++i)
                    wealth += (int)Math.Floor((decimal)(silver[i].Amount / 5));

                for (int i = 0; i < copper.Length; ++i)
                    wealth += (int)Math.Floor((decimal)(copper[i].Amount / 10));

                for (int i = 0; i < xormite.Length; ++i)
                    wealth += (xormite[i].Amount) * 3;

                for (int i = 0; i < crystals.Length; ++i)
                    wealth += (crystals[i].Amount) * 5;

                for (int i = 0; i < jewels.Length; ++i)
                    wealth += (jewels[i].Amount) * 2;

                for (int i = 0; i < gems.Length; ++i)
                    wealth += (gems[i].Amount) * 2;

                for (int i = 0; i < nuggets.Length; ++i)
                    wealth += (nuggets[i].Amount);
            }

            return wealth;
        }
    }
}

namespace Server.Gumps
{
    public class StatsGump : Gump
    {
        public int m_Origin;

        private readonly StatusValues m_Values;
        private RefreshSession m_Refresh;

        public static void Initialize()
        {
            CommandSystem.Register(
                "status",
                AccessLevel.Player,
                new CommandEventHandler(MyStats_OnCommand)
            );
        }

        public static void Register(string command, AccessLevel access, CommandEventHandler handler)
        {
            CommandSystem.Register(command, access, handler);
        }

        [Usage("status")]
        [Description("Opens Stats Gump.")]
        public static void MyStats_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;
            from.CloseGump(typeof(StatsGump));
            from.SendGump(new StatsGump(from, from, 0));
        }

        public StatsGump(Mobile viewer, Mobile subject, int origin)
            : this(origin, new StatusValues(viewer, subject))
        {
            if (origin == 0)
                viewer.SendSound(0x4A);

            // Inspecting someone else with a book or spell grants a one-time view.
            if (viewer == subject && viewer.NetState != null)
            {
                m_Refresh = new RefreshSession(viewer.NetState, this);
            }
        }

        private StatsGump(int origin, StatusValues values)
            : base(50, 50)
        {
            m_Origin = origin;
            m_Values = values;

            int art = 11420;
            string accent = "#E8CE86";
            if (origin == 1)
            {
                art = 11417;
                accent = "#E8BD95";
            }
            else if (origin == 2)
            {
                art = 11419;
                accent = "#E2B8E2";
            }

            Resizable = false;
            AddPage(0);
            AddImage(1, 1, art, values.Hue);

            AddStatusText(19, 12, 623, accent, "<B>Status</B>  /  " + values.Heading);
            AddButton(667, 12, 4017, 4017, 0, GumpButtonType.Reply, 0);

            AddPanel(12, "Character", accent);
            AddPanel(243, "Recovery and supplies", accent);
            AddPanel(474, "Combat and casting", accent);
            foreach (StatusRow row in values.Rows)
                AddRow(row.X, row.Index, row.Label, row.Value, row.Help);

            AddButton(20, 402, 4011, 4011, 666, GumpButtonType.Reply, 0);
            bool wanted = values.Wanted;
            AddStatusText(60, 406, 106, wanted ? "#FFA899" : "#ADDFBA", wanted ? "Guilty" : "Innocent");
            AddStatusText(185, 406, 500, "#F3EADB", "Hover a name or value for its limits and bonuses.");
        }

        private const int PanelWidth = 222;
        private const int LabelWidth = 96;
        private const int FirstRowY = 78;
        private const int RowHeight = 24;

        private void AddPanel(int x, string title, string accent)
        {
            AddImageTiled(x, 45, PanelWidth, 347, 2624);
            AddStatusText(x + 8, 51, PanelWidth - 16, accent, "<B>" + title + "</B>");
        }

        private void AddStatusText(int x, int y, int width, string color, string html)
        {
            AddHtml(x, y, width, 21, "<BASEFONT COLOR=" + color + ">" + html + "</BASEFONT>", false, false);
        }

        private void AddRow(int x, int index, string label, string value, string help)
        {
            int y = FirstRowY + index * RowHeight;
            AddStatusText(x + 6, y, LabelWidth, "#E2DACB", label);
            Add(new StatusTooltip(help));
            AddStatusText(x + 6 + LabelWidth, y, PanelWidth - LabelWidth - 12, "#FFFFFF",
                "<DIV ALIGN=RIGHT>" + value + "</DIV>");
            Add(new StatusTooltip(help));
        }

        private static string WithCap(int value, int cap, string unit)
        {
            return value + unit + CapSuffix(cap + unit);
        }

        private static string CapSuffix(string limit)
        {
            return "<BASEFONT COLOR=#C4BAC0> / " + limit + "</BASEFONT>";
        }

        private sealed class RefreshTimer : Timer
        {
            public static readonly RefreshTimer Instance = new RefreshTimer();

            // A full rotation takes 896 ms, leaving room for timer and transport latency.
            private const int GroupCount = 16;
            private const int GroupIntervalMs = 56;
            private readonly List<RefreshSession>[] m_Groups = new List<RefreshSession>[GroupCount];
            private readonly System.Diagnostics.Stopwatch m_Clock = System.Diagnostics.Stopwatch.StartNew();
            private int m_Count, m_NextGroup, m_NextAssignment;
            private long m_NextDue;

            private RefreshTimer()
                : base(TimeSpan.Zero, TimeSpan.FromMilliseconds(25))
            {
                for (int i = 0; i < m_Groups.Length; ++i)
                    m_Groups[i] = new List<RefreshSession>();
            }

            public List<RefreshSession> Register(RefreshSession session)
            {
                int group = m_NextAssignment;
                for (int i = 1; i < GroupCount && m_Groups[group].Count > 0; ++i)
                {
                    int other = (m_NextAssignment + i) % GroupCount;
                    if (m_Groups[other].Count < m_Groups[group].Count)
                        group = other;
                }

                m_NextAssignment = (group + 1) % GroupCount;
                m_Groups[group].Add(session);
                if (++m_Count == 1)
                {
                    m_NextGroup = group;
                    m_NextDue = m_Clock.ElapsedMilliseconds + GroupIntervalMs;
                    Start();
                }
                return m_Groups[group];
            }

            public void Remove(RefreshSession session, List<RefreshSession> group)
            {
                if (group.Remove(session) && --m_Count == 0)
                    Stop();
            }

            protected override void OnTick()
            {
                long now = m_Clock.ElapsedMilliseconds;
                if (m_Count == 0 || now < m_NextDue)
                    return;

                // After a delayed server slice, resume one group at a time.
                if (now - m_NextDue >= GroupIntervalMs)
                    m_NextDue = now;
                m_NextDue += GroupIntervalMs;
                List<RefreshSession> group = m_Groups[m_NextGroup];
                m_NextGroup = (m_NextGroup + 1) % GroupCount;
                for (int i = group.Count - 1; i >= 0; --i)
                    group[i].Refresh();
            }
        }

        private sealed class RefreshSession
        {
            private readonly NetState m_State;
            private readonly List<RefreshSession> m_Group;
            private StatsGump m_Current;
            private int m_Checks;

            public RefreshSession(NetState state, StatsGump current)
            {
                m_State = state;
                m_Current = current;
                m_Group = RefreshTimer.Instance.Register(this);
            }

            public void Stop()
            {
                RefreshTimer.Instance.Remove(this, m_Group);
            }

            public void Refresh()
            {
                Mobile viewer = m_State.Mobile;
                if (!m_State.Running || viewer == null || viewer.Deleted || viewer.NetState != m_State
                    || viewer.FindGump(typeof(StatsGump)) != m_Current)
                {
                    Stop();
                    return;
                }

                // Title, level and bank balance can traverse skills or nested inventory.
                bool checkInventory = ++m_Checks == 6;
                if (checkInventory)
                    m_Checks = 0;
                if (!m_Current.m_Values.Update(viewer, viewer, checkInventory))
                    return;

                // ClassicUO updates the existing window in place for the same serial and type.
                StatsGump next = new StatsGump(m_Current.m_Origin, m_Current.m_Values);
                next.Serial = m_Current.Serial;
                next.m_Refresh = this;
                m_State.RemoveGump(m_Current);
                m_Current = next;
                viewer.SendGump(next);
            }
        }

        private sealed class StatusRow
        {
            public readonly int X, Index;
            public readonly string Label;
            public string Value, Help;

            public StatusRow(int x, int index, string label)
            {
                X = x;
                Index = index;
                Label = label;
            }
        }

        private sealed class StatusValues
        {
            public readonly List<StatusRow> Rows = new List<StatusRow>();
            public string Heading;
            public int Hue;
            public bool Wanted;
            private int m_Level, m_BankBalance, m_NextRow;
            private bool m_Changed;

            public StatusValues(Mobile viewer, Mobile subject)
            {
                Update(viewer, subject, true);
            }

            public bool Update(Mobile viewer, Mobile subject, bool checkInventory)
            {
                m_Changed = false;
                if (checkInventory)
                {
                    string title = String.IsNullOrEmpty(subject.Title)
                        ? "the " + GetPlayerInfo.GetSkillTitle(subject) : subject.Title;
                    string heading = Utility.FixHtml(subject.Name + " " + title);
                    int hue = PlayerSettings.GetGumpHue(viewer);
                    bool wanted = GetPlayerInfo.IsWanted(subject);
                    m_Changed = Heading != heading || Hue != hue || Wanted != wanted;
                    Heading = heading;
                    Hue = hue;
                    Wanted = wanted;
                    m_Level = GetPlayerInfo.GetPlayerLevel(subject);
                    m_BankBalance = Banker.GetBalance(subject);
                }

                m_NextRow = 0;
                AddCharacterRows(subject);
                AddRecoveryRows(subject);
                AddCombatRows(subject);
                return m_Changed;
            }

            private void SetRow(int x, int index, string label, string value, string help)
            {
                if (m_NextRow == Rows.Count)
                    Rows.Add(new StatusRow(x, index, label));

                StatusRow row = Rows[m_NextRow++];
                if (row.Value != value || row.Help != help)
                {
                    row.Value = value;
                    row.Help = help;
                    m_Changed = true;
                }
            }

            private void AddGearRow(Mobile from, int x, int index, string label, AosAttribute attribute,
                int cap, string unit, string help)
            {
                int equipped = AosAttributes.GetValue(from, attribute);
                string value = WithCap(equipped, cap, unit);
                if (equipped > cap)
                {
                    value = "<BASEFONT COLOR=#FFD08B>" + value + "</BASEFONT>";
                    help += String.Format(" Your equipment is {0} points above this limit.", equipped - cap);
                }
                SetRow(x, index, label, value, help);
            }

            private void AddPoolRow(int x, int index, string label, int applied, int raw, int? cap, string unit, string help)
            {
                string value = cap.HasValue ? WithCap(applied, cap.Value, unit) : applied + unit;
                if (cap.HasValue && raw > cap.Value)
                {
                    value = "<BASEFONT COLOR=#FFD08B>" + value + "</BASEFONT>";
                    help += String.Format(" Total {0}{2}. {1}{2} above the current limit.", raw, raw - cap.Value, unit);
                }
                SetRow(x, index, label, value, help);
            }

            private void AddRegenRow(Mobile from, int index, string label, AosAttribute attribute,
                int raw, int? cap, string help)
            {
                int gear = AosAttributes.GetValue(from, attribute);
                int applied = cap.HasValue ? Math.Min(raw, cap.Value) : raw;
                if (attribute == AosAttribute.RegenHits)
                    applied = Math.Max(0, applied);
                string sources = String.Format("{0} gear and {1} racial or form points in this pool. ", gear, raw - gear);
                AddPoolRow(243, index, label, applied, raw, cap, "", sources + help);
            }

            private void AddStat(int index, string label, int raw, int current, Mobile from)
            {
                bool capped = Core.ML && from is PlayerMobile && from.AccessLevel == AccessLevel.Player;
                string help = String.Format("Base {0}, current {1} after modifiers.", raw, current);
                if (capped)
                {
                    help += " The 150 ceiling applies to the effective stat.";
                    if (from.StatCap > 250)
                        help += " Skill training can raise the base stat to 175.";
                }
                SetRow(12, index, label, capped ? WithCap(current, 150, "") : current.ToString(), help);
            }

            private void AddCharacterRows(Mobile from)
            {
                const int x = 12;
                SetRow(x, 0, "Level", WithCap(m_Level, 100, ""),
                    "Your strongest adventure specialty, overall skill progress, base stats, Fame and the magnitude of your Karma determine this level.");
                AddStat(1, "Strength", from.RawStr, from.Str, from);
                AddStat(2, "Dexterity", from.RawDex, from.Dex, from);
                AddStat(3, "Intelligence", from.RawInt, from.Int, from);
                SetRow(x, 4, "Base stats", WithCap(from.RawStr + from.RawDex + from.RawInt, from.StatCap, ""),
                    "Combined base Strength, Dexterity and Intelligence against this character's training cap. Gear is excluded.");
                SetRow(x, 5, "Hits", WithCap(from.Hits, from.HitsMax, ""), "Current health against your current maximum hit points.");
                SetRow(x, 6, "Stamina", WithCap(from.Stam, from.StamMax, ""), "Current stamina against your current maximum stamina.");
                SetRow(x, 7, "Mana", WithCap(from.Mana, from.ManaMax, ""), "Current mana against your current maximum mana.");
                SetRow(x, 8, "Fame", from.Fame.ToString("N0"),
                    "Ordinary Fame awards stop at 0 and 15,000. Direct rewards can change your balance beyond those bounds.");
                SetRow(x, 9, "Karma", from.Karma.ToString("N0"),
                    "Ordinary Karma awards stop at -15,000 and +15,000. Direct effects can go further, including the Karma cost of Ghost Phase.");
                SetRow(x, 10, "Tithing", from.TithingPoints.ToString("N0"), "Your tithing balance. Altars accept offerings up to a balance of 100,000.");
                SetRow(x, 11, "Murders", from.Kills.ToString(), "Your current long-term murder count.");
            }

            private void AddRecoveryRows(Mobile from)
            {
                const int x = 243;
                int? cap;
                int pool = RegenRates.GetHitsRegenPool(from, out cap);
                AddRegenRow(from, 0, "Hits regen", AosAttribute.RegenHits, pool, cap,
                    "Human +2 shares the limit. Horrific Beast, Dog and Cat add regeneration afterward.");
                pool = RegenRates.GetStamRegenPool(from, out cap);
                AddRegenRow(from, 1, "Stamina regen", AosAttribute.RegenStam, pool, cap,
                    "Vampiric Embrace and Kirin Form share the limit with gear. Focus contributes separately.");
                pool = RegenRates.GetManaRegenPool(from, out cap);
                AddRegenRow(from, 2, "Mana regen", AosAttribute.RegenMana, pool, cap,
                    "Lich Form and Vampiric Embrace share the limit with gear. Focus and eligible Meditation contribute separately.");
                AddGearRow(from, x, 3, "Reagent saving", AosAttribute.LowerRegCost, 100, "%",
                    "Chance to skip ordinary spell reagents. At 100% every qualifying roll succeeds. Elementalism uses this attribute for stamina instead.");
                AddGearRow(from, x, 4, "Mana saving", AosAttribute.LowerManaCost, 40, "%",
                    "Up to 40% from gear applies per cost calculation. Ordinary Magery applies it once. Research spells apply it twice, rounding down each time.");
                int gear = AosAttributes.GetValue(from, AosAttribute.EnhancePotions);
                int potionTotal = BasePotion.EnhancePotions(from);
                int potionGear = Math.Min(gear, BasePotion.EnhancePotionsEquipmentCap);
                AddGearRow(from, x, 5, "Potion gear", AosAttribute.EnhancePotions, BasePotion.EnhancePotionsEquipmentCap, "%",
                    "Equipped Enhance Potions before its cap. Up to 50% from gear counts toward the potion total.");
                SetRow(x, 6, "Potion total", potionTotal + "%",
                    String.Format("Effective enhancement on qualifying potions: {0}% from gear + {1}% from Alchemy. Only gear is capped at 50%.",
                        potionGear, potionTotal - potionGear));
                SetRow(x, 7, "Self bandage", BandageContext.GetSelfHealSeconds(from.Dex).ToString("0.##") + "s",
                    "Application time for a bandage on yourself at this Dexterity. A new bandage replaces the first. Turn-based encounters can pause the timer.");
                SetRow(x, 8, "Hunger", from.Hunger.ToString(), "Ordinary food fills you to 20. Some foods can take you past 20.");
                SetRow(x, 9, "Thirst", from.Thirst.ToString(), "Ordinary drinks quench thirst at 20. Some drinks can take you past 20.");
                SetRow(x, 10, "Bank gold", m_BankBalance.ToString("N0"), "Gold and bank checks in this character's bank, including nested containers.");
                SetRow(x, 11, "Resurrect cost", GetPlayerInfo.GetResurrectCost(from).ToString("N0"),
                    "Standard healer or shrine tribute. Bank gold is used first, then tithing if it covers the fee. Other resurrection routes have their own terms.");
            }

            private void AddCombatRows(Mobile from)
            {
                const int x = 474;
                BaseWeapon weapon = from.Weapon as BaseWeapon;
                int raw;
                int applied;
                if (weapon == null)
                    SetRow(x, 0, "Hit bonus", "N/A", "This attack uses its own accuracy rules.");
                else
                {
                    applied = weapon.GetHitChanceModifier(from, out raw);
                    AddPoolRow(x, 0, "Hit bonus", applied, raw, BaseWeapon.HitChanceCap, "%",
                        String.Format("Hit modifier from {0}% gear, {1}% weapon accuracy and current effects. Combat skills also determine the chance to hit.",
                            AosAttributes.GetValue(from, AosAttribute.AttackChance), weapon.GetHitChanceBonus()));
                }
                applied = BaseWeapon.GetDefenseChanceModifier(from, from.Combatant, out raw);
                AddPoolRow(x, 1, "Defend bonus", applied, raw, BaseWeapon.DefenseChanceCap, "%",
                    from.Combatant == null ? "Defense modifier from gear and effects. An attacker's Discordance can change it."
                        : "Defense modifier including effects against your current opponent. A different attacker can change it.");
                applied = BaseWeapon.GetSwingSpeedModifier(from, out raw);
                AddPoolRow(x, 2, "Swing bonus", applied, raw, BaseWeapon.SwingSpeedCap, "%",
                    "Swing speed modifier after gear, combat effects and penalties. Your stamina and weapon determine the swing delay.");
                SetRow(x, 3, "Swing delay", weapon == null ? "N/A" : weapon.GetDelay(from).TotalSeconds.ToString("0.##") + "s",
                    "Standard weapon recovery at your current stamina, with a 1.25s minimum. Special attacks, movement and turn-based timing can change the interval.");
                applied = BaseWeapon.GetDamageIncreaseModifier(from, out raw);
                AddPoolRow(x, 4, "Damage bonus", applied, raw, BaseWeapon.DamageIncreaseCap, "%",
                    "Gear and combat effects share this damage limit. Weapon bonus and skill bonuses are added separately.");
                SetRow(x, 5, "Weapon bonus", weapon == null ? "N/A" : weapon.GetDamageBonus() + "%",
                    "Damage from the weapon's quality, damage tier and innate bonus. This is added after the capped damage bonus above.");
                SetRow(x, 6, "Reflect physical", AosAttributes.GetValue(from, AosAttribute.ReflectPhysical) + "%",
                    "Equipped percentage of eligible incoming physical damage returned to the attacker.");
                int knightCap = from.Skills.Magery.Value >= 70.0 ? 2 : 4;
                string casting = String.Format("Equipped casting points. Magery, Elementalism and Necromancy cap at 2. Your Knightship cap is {0}. Protection subtracts 2 after the cap. Some schools ignore faster casting.", knightCap);
                SetRow(x, 7, "Faster casting", AosAttributes.GetValue(from, AosAttribute.CastSpeed) + " pts", casting);
                SetRow(x, 8, "Cast recovery", AosAttributes.GetValue(from, AosAttribute.CastRecovery) + " pts",
                    "Each point removes 0.25s of standard recovery. Useful points vary by spell: 1 for Research, 6 for ordinary Magery, 7 for Knightship and 10 for Animal Form.");
                int monsterCap = MyServerSettings.SpellDamageIncreaseVsMonsters();
                int playerCap = Math.Min(monsterCap, MyServerSettings.SpellDamageIncreaseVsPlayers());
                AddGearRow(from, x, 9, "Std spell PvE", AosAttribute.SpellDamage, monsterCap, "%",
                    "Gear versus the standard creature damage limit. Chain Lightning and Meteor Swarm use the PvP limit for the whole cast if a player target is included.");
                AddGearRow(from, x, 10, "Std spell PvP", AosAttribute.SpellDamage, playerCap, "%",
                    "Gear versus the standard player damage limit. Wither caps at 15% in PvP. Poison Strike and weapon spell effects use separate formulas.");
                SetRow(x, 11, "Spell reflection", from.MagicDamageAbsorb.ToString(),
                    "Reflection points remaining. Eligible spells spend points according to their circle.");
                SetRow(x, 12, "Melee ward", from.MeleeDamageAbsorb.ToString(),
                    "Stored melee protection points. Ordinary melee hits on Confictura bypass this pool.");
            }
        }

        // The tooltip command applies to the preceding gump control. Cliloc 1114057 displays its text argument.
        private sealed class StatusTooltip : GumpEntry
        {
            private static readonly byte[] Keyword = Gump.StringToBuffer("tooltip");
            private readonly string m_Text;

            public StatusTooltip(string text)
            {
                m_Text = text;
            }

            public override string Compile()
            {
                return "{ tooltip 1114057 @" + m_Text + "@ }";
            }

            public override void AppendTo(IGumpWriter writer)
            {
                writer.AppendLayout(Keyword);
                writer.AppendLayout(1114057);
                writer.AppendLayout(m_Text);
            }
        }

        public override void OnServerClose(NetState owner)
        {
            if (m_Refresh != null)
                m_Refresh.Stop();
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            if (m_Refresh != null)
            {
                m_Refresh.Stop();
                // A refresh sent just before the client's close can still be in flight.
                sender.Send(new CloseGump(TypeID, 0));
            }
            if (from == null || from.Deleted)
                return;

            if (info.ButtonID == 666)
            {
                // Reopen an inspected character's original snapshot behind the viewer's Wanted window.
                from.SendGump(m_Refresh == null ? new StatsGump(m_Origin, m_Values) : new StatsGump(from, from, m_Origin));
                from.SendGump(new Wanted(from));
            }
            else if (m_Origin == 1)
            {
                from.SendSound(0x55);
            }
            else if (m_Origin == 2)
            {
                from.SendSound(0x0F9);
            }
            else
            {
                from.SendSound(0x4A);
            }
        }
    }
}

namespace Server.Engines.Quests
{
    public class QuestButton
    {
        public static void Initialize()
        {
            EventSink.QuestGumpRequest += new QuestGumpRequestHandler(EventSink_QuestGumpRequest);
        }

        public static void EventSink_QuestGumpRequest(QuestGumpRequestArgs e)
        {
            if (e == null || e.Mobile == null || e.Mobile.Deleted)
                return;

            Mobile from = e.Mobile;
            from.CloseGump(typeof(StatsGump));
            from.SendGump(new StatsGump(from, from, 0));
        }
    }
}
