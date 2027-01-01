using System;
using System.Collections;
using Server;
using Server.Engines.XmlSpawner2;
using Server.Gumps;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

/*
** CTFGump
** ArteGordon
** updated 12/06/04
**
*/

namespace Server.Gumps
{
    public class CTFGump : Gump
    {
        private int y_inc = 25;

        private int PlayersPerPage = 10;

        private int MaxTeamSize = 0; // zero means unlimited number of players

        private CTFGauntlet m_gauntlet;
        private ArrayList m_WorkingList;
        private int viewpage;
        private const int textentrybackground = 0x24A8;

        public CTFGump(CTFGauntlet gauntlet, Mobile from)
            : this(gauntlet, from, 0) { }

        public CTFGump(CTFGauntlet gauntlet, Mobile from, int page)
            : base(20, 30)
        {
            if (from == null || gauntlet == null || gauntlet.Deleted || gauntlet.Challenger == null)
                return;

            from.CloseGump(typeof(CTFGump));

            m_gauntlet = gauntlet;

            viewpage = page;

            int height = 555;

            AddBackground(0, 0, 350, height, 0xDAC);
            //AddAlphaRegion( 0, 0, 340, height );

            AddLabel(90, 10, 0, XmlPoints.GetText(from, 200620)); // "Team KotH Challenge"
            AddLabel(
                20,
                30,
                0,
                String.Format(XmlPoints.GetText(from, 200501), gauntlet.Challenger.Name)
            ); // "Organized by: {0}"
            AddLabel(
                20,
                50,
                0,
                String.Format(XmlPoints.GetText(from, 200502), m_gauntlet.EntryFee)
            ); // "Entry Fee: {0}"
            AddLabel(
                20,
                70,
                0,
                String.Format(XmlPoints.GetText(from, 200503), m_gauntlet.ArenaSize)
            ); // "Arena Size: {0}"

            AddImageTiled(15, 130, 320, 20, 0xdb3);

            // display all of the current team members
            if (gauntlet.Participants != null)
            {
                // copy the master list to a temporary working list
                m_WorkingList = (ArrayList)gauntlet.Participants.Clone();

                AddLabel(
                    150,
                    50,
                    0,
                    String.Format(
                        XmlPoints.GetText(from, 200504),
                        m_WorkingList.Count * m_gauntlet.EntryFee
                    )
                ); // "Total Purse: {0}"

                AddLabel(
                    150,
                    70,
                    0,
                    String.Format(
                        XmlPoints.GetText(from, 200505),
                        m_gauntlet.Location,
                        m_gauntlet.Map
                    )
                ); // "Loc: {0} {1}"

                AddLabel(
                    20,
                    90,
                    0,
                    String.Format(XmlPoints.GetText(from, 200506), gauntlet.Participants.Count)
                ); // "Players: {0}"

                AddLabel(
                    150,
                    90,
                    0,
                    String.Format(XmlPoints.GetText(from, 200507), gauntlet.ActivePlayers())
                ); // "Active: {0}"

                if (gauntlet.TargetScore > 0)
                    AddLabel(
                        20,
                        110,
                        0,
                        String.Format(XmlPoints.GetText(from, 200561), gauntlet.TargetScore)
                    ); // "Target Score: {0}"
                else
                    AddLabel(20, 110, 0, XmlPoints.GetText(from, 200562)); // "Target Score: None"

                if (gauntlet.MatchLength > TimeSpan.Zero)
                    AddLabel(
                        150,
                        110,
                        0,
                        String.Format(XmlPoints.GetText(from, 200563), gauntlet.MatchLength)
                    ); // "Match Length: {0}"
                else
                    AddLabel(150, 110, 0, XmlPoints.GetText(from, 200564)); // "Match Length: Unlimited"

                int yoffset = 155;

                // page up and down buttons
                AddButton(300, 130, 0x15E0, 0x15E4, 13, GumpButtonType.Reply, 0);
                AddButton(320, 130, 0x15E2, 0x15E6, 12, GumpButtonType.Reply, 0);

                // find the players entry to determine the viewing page
                for (int i = 0; i < m_WorkingList.Count; i++)
                {
                    CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)m_WorkingList[i];

                    if (entry == null)
                        continue;

                    if (entry.Participant == from)
                    {
                        viewpage = entry.PageBeingViewed;
                        break;
                    }
                }

                AddLabel(
                    220,
                    130,
                    0,
                    String.Format(
                        "Page: {0}/{1}",
                        viewpage + 1,
                        (int)(m_WorkingList.Count / PlayersPerPage) + 1
                    )
                );

                if (gauntlet.GameInProgress && gauntlet.MatchLength > TimeSpan.Zero)
                {
                    AddLabelCropped(
                        20,
                        130,
                        180,
                        21,
                        0,
                        String.Format(
                            XmlPoints.GetText(from, 200565), // "Time left {0}"
                            TimeSpan.FromSeconds(
                                (double)(
                                    (int)(
                                        (
                                            gauntlet.MatchStart
                                            + gauntlet.MatchLength
                                            - DateTime.Now
                                        ).TotalSeconds
                                    )
                                )
                            )
                        )
                    );
                }
                else if (gauntlet.GameCompleted && gauntlet.MatchLength > TimeSpan.Zero)
                {
                    AddLabelCropped(
                        20,
                        130,
                        180,
                        21,
                        0,
                        String.Format(
                            XmlPoints.GetText(from, 200565), // "Time left {0}"
                            TimeSpan.FromSeconds(
                                (double)(
                                    (int)(
                                        (
                                            gauntlet.MatchStart
                                            + gauntlet.MatchLength
                                            - gauntlet.MatchEnd
                                        ).TotalSeconds
                                    )
                                )
                            )
                        )
                    );
                }

                AddLabel(160, 130, 0, XmlPoints.GetText(from, 200591)); // "Team"

                for (int i = 0; i < m_WorkingList.Count; i++)
                {
                    // determine which page is being viewed

                    if ((int)(i / PlayersPerPage) != viewpage)
                        continue;

                    CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)m_WorkingList[i];

                    if (entry == null)
                        continue;

                    // display the entry with a color indicating whether they have accepted or not
                    Mobile m = entry.Participant;

                    string statusmsg = XmlPoints.GetText(from, 200509); // "Waiting"
                    int texthue = 0;

                    // this section is available during game setup
                    if (!m_gauntlet.GameLocked)
                    {
                        statusmsg = XmlPoints.GetText(from, 200509); // "Waiting"
                        if (entry.Accepted)
                        {
                            texthue = 68;
                            statusmsg = XmlPoints.GetText(from, 200510); // "Accepted"
                        }

                        // check to see if they have the Entry fee
                        if (!m_gauntlet.HasEntryFee(m))
                        {
                            texthue = 33;
                            statusmsg = XmlPoints.GetText(from, 200511); // "Insufficient funds"
                        }

                        // if the game is still open then enable these buttons

                        // if this is the participant then add the accept button to the entry
                        if (m == from)
                        {
                            AddButton(
                                15,
                                yoffset,
                                entry.Accepted ? 0xd1 : 0xd0,
                                entry.Accepted ? 0xd0 : 0xd1,
                                1000 + i,
                                GumpButtonType.Reply,
                                0
                            );
                        }
                        // if this is the organizer then add the kick button and the team assignment to each entry
                        if (from == m_gauntlet.Challenger)
                        {
                            AddImageTiled(223, yoffset, 20, 19, textentrybackground);
                            AddTextEntry(225, yoffset, 20, 19, 0, 500 + i, entry.Team.ToString());
                        }
                        if (from == m_gauntlet.Challenger || from == entry.Participant)
                        {
                            AddButton(
                                190,
                                yoffset,
                                0xFB1,
                                0xFB3,
                                2000 + i,
                                GumpButtonType.Reply,
                                0
                            );
                        }
                    }
                    else
                    {
                        // this section is active after the game has started

                        // enable the forfeit button
                        if (
                            m == from
                            && entry.Status == ChallengeStatus.Active
                            && !m_gauntlet.GameCompleted
                        )
                        {
                            AddButton(
                                190,
                                yoffset,
                                0xFB1,
                                0xFB3,
                                4000 + i,
                                GumpButtonType.Reply,
                                0
                            );
                        }

                        if (entry.Status == ChallengeStatus.Forfeit)
                        {
                            texthue = 33;
                            statusmsg = XmlPoints.GetText(from, 200520); // "Forfeit"
                        }
                        else if (
                            entry.Caution == ChallengeStatus.Hidden
                            && entry.Status == ChallengeStatus.Active
                        )
                        {
                            texthue = 53;
                            statusmsg = XmlPoints.GetText(from, 200521); // "Hidden"
                        }
                        else if (
                            entry.Caution == ChallengeStatus.OutOfBounds
                            && entry.Status == ChallengeStatus.Active
                        )
                        {
                            texthue = 53;
                            statusmsg = XmlPoints.GetText(from, 200522); // "Out of Bounds"
                        }
                        else if (
                            entry.Caution == ChallengeStatus.Offline
                            && entry.Status == ChallengeStatus.Active
                        )
                        {
                            texthue = 53;
                            statusmsg = XmlPoints.GetText(from, 200523); // "Offline"
                        }
                        else if (entry.Status == ChallengeStatus.Active)
                        {
                            texthue = 68;
                            if (entry.Winner)
                                statusmsg = XmlPoints.GetText(from, 200524); // "Winner"
                            else
                                statusmsg = XmlPoints.GetText(from, 200525); // "Active"
                        }
                        else if (entry.Status == ChallengeStatus.Dead)
                        {
                            texthue = 33;
                            statusmsg = XmlPoints.GetText(from, 200526); // "Dead"
                        }
                        else if (entry.Status == ChallengeStatus.Disqualified)
                        {
                            texthue = 33;
                            statusmsg = XmlPoints.GetText(from, 200527); // "Disqualified"
                        }
                    }

                    if (m != null)
                    {
                        int teamhue = 0;
                        if (entry.Team > 0)
                        {
                            teamhue = BaseChallengeGame.TeamColor(entry.Team);
                        }
                        AddLabel(40, yoffset, teamhue, m.Name);
                        AddLabel(165, yoffset, teamhue, entry.Team.ToString());
                        AddLabel(255, yoffset, texthue, statusmsg);

                        if (m_gauntlet.GameInProgress || m_gauntlet.GameCompleted)
                        {
                            AddLabel(13, yoffset, 0, entry.Score.ToString());
                        }
                    }

                    yoffset += y_inc;
                }
            }

