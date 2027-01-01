using System;
using Server.Engines.XmlSpawner2;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Spells;
using Server.Spells.Song;

namespace Server.Custom.Confictura.Shardfolk
{
    // A quote carries no money. Only a resident's next social action can start the song.
    internal sealed class Recital : KnightsMinneSong
    {
        private readonly ResidentMobile m_Singer;
        private readonly ResidentRecord m_Person;
        private readonly PlayerMobile m_Customer;
        private readonly NetState m_Session;
        private readonly Region m_Region;
        private readonly SongBook m_Book;
        private readonly Item m_Lute;
        private readonly string m_Name, m_Ticket;
        private readonly long m_Epoch;
        private readonly int m_Fee, m_Range;
        private DateTime m_Until;
        private bool m_Started, m_Settling, m_Closed;

        private Recital(ResidentMobile singer, ResidentRecord person, PlayerMobile customer,
            SongBook book, int range, DateTime now) : base(singer, null)
        {
            m_Singer = singer;
            m_Person = person;
            m_Customer = customer;
            m_Session = customer.NetState;
            m_Region = singer.Region;
            m_Book = book;
            m_Lute = book.Instrument;
            m_Name = singer.Name;
            m_Ticket = ResidentEconomy.Next(person);
            m_Epoch = person.IntentEpoch;
            m_Fee = ResidentEconomy.Terms.SongFee;
            m_Range = Math.Min(range, 3);
            m_Until = now.AddSeconds(30);
        }

        private sealed class Offer : Gump
        {
            private Recital m_Song;

            internal Offer(Recital song) : base(50, 60)
            {
                m_Song = song;
                AddPage(0);
                AddBackground(0, 0, 409, 204, 5054);
                AddLabel(20, 15, 1152, "Knight's Minne by " + song.m_Name);
                AddLabel(20, 46, 1152, "A song to raise your physical resistance.");
                AddLabel(20, 70, 1152, "Stay within " + song.m_Range + (song.m_Range == 1 ? " tile." : " tiles.") + " The offer lasts 30 seconds.");
                AddLabel(20, 94, 1152, song.m_Fee + " gold from your backpack, only on success.");
                AddLabel(20, 118, 1152, "If the song fails, you keep your gold.");
                AddButton(20, 158, 4005, 4007, 1, GumpButtonType.Reply, 0);
                AddLabel(60, 158, 1152, "Play for me");
                AddButton(210, 158, 4017, 4019, 0, GumpButtonType.Reply, 0);
                AddLabel(250, 158, 1152, "Decline");
            }

            public override void OnResponse(NetState sender, RelayInfo info)
            {
                Recital song = m_Song;
                m_Song = null;
                if (song == null || sender == null || sender != song.m_Session ||
                    sender.Mobile != song.m_Customer || sender.Mobile.NetState != sender)
                    return;

                if (info == null || info.ButtonID != 1)
                    song.Close(false);
                else
                    song.Accept();
            }
        }

        internal static string Ask(ResidentMobile body, Mobile visitor, int range, DateTime now, out bool personal)
        {
            personal = false;
            ResidentRecord person = ResidentRegistry.ActiveProfile(body);
            PlayerMobile customer = visitor as PlayerMobile;
            if (person == null || person.Job != "Socialite" || customer == null)
                return "Try asking one of the musicians in town.";
            if (ResidentEconomy.Terms == null || !ResidentEconomy.Terms.Enabled ||
                ResidentEconomy.Terms.SongFee <= 0 || person.Transactions.Count == 0)
                return "I'm not taking requests at the moment.";
            if (body.Performance != null)
                return "Someone has already asked me to play.";
            if (!body.InRange(customer, 3))
                return "Come a little closer so you can hear the song.";
            SongBook book = ResidentMusic.Ready(body, person);
            if (book == null)
                return "I'm not ready to play yet. I need practice, music and a lute.";
            if (Active(customer))
            {
                personal = true;
                return "You can still hear Knight's Minne. Wait for it to fade.";
            }
            if (customer.PhysicalResistance >= customer.GetMaxResistance(ResistanceType.Physical))
            {
                personal = true;
                return "My song can't raise your resistance any higher.";
            }
            Recital song = new Recital(body, person, customer, book, range, now);
            if (!song.Current(now, false))
                return "I can't perform here just now.";
            customer.CloseGump(typeof(Offer));
            customer.SendGump(new Offer(song));
            return "I'll play Knight's Minne for " + song.m_Fee + " gold if you like.";
        }

