using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Accounting;
using Server.Commands;
using Server.Commands.Generic;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Regions;

namespace Server.Gumps
{
    // Ephemeral state for a single offer. Neither a moved corpse nor a later
    // death of the same character inherits permission from a previous window.
    internal sealed class RevivalChoice
    {
        internal const int Here = 1, Decline = 2, Body = 3;
        private readonly PlayerMobile m_Patient;
        private readonly NetState m_Client;
        private readonly int m_Death;
        private readonly Corpse m_Body;
        private readonly Map m_Map;
        private readonly Point3D m_Site;
        private readonly Mobile m_Helper;
        private readonly int m_Range;
        private readonly bool m_BodyOnly;
        private readonly bool m_AllowHere;
        private readonly bool m_AllowBody;
        private bool m_Used;

        internal RevivalChoice(Mobile patient, Mobile helper = null, int range = 0, Corpse selected = null)
        {
            m_Patient = patient as PlayerMobile;
            if (m_Patient == null || !m_Patient.Player)
                return;
            m_Death = m_Patient.DeathSequence;
            m_Client = patient.NetState;
            m_Helper = helper;
            m_Range = range;
            m_BodyOnly = selected != null;
            m_Body = selected ?? patient.Corpse as Corpse;
            if (m_Body != null)
            {
                m_Map = m_Body.Map;
                m_Site = m_Body.Location;
            }
            m_AllowHere = !m_BodyOnly && ResurrectionTarget.Here(patient);
            m_AllowBody = ResurrectionTarget.CanReturn(patient, m_Body);
        }

        internal void AddOptions(Gump view)
        {
            if (m_AllowHere)
            {
                view.AddButton(10, 225, 4023, 4023, Here, GumpButtonType.Reply, 0);
                view.AddHtml(46, 225, 85, 24, "<BASEFONT COLOR=#FFF0CC>Rise here</BASEFONT>", false, false);
            }
            if (m_AllowBody)
            {
                view.AddButton(130, 225, 4023, 4023, Body, GumpButtonType.Reply, 0);
                view.AddHtml(166, 225, 115, 24, "<BASEFONT COLOR=#FFF0CC>Rise at my body</BASEFONT>", false, false);
            }
            view.AddHtml(265, 225, 96, 24, "<BASEFONT COLOR=#FFF0CC><RIGHT>Stay a ghost</RIGHT></BASEFONT>", false, false);
            view.AddButton(367, 225, 4020, 4020, Decline, GumpButtonType.Reply, 0);
        }

        internal bool Current(Mobile patient)
        {
            return !m_Used && m_Patient != null && patient == m_Patient && !patient.Alive &&
                !patient.Deleted && m_Death == m_Patient.DeathSequence && m_Client != null && m_Client == patient.NetState;
        }

        internal bool Available(Mobile patient, int choice)
        {
            if (!Current(patient))
                return false;
            if (choice == Here)
            {
                if (!m_AllowHere || !ResurrectionTarget.Here(patient))
                    return false;
            }
            else if (choice != Body || !m_AllowBody || m_Body.Map != m_Map ||
                m_Body.Location != m_Site || !ResurrectionTarget.CanReturn(patient, m_Body))
                return false;

            return m_Helper == null || ResurrectionTarget.CanAid(patient, m_Helper, m_Range, m_BodyOnly ? m_Body : null);
        }

        internal bool Revive(Mobile patient, int choice)
        {
            if (!Available(patient, choice))
                return false;
            m_Used = true;
            return ResurrectionTarget.Return(patient, choice == Body ? m_Body : null, patient.Resurrect);
        }
    }

    public class ResurrectCostGump : Gump
    {
        private int m_Price;
        private int m_Healer;
        private int m_Bank;
        private int m_Tithe;
        private int m_ResurrectType;
        private readonly bool m_FromSpace;
        private readonly bool m_WarnOfLoss;

        private readonly CityReturn m_City;
        private readonly RevivalChoice m_Choice;
        private readonly RevivalTerms m_Terms;
        private readonly Func<Mobile, bool> m_Eligible;

        public ResurrectCostGump(Mobile owner, int healer)
            : this(owner, healer, null) { }