            // the challenger gets additional options
            if (from == gauntlet.Challenger && !m_gauntlet.GameLocked)
            {
                AddImageTiled(15, height - 135, 320, 20, 0xdb3);

                AddButton(130, height - 35, 0xFA8, 0xFAA, 100, GumpButtonType.Reply, 0);
                AddLabel(170, height - 35, 0, XmlPoints.GetText(from, 200528)); // "Add"

                AddButton(230, height - 35, 0xFB7, 0xFB9, 300, GumpButtonType.Reply, 0);
                AddLabel(270, height - 35, 0, XmlPoints.GetText(from, 200529)); // "Start"

                // set entry fee
                AddButton(20, height - 110, 0xFAE, 0xFAF, 10, GumpButtonType.Reply, 0);
                AddImageTiled(120, height - 110, 60, 19, textentrybackground);
                AddTextEntry(120, height - 110, 60, 25, 0, 10, m_gauntlet.EntryFee.ToString());
                AddLabel(55, height - 110, 0, XmlPoints.GetText(from, 200572)); // "Entry Fee: "

                // set arena size
                AddButton(20, height - 85, 0xFAE, 0xFAF, 20, GumpButtonType.Reply, 0);
                AddImageTiled(130, height - 85, 30, 19, textentrybackground);
                AddTextEntry(130, height - 85, 30, 25, 0, 20, m_gauntlet.ArenaSize.ToString());
                AddLabel(55, height - 85, 0, XmlPoints.GetText(from, 200573)); //  "Arena Size: "

                // set target score
                AddButton(200, height - 110, 0xFAE, 0xFAF, 30, GumpButtonType.Reply, 0);
                AddImageTiled(275, height - 110, 30, 19, textentrybackground);
                AddTextEntry(275, height - 110, 30, 25, 0, 30, m_gauntlet.TargetScore.ToString());
                AddLabel(235, height - 110, 0, XmlPoints.GetText(from, 200566)); //  "Score: "

                // set match length
                AddButton(200, height - 85, 0xFAE, 0xFAF, 40, GumpButtonType.Reply, 0);
                AddImageTiled(310, height - 85, 25, 19, textentrybackground);
                AddTextEntry(
                    310,
                    height - 85,
                    25,
                    25,
                    0,
                    40,
                    m_gauntlet.MatchLength.TotalMinutes.ToString()
                );
                AddLabel(235, height - 85, 0, XmlPoints.GetText(from, 200567)); // "Length mins: "

                // set teams
                AddButton(200, height - 60, 0xFAE, 0xFAF, 11, GumpButtonType.Reply, 0);
                AddLabel(240, height - 60, 0, XmlPoints.GetText(from, 200592)); // "Set Teams"
            }
            else
            {
                AddImageTiled(15, height - 60, 320, 20, 0xdb3);
            }

