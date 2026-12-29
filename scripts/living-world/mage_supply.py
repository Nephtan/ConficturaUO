"""Buy complete reagent sets for one already chosen learned attack. No new orders or spell choices."""
from umbra import one


def magic(text):
    anchor = "        internal static Type FirstLesson(ResidentMobile body, Predicate<Type> available, out bool supplied)\n        {"
    text = one(text, anchor, anchor + """
            Spell ignored;
            return FirstLesson(body, available, out supplied, out ignored);
        }

        internal static Type FirstLesson(ResidentMobile body, Predicate<Type> available, out bool supplied,
            out Spell attack)
        {
            attack = null;""")
    text = one(text, "                    supplied = true;", """                    supplied = true;
                    attack = null;""")
    return one(text, "                    best = product;", """                    best = product;
                    attack = learned ? spell : null;""")


def errands(text):
    anchor = "        private static GenericBuyInfo StudyLine(ResidentMobile body, ResidentRecord person,"
    text = one(text, anchor, """        // Each attack ingredient costs one unit per cast. Only missing lines
        // will be ordered before departure. Leave room and funds for them all.
        private static int LessonUnits(ResidentMobile body, long spare, GenericBuyInfo[] rows,
            GenericBuyInfo first, Server.Spells.Spell attack)
        {
            if (attack == null || !IsReagent(first.Type) || Array.IndexOf(attack.Reagents, first.Type) < 0)
                return 1;

            Container pack = body.Backpack;
            // Plan up to two follow-up attempts without drawing on the mana reserve.
            int roomForMagic = body.Mana - (body.ManaMax + 4) / 5;
            int mana = Math.Max(1, attack.ScaleMana(attack.GetMana()));
            int sets = Math.Min(3, roomForMagic / mana);
            if (sets <= 1)
                return 1;
            int stacks = 0;
            long cost = 0;
            foreach (Type type in attack.Reagents)
            {
                int held = pack.GetAmount(type);
                if (held > 0)
                {
                    sets = Math.Min(sets, held);
                    continue;
                }

                GenericBuyInfo line = Array.Find(rows, r => r != null && r.Type == type);
                if (line == null || line.Amount < 1 || line.Price < 1 || !IsReagent(type))
                    return 1;
                sets = Math.Min(sets, Math.Min(line.Amount, Need(body, type)));
                cost += line.Price;
                ++stacks;
            }

            if (stacks == 0 || (pack.MaxItems > 0 && pack.TotalItems + stacks > pack.MaxItems))
                return 1;

            long purse = Math.Min(spare, pack.GetAmount(typeof(Gold)));
            int room = WeightOverloading.GetMaxWeight(body) - Mobile.BodyWeight - body.TotalWeight - 4;
            if (pack.MaxWeight > 0)
                room = Math.Min(room, pack.MaxWeight - pack.TotalWeight);
            for (; sets > 1; --sets)
            {
                // BaseReagent weighs 0.1 and PileWeight rounds up per stack.
                if (cost * sets <= purse && ((sets + 9) / 10) * stacks <= room)
                    return sets;
            }
            return 1;
        }

""" + anchor)
    text = one(text, "GenericBuyInfo[] rows, out bool lesson)", "GenericBuyInfo[] rows, out int units)")
    text = one(text, "            Type next = BattleMagic.FirstLesson", """            Server.Spells.Spell attack;
            Type next = BattleMagic.FirstLesson""")
    text = one(text, """            }, out supplied);
            lesson = !supplied;""", """            }, out supplied, out attack);
            units = 0;""")
    text = one(text, """                    result = row;
                    break;""", """                    result = row;
                    if (!supplied)
                        units = LessonUnits(body, spare, rows, row, attack);
                    break;""")
    text = one(text, "                bool first;\n                return StudyLine", "                int first;\n                return StudyLine")
    text = one(text, "            bool lesson = false;", "            int lesson = 0;")
    return one(text, "int units = lesson ? 1 :", "int units = lesson > 0 ? lesson :")
