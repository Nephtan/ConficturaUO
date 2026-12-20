using System;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Misc;
using Server.Mobiles;
using Voice = Server.Custom.Confictura.Shardfolk.LocalTalk.Voice;
using Topic = Server.Custom.Confictura.Shardfolk.LocalTalk.Topic;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class CompanionTalk
    {
        internal static Voice Identify(Mobile actor)
        {
            if (!(actor is CharacterClone || actor is HenchmanArcher || actor is HenchmanFighter ||
                actor is HenchmanMonster || actor is HenchmanWizard))
                return Voice.None;
            long binding;
            Capability roles = WorldActors.Resolve(actor, out binding);
            if (binding == 0 || (roles & Capability.Summon) != 0)
                return Voice.None;

            CharacterClone copy = actor as CharacterClone;
            if (copy != null)
            {
                if (!CloneOfflinePlayerCharacters.CloneOfflinePlayerCharacters.IsCurrent(copy))
                    return Voice.None;
                if (!copy.Controlled && copy.ControlMaster == null && !copy.Paid && !copy.IsHired)
                    return Voice.Double;
                return copy.InService ? Voice.Double : Voice.None;
            }

            BaseCreature companion = (BaseCreature)actor;
            if (companion.Controlled && ResidentRegistry.IsHumanOnline(companion.ControlMaster) &&
                HenchmanFunctions.Deployed(companion))
                return Voice.Henchman;
            return Voice.None;
        }

        private static string Duty(BaseCreature actor)
        {
            if (actor is HenchmanMonster)
            {
                if (actor.AI == AIType.AI_Mage)
                    return "I know magic. Give me room to weave a spell.";
                if (actor.AI == AIType.AI_Archer)
                    return "I strike from afar. Keep a clear path between me and my prey.";
                return "I fight close. Let them come within reach.";
            }
            if (actor is HenchmanWizard)
                return "I work magic. A spell takes time, so give me a moment when swords are drawn.";
            if (actor is HenchmanArcher)
                return "I shoot from a distance. A clear line of sight is worth more to me than a shield.";
            return "I fight at close quarters. There's room for one more sword arm up front.";
        }

        private static string Remembered(BaseCreature actor, string gift)
        {
            switch (gift)
            {
                case "bandages": return "Aye, you gave me bandages. I was glad to have them.";
                case "potion": return "Aye, you handed me a potion. Thank you for that.";
                case "treasure": return "I remember you sharing your treasure with me.";
            }

            if (actor is HenchmanMonster)
            {
                if (actor.AI == AIType.AI_Mage)
                    return "I know your voice. No spell needed for that.";
                if (actor.AI == AIType.AI_Archer)
                    return "I'd know that voice from across a field. Aye, we've met.";
                return "I know you. Come closer, friend.";
            }
            if (actor is HenchmanWizard)
                return "We've talked before. I find a voice easier to remember than a spell.";
            if (actor is HenchmanArcher)
                return "Aye, I remember you. A keen eye's good for more than shooting.";
            return "Aye, we've spoken. Good to see a friendly face on the road.";
        }

        internal static string Reply(Mobile actor, Mobile visitor, Voice role, Topic topic, DateTime now)
        {
            if (Identify(actor) != role || (role != Voice.Double && role != Voice.Henchman))
                return null;
            CharacterClone copy = actor as CharacterClone;
            bool master = ((BaseCreature)actor).ControlMaster == visitor;
            bool familiar = CompanionMemory.Recognizes(actor, visitor, now);
            switch (topic)
            {
                case Topic.Supplies:
                    return copy == null ? null : CompanionLife.Supplies(copy, visitor);
                case Topic.Memory:
                    if (copy == null && familiar)
                        return Remembered((BaseCreature)actor, CompanionMemory.LastGift(actor, visitor, now));
                    return familiar ? "Aye, we've spoken recently. Good to see you again." :
                        "I don't recall speaking with you recently.";
                case Topic.Greeting:
                    if (familiar)
                        return master ? "Welcome back. Shall we be off?" : "Good to see you again.";
                    if (copy != null && !copy.Paid)
                        return "Well met. Ask me about my work or what I can teach.";
                    return master ? "Ready when you are." : "Well met, traveler.";
                case Topic.Origin:
                    return copy != null ? "The adventurer I stand in for keeps a private hearth." :
                        "Home is where we make camp tonight.";
                case Topic.Trade:
                    if (copy == null)
                        return master ? "I can use bandages for the road. Ask for a report to check my supplies." :
                            "My service is promised already.";
                    if (copy.Paid)
                        return master ? "You've paid for my time already." : "I'm already in service.";
                    if (copy.CheckTeachingMatch(visitor))
                        return "We've a lesson pending. The next coins you hand me are for training.";
                    return copy.Pay > 0 ? "My rate is " + copy.Pay + " gold per full hour. I'll give you change." :
                        "I haven't the training to hire out yet.";
                case Topic.Day:
                    if (copy != null)
                    {
                        if (!copy.Paid)
                            return CompanionLife.Today(copy, now);
                        if (!master)
                            return "I'm on duty today.";
                        long minutes = (copy.PaidTicks + TimeSpan.TicksPerMinute - 1) / TimeSpan.TicksPerMinute;
                        return "We have about " + minutes + (minutes == 1 ? " minute" : " minutes") + " left together.";
                    }
                    if (master)
                        return "I have " + actor.Hunger + " bandages and about " + (actor.Fame / 5) + " minutes of travel left.";
                    return "I'm keeping watch for trouble.";
                case Topic.Work:
                    return copy == null ? Duty((BaseCreature)actor) : CompanionLife.Work(copy);
                case Topic.Study:
                    if (copy == null)
                        return Duty((BaseCreature)actor);
                    return LocalTalk.LessonAvailable(copy, visitor) ?
                        "Look at my training options. Choose a lesson before handing over gold." :
                        "I haven't a lesson to offer you right now.";
            }
            // Directions and public color use the same floor and site checks as other speakers.
            return LocalTalk.Reply(actor, visitor, role, topic, now);
        }
    }
}