            AddButton(20, height - 35, 0xFAB, 0xFAD, 1, GumpButtonType.Reply, 0);
            AddLabel(60, height - 35, 0, XmlPoints.GetText(from, 200532)); // "Refresh"

            if (gauntlet.GameInProgress)
            {
                AddLabel(150, height - 35, 68, XmlPoints.GetText(from, 200533)); // "Game is in progress!"
            }
            else if (gauntlet.Winner != 0)
            {
                AddLabel(
                    130,
                    height - 35,
                    68,
                    String.Format(XmlPoints.GetText(from, 200593), gauntlet.Winner)
                ); // "Team {0} is the winner!"
            }

            //AddButton( 30, height - 35, 0xFB7, 0xFB9, 0, GumpButtonType.Reply, 0 );
            //AddLabel( 70, height - 35, 0, "Close" );

            // display the teams gump
            from.CloseGump(typeof(TeamsGump));
            from.SendGump(new TeamsGump(m_gauntlet, from));
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            if (
                state == null
                || info == null
                || state.Mobile == null
                || m_gauntlet == null
                || m_gauntlet.Challenger == null
            )
                return;

            if (m_gauntlet.Deleted || state.Mobile.Deleted || state.Mobile.NetState != state)
                return;

            int action = info.ButtonID;
            if (action == 10 || action == 11 || action == 20 || action == 30 || action == 40 ||
                action == 100 || action == 300)
            {
                if (!m_gauntlet.CanOrganize(state.Mobile))
                {
                    state.Mobile.SendMessage("Only the organizer in this challenge court may change or start this match.");
                    return;
                }
            }
            if (action >= 1000)
            {
                bool forfeit = action >= 4000;
                bool remove = !forfeit && action >= 2000;
                int index = action - (forfeit ? 4000 : remove ? 2000 : 1000);
                if (m_WorkingList == null || index >= m_WorkingList.Count || m_gauntlet.Participants == null)
                    return;
                CTFGauntlet.ChallengeEntry selected = m_WorkingList[index] as CTFGauntlet.ChallengeEntry;
                if (selected == null || !m_gauntlet.Participants.Contains(selected) ||
                    (selected.Participant != state.Mobile && !(remove && m_gauntlet.CanOrganize(state.Mobile))))
                    return;

                if (forfeit)
                {
                    if (!m_gauntlet.GameInProgress || selected.Status != ChallengeStatus.Active)
                        return;
                    selected.Status = ChallengeStatus.Forfeit;
                    m_gauntlet.Forfeit(selected.Participant);
                    RefreshAllGumps(m_gauntlet, true);
                    return;
                }
                if (m_gauntlet.GameLocked)
                    return;
            }

