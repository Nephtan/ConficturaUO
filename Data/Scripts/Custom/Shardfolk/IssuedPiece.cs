using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;

namespace Server.Custom.Confictura.Shardfolk
{
    // Only issued clothing has a repair pattern. A serial in Gear alone never authorizes a grant.
    public sealed class IssuedPiece
    {
        public int Serial, Hue, Slot;
        public string Pattern;

        private static readonly Dictionary<string, Func<int, BaseClothing>> Patterns =
            new Dictionary<string, Func<int, BaseClothing>>
            {
                { typeof(FancyShirt).FullName, hue => new FancyShirt(hue) },
                { typeof(Shirt).FullName, hue => new Shirt(hue) },
                { typeof(LongPants).FullName, hue => new LongPants(hue) },
                { typeof(ThighBoots).FullName, hue => new ThighBoots(hue) },
                { typeof(Sandals).FullName, hue => new Sandals(hue) },
                { typeof(Shoes).FullName, hue => new Shoes(hue) },
                { typeof(Boots).FullName, hue => new Boots(hue) },
                { typeof(FullApron).FullName, hue => new FullApron(hue) },
                { typeof(Bandana).FullName, hue => new Bandana(hue) },
                { typeof(StrawHat).FullName, hue => new StrawHat(hue) },
                { typeof(HalfApron).FullName, hue => new HalfApron(hue) },
                { typeof(PlainDress).FullName, hue => new PlainDress(hue) },
                { typeof(Surcoat).FullName, hue => new Surcoat(hue) },
                { typeof(WideBrimHat).FullName, hue => new WideBrimHat(hue) },
                { typeof(Doublet).FullName, hue => new Doublet(hue) },
                { typeof(Tunic).FullName, hue => new Tunic(hue) },
                { typeof(FancyDress).FullName, hue => new FancyDress(hue) },
                { typeof(FeatheredHat).FullName, hue => new FeatheredHat(hue) },
                { typeof(Bonnet).FullName, hue => new Bonnet(hue) },
                { typeof(TricorneHat).FullName, hue => new TricorneHat(hue) },
                { typeof(Cloak).FullName, hue => new Cloak(hue) },
                { typeof(Robe).FullName, hue => new Robe(hue) },
                { typeof(BodySash).FullName, hue => new BodySash(hue) }
            };

        internal IssuedPiece Snapshot()
        {
            return (IssuedPiece)MemberwiseClone();
        }

        // The native allocator can reuse an absent item's number after a restart.
        // Keep serial-only protection for the pack and older, unpatterned entries.
        internal static bool Recorded(ResidentRecord profile, Item item)
        {
            if (PersonalKit.Personal(item))
                return true;
            if (item == null || !profile.Gear.Contains(item.Serial))
                return false;
            foreach (IssuedPiece row in profile.Outfit)
                if (row.Serial == item.Serial)
                    return row.Pattern == item.GetType().FullName;
            return true;
        }

        internal static bool Uncut(Mobile from, BaseClothing garment)
        {
            ResidentMobile owner = from as ResidentMobile;
            if (owner == null)
                return false;
            ResidentRecord row = ResidentRegistry.ActiveProfile(owner) ?? ResidentRegistry.HeldProfile(owner);
            return row == null || Recorded(row, garment);
        }

        // Only for freshly constructed clothing. Skip numbers reserved by other missing layers.
        internal static BaseClothing ForIssue(ResidentRecord profile, BaseClothing piece, int replacing)
        {
            for (int skipped = 0; piece.Serial != replacing && profile.Gear.Contains(piece.Serial); ++skipped)
            {
                if (piece.Parent != null || piece.Map != Map.Internal || skipped >= profile.Gear.Count)
                    throw new InvalidOperationException("Invalid new outfit piece.");
                Func<int, BaseClothing> create = Patterns[piece.GetType().FullName];
                int hue = piece.Hue;
                piece.Delete();
                piece = create(hue);
            }
            return piece;
        }

