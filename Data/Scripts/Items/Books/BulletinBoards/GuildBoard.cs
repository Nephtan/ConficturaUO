using System;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using System.Net;
using Server;
using Server.Accounting;
using Server.Commands;
using Server.Gumps;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Prompts;
using Server.Regions;
using Server.Spells;
using Server.Targeting;

namespace Server.Items
{
    [Flipable(0x577B, 0x577C)]
    public class GuildBoard : Item
    {
        [Constructable]
        public GuildBoard()
            : base(0x577B)
        {
            Weight = 1.0;
            Name = "Local Guilds";
            Hue = 0xB79;
        }

        public override void OnDoubleClick(Mobile e)
        {
            if (e.InRange(this.GetWorldLocation(), 4))
            {
                e.CloseGump(typeof(GuildBoardGump));
                e.SendGump(new GuildBoardGump(e));
            }
            else
            {
                e.SendLocalizedMessage(502138); // That is too far away for you to use
            }
        }

        public class GuildBoardGump : Gump
        {
            public GuildBoardGump(Mobile from)
                : base(100, 100)
            {
                from.SendSound(0x59);
                StringBuilder directory = new StringBuilder();
                SortedDictionary<string, List<BaseGuildmaster>> guilds =
                    new SortedDictionary<string, List<BaseGuildmaster>>(StringComparer.OrdinalIgnoreCase);
                foreach (Mobile mobile in World.Mobiles.Values)
                {
                    BaseGuildmaster master = mobile as BaseGuildmaster;
                    if (master == null || master.Deleted || master.Map == null || master.Map == Map.Internal)
                        continue;

                    string name = GetPlayerInfo.GetNPCGuild(master);
                    List<BaseGuildmaster> members;
                    if (!guilds.TryGetValue(name, out members))
                    {
                        members = new List<BaseGuildmaster>();
                        guilds.Add(name, members);
                    }
                    members.Add(master);
                }

                foreach (KeyValuePair<string, List<BaseGuildmaster>> guild in guilds)
                {
                    directory.Append("<B>").Append(Utility.FixHtml(guild.Key)).Append("</B><BR>");
                    guild.Value.Sort(CompareMasters);
                    foreach (BaseGuildmaster master in guild.Value)
                    {
                        directory.Append(Utility.FixHtml(master.Name)).Append(" ")
                            .Append(Utility.FixHtml(master.Title)).Append("<BR>")
                            .Append(Utility.FixHtml(Worlds.GetRegionName(master.Map, master.Location))).Append("<BR>");
                    }
                    directory.Append("<BR>");
                }
                if (directory.Length == 0)
                    directory.Append("No local guildmasters are listed at present.<BR><BR>");

                this.Closable = true;
                this.Disposable = true;
                this.Dragable = true;
                this.Resizable = false;

                AddPage(0);
                AddImage(0, 0, 9541, Server.Misc.PlayerSettings.GetGumpHue(from));

                PlayerMobile pm = (PlayerMobile)from;
                if (pm.NpcGuild != NpcGuild.None)
                {
                    AddHtml(
                        55,
                        402,
                        285,
                        20,
                        @"<BODY><BASEFONT Color=#e97f76>Resign From My Local Guild</BASEFONT></BODY>",
                        (bool)false,
                        (bool)false
                    );
                    AddButton(16, 401, 4005, 4005, 10, GumpButtonType.Reply, 0);
                }

                AddHtml(
                    11,
                    12,
                    562,
                    20,
                    @"<BODY><BASEFONT Color=#b6d593>LOCAL GUILDS</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
                AddHtml(
                    12,
                    44,
                    623,
                    349,
                    @"<BODY><BASEFONT Color=#b6d593>"
                        + directory
                        + "<B>About local guilds</B><BR>These local trade guilds are separate from adventurer guilds. "
                        + "You can belong to one local guild at a time. To join, select Join on a guildmaster to hear their terms. "
                        + "Your current entry fee is " + BaseGuildmaster.JoiningFee(from).ToString("N0")
                        + " gold. Give the guildmaster the exact amount in gold or a bank check.<BR><BR>"
                        + "To resign, use this board or choose Resign on your guildmaster. The fee increases when you join another guild.<BR><BR>"
                        + "Guild membership grants access to additional goods, improved prices when selling to fellow members, "
                        + "and a personal ring that helps you train guild skills. A guildmaster can replace a lost ring for 400 gold. "
                        + "Membership in the Thieves Guild is required to steal from other players."
                        + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)true
                );
                AddButton(609, 8, 4017, 4017, 0, GumpButtonType.Reply, 0);
            }

            private static int CompareMasters(BaseGuildmaster a, BaseGuildmaster b)
            {
                int order = StringComparer.OrdinalIgnoreCase.Compare(a.Name, b.Name);
                if (order == 0)
                    order = StringComparer.OrdinalIgnoreCase.Compare(a.Title, b.Title);
                if (order == 0)
                    order = a.Serial.CompareTo(b.Serial);
                return order;
            }

            public override void OnResponse(NetState state, RelayInfo info)
            {
                Mobile from = state.Mobile;
                PlayerMobile pm = (PlayerMobile)from;
                from.SendSound(0x59);

                if (info.ButtonID > 0)
                {
                    pm.NpcGuild = NpcGuild.None;
                    from.SendMessage(0X22, "You have resigned from the local guild.");

                    if (((PlayerMobile)from).CharacterGuilds > 0)
                    {
                        int fees = ((PlayerMobile)from).CharacterGuilds;
                        ((PlayerMobile)from).CharacterGuilds = fees * 2;
                    }
                    else
                    {
                        ((PlayerMobile)from).CharacterGuilds = 4000;
                    }

                    ArrayList targets = new ArrayList();
                    foreach (Item item in World.Items.Values)
                        if (item is GuildRings)
                        {
                            GuildRings guildring = (GuildRings)item;
                            if (guildring.RingOwner == from)
                            {
                                targets.Add(item);
                            }
                        }
                    for (int i = 0; i < targets.Count; ++i)
                    {
                        Item item = (Item)targets[i];
                        item.Delete();
                    }
                }
            }
        }

        public GuildBoard(Serial serial)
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
        }
    }
}