            switch (info.ButtonID)
            {
                case 1:
                    // refresh

                    //m_gauntlet.CheckForDisqualification();

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;

                case 10:
                    // Entry fee
                    int val = 0;
                    TextRelay tr = info.GetTextEntry(10);
                    if (tr != null)
                    {
                        try
                        {
                            val = int.Parse(tr.Text);
                        }
                        catch { }
                    }
                    m_gauntlet.EntryFee = val;

                    m_gauntlet.ResetAcceptance();

                    // update all the gumps
                    RefreshAllGumps(m_gauntlet, true);

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;
                case 11:
                    // update teams
                    if (m_WorkingList != null)
                        for (int i = 0; i < m_WorkingList.Count; i++)
                        {
                            // is this on the visible page?
                            if ((int)(i / PlayersPerPage) != viewpage)
                                continue;

                            CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)
                                m_WorkingList[i];
                            if (entry != null)
                            {
                                int tval = 0;
                                tr = info.GetTextEntry(500 + i);
                                if (tr != null)
                                {
                                    try
                                    {
                                        tval = int.Parse(tr.Text);
                                    }
                                    catch { }
                                }
                                entry.Team = tval;
                            }
                        }

                    m_gauntlet.ResetAcceptance();
                    // update all the gumps
                    RefreshAllGumps(m_gauntlet, true);

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;
                case 12:
                    // page up
                    // try doing the default for non-participants
                    int nplayers = 0;
                    if (m_gauntlet.Participants != null)
                        nplayers = m_gauntlet.Participants.Count;

