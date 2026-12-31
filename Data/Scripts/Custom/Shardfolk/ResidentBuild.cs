using System;
using System.IO;

namespace Server.Custom.Confictura.Shardfolk
{
    // Grouped December 23 player data. Weights only compete within the already chosen
    // trade or weapon school. The resulting native stats and clothing persist on the body.
    internal sealed class ResidentBuild
    {
        internal enum Style { Light, Outer, Field }

        private readonly SkillName m_Role;
        private readonly int m_Weight;
        private readonly int m_Str, m_Dex, m_Int;
        internal readonly Style Dress;

        // Each row is a count and three medians from the same group. Preserve the 175
        // starting points, reserving 25 in each stat before scaling the other 100.
        private ResidentBuild(SkillName role, int weight, double str, double dex, double intel, Style dress)
        {
            m_Role = role;
            m_Weight = weight;
            double total = str + dex + intel;
            m_Str = 25 + (int)Math.Round(str * 100 / total);
            m_Dex = 25 + (int)Math.Round(dex * 100 / total);
            m_Int = 175 - m_Str - m_Dex;
            Dress = dress;
        }

        private static readonly ResidentBuild[] Groups =
        {
            new ResidentBuild(SkillName.Mining, 64, 148, 26, 27.5, Style.Outer),
            new ResidentBuild(SkillName.Mining, 35, 60, 10, 10, Style.Light),
            new ResidentBuild(SkillName.Blacksmith, 64, 148, 26, 27.5, Style.Outer),
            new ResidentBuild(SkillName.Blacksmith, 35, 60, 10, 10, Style.Light),
            new ResidentBuild(SkillName.Tinkering, 68, 150, 31, 30, Style.Outer),
            new ResidentBuild(SkillName.Lumberjacking, 22, 142, 30.5, 30, Style.Outer),
            new ResidentBuild(SkillName.Lumberjacking, 5, 95, 73, 91, Style.Field),
            new ResidentBuild(SkillName.Carpentry, 22, 142, 30.5, 30, Style.Outer),
            new ResidentBuild(SkillName.Carpentry, 5, 95, 73, 91, Style.Field),
            new ResidentBuild(SkillName.Bowcraft, 22, 110, 50.5, 23, Style.Field),
            new ResidentBuild(SkillName.Tailoring, 16, 133, 48.5, 42.5, Style.Field),
            new ResidentBuild(SkillName.Mercantile, 21, 100, 12, 19, Style.Field),
            new ResidentBuild(SkillName.Mercantile, 6, 65, 59.5, 48.5, Style.Field),
            new ResidentBuild(SkillName.Magery, 61, 118, 19, 42, Style.Field),
            new ResidentBuild(SkillName.Magery, 60, 25, 10, 45, Style.Outer),
            new ResidentBuild(SkillName.Magery, 51, 59, 21, 99, Style.Field),
            new ResidentBuild(SkillName.Magery, 35, 95, 43, 67, Style.Field),
            new ResidentBuild(SkillName.Musicianship, 35, 113, 44, 51, Style.Field),
            new ResidentBuild(SkillName.Musicianship, 15, 100, 66, 54, Style.Field),
            new ResidentBuild(SkillName.Musicianship, 9, 86, 117, 37, Style.Field),
            new ResidentBuild(SkillName.Musicianship, 8, 76.5, 35.5, 116.5, Style.Field),
            new ResidentBuild(SkillName.Swords, 57, 125, 67, 25, Style.Field),
            new ResidentBuild(SkillName.Swords, 48, 35, 35, 10, Style.Outer),
            new ResidentBuild(SkillName.Swords, 27, 100, 85, 41, Style.Field),
            new ResidentBuild(SkillName.Swords, 12, 99.5, 122, 39.5, Style.Field),
            new ResidentBuild(SkillName.Swords, 10, 60, 12, 10.5, Style.Light),
            new ResidentBuild(SkillName.Fencing, 13, 100, 50, 23, Style.Field),
            new ResidentBuild(SkillName.Fencing, 7, 85, 100, 38, Style.Field),
            new ResidentBuild(SkillName.Bludgeoning, 15, 95, 50, 25, Style.Field),
            new ResidentBuild(SkillName.Marksmanship, 17, 100, 43, 20, Style.Field),
            new ResidentBuild(SkillName.Marksmanship, 13, 85, 85, 38, Style.Field),
            new ResidentBuild(SkillName.Marksmanship, 5, 91, 120, 49, Style.Field),
        };

        internal static ResidentBuild Select(ResidentRecord person)
        {
            SkillName main, partner;
            if (!DailyLife.StartingPair(person, true, out main, out partner))
                throw new InvalidDataException("No opening trade.");
            SkillName role = main == SkillName.Healing ? partner : main;
            int total = 0;
            foreach (ResidentBuild group in Groups)
                if (group.m_Role == role)
                    total += group.m_Weight;
            // Expanding the high bits avoids coupling a power-of-two pool to the school roll.
            int choice = (int)((long)DailyLife.Trait(person, 137, Int32.MaxValue) * total / Int32.MaxValue);
            foreach (ResidentBuild group in Groups)
            {
                if (group.m_Role != role)
                    continue;
                choice -= group.m_Weight;
                if (choice < 0)
                    return group;
            }
            throw new InvalidDataException("No resident build for the chosen trade.");
        }

        internal void Start(ResidentMobile body)
        {
            body.RawStr = m_Str;
            body.RawDex = m_Dex;
            body.RawInt = m_Int;
        }
    }
}
