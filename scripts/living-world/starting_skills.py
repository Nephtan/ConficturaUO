"""Admission and one-time upgrade draft. Return source strings, never touch Data, a save or a stage."""


def change(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected admission source: " + before[:64])
    return text.replace(before, after)


def candidate(life, craft, routines):
    routines = change(routines, "Adventurer|6|Tracking|", "Adventurer|6|Healing|")
    craft = change(craft, "25 + DailyLife.Trait(person, 4, 51)", "DailyLife.StartingSkill")
    life = change(life, "determines preferences. A new character may start at a different skill level.",
                  "determines preferences, including the adventurer's weapon school.")
    start = life.index("        internal static int Prepare(")
    end = life.index("        // The historical timetable", start)
    if life[start:end].count("25 + Trait(profile, 4, 51)") != 1:
        raise ValueError("Expected the original skill roll")
    return life[:start] + """        internal const int StartingSkill = 50;

        private static bool StartingPair(ResidentRecord person, bool fresh, out SkillName main, out SkillName partner)
        {
            main = Roles[person.Job].Skill;
            partner = main;
            if (FieldWork.Logger(person))
            {
                main = SkillName.Lumberjacking;
                partner = SkillName.Carpentry;
                return true;
            }
            if (person.Job == "Crafter")
            {
                // Never choose a new trade for a saved identity, even if disabled for admission.
                if (CraftChoice.Specialty(person.Trade) == null || !Enum.TryParse(person.Trade, out main))
                    return false;
                if (FieldWork.Metalworker(person))
                    partner = SkillName.Mining;
                else if (FieldWork.Woodworker(person))
                    partner = SkillName.Lumberjacking;
                else if (main == SkillName.Tailoring)
                    partner = SkillName.ArmsLore;
                else
                    return false;
                return true;
            }
            if (!String.IsNullOrEmpty(person.Trade))
                return false;
            if (FieldWork.Miner(person) && main == SkillName.Mining)
                partner = SkillName.Blacksmith;
            else if (person.Job == "Merchant" && main == SkillName.Mercantile)
                partner = SkillName.ArmsLore;
            else if (person.Job == "Mage" && main == SkillName.Magery)
                partner = SkillName.Meditation;
            else if (person.Job == "Socialite" && main == SkillName.Musicianship)
                partner = SkillName.Begging;
            else if (person.Job == "Adventurer" && main == SkillName.Healing)
                partner = ExpeditionKit.Skill(person);
            else if (!fresh && person.Job == "Builder" && main == SkillName.Carpentry)
                partner = SkillName.Lumberjacking;
            else
                return false;
            return true;
        }

        private static void SupplyPoints(Skills skills, Skill skill, int opening, int target, int total)
        {
            if (skill.BaseFixedPoint != opening ||
                (opening < target && !skills.TryGrant(skill, target - opening, null)) ||
                skill.BaseFixedPoint != target || skills.GetBaseTotal() != total)
                throw new InvalidDataException("Starting skill grant failed.");
        }

        // Only the new character can spend the optional final 20 creation points.
        // Existing characters keep their school, earned bases and all unrelated skills.
        private static SkillOpening OpenSkills(ResidentMobile body, ResidentRecord person, bool fresh)
        {
            SkillName main, partner;
            if (!StartingPair(person, fresh, out main, out partner) || main == partner)
                return SkillOpening.CheckTrade;
            Skills skills = body.Skills;
            Skill first = skills[main], second = skills[partner];
            Skill tactics = fresh && person.Job == "Adventurer" ? skills.Tactics : null;
            int before = skills.GetBaseTotal();
            int a = Math.Max(StartingSkill * 10, first.BaseFixedPoint);
            int b = Math.Max(StartingSkill * 10, second.BaseFixedPoint);
            int left = a - first.BaseFixedPoint, right = b - second.BaseFixedPoint;
            int after = before + left + right + (tactics == null ? 0 : 200);
            if (after > skills.Cap)
                return SkillOpening.TotalCap;
            if (a > first.CapFixedPoint || b > second.CapFixedPoint || (tactics != null && tactics.CapFixedPoint < 200))
                return SkillOpening.SkillCap;
            if ((left > 0 && first.Lock != SkillLock.Up) || (right > 0 && second.Lock != SkillLock.Up) ||
                (tactics != null && tactics.Lock != SkillLock.Up))
                return SkillOpening.Locked;
            if (after == before)
                return SkillOpening.Qualified;

            // Both deficits fit before the first grant. Any unexpected refusal or
            // callback drift fails the whole generation through Admit/Bind quarantine.
            SupplyPoints(skills, first, a - left, a, before + left);
            SupplyPoints(skills, second, b - right, b, before + left + right);
            if (tactics != null)
                SupplyPoints(skills, tactics, 0, 200, after);
            if (first.BaseFixedPoint != a || second.BaseFixedPoint != b)
                throw new InvalidDataException("Starting skills changed during a grant.");
            return fresh ? SkillOpening.Created : SkillOpening.Raised;
        }

        internal static void UpgradeSkills(ResidentMobile body, ResidentRecord person)
        {
            if (body.Opening == SkillOpening.Pending)
                body.Opening = OpenSkills(body, person, false);
        }

        internal static int Prepare(ResidentMobile body, ResidentRecord profile, int craft)
        {
            if (body.Opening != SkillOpening.Pending || body.Skills.GetBaseTotal() != 0)
                throw new InvalidDataException("Starting skills require a new resident.");
            if (profile.Job == "Crafter")
                profile.Trade = CraftChoice.Choose(profile, craft).ToString();
            body.Opening = OpenSkills(body, profile, true);
            if (body.Opening != SkillOpening.Created)
                throw new InvalidDataException("Invalid starting skills.");
            Utility.AssignRandomHair(body);
            return Roles[profile.Job].Hue;
        }

""" + life[end:], craft, routines


def migration(mobile, registry):
    mobile = change(mobile, "    public sealed partial class ResidentMobile", """    internal enum SkillOpening : byte
    {
        Pending = 0, Created = 1, Qualified = 2, Raised = 3,
        CheckTrade = 4, TotalCap = 5, SkillCap = 6, Locked = 7
    }

    public sealed partial class ResidentMobile""")
    mobile = change(mobile, "        private string m_Incarnation;", """        private string m_Incarnation;
        internal SkillOpening Opening;""")
    mobile = change(mobile, "            writer.Write((int)0);", "            writer.Write((int)1);")
    mobile = change(mobile, "            writer.Write(m_Incarnation);", """            writer.Write(m_Incarnation);
            writer.Write((byte)Opening);""")
    mobile = change(mobile, "            if (version != 0)", "            if (version != 0 && version != 1)")
    mobile = change(mobile, "            ResidentRegistry.Observe(this);", """            if (version == 1)
            {
                Opening = (SkillOpening)reader.ReadByte();
                if (Opening == SkillOpening.Pending || Opening > SkillOpening.Locked)
                    throw new InvalidOperationException("Invalid resident skill decision.");
            }
            ResidentRegistry.Observe(this);""")
    registry = change(registry, "                m_Bound = true;", """                // After the entire matched pair is validated, before normal activity or
                // any independent legacy cap correction. Include retired bodies in custody.
                foreach (ResidentMobile body in Loaded)
                    ReviewSkills(body, Bodies[body.Serial]);
                m_Bound = true;""")
    registry = change(registry, "        public static bool IsResident(Mobile m)", """        private static void ReviewSkills(ResidentMobile body, ResidentRecord person)
        {
            if (!Match(person, body) || !OwnsContainers(body) || (person.Retired && body.Map != Map.Internal))
                throw new InvalidDataException("Unverified resident skill owner.");
            DailyLife.UpgradeSkills(body, person);
            if (body.Opening >= SkillOpening.CheckTrade)
                Console.WriteLine("Shardfolk {0} skill adjustment held: {1}.", body.Serial, body.Opening);
        }

        public static bool IsResident(Mobile m)""")
    registry = change(registry, "|| !Match(record, body) || !OwnsContainers(body) || (record.House",
                      "|| !Match(record, body) || body.Opening == SkillOpening.Pending ||\n                    !OwnsContainers(body) || (record.House")
    return mobile, registry
