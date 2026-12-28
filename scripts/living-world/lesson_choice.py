"""Offline alternative for WorkshopOrders.Lesson. No stage, file writes or launch path."""


def candidate(source):
    start = source.index("        private static Order Lesson(")
    end = source.index("        private static GenericBuyInfo PracticeLine(", start)
    lesson = source[start:end]
    old = "(best != null && cost >= best.Outlay))"
    if lesson.count(old) != 1:
        raise ValueError("Expected the original first-cheapest lesson")
    lesson = lesson.replace(old, """(best != null &&
                    (cost > best.Outlay || (cost == best.Outlay && !BetterLesson(body, person, best, recipe)))))""")
    return source[:start] + lesson + """        // Only compare equal-cost training on one input. The passive skill check
        // uses progress through the window, before the craft success floor.
        // Leave existing tool choices and workers already holding samples alone.
        private static bool BetterLesson(ResidentMobile body, ResidentRecord person, Order best, CraftItem recipe)
        {
            Skill skill = body.Skills[best.System.MainSkill];
            if (!Core.AOS || Server.Misc.MyServerSettings.SkillGain() != 0.0 ||
                best.System.GetChanceAtMin(best.Recipe) != best.System.GetChanceAtMin(recipe) ||
                WorkTool(best.Recipe.ItemType) || person.Lots.Exists(l => l.Source == "Sample"))
                return false;

            // For the slowest gain divisor (2), skill headroom alone must cover
            // the 1% minimum. Otherwise the gain comparison can reverse near cap.
            if ((skill.Cap - skill.Base) / skill.Cap * skill.Info.GainFactor / 4.0 < 0.01)
                return false;
            CraftSkill prior = best.Recipe.Skills.GetAt(0);
            CraftSkill other = recipe.Skills.GetAt(0);
            double value = skill.Value;
            double p = (value - prior.MinSkill) / (prior.MaxSkill - prior.MinSkill);
            double q = (value - other.MinSkill) / (other.MaxSkill - other.MinSkill);
            // q > p improves output. q + p < 1 also improves p * (1 - p)
            // in the AOS gain check. Keep the original on a tradeoff or tie.
            return p >= 0 && q > p && p + q < 1 && !Unsold(body, person, recipe.ItemType);
        }

""" + source[end:]