        private bool Current(DateTime now, bool reserved)
        {
            return !m_Closed && now < m_Until && !Core.Closing && !World.Loading && !World.Saving &&
                m_Session != null && m_Customer.NetState == m_Session && m_Session.Mobile == m_Customer &&
                m_Customer.AccessLevel == AccessLevel.Player && m_Singer.AccessLevel == AccessLevel.Player &&
                m_Singer.Performance == (reserved ? this : null) && m_Singer.Name == m_Name &&
                m_Singer.Region == m_Region && m_Customer.Region == m_Region &&
                ResidentRegistry.ActiveProfile(m_Singer) == m_Person && m_Person.IntentEpoch == m_Epoch &&
                ResidentEconomy.Terms.Enabled && ResidentEconomy.Terms.SongFee == m_Fee && m_Fee > 0 &&
                ResidentEconomy.Next(m_Person) == m_Ticket && DailyLife.Started(m_Person, now) &&
                LocalTalk.Eligible(m_Customer, m_Singer, m_Range) &&
                ActorRoutine.OwnsRoutine(m_Singer) && ResidentTravel.CanTravel(m_Singer, m_Person) &&
                !ResidentTravel.Busy(m_Singer) && !ResidentPortal.Waiting(m_Singer) &&
                !FieldWork.Busy(m_Singer) && !CraftWork.Busy(m_Singer) &&
                !BankVisit.Inside(m_Singer) && !HuntingTrip.Underway(m_Person) &&
                !CompanionParty.HasSeat(m_Singer) && !m_Singer.Blessed && !m_Customer.Blessed &&
                !m_Customer.Frozen && !m_Customer.Paralyzed && !m_Customer.Criminal && m_Customer.Kills == 0 &&
                m_Customer.Aggressed.Count == 0 && m_Customer.Aggressors.Count == 0 &&
                !XmlPoints.AreInAnyGame(m_Customer) && !XmlPoints.AreInAnyGame(m_Singer) &&
                (m_Customer.NONPK != NONPK.PK || m_Singer.NONPK == NONPK.PK) &&
                m_Singer.CanBeBeneficial(m_Customer, false) && !m_Singer.IsBeneficialCriminal(m_Customer) &&
                NotorietyHandlers.AllowsPaidSupport(m_Singer, m_Customer) &&
                !Active(m_Customer) && m_Customer.PhysicalResistance < m_Customer.GetMaxResistance(ResistanceType.Physical) &&
                ResidentMusic.Ready(m_Singer, m_Person) == m_Book && m_Book.Instrument == m_Lute;
        }

        private bool Funded()
        {
            return m_Customer.Backpack != null && m_Customer.Backpack.Parent == m_Customer &&
                m_Customer.Backpack.GetAmount(typeof(Gold)) >= m_Fee;
        }

        private void Accept()
        {
            DateTime now = DateTime.UtcNow;
            if (!Current(now, false) || !Funded())
            {
                Close(false);
                return;
            }

            m_Singer.Performance = this;
            m_Until = now.AddSeconds(20);
            Timer.DelayCall(TimeSpan.FromSeconds(20), Timeout);
            m_Customer.SendMessage("Stay close while the musician plays.");
        }

        private void Timeout()
        {
            if (!m_Closed)
                Close(false);
        }

        private void Close(bool paid)
        {
            if (m_Closed)
                return;
            m_Closed = true;
            if (m_Singer.Performance == this)
                m_Singer.Performance = null;
            if (m_Session != null && m_Customer.NetState == m_Session && m_Session.Mobile == m_Customer)
                m_Customer.SendMessage(paid ? "You paid " + m_Fee + " gold for Knight's Minne." :
                    "No gold was taken for the song.");
        }

        internal static bool Plan(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            Recital song = body.Performance;
            if (song == null)
                return false;
            if (song.m_Started || !song.Current(now, true))
            {
                song.Close(false);
                return false;
            }
            return ActorRoutine.Offer(body, ActorRoutine.Activity.Social, song.Begin);
        }

        private bool Begin(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!m_Started && body == m_Singer && person == m_Person && Current(DateTime.UtcNow, true) &&
                ResidentEconomy.Ready(body, person) && Funded())
            {
                m_Started = true;
                if (Cast())
                    return true;
            }
            Close(false);
            return false;
        }

        internal bool Payment(ResidentMobile body, ResidentRecord person, string ticket, int host, int item, int fee)
        {
            return m_Settling && m_Started && body == m_Singer && person == m_Person && fee == m_Fee &&
                ticket == m_Ticket && host == m_Customer.Serial && item == m_Lute.Serial &&
                Current(DateTime.UtcNow, true) && Funded();
        }

        private bool Collect()
        {
            if (!Funded())
                return false;
            Gold gold = new Gold(m_Fee);
            bool paid = false;
            try
            {
                if (!ResidentEconomy.CanCarry(m_Singer, gold))
                    return false;
                m_Singer.Backpack.DropItem(gold);
                paid = gold.Parent == m_Singer.Backpack && gold.Amount == m_Fee &&
                    m_Customer.Backpack.ConsumeTotal(typeof(Gold), m_Fee);
                return paid;
            }
            finally
            {
                if (!paid)
                    gold.Delete();
            }
        }

        public override void OnDisturb(DisturbType type, bool message)
        {
            base.OnDisturb(type, message);
            Close(false);
        }

        public override void OnCast()
        {
            bool success = false;
            bool played = false;
            bool attempted = false;
            try
            {
                SongBook book;
                if (m_Closed || !m_Started || m_Singer.Performance != this || m_Singer.Spell != this ||
                    m_Session != m_Customer.NetState || !ActorRoutine.Perceives(m_Singer, m_Customer, m_Range) ||
                    m_Customer.Region != m_Region || m_Singer.Region != m_Region || m_Customer.Hidden ||
                    !Funded() || Active(m_Customer) || !TryBeginPerformance(out book) ||
                    ResidentMusic.Ready(m_Singer, m_Person) != m_Book || book != m_Book || book.Instrument != m_Lute)
                    return;

                attempted = true;
                played = CheckSequence();
                FinishSequence();
                if (!played || !Current(DateTime.UtcNow, true))
                    return;

                // FinishSequence releases the native cast first. Only this exact performance
                // can then book a single sale on the same world-thread callback.
                m_Settling = true;
                success = ResidentEconomy.Settle(m_Singer, m_Person, m_Ticket, Deal.Sale, m_Customer.Serial,
                    m_Lute.Serial, 1, m_Fee, 0, delegate { return PlayFor(m_Customer, Collect); });
                if (success)
                    Acquaintance.Played(m_Person, m_Customer, m_Fee, DateTime.UtcNow);
            }
            finally
            {
                m_Settling = false;
                if (m_Singer.Spell == this)
                    FinishSequence();
                Close(success);
                if (attempted && !m_Lute.Deleted)
                    BardFunctions.UseBardInstrument(m_Lute, played, m_Singer);
            }
        }
    }
}