        internal ResurrectCostGump(Mobile owner, int healer, CityReturn city, Func<Mobile, bool> eligible = null)
            : base(50, 50)
        {
            owner.CloseGump(typeof(ResurrectCostGump));
            AutoRessurection.BeginHealerOffer(owner);
            m_Eligible = eligible;
            m_Choice = new RevivalChoice(owner);
            owner.SendSound(0x0F8);
            m_City = city;
            if (city != null)
            {
                AddCityChoice(owner, city);
                return;
            }
            string color = "#b7cbda";

            m_Healer = healer;
            m_Terms = new RevivalTerms((PlayerMobile)owner, 0);
            m_Price = m_Terms.Price;
            m_Bank = Banker.GetBalance(owner);
            m_Tithe = owner.TithingPoints;
            m_ResurrectType = 0;

            string sText = "";

            string c1 = "5";
            string c2 = "10";
            string loss = "";

            m_FromSpace = GetPlayerInfo.isFromSpace(owner);
            if (m_FromSpace)
            {
                loss =
                    " If you do, you will suffer a "
                    + c2
                    + "% loss to your fame and karma. You will also lose "
                    + c1
                    + "% of your statistics and skills.";
                c1 = "10";
                c2 = "20";
            }

            if (m_Price > 0)
            {
                if (m_Price > m_Bank && m_Price > m_Tithe)
                {
                    if (m_Healer < 2)
                    {
                        sText =
                            "You currently do not have enough gold in the bank or tithed to provide an offering to the healer. Do you wish to plead to the healer for your life back now, without providing tribute? If you do, you will suffer a "
                            + c2
                            + "% loss to your fame and karma. You will also lose "
                            + c1
                            + "% of your statistics and skills.";
                    }
                    else
                    {
                        sText =
                            "You currently do not have enough gold in the bank or tithed to provide an offering to the shrine. Do you wish to plead to the gods for your life back now, without providing tribute? If you do, you will suffer a "
                            + c2
                            + "% loss to your fame and karma. You will also lose "
                            + c1
                            + "% of your statistics and skills.";

                        if (m_Healer == 3)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to Azrael. Do you wish to plead to him for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 4)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the Reaper. Do you wish to plead to him for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 5)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the goddess of the sea. Do you wish to plead to Amphitrite for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 6)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the Archmages. Do you wish to plead to the Archmages for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 7)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to Sin'Vraal. Do you wish to plead to him for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 8)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the god of the sea. Do you wish to plead to Neptune for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 9)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the lord of the sea. Do you wish to plead to Poseidon for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 10)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to Ktulu. Do you wish to plead to him for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 11)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to Durama. Do you wish to plead for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                        else if (m_Healer == 12)
                        {
                            sText =
                                "You currently do not have enough gold in the bank or tithed to provide an offering to the Ancient Dryad. Do you wish to plead for your life back now, without providing tribute? If you do, you will suffer a "
                                + c2
                                + "% loss to your fame and karma. You will also lose "
                                + c1
                                + "% of your statistics and skills.";
                        }
                    }
                    m_ResurrectType = 1;
                }
                else
                {
                    string tribute = "tithing";
                    if (m_Bank >= m_Price)
                    {
                        tribute = "gold in the bank";
                    }

                    if (m_Healer < 2)
                    {
                        sText =
                            "You currently have enough "
                            + tribute
                            + " to provide an offering to the healer. Do you wish to offer the tribute to the healer for your life back?"
                            + loss;
                    }
                    else
                    {
                        sText =
                            "You currently have enough "
                            + tribute
                            + " to provide an offering to the shrine. Do you wish to offer the tribute to the gods for your life back?"
                            + loss;

                        if (m_Healer == 3)
                        {
                            sText =
                                "Azrael is not ready for your soul just yet, and you currently have enough "
                                + tribute
                                + " to provide an offering to him. Do you wish to offer the tribute to Azrael for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 4)
                        {
                            sText =
                                "Although the Reaper would gladly take your soul, he thinks your time has come to an end too soon. You currently have enough "
                                + tribute
                                + " to provide an offering to the Reaper. Do you wish to offer the tribute to him for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 5)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to the goddess of the sea. Do you wish to offer the tribute to Amphitrite for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 6)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to the Archmages. Do you wish to offer the tribute to the Archmages for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 7)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to Sin'Vraal. Do you wish to offer the tribute to Sin'Vraal for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 8)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to the god of the sea. Do you wish to offer the tribute to Neptune for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 9)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to the lord of the sea. Do you wish to offer the tribute to Poseidon for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 10)
                        {
                            sText =
                                "Ktulu is not ready for your soul just yet, and you currently have enough "
                                + tribute
                                + " to provide an offering to him. Do you wish to offer the tribute to Ktulu for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 11)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to Durama. Do you wish to offer the tribute for your life back?"
                                + loss;
                        }
                        else if (m_Healer == 12)
                        {
                            sText =
                                "You currently have enough "
                                + tribute
                                + " to provide an offering to the Ancient Dryad. Do you wish to offer the tribute for your life back?"
                                + loss;
                        }
                    }
                    m_ResurrectType = 2;
                }
            }
            else
            {
                if (m_Healer < 2)
                {
                    sText = "Do you wish to have the healer return you to life?";
                }
                else
                {
                    sText = "Do you wish to have the gods return you to life?";

                    if (m_Healer == 3)
                    {
                        sText = "Do you wish to have Azrael return you to life?";
                    }
                    else if (m_Healer == 4)
                    {
                        sText = "Do you wish to have the Reaper return you to life?";
                    }
                    else if (m_Healer == 5)
                    {
                        sText = "Do you wish to have Amphitrite return you to life?";
                    }
                    else if (m_Healer == 6)
                    {
                        sText = "Do you wish to have the Archmages return you to life?";
                    }
                    else if (m_Healer == 7)
                    {
                        sText = "Do you wish to have Sin'Vraal return you to life?";
                    }
                    else if (m_Healer == 8)
                    {
                        sText = "Do you wish to have Neptune return you to life?";
                    }
                    else if (m_Healer == 9)
                    {
                        sText = "Do you wish to have Poseidon return you to life?";
                    }
                    else if (m_Healer == 10)
                    {
                        sText = "Do you wish to have Ktulu return you to life?";
                    }
                    else if (m_Healer == 11)
                    {
                        sText = "Do you wish to have Durama return you to life?";
                    }
                    else if (m_Healer == 12)
                    {
                        sText = "Do you wish to have the Ancient Dryad return you to life?";
                    }
                }
            }

            string sGrave = "RETURN TO THE LIVING";
            switch (Utility.RandomMinMax(0, 3))
            {
                case 0:
                    sGrave = "YOUR LIFE BACK";
                    break;
                case 1:
                    sGrave = "YOUR RESURRECTION";
                    break;
                case 2:
                    sGrave = "RETURN TO THE LIVING";
                    break;
                case 3:
                    sGrave = "RETURN FROM THE DEAD";
                    break;
            }

            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;

            AddPage(0);

            m_WarnOfLoss = (m_ResurrectType == 1 && Death.HasImmediatePenalty(owner))
                || (m_ResurrectType == 2 && m_FromSpace);
            if (m_WarnOfLoss)
            {
                sGrave = "RESURRECTION WITH LOSS";
                color = "#FFD3B8";
            }
            else if (m_ResurrectType == 1)
                sText = "You cannot afford the tribute. You may return to life without losing stats, skills, fame or karma.";

            ResurrectNowGump.AddOfferArt(this, owner, m_WarnOfLoss);
            AddHtml(
                10,
                11,
                349,
                20,
                @"<BODY><BASEFONT Color=" + color + ">" + sGrave + "</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );
            AddButton(368, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);

            AddHtml(
                11,
                41,
                385,
                141,
                @"<BODY><BASEFONT Color=" + color + ">" + sText + "</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );

            m_Choice.AddOptions(this);

            if (m_Price > 0)
            {
                AddHtml(
                    238,
                    193,
                    100,
                    20,
                    @"<BODY><BASEFONT Color=" + color + ">Resurrect:</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                AddHtml(
                    343,
                    194,
                    54,
                    20,
                    @"<BODY><BASEFONT Color="
                        + color
                        + ">"
                        + String.Format("{0} Gold", m_Price)
                        + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
            }

            if (m_Bank >= m_Price && m_Price > 0)
            {
                AddHtml(
                    11,
                    195,
                    61,
                    20,
                    @"<BODY><BASEFONT Color=" + color + ">Bank:</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                AddHtml(
                    77,
                    195,
                    100,
                    20,
                    @"<BODY><BASEFONT Color="
                        + color
                        + ">"
                        + String.Format("{0} Gold", m_Bank)
                        + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
            }
            else if (m_Tithe >= m_Price && m_Price > 0)
            {
                AddHtml(
                    11,
                    195,
                    61,
                    20,
                    @"<BODY><BASEFONT Color=" + color + ">Tithe:</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                AddHtml(
                    77,
                    195,
                    100,
                    20,
                    @"<BODY><BASEFONT Color="
                        + color
                        + ">"
                        + (owner.TithingPoints).ToString()
                        + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
            }
        }

        private void AddCityChoice(Mobile owner, CityReturn city)
        {
            RevivalTerms terms = city.Terms;
            AddPage(0);
            ResurrectNowGump.AddOfferArt(this, owner, terms.Penalty);
            AddHtml(13, 11, 340, 24, "<BASEFONT COLOR=#FFF0CC>" +
                (terms.Penalty ? "RESURRECTION WITH LOSS" : "CITY RESURRECTION") + "</BASEFONT>", false, false);
            AddButton(368, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);
            AddHtml(14, 44, 378, 72, "<BASEFONT COLOR=#FFF0CC>" + city.Summary + "</BASEFONT>", false, false);
            string notice = terms.Penalty ? String.Format(
                "Base stats and eligible skills fall by {0}% before rounding. Positive fame and karma can fall by {1}%.",
                terms.Hardship && terms.Space ? 10 : 5, terms.Hardship && terms.Space ? 20 : 10) :
                "You keep your stats, skills, fame and karma.";
            AddHtml(14, 119, 378, 100, "<BASEFONT COLOR=#FFE6CE>" + notice +
                " You only pay if you return to life.</BASEFONT>", false, false);
            m_Choice.AddOptions(this);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            Mobile from = state.Mobile;
            if (!m_Choice.Current(from))
                return;

            from.SendSound(0x0F8);
            from.CloseGump(typeof(ResurrectCostGump));
            int choice = info.ButtonID;
            if (choice != RevivalChoice.Here && choice != RevivalChoice.Body)
            {
                from.SendMessage("You decide to remain in the spirit realm.");
                return;
            }
            if (m_Eligible != null && !m_Eligible(from))
            {
                from.SendMessage("That source of aid is no longer available.");
                return;
            }

            if (m_City != null)
            {
                m_City.Accept((PlayerMobile)from, m_Choice, choice);
                return;
            }
            if (!m_Terms.Revive((PlayerMobile)from, null, m_Choice, choice))
            {
                if (m_Choice.Current(from))
                {
                    from.SendMessage("The terms or return site changed. Review your options.");
                    from.SendGump(new ResurrectCostGump(from, m_Healer, null, m_Eligible));
                }
                return;
            }
            if (m_Terms.Gold > 0)
            {
                from.SendLocalizedMessage(1060398, m_Terms.Gold.ToString());
                from.SendLocalizedMessage(1060022, Banker.GetBalance(from).ToString());
            }
            if (m_Terms.Tithe > 0)
                from.SendMessage("You offered {0} tithing points and have {1} left.", m_Terms.Tithe, from.TithingPoints);
            from.Hidden = true;
        }
    }
}

namespace Server
{
    public class AutoRessurection
    {
        private static readonly Dictionary<Mobile, Timer> m_Offers = new Dictionary<Mobile, Timer>();

        public static void Initialize()
        {
            EventSink.PlayerDeath += new PlayerDeathEventHandler(EventSink_PlayerDeath);
            EventSink.Login += OnLogin;
            EventSink.Disconnected += OnDisconnected;
        }

        private static void EventSink_PlayerDeath(PlayerDeathEventArgs e)
        {
            if (e == null || e.Mobile == null || e.Mobile.Deleted)
                return;

            ScheduleOffer(e.Mobile);
        }

        private static void OnLogin(LoginEventArgs e)
        {
            ScheduleOffer(e.Mobile);
        }

        private static void OnDisconnected(DisconnectedEventArgs e)
        {
            CancelOffer(e.Mobile);
        }

        internal static void BeginHealerOffer(Mobile owner)
        {
            EndOffers(owner);
        }

        // A successful return can come from staff while several offers for this death are open.
        // CloseGump removes just one instance. Leave unrelated choices, including pet aid, alone.
        internal static void EndOffers(Mobile owner)
        {
            CancelOffer(owner);
            CloseOffers(owner, typeof(ResurrectNowGump));
            CloseOffers(owner, typeof(ResurrectCostGump));
            CloseOffers(owner, typeof(CityResFeeGump));
            CloseOffers(owner, typeof(ResurrectGump));
        }

        private static void CloseOffers(Mobile owner, Type type)
        {
            while (owner.HasGump(type))
                owner.CloseGump(type);
        }

        public static void CancelOffer(Mobile m)
        {
            Timer timer;
            if (m != null && m_Offers.TryGetValue(m, out timer))
            {
                m_Offers.Remove(m);
                timer.Stop();
            }
        }

        private static void ScheduleOffer(Mobile m)
        {
            CancelOffer(m);
            if (m == null || m.Deleted || m.Alive || !m.Player || m.NetState == null || GetPlayerInfo.GetResurrectCost(m) <= 0)
                return;
            NetState session = m.NetState;
            Timer timer = null;
            timer = Timer.DelayCall(TimeSpan.FromSeconds(5), delegate
            {
                Timer pending;
                if (!m_Offers.TryGetValue(m, out pending) || pending != timer)
                    return;
                m_Offers.Remove(m);
                if (m.Deleted || m.Alive || m.NetState != session || !session.Running || GetPlayerInfo.GetResurrectCost(m) <= 0
                    || m.HasGump(typeof(ResurrectCostGump)) || m.HasGump(typeof(ResurrectGump)) || m.HasGump(typeof(ResurrectNowGump))
                    || (m.Backpack != null && m.Backpack.FindItemByType(typeof(SoulOrb)) != null))
                    return;
                BuffInfo.RemoveBuff(m, BuffIcon.Resurrection);
                m.SendGump(new ResurrectNowGump(m));
            });
            m_Offers[m] = timer;
        }
    }
}

namespace Server.Gumps
{
    public class ResurrectNowGump : Gump
    {
        private readonly RevivalChoice m_Choice;
        private readonly bool m_Penalty, m_Space;

        public ResurrectNowGump(Mobile from)
            : base(50, 50)
        {
            from.CloseGump(typeof(ResurrectNowGump));
            m_Choice = new RevivalChoice(from);
            int price = GetPlayerInfo.GetResurrectCost(from);
            int bank = Banker.GetBalance(from);
            bool penalty = m_Penalty = Death.HasImmediatePenalty(from);
            bool fromSpace = m_Space = GetPlayerInfo.isFromSpace(from);

            AddPage(0);
            AddOfferArt(this, from, penalty);
            AddButton(368, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);
            string heading = penalty ? "RETURN WITH LOSS" : "RETURN FROM THE SPIRIT REALM";
            AddHtml(13, 11, 340, 24, "<BASEFONT COLOR=#FFF0CC>" + heading + "</BASEFONT>", false, false);

            string terms = "Return to life without paying tribute or losing stats, skills, fame or karma.";
            if (penalty)
                terms = String.Format("Return without tribute. Base stats and eligible skills fall by {0}% before rounding. Low values are protected. Positive fame and karma can also fall.", fromSpace ? 10 : 5);
            AddHtml(14, 44, 378, 87, "<BASEFONT COLOR=#FFE6CE>" + terms + "</BASEFONT>", false, false);
            AddHtml(14, 135, 378, 23, "<BASEFONT COLOR=#FFF0CC>Or stay a ghost and seek a healer or shrine.</BASEFONT>", false, false);
            AddHtml(14, 163, 378, 48, String.Format("<BASEFONT COLOR=#E2D6C5>Tribute {0:N0} gold<br>Bank {1:N0} gold   /   Tithing {2:N0}</BASEFONT>", price, bank, from.TithingPoints), false, false);

            m_Choice.AddOptions(this);
        }

        internal static void AddOfferArt(Gump gump, Mobile from, bool loss)
        {
            int hue = PlayerSettings.GetGumpHue(from);
            // Keep the player's subdued-art setting. The written warning appears in either mode.
            if (hue == 0 && loss)
                hue = 32;
            gump.AddImage(0, 0, from.Karma < 0 ? 9587 : 9586, hue);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            Mobile from = state.Mobile;
            if (!m_Choice.Current(from))
                return;
            from.CloseGump(typeof(ResurrectNowGump));
            from.SendSound(0x0F8);
            if (info.ButtonID != RevivalChoice.Here && info.ButtonID != RevivalChoice.Body)
                return;

            if (m_Penalty != Death.HasImmediatePenalty(from) || m_Space != GetPlayerInfo.isFromSpace(from) ||
                !m_Choice.Revive(from, info.ButtonID))
            {
                if (m_Choice.Current(from))
                {
                    from.SendMessage("The terms or return site changed. Review your options.");
                    from.SendGump(new ResurrectNowGump(from));
                }
                return;
            }
            from.PlaySound(0x214);
            from.FixedEffect(0x376A, 10, 16);
            if (m_Penalty)
                Death.Penalty(from, true);
            from.Hits = from.HitsMax;
            from.Stam = from.StamMax;
            from.Mana = from.ManaMax;
            from.Hidden = true;
        }
    }
}

namespace Server.Misc
{
    // Quote the cost after allowing for a city fee, without reserving or taking gold.
    internal sealed class RevivalTerms
    {
        internal readonly int Price, Fee, Gold, Tithe;
        internal readonly bool Hardship, Penalty, Space;
        private readonly PlayerMobile m_Patient;
        private readonly Container m_Corpse;
        private readonly Item m_Wrap;
        private bool m_Used;

        internal RevivalTerms(PlayerMobile patient, int fee)
        {
            m_Patient = patient;
            m_Corpse = patient.Corpse;
            m_Wrap = patient.FindItemOnLayer(Layer.OuterTorso);
            Price = GetPlayerInfo.GetResurrectCost(patient);
            Space = GetPlayerInfo.isFromSpace(patient);
            Fee = fee;
            Gold = fee;
            if (Price <= 0)
                return;
            if (Banker.GetBalance(patient) - (long)fee >= Price)
                Gold += Price;
            else if (patient.TithingPoints >= Price)
                Tithe = Price;
            else
                Hardship = true;
            Penalty = Hardship ? Death.HasImmediatePenalty(patient) : Space;
        }

        internal bool Current(PlayerMobile patient)
        {
            if (m_Used || patient != m_Patient || patient == null || patient.Deleted || patient.Alive ||
                patient.Corpse != m_Corpse || patient.FindItemOnLayer(Layer.OuterTorso) != m_Wrap ||
                Fee < 0 || Fee > 500 || Banker.GetBalance(patient) < Gold || patient.Map == null ||
                patient.Map == Map.Internal || (!ResurrectionTarget.Here(patient) &&
                !ResurrectionTarget.CanReturn(patient, patient.Corpse) &&
                !ResurrectionTarget.CanReturn(patient, ResurrectionTarget.Memorial(patient))))
                return false;

            RevivalTerms check = new RevivalTerms(patient, Fee);
            return Price == check.Price && Space == check.Space && Gold == check.Gold &&
                Tithe == check.Tithe && Penalty == check.Penalty && Hardship == check.Hardship;
        }

        internal bool Revive(PlayerMobile patient, CityManagementStone city,
            RevivalChoice offer = null, int choice = RevivalChoice.Here)
        {
            if (!Current(patient) || (city == null ? Fee != 0 :
                city.Deleted || city.ResFee != Fee || city.CityTreasury > Int32.MaxValue - Fee))
                return false;

            // Synchronous on the world thread. A regional refusal or a stale ghost
            // cannot charge. Settle the combined debit with a single banker call.
            m_Used = true;
            if (offer != null)
            {
                if (!offer.Revive(patient, choice))
                    return false;
            }
            else
            {
                patient.Resurrect();
                if (patient.Deleted || !patient.Alive)
                    return false;
            }
            if (Gold > 0 && !Banker.Withdraw(patient, Gold))
            {
                Console.WriteLine("Resurrection balance changed during return for {0}. Check the account ledger.", patient.Serial);
                return false;
            }
            if (Tithe > 0)
                patient.TithingPoints -= Tithe;
            if (city != null)
                city.CityTreasury += Fee;
            if (Penalty)
                Death.Penalty(patient, Hardship);
            patient.Hits = patient.HitsMax;
            patient.Stam = patient.StamMax;
            patient.Mana = patient.ManaMax;
            patient.PlaySound(0x214);
            patient.FixedEffect(0x376A, 10, 16);
            return true;
        }
    }

    class Death
    {
        // The target command and staff menus can offer aid, never force a player's return.
        internal static bool TryStaffResurrect(Mobile patient, bool showEffect, Mobile staff, Corpse selected = null)
        {
            if (patient == null || patient.Deleted || patient.Alive || staff == null || staff.Deleted ||
                staff.AccessLevel < AccessLevel.GameMaster || (staff != patient && staff.AccessLevel <= patient.AccessLevel))
                return false;

            Action effect = delegate
            {
                if (showEffect)
                {
                    patient.PlaySound(0x214);
                    patient.FixedEffect(0x376A, 10, 16);
                }
            };

            if (patient is PlayerMobile && patient.Player)
            {
                NetState session = staff.NetState;
                return ResurrectGump.Offer(patient, selected == null ?
                    "A member of staff offers to revive you. Choose where to rise or stay a ghost." :
                    "A member of staff offers aid at your body. You can rise there or stay a ghost.",
                    delegate
                    {
                        return session != null && session.Running && staff.NetState == session && !staff.Deleted &&
                            staff.AccessLevel >= AccessLevel.GameMaster &&
                            (staff == patient || staff.AccessLevel > patient.AccessLevel);
                    }, effect, selected);
            }

            Server.Custom.Confictura.Shardfolk.ResidentMobile resident =
                patient as Server.Custom.Confictura.Shardfolk.ResidentMobile;
            if (resident != null)
                return Server.Custom.Confictura.Shardfolk.ResidentRescue.Immediate(resident, staff);

            Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone copy =
                patient as Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone;
            if (copy != null && copy.Fallen)
            {
                if (!copy.RaiseAt(copy.Memorial))
                    return false;
            }
            else
                patient.Resurrect();

            if (patient.Deleted || !patient.Alive)
                return false;
            effect();
            return true;
        }

        internal static void MovementAid(Mobile patient, Func<bool> eligible, string message)
        {
            if (!eligible())
                return;
            Server.Custom.Confictura.Shardfolk.ResidentMobile resident =
                patient as Server.Custom.Confictura.Shardfolk.ResidentMobile;
            if (resident != null)
            {
                Server.Custom.Confictura.Shardfolk.ResidentRescue.Immediate(resident);
                return;
            }

            Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone copy =
                patient as Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone;
            if (copy != null)
            {
                if (copy.Fallen && copy.RaiseAt(copy.Memorial))
                {
                    copy.PlaySound(0x214);
                    copy.FixedEffect(0x376A, 10, 16);
                    Penalty(copy, false);
                }
                return;
            }

            if (patient.Player && !patient.HasGump(typeof(ResurrectGump)))
                ResurrectGump.Offer(patient, "The magic here offers you another chance at life. Stay close while deciding.",
                    eligible, delegate
                    {
                        patient.PlaySound(0x214);
                        patient.FixedEffect(0x376A, 10, 16);
                        Penalty(patient, false);
                        patient.Hidden = true;
                        patient.SendMessage(message);
                    });
        }

        internal static bool HasImmediatePenalty(Mobile from)
        {
            return from.SkillsTotal > 200 && from.RawDex + from.RawInt + from.RawStr > 90;
        }

        public static void Penalty(Mobile from, bool allPenalty)
        {
            // A double has no bank or tithing account. Apply hardship to its
            // temporary stats only. Its player's origin determines the usual rate.
            Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone copy =
                from as Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone;
            PlayerMobile origin = copy != null && copy.OfflineDouble ? copy.Original as PlayerMobile : from as PlayerMobile;
            if (origin != null && (GetPlayerInfo.isFromSpace(origin) || allPenalty))
            {
                double val1 = 0.10;
                double val2 = 0.95;

                if (GetPlayerInfo.isFromSpace(origin) && allPenalty)
                {
                    val1 = 0.20;
                    val2 = 0.90;
                }

                if (from.Fame > 0) // 10% FAME LOSS
                {
                    int amount = (int)(from.Fame * val1);
                    if (from.Fame - amount < 0)
                    {
                        amount = from.Fame;
                    }
                    if (from.Fame < 1)
                    {
                        from.Fame = 0;
                    }
                    Misc.Titles.AwardFame(from, -amount, true);
                }

                if (from.Karma > 0) // 10% KARMA LOSS
                {
                    int amount = (int)(from.Karma * val1);
                    if (from.Karma - amount < 0)
                    {
                        amount = from.Karma;
                    }
                    if (from.Karma < 1)
                    {
                        from.Karma = 0;
                    }
                    Misc.Titles.AwardKarma(from, -amount, true);
                }

                double loss = val2;

                if (from.RawStr * loss > 10)
                    from.RawStr = (int)(from.RawStr * loss);
                if (from.RawStr < 10)
                {
                    from.RawStr = 10;
                }
                if (from.RawInt * loss > 10)
                    from.RawInt = (int)(from.RawInt * loss);
                if (from.RawInt < 10)
                {
                    from.RawInt = 10;
                }
                if (from.RawDex * loss > 10)
                    from.RawDex = (int)(from.RawDex * loss);
                if (from.RawDex < 10)
                {
                    from.RawDex = 10;
                }

                for (int s = 0; s < from.Skills.Length; s++)
                {
                    if (from.Skills[s].Base * loss > 35)
                        from.Skills[s].Base *= loss;
                }
            }
        }
    }
}

namespace Server.Misc
{
    class GhostHelper
    {
        internal static bool Shrine(Item shrine)
        {
            return shrine is AnkhWest
                || shrine is AnkhNorth
                || shrine is AltarDryad
                || shrine is AltarEvil
                || shrine is AltarDurama
                || shrine is AltarWizard
                || shrine is AltarGargoyle
                || shrine is AltarDaemon
                || shrine is AltarSea
                || shrine is AltarStatue
                || shrine is AltarShrineSouth
                || shrine is AltarShrineEast
                || shrine is AltarGodsSouth
                || shrine is AltarGodsEast;
        }

        public static void OnGhostWalking(Mobile from)
        {
            Map map = from.Map;

            if (map == null)
                return;

            int range = 1000; // 1000 TILES AWAY
            IEntity nearest = null;
            int distance = Int32.MaxValue;
            IPooledEnumerable eable1 = from.GetMobilesInRange(range);
            try
            {
                foreach (Mobile healer in eable1)
                    if (healer is BaseHealer)
                    {
                        bool WillResurrectMe = true;

                        Region reg = Region.Find(healer.Location, healer.Map);

                        if (healer is WanderingHealer || healer is EvilHealer)
                        {
                            WillResurrectMe = true;
                        }
                        else if (
                            (
                                reg.IsPartOf("Xardok's Castle")
                                || Server.Misc.Worlds.IsCrypt(from.Location, from.Map)
                            ) && (from.Karma < 0 || from.Kills > 0 || from.Criminal)
                        )
                        {
                            WillResurrectMe = true;
                        }
                        else if (from.Criminal || from.Kills > 0 || from.Karma < 0)
                        {
                            WillResurrectMe = false;
                        }

                        if (WillResurrectMe && SameArea(from, healer))
                        {
                            int current = HowFar(from.X, from.Y, healer.X, healer.Y);
                            if (current < distance)
                            {
                                nearest = healer;
                                distance = current;
                            }
                        }
                    }
            }
            finally
            {
                eable1.Free();
            }

            int crim = 0;

            IPooledEnumerable eable2 = from.GetItemsInRange(range);
            try
            {
                foreach (Item shrine in eable2)
                    if (Shrine(shrine))
                    {
                        Region spot = Region.Find(shrine.Location, shrine.Map);

                        crim = 0;

                        if (spot.IsPartOf(typeof(VillageRegion)) && from.Criminal == true)
                        {
                            crim = 1;
                        }

                        if (crim == 0 && SameArea(from, shrine))
                        {
                            int current = HowFar(from.X, from.Y, shrine.X, shrine.Y);
                            if (current < distance)
                            {
                                nearest = shrine;
                                distance = current;
                            }
                        }
                    }
            }
            finally
            {
                eable2.Free();
            }

            if (nearest != null)
                from.QuestArrow = new GhostArrow(from, nearest, distance * 2);
        }

        public static int HowFar(int x1, int y1, int x2, int y2)
        {
            int xDelta = Math.Abs(x1 - x2);
            int yDelta = Math.Abs(y1 - y2);
            return (int)(Math.Sqrt(Math.Pow(xDelta, 2) + Math.Pow(yDelta, 2)));
        }

        public static bool SameArea(Mobile from, Mobile healer)
        {
            return SameArea(from, (IEntity)healer);
        }

        internal static bool SameArea(Mobile from, IEntity destination)
        {
            if (from == null || from.Deleted || from.Map == null || from.Map == Map.Internal
                || destination == null || destination.Map != from.Map)
                return false;

            Item item = destination as Item;
            Mobile mobile = destination as Mobile;
            if (item != null && (item.Deleted || item.Parent != null))
                return false;
            if (mobile != null && mobile.Deleted)
                return false;

            return SameArea(from, destination.Location);
        }

        internal static bool SameArea(Mobile from, Point3D point)
        {
            if (from == null || from.Deleted || from.Map == null || from.Map == Map.Internal)
                return false;

            // Land boundaries use sea level on the destination side. Region names use actual Z.
            Point3D land = new Point3D(point.X, point.Y, 0);
            if (Worlds.IsPlayerInTheLand(from.Map, from.Location, from.X, from.Y)
                && Worlds.IsPlayerInTheLand(from.Map, land, land.X, land.Y))
                return true;

            return Worlds.GetRegionName(from.Map, point) == Worlds.GetRegionName(from.Map, from.Location);
        }
    }

    public class GhostArrow : QuestArrow
    {
        private Mobile m_From;
        private Timer m_Timer;

        public GhostArrow(Mobile from, Mobile target, int range)
            : this(from, (IEntity)target, range) { }

        internal GhostArrow(Mobile from, IEntity target, int range)
            : base(from, target)
        {
            m_From = from;
            m_Timer = new GhostTimer(from, target, range, this);
            m_Timer.Start();
        }

        public override void OnClick(bool rightClick)
        {
            if (rightClick)
            {
                m_From = null;
                Stop();
            }
        }

        public override void OnStop()
        {
            m_Timer.Stop();
        }
    }

    public class GhostTimer : Timer
    {
        private Mobile m_From;
        private IEntity m_Target;
        private DateTime m_Expires;
        private int m_Range;
        private int m_LastX = -1,
            m_LastY = -1;
        private QuestArrow m_Arrow;

        public GhostTimer(Mobile from, Mobile target, int range, QuestArrow arrow)
            : this(from, (IEntity)target, range, arrow) { }

        internal GhostTimer(Mobile from, IEntity target, int range, QuestArrow arrow)
            : base(TimeSpan.FromSeconds(0.25), TimeSpan.FromSeconds(2.5))
        {
            m_From = from;
            m_Target = target;
            m_Expires = target is Item ? DateTime.UtcNow.AddMinutes(10) : DateTime.MaxValue;
            m_Range = range;

            m_Arrow = arrow;
        }

        protected override void OnTick()
        {
            if (!m_Arrow.Running)
            {
                Stop();
                return;
            }
            else if (
                m_From.NetState == null
                || m_From.Alive
                || m_From.Deleted
                || DateTime.UtcNow >= m_Expires
                || !GhostHelper.SameArea(m_From, m_Target)
                || !m_From.InRange(m_Target.Location, m_Range)
            )
            {
                m_Arrow.Stop();
                Stop();
                if (!m_From.Alive && !m_From.Deleted && m_From.NetState != null)
                {
                    GhostHelper.OnGhostWalking(m_From);
                }
                return;
            }

            if (m_LastX != m_Target.X || m_LastY != m_Target.Y)
            {
                m_LastX = m_Target.X;
                m_LastY = m_Target.Y;

                m_Arrow.Update();
            }
        }
    }
}

namespace Server.Mobiles
{
    [CorpseName("target")]
    public class ShrineCritter : BaseCreature
    {
        private Timer m_ExpiryTimer;

        [Constructable]
        public ShrineCritter()
            : base(AIType.AI_Animal, FightMode.Aggressor, 10, 1, 0.2, 0.4)
        {
            Name = "target";
            Body = 0;
            BaseSoundID = 0;
            Hidden = true;
            CantWalk = true;
            m_ExpiryTimer = Timer.DelayCall(TimeSpan.FromMinutes(10.0), Delete);

            SetSkill(SkillName.Hiding, 500.0);
            SetSkill(SkillName.Stealth, 500.0);
        }

        public override bool DeleteCorpseOnDeath
        {
            get { return true; }
        }

        public override void OnAfterDelete()
        {
            if (m_ExpiryTimer != null)
            {
                m_ExpiryTimer.Stop();
                m_ExpiryTimer = null;
            }

            base.OnAfterDelete();
        }

        public ShrineCritter(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            m_ExpiryTimer = Timer.DelayCall(TimeSpan.FromSeconds(1.0), Delete);
        }
    }
}
