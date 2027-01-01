using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;

namespace Server.Gumps
{
    // Both choices refer to one ghost, one public stone and one quoted payment.
    internal sealed class CityReturn
    {
        private readonly CityResurrectionStone m_Stone;
        private readonly CivicSign m_Sign;
        private readonly CityManagementStone m_City;
        internal readonly RevivalTerms Terms;

        private CityReturn(PlayerMobile from, CityResurrectionStone stone)
        {
            m_Stone = stone;
            m_Sign = stone.Sign;
            m_City = m_Sign.Stone;
            Terms = new RevivalTerms(from, m_City.ResFee);
        }

        private bool Valid(PlayerMobile from)
        {
            return from != null && !from.Deleted && from.Player && !from.Alive &&
                !m_Stone.Deleted && m_Stone.Parent == null && m_Stone.Map == from.Map &&
                m_Stone.Sign == m_Sign && !m_Sign.Deleted && m_Sign.Stone == m_City &&
                !m_City.Deleted && m_City.HasHealer && m_City.ResStone == m_Stone &&
                m_City.ResFee == Terms.Fee && from.InRange(m_Stone, 2) && from.InLOS(m_Stone) &&
                Terms.Current(from);
        }

        internal static void Open(Mobile visitor, CityResurrectionStone stone)
        {
            PlayerMobile from = visitor as PlayerMobile;
            if (from == null || from.Deleted || from.Alive || !from.Player || stone == null || stone.Deleted)
                return;
            if (stone.Sign == null || stone.Sign.Deleted || stone.Sign.Stone == null || stone.Sign.Stone.Deleted)
            {
                from.SendMessage(53, "This stone is not linked to a city. Contact a game master.");
                return;
            }
            if (from.Map != stone.Map || !from.InRange(stone, 2) || !from.InLOS(stone))
            {
                from.SendMessage("Move closer and keep the stone in sight.");
                return;
            }
            CityReturn offer = new CityReturn(from, stone);
            from.CloseGump(typeof(CityResFeeGump));
            from.CloseGump(typeof(ResurrectCostGump));
            if (offer.Terms.Fee != 0)
                from.SendGump(new CityResFeeGump(from, offer));
            else
                offer.Review(from);
        }

        internal string Summary
        {
            get
            {
                string tribute = Terms.Hardship ? Terms.Price + " waived for hardship" :
                    Terms.Tithe > 0 ? Terms.Tithe + " tithing points" : Terms.Price + " gold";
                return "City fee " + Terms.Fee + " gold<BR>Shrine tribute " + tribute +
                    "<BR>Bank withdrawal " + Terms.Gold + " gold";
            }
        }

        internal void Review(PlayerMobile from)
        {
            if (!Valid(from))
            {
                if (Banker.GetBalance(from) < Terms.Fee)
                    from.SendMessage("You need {0} gold in the bank for the city fee.", Terms.Fee);
                else
                    from.SendMessage("The offer has expired or the stone cannot be used here.");
                return;
            }
            from.CloseGump(typeof(ResurrectCostGump));
            from.SendGump(new ResurrectCostGump(from, 2, this));
        }

        internal void Accept(PlayerMobile from, RevivalChoice offer, int choice)
        {
            if (!Valid(from) || !Terms.Revive(from, m_City, offer, choice))
            {
                if (!from.Alive)
                    from.SendMessage("You remain a ghost. Nothing was charged. Request a new offer at the stone.");
                return;
            }
            from.Hidden = true;
            if (Terms.Gold > 0)
            {
                from.SendLocalizedMessage(1060398, Terms.Gold.ToString());
                from.SendLocalizedMessage(1060022, Banker.GetBalance(from).ToString());
            }
            if (Terms.Tithe > 0)
                from.SendMessage("You offered {0} tithing points and have {1} left.", Terms.Tithe, from.TithingPoints);
        }
    }

    public class CityResFeeGump : Gump
    {
        private readonly CityReturn m_Offer;
        private const int Continue = 1;
        private const int Decline = 2;

        internal CityResFeeGump(PlayerMobile from, CityReturn offer)
            : base(50, 50)
        {
            from.CloseGump(typeof(CityResFeeGump));
            m_Offer = offer;
            Closable = true;
            Disposable = true;
            Dragable = true;
            Resizable = false;
            AddPage(0);
            AddBackground(0, 0, 372, 218, 5120);
            AddItem(9, 16, 2);
            AddItem(30, 16, 3);
            AddHtml(71, 15, 287, 30, "<BASEFONT COLOR=WHITE>City resurrection</BASEFONT>", false, false);
            AddHtml(71, 45, 287, 78, "<BASEFONT COLOR=WHITE>" + offer.Summary + "</BASEFONT>", false, false);
            AddHtml(19, 122, 335, 52, "<BASEFONT COLOR=WHITE>Review the shrine's terms next. You only pay if you return to life.</BASEFONT>", false, false);
            AddButton(82, 180, 247, 248, Continue, GumpButtonType.Reply, 0);
            AddButton(224, 180, 241, 242, Decline, GumpButtonType.Reply, 0);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            PlayerMobile from = state.Mobile as PlayerMobile;
            if (from == null || from.Deleted || from.Alive || info.ButtonID <= 0)
                return;
            switch (info.ButtonID)
            {
                case Continue:
                    m_Offer.Review(from);
                    break;
                case Decline:
                    break;
            }
        }
    }
}