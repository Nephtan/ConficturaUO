using System;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    internal static class ResidentMusic
    {
        internal const int Minne = 360;
        private const string Learned = "I bought what I needed for Knight's Minne.";
        private const string TakingRequests = "I can play Knight's Minne now. Ask me for a song.";

        // An earlier shop report can outlast the instrument or a change in service terms.
        internal static string Report(Mobile actor, ResidentRecord person, string fact)
        {
            if (fact != Learned && fact != TakingRequests)
                return fact;
            ResidentMobile singer = actor as ResidentMobile;
            TradeTerms terms = ResidentEconomy.Terms;
            return singer != null && terms != null && terms.Enabled && terms.SongFee > 0 &&
                singer.Performance == null && Ready(singer, person) != null ? TakingRequests : Learned;
        }

        internal static bool Trained(ResidentMobile body, ResidentRecord person)
        {
            return person != null && person.Job == "Socialite" && body.Backpack != null &&
                body.Skills[SkillName.Musicianship].Value >= 50.0;
        }

        private static Item Held(ResidentMobile body, Type type)
        {
            foreach (Item item in body.Backpack.Items)
                if (item.GetType() == type && item.Movable && !item.Deleted &&
                    item.Parent == body.Backpack && item.GetBounce() == null && !item.InSecureTrade)
                    return item;
            return null;
        }

        internal static SongBook Ready(ResidentMobile body, ResidentRecord person)
        {
            if (!Trained(body, person))
                return null;
            SongBook book = Held(body, typeof(SongBook)) as SongBook;
            Lute lute = Held(body, typeof(Lute)) as Lute;
            if (book == null || !book.HasSpell(Minne) || lute == null || lute.UsesRemaining <= 0 ||
                book.Instrument != lute || Spellbook.Find(body, -1, SpellbookType.Song) != book)
                return null;
            return book;
        }

        // Shop one item at a time. An out-of-stock page never consumes the book.
        internal static Type Missing(ResidentMobile body, ResidentRecord person)
        {
            if (!Trained(body, person))
                return null;
            SongBook book = Held(body, typeof(SongBook)) as SongBook;
            if (book == null)
                return typeof(SongBook);
            if (!book.HasSpell(Minne) && Held(body, typeof(KnightsMinneScroll)) == null)
                return typeof(KnightsMinneScroll);
            return Held(body, typeof(Lute)) == null ? typeof(Lute) : null;
        }

        internal static bool Prepare(ResidentMobile body, ResidentRecord person)
        {
            if (!Trained(body, person) || !ResidentEconomy.Ready(body, person))
                return false;
            SongBook book = Held(body, typeof(SongBook)) as SongBook;
            if (book == null)
                return false;
            if (!book.HasSpell(Minne))
            {
                KnightsMinneScroll music = Held(body, typeof(KnightsMinneScroll)) as KnightsMinneScroll;
                if (music == null || music.Amount != 1 || !music.VerifyMove(body) || !music.CheckLift(body) ||
                    !book.OnDragDrop(body, music) || !music.Deleted || !book.HasSpell(Minne))
                    return false;
            }
            Lute lute = Held(body, typeof(Lute)) as Lute;
            if (lute != null && lute.UsesRemaining > 0)
                book.Instrument = lute;
            return Ready(body, person) != null;
        }

        internal static string Shop(ResidentMobile body, ResidentRecord person, Waypoint site, BaseVendor shop)
        {
            Type missing = Missing(body, person);
            if (missing == null || !ResidentEconomy.Ready(body, person))
                return null;
            GenericBuyInfo line = TownTrade.Find(shop, missing);
            if (line == null || TownTrade.Buy(body, person, site, line, 1, Deal.Purchase) == null)
                return null;
            if (Prepare(body, person))
                return Learned;
            if (missing == typeof(SongBook))
                return "I bought a book for my sheet music.";
            return missing == typeof(Lute) ? "I bought a lute." : "I bought the music for Knight's Minne.";
        }
    }
}