                    int page = viewpage + 1;
                    if (page > (int)(nplayers / PlayersPerPage))
                    {
                        page = (int)(nplayers / PlayersPerPage);
                    }

                    if (m_WorkingList != null)
                        for (int i = 0; i < m_WorkingList.Count; i++)
                        {
                            CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)
                                m_WorkingList[i];
                            if (entry != null)
                            {
                                if (entry.Participant == state.Mobile)
                                {
                                    entry.PageBeingViewed++;

                                    if (entry.PageBeingViewed > (int)(nplayers / PlayersPerPage))
                                        entry.PageBeingViewed = (int)(nplayers / PlayersPerPage);

                                    page = entry.PageBeingViewed;
                                    //break;
                                }
                            }
                        }

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, page));
                    break;
                case 13:
                    // page down
                    // try doing the default for non-participants
                    page = viewpage - 1;
                    if (page < 0)
                    {
                        page = 0;
                    }
                    if (m_WorkingList != null)
                        for (int i = 0; i < m_WorkingList.Count; i++)
                        {
                            CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)
                                m_WorkingList[i];
                            if (entry != null)
                            {
                                if (entry.Participant == state.Mobile)
                                {
                                    entry.PageBeingViewed--;

                                    if (entry.PageBeingViewed < 0)
                                        entry.PageBeingViewed = 0;

                                    page = entry.PageBeingViewed;
                                    //break;
                                }
                            }
                        }

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, page));
                    break;

                case 20:
                    // arena size
                    val = 0;
                    tr = info.GetTextEntry(20);
                    if (tr != null)
                    {
                        try
                        {
                            val = int.Parse(tr.Text);
                        }
                        catch { }
                    }
                    m_gauntlet.ArenaSize = val;

                    m_gauntlet.ResetAcceptance();

                    // update all the gumps
                    RefreshAllGumps(m_gauntlet, true);

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;

                case 30:
                    // target score
                    val = 0;
                    tr = info.GetTextEntry(30);
                    if (tr != null)
                    {
                        try
                        {
                            val = int.Parse(tr.Text);
                        }
                        catch { }
                    }
                    m_gauntlet.TargetScore = val;

                    m_gauntlet.ResetAcceptance();

                    // update all the gumps
                    RefreshAllGumps(m_gauntlet, true);

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;

                case 40:
                    // match length
                    double dval = 0;
                    tr = info.GetTextEntry(40);
                    if (tr != null)
                    {
                        try
                        {
                            dval = double.Parse(tr.Text);
                        }
                        catch { }
                    }
                    m_gauntlet.MatchLength = TimeSpan.FromMinutes(dval);

                    m_gauntlet.ResetAcceptance();

                    // update all the gumps
                    RefreshAllGumps(m_gauntlet, true);

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;

                case 100:

                    // add to Participants
                    if (m_gauntlet.Participants == null)
                        m_gauntlet.Participants = new ArrayList();

                    if (MaxTeamSize > 0 && m_gauntlet.Participants.Count >= MaxTeamSize)
                    {
                        XmlPoints.SendText(state.Mobile, 100535); // "Challenge is full!"
                    }
                    else
                    {
                        state.Mobile.Target = new MemberTarget(m_gauntlet, m_gauntlet.Participants);
                    }

                    state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                    break;

                case 300:
                    if (m_WorkingList == null || m_gauntlet.Participants == null ||
                        m_WorkingList.Count != m_gauntlet.Participants.Count || m_gauntlet.TotalPurse != 0)
                        return;

                    bool complete = true;
                    foreach (CTFGauntlet.ChallengeEntry entry in m_WorkingList)
                    {
                        if (entry == null || !m_gauntlet.Participants.Contains(entry) ||
                            entry.Participant == null || entry.Participant.Deleted)
                            return;

                        Mobile player = entry.Participant;
                        if (!m_gauntlet.CheckQualify(player))
                        {
                            complete = false;
                            break;
                        }
                        if (!entry.Accepted)
                        {
                            XmlPoints.SendText(state.Mobile, 100539, player.Name);
                            complete = false;
                            break;
                        }
                    }

                    if (!complete || !m_gauntlet.ReadyToPlaceTeams())
                    {
                        if (complete)
                            state.Mobile.SendMessage("Start requires two or more teams, everyone here, and a clear base and flag site for each team.");
                        state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                        return;
                    }

                    // Check the entire court and roster before collecting. A failed withdrawal
                    // must not leave a partial purse or enroll only part of a team.
                    ArrayList paid = new ArrayList();
                    foreach (CTFGauntlet.ChallengeEntry entry in m_WorkingList)
                    {
                        if (!m_gauntlet.CollectEntryFee(entry.Participant, m_gauntlet.EntryFee))
                        {
                            foreach (Mobile payer in paid)
                            {
                                int amount = m_gauntlet.EntryFee;
                                while (amount > 0)
                                {
                                    int stack = Math.Min(amount, 60000);
                                    payer.BankBox.DropItem(new Gold(stack));
                                    amount -= stack;
                                }
                                m_gauntlet.TotalPurse -= m_gauntlet.EntryFee;
                                payer.SendMessage("The match could not start. Your entry fee was returned.");
                            }
                            state.Mobile.SendGump(new CTFGump(m_gauntlet, state.Mobile, viewpage));
                            return;
                        }
                        paid.Add(entry.Participant);
                    }

                    foreach (CTFGauntlet.ChallengeEntry entry in m_WorkingList)
                    {
                        XmlPoints points = (XmlPoints)XmlAttach.FindAttachment(entry.Participant, typeof(XmlPoints));
                        points.ChallengeGame = m_gauntlet;
                        entry.Status = ChallengeStatus.Active;
                    }

                    m_gauntlet.StartGame();
                    RefreshAllGumps(m_gauntlet, true);
                    break;

                default:
                {
                    // kick buttons
                    if (info.ButtonID >= 2000)
                    {
                        int selection = info.ButtonID - 2000;

                        if (selection < m_WorkingList.Count)
                        {
                            CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)
                                m_WorkingList[selection];
                            // find the master participants list entry with the same participant
                            if (m_gauntlet.Participants != null)
                            {
                                CTFGauntlet.ChallengeEntry kickentry = null;

                                foreach (
                                    CTFGauntlet.ChallengeEntry masterentry in m_gauntlet.Participants
                                )
                                {
                                    if (entry == masterentry)
                                    {
                                        kickentry = masterentry;
                                        break;
                                    }
                                }

                                // and remove it
                                if (kickentry != null)
                                {
                                    m_gauntlet.Participants.Remove(kickentry);

                                    // refresh his gump and inform him that he has been kicked
                                    if (kickentry.Participant != null)
                                    {
                                        XmlPoints.SendText(
                                            kickentry.Participant,
                                            100545,
                                            m_gauntlet.ChallengeName
                                        ); // "You have been kicked from {0}"
                                        kickentry.Participant.SendGump(
                                            new CTFGump(m_gauntlet, kickentry.Participant, viewpage)
                                        );
                                    }
                                }
                            }

                            m_gauntlet.ResetAcceptance();
                        }

                        // refresh all gumps
                        RefreshAllGumps(m_gauntlet, true);
                        //state.Mobile.SendGump( new CTFGump( m_gauntlet, state.Mobile));
                    }
                    else
                    // accept buttons
                    if (info.ButtonID >= 1000)
                    {
                        int selection = info.ButtonID - 1000;
                        // set the acceptance flag of the participant
                        if (selection < m_WorkingList.Count)
                        {
                            CTFGauntlet.ChallengeEntry entry = (CTFGauntlet.ChallengeEntry)
                                m_WorkingList[selection];

                            entry.Accepted = !entry.Accepted;
                        }

                        // refresh all gumps
                        RefreshAllGumps(m_gauntlet, true);

                        //state.Mobile.SendGump( new CTFGump( m_gauntlet, state.Mobile));
                    }

                    break;
                }
            }
        }

        public static void RefreshAllGumps(CTFGauntlet gauntlet, bool force)
        {
            if (gauntlet.Participants != null)
            {
                foreach (CTFGauntlet.ChallengeEntry entry in gauntlet.Participants)
                {
                    if (entry.Participant != null)
                    {
                        if (force || entry.Participant.HasGump(typeof(CTFGump)))
                        {
                            entry.Participant.SendGump(new CTFGump(gauntlet, entry.Participant));
                        }
                    }
                }
            }

            // update for the organizer
            if (gauntlet.Challenger != null)
            {
                if (force || gauntlet.Challenger.HasGump(typeof(CTFGump)))
                {
                    gauntlet.Challenger.SendGump(new CTFGump(gauntlet, gauntlet.Challenger));
                }
            }
        }

        private class MemberTarget : Target
        {
            private ArrayList m_list;
            private CTFGauntlet m_gauntlet;

            public MemberTarget(CTFGauntlet gauntlet, ArrayList list)
                : base(30, false, TargetFlags.None)
            {
                m_list = list;
                m_gauntlet = gauntlet;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (from == null || targeted == null || m_gauntlet == null || m_list == null)
                    return;

                if (!m_gauntlet.CanOrganize(from) || m_list != m_gauntlet.Participants)
                    return;

                if (targeted is Mobile && ((Mobile)targeted).Player)
                {
                    Mobile pm = targeted as Mobile;

                    // make sure they qualify
                    if (!m_gauntlet.CheckQualify(pm))
                    {
                        return;
                    }

                    // see if they are already in the game
                    if (m_gauntlet.Participants != null)
                    {
                        foreach (CTFGauntlet.ChallengeEntry entry in m_gauntlet.Participants)
                        {
                            if (pm == entry.Participant)
                            {
                                XmlPoints.SendText(from, 100548, pm.Name); // "{0} has already been added to the game."
                                return;
                            }
                        }
                    }

                    m_list.Add(new CTFGauntlet.ChallengeEntry(pm));

                    XmlPoints.SendText(from, 100549, pm.Name); // "You have added {0} to the challenge."

                    XmlPoints.SendText(pm, 100550, m_gauntlet.Name); // "You have been invited to participate in {0}."

                    // clear all acceptances
                    m_gauntlet.ResetAcceptance();

                    // refresh all gumps
                    RefreshAllGumps(m_gauntlet, true);
                }
            }
        }

        private class CTFBaseTarget : Target
        {
            private CTFGauntlet m_gauntlet;
            private int m_team;

            public CTFBaseTarget(CTFGauntlet gauntlet, int team)
                : base(30, true, TargetFlags.None)
            {
                m_team = team;
                m_gauntlet = gauntlet;
            }

            protected override void OnTarget(Mobile from, object targeted)
            {
                if (from == null || targeted == null || m_gauntlet == null || m_team == 0)
                    return;

                if (!m_gauntlet.PlaceBase(from, m_team, targeted))
                {
                    from.SendMessage("Choose clear ground in this court, away from other bases, with a clear tile east for the flag.");
                    if (m_gauntlet.CanOrganize(from))
                        from.SendGump(new CTFGump(m_gauntlet, from));
                    return;
                }

                from.SendMessage("Team {0} base placed. Each player must confirm the new layout.", m_team);
                RefreshAllGumps(m_gauntlet, true);
            }
        }

        public class TeamsGump : Gump
        {
            private CTFGauntlet m_gauntlet;

            public TeamsGump(CTFGauntlet gauntlet, Mobile from)
                : base(350, 30)
            {
                m_gauntlet = gauntlet;

                int yinc = 25;

                if (gauntlet == null)
                    return;

                ArrayList Teams = gauntlet.GetTeams();

                // make sure that all bases have teams defined
                ArrayList dlist = new ArrayList();
                foreach (CTFBase b in gauntlet.HomeBases)
                {
                    bool hasteam = false;
                    if (Teams != null)
                    {
                        foreach (TeamInfo t in Teams)
                        {
                            if (b != null && !b.Deleted && t.ID == b.Team)
                            {
                                hasteam = true;
                                break;
                            }
                        }
                    }

                    if (!hasteam)
                    {
                        // delete it
                        dlist.Add(b);
                    }
                }

                foreach (CTFBase b in dlist)
                {
                    gauntlet.HomeBases.Remove(b);
                    if (b != null)
                        b.Delete();
                }

                // gump height determined by number of teams
                int height = Teams.Count * yinc + 80;

                if (from == m_gauntlet.Challenger && !m_gauntlet.GameLocked)
                {
                    AddBackground(0, 0, 290, height, 0xDAC);
                    AddLabel(240, 40, 0, XmlPoints.GetText(from, 200622)); // "Base"
                }
                else
                {
                    AddBackground(0, 0, 260, height, 0xDAC);
                }
                //AddAlphaRegion( 0, 0, 340, height );

                AddLabel(60, 10, 0, XmlPoints.GetText(from, 200623)); // "CTF Team Status"

                AddLabel(20, 40, 0, XmlPoints.GetText(from, 200591)); // "Team"
                AddLabel(75, 40, 0, XmlPoints.GetText(from, 200596)); // "Members"
                AddLabel(135, 40, 0, XmlPoints.GetText(from, 200597)); // "Active"
                AddLabel(185, 40, 0, XmlPoints.GetText(from, 200598)); // "Score"

                int yoffset = 60;
                // list all of the teams and their status
                foreach (TeamInfo t in Teams)
                {
                    int teamhue = 0;
                    if (t.ID > 0)
                    {
                        teamhue = BaseChallengeGame.TeamColor(t.ID);
                    }
                    AddLabel(20, yoffset, teamhue, t.ID.ToString());
                    AddLabel(75, yoffset, teamhue, t.Members.Count.ToString());
                    AddLabel(135, yoffset, teamhue, t.NActive.ToString());
                    AddLabel(185, yoffset, teamhue, t.Score.ToString());

                    // organizer gets the base placement buttons
                    if (from == m_gauntlet.Challenger && !m_gauntlet.GameLocked && t.ID > 0 && t.ID <= Int32.MaxValue - 1000)
                    {
                        AddButton(240, yoffset, 0xFAE, 0xFAF, 1000 + t.ID, GumpButtonType.Reply, 0);
                    }

                    yoffset += yinc;
                }
            }

            public override void OnResponse(NetState state, RelayInfo info)
            {
                if (state == null || info == null || state.Mobile == null || m_gauntlet == null)
                    return;

                switch (info.ButtonID)
                {
                    default:
                    {
                        // base buttons
                        if (info.ButtonID >= 1000)
                        {
                            int team = info.ButtonID - 1000;
                            if (team <= 0 || !m_gauntlet.CanOrganize(state.Mobile) || m_gauntlet.GetTeam(team) == null)
                                return;

                            state.Mobile.SendMessage("Select the floor for Team {0}. The flag and team will stand one tile east.", team);
                            state.Mobile.Target = new CTFBaseTarget(m_gauntlet, team);
                        }
                        break;
                    }
                }
            }
        }
    }
}