        internal static void Register(ResidentRecord profile, BaseClothing piece)
        {
            string pattern = piece.GetType().FullName;
            if (!Patterns.ContainsKey(pattern) || piece.Movable || !profile.Gear.Contains(piece.Serial))
                throw new InvalidOperationException("Unrecognized issue.");
            profile.Outfit.Add(new IssuedPiece { Serial = piece.Serial, Pattern = pattern,
                Hue = piece.Hue, Slot = (int)piece.Layer });
        }

        internal static void Validate(ResidentMobile body, ResidentRecord profile)
        {
            if (profile.Gear == null || profile.Gear.Count < 1 || profile.Gear.Count > 8 ||
                profile.Outfit == null || profile.Outfit.Count >= profile.Gear.Count ||
                body.Backpack == null || body.Backpack.Serial != profile.Gear[0])
                throw new InvalidDataException("Invalid outfit.");

            List<int> ids = new List<int>();
            foreach (int id in profile.Gear)
            {
                if (!((Server.Serial)id).IsItem || ids.Contains(id))
                    throw new InvalidDataException("Repeated gear.");
                ids.Add(id);
            }

            // Older profiles contain serials only. Learn from the real pieces still in custody.
            if (profile.Outfit.Count == 0)
            {
                foreach (int id in profile.Gear)
                {
                    BaseClothing piece = World.FindItem(id) as BaseClothing;
                    if (piece != null && !piece.Deleted && !piece.Movable && piece.RootParent == body &&
                        Patterns.ContainsKey(piece.GetType().FullName))
                        Register(profile, piece);
                }
            }
            List<int> slots = new List<int>();
            ids.Clear();
            foreach (IssuedPiece row in profile.Outfit)
            {
                if (row == null || String.IsNullOrEmpty(row.Pattern) || !Patterns.ContainsKey(row.Pattern) ||
                    row.Hue < 0 || row.Hue > 0xffff || row.Slot < 1 || row.Slot >= (int)Layer.Bank ||
                    profile.Gear.IndexOf(row.Serial) < 1 || ids.Contains(row.Serial) || slots.Contains(row.Slot))
                    throw new InvalidDataException("Invalid clothing record.");
                ids.Add(row.Serial);
                slots.Add(row.Slot);
            }
        }

        private bool Matches(ResidentMobile body, Item item)
        {
            return item != null && !item.Deleted && !item.Movable && item.Serial == Serial &&
                item.GetType().FullName == Pattern && (int)item.Layer == Slot && item.RootParent == body;
        }

        internal static bool Stow(ResidentMobile body, ResidentRecord profile, Item item)
        {
            return profile != null && item.Layer == Layer.OuterTorso && item.Parent == body &&
                body.Backpack != null && profile.Outfit.Exists(row => row.Matches(body, item));
        }

        internal static void Restore(ResidentMobile body, ResidentRecord profile)
        {
            foreach (IssuedPiece row in profile.Outfit)
            {
                if (body.FindItemOnLayer((Layer)row.Slot) != null)
                    continue;
                Item old = World.FindItem(row.Serial);
                if (old != null && old.GetType().FullName == row.Pattern)
                {
                    if (row.Matches(body, old) && old.Parent == body.Backpack)
                        body.EquipItem(old);
                    continue;
                }
                // A different type cannot be the missing garment. Leave that object untouched.
                int index = profile.Gear.IndexOf(row.Serial);
                if (index <= 0)
                    continue;
                BaseClothing piece = ForIssue(profile, Patterns[row.Pattern](row.Hue), row.Serial);
                piece.Movable = false;
                if ((int)piece.Layer == row.Slot && body.EquipItem(piece))
                {
                    profile.Gear[index] = piece.Serial;
                    row.Serial = piece.Serial;
                }
                else if (piece.Parent == null)
                    piece.Delete();
            }
        }
    }
}
