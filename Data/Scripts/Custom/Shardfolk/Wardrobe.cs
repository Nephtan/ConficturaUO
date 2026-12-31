using System;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only the separately identified starting clothes are issued. Supplies,
    // workshop tools and expedition equipment come from real inventory.
    internal static class Wardrobe
    {
        private static int Trim(ResidentRecord person, int stream)
        {
            return 1102 + DailyLife.Trait(person, stream, 8);
        }

        private static void Wear(ResidentMobile body, ResidentRecord person, BaseClothing piece)
        {
            piece = IssuedPiece.ForIssue(person, piece, 0);
            if (body.FindItemOnLayer(piece.Layer) == null && body.EquipItem(piece))
            {
                piece.Movable = false;
                person.Gear.Add(piece.Serial);
                IssuedPiece.Register(person, piece);
                ResidentStats.Add(ResidentEvent.Issued);
                return;
            }
            // Never replace an existing item on a character loaded from an earlier save.
            if (piece.Parent == null)
                piece.Delete();
        }

        internal static void Start(ResidentMobile body, ResidentRecord person, int hue, ResidentBuild build)
        {
            if (person.DressVersion != 0 || person.Gear.Count != 1 || body.Backpack == null ||
                body.Backpack.Serial != person.Gear[0])
                throw new InvalidOperationException("Unrecognized initial clothing state.");

            // Keep a trade color and vary one coordinated accent. Field styles use ordinary
            // work clothing, without bestowing the armor worn by established players.
            int pattern = DailyLife.Trait(person, 141, Int32.MaxValue) >> 12;
            int accent = 1102 + pattern % 8;
            if ((pattern & 8) != 0)
                hue = accent;
            bool light = build.Dress == ResidentBuild.Style.Light;
            bool fancy = person.Job == "Merchant" || person.Job == "Socialite" || person.Trade == "Tailoring";
            Wear(body, person, fancy ? (BaseClothing)new FancyShirt(hue) : new Shirt(hue));
            Wear(body, person, new LongPants(build.Dress == ResidentBuild.Style.Field ? 1109 : Trim(person, 70)));
            int leather = accent;
            if (person.Job == "Miner" && !light)
                Wear(body, person, new ThighBoots(leather));
            else if (person.Job == "Mage")
                Wear(body, person, new Sandals(leather));
            else if (light || fancy || person.Trade == "Tinkering")
                Wear(body, person, new Shoes(leather));
            else
                Wear(body, person, new Boots(leather));
            if (person.Gear.Count != 4)
                throw new InvalidOperationException("Required starting outfit did not fit.");
            Finish(body, person);
            if (build.Dress == ResidentBuild.Style.Outer && body.FindItemOnLayer(Layer.Cloak) == null)
                Wear(body, person, new Cloak(accent));
            // Leave the helmet layer free for the two trades that buy armor.
            else if (!light && person.Job != "Mage" && person.Job != "Adventurer" &&
                body.FindItemOnLayer(Layer.Helm) == null && (pattern & 16) != 0)
                Wear(body, person, person.Trade == "Tailoring" ?
                    (BaseClothing)new WideBrimHat(hue) : new Bandana(accent));
        }

        internal static void Finish(ResidentMobile body, ResidentRecord person)
        {
            if (person.DressVersion != 0 || person.Retired || body.Deleted || !body.Alive || body.Backpack == null ||
                person.Gear.Count != 4 || body.Backpack.Serial != person.Gear[0])
                return;
            int trim = Trim(person, 72);
            int color = body.FindItemOnLayer(Layer.Shirt) == null ? trim : body.FindItemOnLayer(Layer.Shirt).Hue;
            bool choice = DailyLife.Trait(person, 73, 2) == 1;
            switch (person.Job)
            {
                case "Miner":
                    Wear(body, person, new FullApron(trim));
                    Wear(body, person, new Bandana(color));
                    break;
                case "Builder":
                    Wear(body, person, new StrawHat(trim));
                    Wear(body, person, new HalfApron(color));
                    break;
                case "Merchant":
                    Wear(body, person, body.Female ? (BaseClothing)new PlainDress(trim) : new Surcoat(trim));
                    Wear(body, person, new WideBrimHat(color));
                    break;
                case "Crafter":
                    switch (person.Trade)
                    {
                        case "Tailoring": Wear(body, person, new Doublet(trim)); break;
                        case "Bowcraft": Wear(body, person, new Tunic(trim)); break;
                        case "Tinkering": Wear(body, person, new HalfApron(trim)); break;
                        case "Carpentry":
                            Wear(body, person, new FullApron(trim));
                            Wear(body, person, new Bandana(color));
                            break;
                        default: Wear(body, person, new FullApron(trim)); break;
                    }
                    break;
                case "Socialite":
                    if (body.Female)
                    {
                        Wear(body, person, new FancyDress(color));
                        Wear(body, person, choice ? (BaseClothing)new FeatheredHat(trim) : new Bonnet(trim));
                    }
                    else
                    {
                        Wear(body, person, choice ? (BaseClothing)new Doublet(trim) : new Surcoat(trim));
                        Wear(body, person, choice ? (BaseClothing)new TricorneHat(color) : new FeatheredHat(color));
                    }
                    Wear(body, person, new Cloak(color));
                    break;
                case "Mage":
                    Wear(body, person, new Robe(color));
                    break;
                case "Adventurer":
                    Wear(body, person, new BodySash(trim));
                    break;
            }
            person.DressVersion = 1;
            ResidentStats.Add(ResidentEvent.Dressed);
        }

        // All five local leg armour families occupy Pants. Only the resident's
        // own issued pair can be stowed without the normal lift check.
        internal static bool Trousers(ResidentMobile body, ResidentRecord person, Item item)
        {
            return item != null && item.GetType() == typeof(LongPants) && item.Layer == Layer.Pants &&
                !item.Deleted && !item.Movable && item.RootParent == body && person.Serial == body.Serial &&
                IssuedPiece.Recorded(person, item);
        }

        internal static bool PutOnTrousers(ResidentMobile body, ResidentRecord person)
        {
            if (!ResidentEconomy.Ready(body, person) || body.FindItemOnLayer(Layer.Pants) != null)
                return false;
            foreach (int serial in person.Gear)
            {
                Item item = World.FindItem(serial);
                if (Trousers(body, person, item) && item.Parent == body.Backpack)
                    return body.EquipItem(item);
            }
            return false;
        }

        internal static int Tier(ResidentMobile body, ResidentRecord person)
        {
            double value;
            if (person.Job == "Mage")
                value = body.Skills.Magery.Base;
            else if (person.Job == "Adventurer")
            {
                Skills skills = body.Skills;
                double style = Math.Max(Math.Max(skills.Swords.Base, skills.Fencing.Base),
                    Math.Max(skills.Bludgeoning.Base, skills.Marksmanship.Base));
                value = Math.Min(style, skills.Tactics.Base);
            }
            else
                return -1;
            return value >= 85.0 ? 3 : value >= 70.0 ? 2 : value >= 55.0 ? 1 : 0;
        }
    }
}
