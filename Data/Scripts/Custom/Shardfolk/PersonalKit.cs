using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Custom.Confictura.Shardfolk
{
    // These are the actual tools and consumables, distinct from the replacement
    // patterns for issued clothing. A broken tool never becomes an entitlement.
    internal sealed class PersonalKit
    {
        private sealed class Piece
        {
            internal Item Asset;
            internal int Units, Cost;
        }

        private static readonly Dictionary<Item, PersonalKit> Owners = new Dictionary<Item, PersonalKit>();
        private readonly List<Piece> m_Pieces = new List<Piece>();
        private readonly ResidentMobile m_Body;
        private int m_Cost;

        private PersonalKit(ResidentMobile body)
        {
            m_Body = body;
        }

        internal int Basis { get { return m_Cost; } }

        internal static bool Personal(Item item)
        {
            return item != null && Owners.ContainsKey(item);
        }

        internal static int Price(ResidentRecord owner, Item item)
        {
            PersonalKit kit;
            if (owner != null && item != null && Owners.TryGetValue(item, out kit) &&
                kit.m_Body.ProfileKey == owner.Id && kit.m_Body.Incarnation == owner.Incarnation &&
                kit.m_Body.Serial == owner.Serial && item.RootParent == kit.m_Body)
                foreach (Piece piece in kit.m_Pieces)
                    if (piece.Asset == item)
                        return piece.Cost;
            return 0;
        }

        internal static void Removed(Item item)
        {
            PersonalKit kit;
            if (item.Deleted && Owners.TryGetValue(item, out kit))
            {
                kit.m_Pieces.RemoveAll(piece => piece.Asset == item);
                Owners.Remove(item);
            }
        }

        // This is also the v3 catalogue for surviving pieces. Preserve these prices
        // when changing future issues. A missing spent piece never gets replaced.
        private sealed class Pattern
        {
            internal Type Kind;
            internal int Units, Cost;
            internal Func<Item> Make;
        }

        private static Pattern Line<T>(int cost, int units = 1) where T : Item, new()
        {
            return new Pattern { Kind = typeof(T), Units = units, Cost = cost, Make = delegate { return new T(); } };
        }

        // StoreSalesList face values include the initial pages. No sale or profit is recorded.
        private static readonly Pattern[] Shovels = { Line<Shovel>(12) };
        private static readonly Dictionary<SkillName, Pattern[]> Catalog = new Dictionary<SkillName, Pattern[]>
        {
            { SkillName.Mining, new[] { Line<Pickaxe>(25) } },
            { SkillName.Blacksmith, new[] { Line<Tongs>(13) } },
            { SkillName.Tinkering, new[] { Line<TinkerTools>(7) } },
            { SkillName.Lumberjacking, new[] { Line<Hatchet>(25) } },
            { SkillName.Carpentry, new[] { Line<Saw>(15) } },
            { SkillName.Bowcraft, new[] { Line<FletcherTools>(SupplyPrices.Fletching) } },
            { SkillName.Tailoring, new[] { Line<SewingKit>(SupplyPrices.Sewing), Line<Scissors>(11) } },
            { SkillName.Mercantile, new Pattern[0] },
            { SkillName.Musicianship, new[] { Line<Lute>(21), Line<SongBook>(24 + 32) } },
            { SkillName.Magery, new[] { Line<Spellbook>(18 + 12 + 12 + 22), Line<SulfurousAsh>(30, 10),
                Line<Garlic>(15, 5), Line<Ginseng>(15, 5), Line<SpidersSilk>(15, 5) } },
            { SkillName.Swords, new[] { Line<Longsword>(55), Line<Bandage>(12, 6) } },
            { SkillName.Fencing, new[] { Line<Kryss>(32), Line<Bandage>(12, 6) } },
            { SkillName.Bludgeoning, new[] { Line<Club>(16), Line<Bandage>(12, 6) } },
            { SkillName.Marksmanship, new[] { Line<Bow>(40), Line<Arrow>(24, 12), Line<Bandage>(12, 6) } }
        };

        private void Prepare(ResidentBuild build)
        {
            Pattern[] plan = build.Role == SkillName.Mining && build.Dress == ResidentBuild.Style.Outer ?
                Shovels : Catalog[build.Role];
            foreach (Pattern pattern in plan)
            {
                Item item = pattern.Make();
                m_Pieces.Add(new Piece { Asset = item, Cost = pattern.Cost, Units = pattern.Units });
                m_Cost = checked(m_Cost + pattern.Cost);
                item.Amount = pattern.Units;
                SongBook songs = item as SongBook;
                if (songs != null)
                {
                    songs.Content = 1UL << (ResidentMusic.Minne - songs.BookOffset);
                    songs.Instrument = (Lute)m_Pieces[0].Asset;
                }
                else if (item is Spellbook)
                    ((Spellbook)item).Content = (1UL << 3) | (1UL << 4) | (1UL << 10);
            }
        }

        private bool Matches(ResidentRecord person)
        {
            SkillName main, partner;
            if (!DailyLife.StartingPair(person, true, out main, out partner))
                return false;
            SkillName role = main == SkillName.Healing ? partner : main;
            Pattern[] plan;
            if (role == SkillName.Mining && m_Cost == Shovels[0].Cost)
                plan = Shovels;
            else if (!Catalog.TryGetValue(role, out plan))
                return false;
            int total = 0, next = 0;
            foreach (Pattern pattern in plan)
            {
                total += pattern.Cost;
                if (next < m_Pieces.Count)
                {
                    Piece piece = m_Pieces[next];
                    if (piece.Asset != null && piece.Asset.GetType() == pattern.Kind &&
                        piece.Units == pattern.Units && piece.Cost == pattern.Cost)
                        ++next;
                }
            }
            return total == m_Cost && next == m_Pieces.Count;
        }

        internal bool WearWeapon(ResidentMobile body, ResidentRecord person)
        {
            if (m_Body == body && person.Job == "Adventurer")
                foreach (Piece piece in m_Pieces)
                {
                    BaseWeapon weapon = piece.Asset as BaseWeapon;
                    if (weapon != null && weapon.Parent == body.Backpack && Price(person, weapon) > 0)
                        return ExpeditionKit.Wear(body, person, weapon);
                }
            return false;
        }

        private bool Give(Item item, ResidentRecord person)
        {
            if (!ResidentEconomy.CanCarry(m_Body, item) || !item.Movable || item.Parent != null)
                return false;
            // Use DropItem directly. Stacking with other goods would destroy the item's identity.
            m_Body.Backpack.DropItem(item);
            if (item.Deleted || item.Parent != m_Body.Backpack)
                return false;
            if (person.Job == "Adventurer" && item is BaseWeapon)
                return item.VerifyMove(m_Body) && item.CheckLift(m_Body) &&
                    ExpeditionKit.Fits(m_Body, person, (BaseWeapon)item) &&
                    m_Body.EquipItem(item) && item.Parent == m_Body;
            return true;
        }

        internal static bool Issue(ResidentMobile body, ResidentRecord person, ResidentBuild build, int grant)
        {
            if (body.Kit != null || body.Backpack == null || body.Backpack.Items.Count != 0 ||
                grant != TradeBook.StarterTarget)
                return false;

            PersonalKit kit = new PersonalKit(body);
            Gold cash = null;
            bool issued = false;
            try
            {
                kit.Prepare(build);
                if (kit.m_Cost < 0 || kit.m_Cost > grant - grant / 4)
                    return false;
                foreach (Piece piece in kit.m_Pieces)
                {
                    Owners.Add(piece.Asset, kit);
                    if (!kit.Give(piece.Asset, person))
                        return false;
                }
                cash = new Gold(grant - kit.m_Cost);
                if (!kit.Give(cash, person) || cash.Amount + kit.m_Cost != grant)
                    return false;
                body.Kit = kit;
                issued = true;
                return true;
            }
            finally
            {
                if (!issued)
                {
                    if (cash != null)
                        cash.Delete();
                    // Remove before Delete, which also calls Removed on a parented item.
                    foreach (Piece piece in kit.m_Pieces)
                    {
                        Owners.Remove(piece.Asset);
                        piece.Asset.Delete();
                    }
                }
            }
        }

        // Both loaded and newly created items must still belong to exactly this
        // resident. Never claim a replacement, a recycled serial or a bank lot.
        internal bool Valid(ResidentMobile body, ResidentRecord person)
        {
            if (m_Body != body || person.Transactions.Count == 0 || person.Supplement != null ||
                person.Transactions[0].Gold != TradeBook.StarterTarget || m_Cost < 0 ||
                m_Cost > TradeBook.StarterTarget * 3 / 4 || m_Pieces.Count > 5 || !Matches(person))
                return false;
            int left = m_Cost;
            foreach (Piece piece in m_Pieces)
            {
                Item item = piece.Asset;
                PersonalKit owner;
                if (item == null || item.Deleted || World.FindItem(item.Serial) != item ||
                    !Owners.TryGetValue(item, out owner) || owner != this || !item.Movable ||
                    item.RootParent != body || (item.Parent != body && item.Parent != body.Backpack) ||
                    item.Amount <= 0 || item.Amount > piece.Units || piece.Units < 1 || piece.Units > 12 ||
                    piece.Cost < 1 || piece.Cost > left || person.Gear.Contains(item.Serial) ||
                    person.Lots.Exists(lot => lot.Serial == item.Serial))
                    return false;
                left -= piece.Cost;
            }
            return true;
        }

        internal static void Write(GenericWriter writer, PersonalKit kit)
        {
            writer.Write(kit == null ? -1 : kit.m_Cost);
            if (kit == null)
                return;
            writer.Write(kit.m_Pieces.Count);
            foreach (Piece piece in kit.m_Pieces)
            {
                writer.Write(piece.Asset);
                writer.Write(piece.Asset.GetType().FullName);
                writer.Write(piece.Units);
                writer.Write(piece.Cost);
            }
        }

        internal static PersonalKit Read(GenericReader reader, ResidentMobile body)
        {
            int cost = reader.ReadInt();
            if (cost == -1)
                return null;
            int count = reader.ReadInt();
            if (cost < 0 || cost > TradeBook.StarterTarget * 3 / 4 || count < 0 || count > 5)
                throw new InvalidDataException("Invalid personal allowance.");
            PersonalKit kit = new PersonalKit(body);
            kit.m_Cost = cost;
            for (int i = 0; i < count; ++i)
            {
                Item item = reader.ReadItem();
                string type = reader.ReadString();
                if (item == null || item.GetType().FullName != type || Owners.ContainsKey(item))
                    throw new InvalidDataException("Missing or ambiguous personal item.");
                kit.m_Pieces.Add(new Piece { Asset = item, Units = reader.ReadInt(), Cost = reader.ReadInt() });
                Owners.Add(item, kit);
            }
            return kit;
        }
    }

    public sealed partial class ResidentMobile
    {
        internal PersonalKit Kit;

        public override bool CheckLift(Mobile from, Item item, ref LRReason reject)
        {
            return (from == this || !PersonalKit.Personal(item)) && base.CheckLift(from, item, ref reject);
        }

        public override bool CheckItemUse(Mobile from, Item item)
        {
            return (from == this || !PersonalKit.Personal(item)) && base.CheckItemUse(from, item);
        }

        public override void OnItemRemoved(Item item)
        {
            PersonalKit.Removed(item);
            base.OnItemRemoved(item);
        }
    }

    internal static partial class ResidentEconomy
    {
        internal static bool CanFund(ResidentRecord profile)
        {
            return m_Book != null && m_Book.CanFund(profile);
        }

        // Admission precedes AI registration. Ordinary purchases still require a live work turn.
        internal static bool Open(ResidentMobile body, ResidentRecord profile, ResidentBuild build)
        {
            if (m_Book == null || body.Kit != null || profile.Transactions.Count != 0 ||
                ResidentRegistry.ActiveProfile(body) != profile || body.Map != Map.Internal ||
                body.Opening != SkillOpening.Created || World.Loading || World.Saving ||
                System.Threading.Thread.CurrentThread != Core.Thread)
                return false;
            const int total = TradeBook.StarterTarget;
            if (!m_Book.Apply(profile, m_Book.GrantTicket(profile), Deal.Grant, 0, 0, 1, total, 0,
                DateTime.UtcNow.Ticks, delegate { return PersonalKit.Issue(body, profile, build, total); }))
                return false;
            ResidentStats.Payment(profile, Deal.Grant, total, 0);
            return body.Kit != null && body.Kit.Valid(body, profile);
        }
    }
}
