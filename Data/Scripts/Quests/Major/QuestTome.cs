using Server.Custom.Confictura;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Custom.Confictura.Shardfolk;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using Server;
using Server.Accounting;
using Server.Gumps;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Network;
using Server.Regions;

namespace Server.Items
{
    public class QuestTome : Item, ISpawner
    {
        // A name and a title are display text. The tome owns just the one creature it summoned.
        private static readonly Dictionary<QuestTome, BaseCreature> Active =
            new Dictionary<QuestTome, BaseCreature>();
        private Mobile m_Challenger;

        bool ISpawner.UnlinkOnTaming { get { return true; } }
        Point3D ISpawner.HomeLocation { get { return Point3D.Zero; } }
        int ISpawner.HomeRange { get { return 0; } }

        void ISpawner.Remove(ISpawnable spawn)
        {
            BaseCreature boss;
            if (Active.TryGetValue(this, out boss) && (ISpawnable)boss == spawn)
                Detach(boss);
        }

        private void Detach(BaseCreature boss)
        {
            if (boss.Spawner == this)
                boss.Spawner = null;
            Active.Remove(this);
            m_Challenger = null;
        }

        private static bool Independent(BaseCreature boss)
        {
            return boss != null && !boss.Deleted && boss.Account == null && !boss.Player && boss.NetState == null
                && !boss.Controlled && !boss.Summoned && !boss.IsStabled && !boss.IsDeadBondedPet
                && boss.ControlMaster == null && boss.SummonMaster == null
                && !(boss is Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone);
        }

        private bool Owns(BaseCreature boss)
        {
            BaseCreature current;
            return Active.TryGetValue(this, out current) && current == boss && Independent(boss)
                && boss.Spawner == this && m_Challenger == QuestTomeOwner
                && m_Challenger != null && !m_Challenger.Deleted;
        }

        private void Attach(BaseCreature boss)
        {
            Active.Add(this, boss);
            m_Challenger = QuestTomeOwner;
            boss.Spawner = this;
        }

        private void Withdraw()
        {
            BaseCreature boss;
            if (!Active.TryGetValue(this, out boss))
                return;

            bool owned = Owns(boss);
            Detach(boss);
            if (!owned)
                return;

            Effects.SendLocationParticles(
                EffectItem.Create(boss.Location, boss.Map, EffectItem.DefaultDuration),
                0x3728, 10, 10, 2023
            );
            boss.PlaySound(0x1FE);
            boss.Delete();
        }

        public override void OnDelete()
        {
            Withdraw();
            base.OnDelete();
        }

        internal static QuestTome Finish(BaseCreature boss)
        {
            QuestTome book = boss == null ? null : boss.Spawner as QuestTome;
            if (book == null || book.Deleted || !book.Owns(boss))
                return null;

            book.Detach(boss);
            return book;
        }

        internal static List<VillainRecord> CaptureVillains()
        {
            List<VillainRecord> records = new List<VillainRecord>();
            foreach (KeyValuePair<QuestTome, BaseCreature> pair in Active)
            {
                QuestTome book = pair.Key;
                BaseCreature boss = pair.Value;
                if (!book.Deleted && book.Owns(boss))
                    records.Add(new VillainRecord { Book = book.Serial, Boss = boss.Serial, Owner = book.QuestTomeOwner.Serial });
            }
            return records;
        }

        internal static void RestoreVillains(List<VillainRecord> records)
        {
            // Worlds without a matching sidecar must never infer ownership from names.
            if (records == null)
                return;

            Dictionary<QuestTome, BaseCreature> pending = new Dictionary<QuestTome, BaseCreature>();
            Dictionary<Mobile, bool> used = new Dictionary<Mobile, bool>();
            foreach (VillainRecord record in records)
            {
                QuestTome book = World.FindItem(record.Book) as QuestTome;
                BaseCreature boss = World.FindMobile(record.Boss) as BaseCreature;
                Mobile owner = World.FindMobile(record.Owner);
                if (record.Version != 0 || book == null || book.Deleted || !Independent(boss)
                    || boss.Spawner != null || used.ContainsKey(boss) || pending.ContainsKey(book)
                    || owner == null || owner.Deleted || book.QuestTomeOwner != owner
                    || ResidentRegistry.AsOriginal(owner) == null || CloneThings.IsReplica(book)
                    || boss.GetType() != ScriptCompiler.FindTypeByName(book.VillainType))
                    throw new System.IO.InvalidDataException("Invalid quest villain binding.");

                used.Add(boss, true);
                pending.Add(book, boss);
            }
            foreach (KeyValuePair<QuestTome, BaseCreature> pair in pending)
                pair.Key.Attach(pair.Value);
        }

        public Mobile QuestTomeOwner;

        [CommandProperty(AccessLevel.GameMaster)]
        public Mobile QuestTome_Owner
        {
            get { return QuestTomeOwner; }
            set { QuestTomeOwner = value; }
        }

        /////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

        public string QuestTomeStoryGood;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_StoryGood
        {
            get { return QuestTomeStoryGood; }
            set { QuestTomeStoryGood = value; }
        }

        public string QuestTomeLocateGood;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_LocateGood
        {
            get { return QuestTomeLocateGood; }
            set { QuestTomeLocateGood = value; }
        }

        public string QuestTomeWorldGood;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_WorldGood
        {
            get { return QuestTomeWorldGood; }
            set { QuestTomeWorldGood = value; }
        }

        public string QuestTomeNPCGood;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_NPCGood
        {
            get { return QuestTomeNPCGood; }
            set { QuestTomeNPCGood = value; }
        }

        public string QuestTomeStoryEvil;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_StoryEvil
        {
            get { return QuestTomeStoryEvil; }
            set { QuestTomeStoryEvil = value; }
        }

        public string QuestTomeLocateEvil;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_LocateEvil
        {
            get { return QuestTomeLocateEvil; }
            set { QuestTomeLocateEvil = value; }
        }

        public string QuestTomeWorldEvil;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_WorldEvil
        {
            get { return QuestTomeWorldEvil; }
            set { QuestTomeWorldEvil = value; }
        }

        public string QuestTomeNPCEvil;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_NPCEvil
        {
            get { return QuestTomeNPCEvil; }
            set { QuestTomeNPCEvil = value; }
        }

        /////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

        public string QuestTomeCitizen;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_Citizen
        {
            get { return QuestTomeCitizen; }
            set { QuestTomeCitizen = value; }
        }

        public int QuestTomeGoals;

        [CommandProperty(AccessLevel.Owner)]
        public int QuestTome_Goals
        {
            get { return QuestTomeGoals; }
            set
            {
                QuestTomeGoals = value;
                InvalidateProperties();
            }
        }

        public string QuestTomeDungeon;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_Dungeon
        {
            get { return QuestTomeDungeon; }
            set { QuestTomeDungeon = value; }
        }

        public string QuestTomeLand;

        [CommandProperty(AccessLevel.GameMaster)]
        public string QuestTome_Land
        {
            get { return QuestTomeLand; }
            set { QuestTomeLand = value; }
        }

        public int QuestTomeType;

        [CommandProperty(AccessLevel.Owner)]
        public int QuestTome_Type
        {
            get { return QuestTomeType; }
            set
            {
                QuestTomeType = value;
                InvalidateProperties();
            }
        }

        /////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

        public string GoalItem1;

        [CommandProperty(AccessLevel.Owner)]
        public string Goal_Item1
        {
            get { return GoalItem1; }
            set
            {
                GoalItem1 = value;
                InvalidateProperties();
            }
        }

        public string GoalItem2;

        [CommandProperty(AccessLevel.Owner)]
        public string Goal_Item2
        {
            get { return GoalItem2; }
            set
            {
                GoalItem2 = value;
                InvalidateProperties();
            }
        }

        public string GoalItem3;

        [CommandProperty(AccessLevel.Owner)]
        public string Goal_Item3
        {
            get { return GoalItem3; }
            set
            {
                GoalItem3 = value;
                InvalidateProperties();
            }
        }

        public string GoalItem4;

        [CommandProperty(AccessLevel.Owner)]
        public string Goal_Item4
        {
            get { return GoalItem4; }
            set
            {
                GoalItem4 = value;
                InvalidateProperties();
            }
        }

        /////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

        public string VillainCategory;

        [CommandProperty(AccessLevel.Owner)]
        public string Villain_Category
        {
            get { return VillainCategory; }
            set
            {
                VillainCategory = value;
                InvalidateProperties();
            }
        }

        public string VillainType;

        [CommandProperty(AccessLevel.Owner)]
        public string Villain_Type
        {
            get { return VillainType; }
            set
            {
                VillainType = value;
                InvalidateProperties();
            }
        }

        public string VillainName;

        [CommandProperty(AccessLevel.Owner)]
        public string Villain_Name
        {
            get { return VillainName; }
            set
            {
                VillainName = value;
                InvalidateProperties();
            }
        }

        public string VillainTitle;

        [CommandProperty(AccessLevel.Owner)]
        public string Villain_Title
        {
            get { return VillainTitle; }
            set
            {
                VillainTitle = value;
                InvalidateProperties();
            }
        }

        public int VillainBody;

        [CommandProperty(AccessLevel.Owner)]
        public int Villain_Body
        {
            get { return VillainBody; }
            set
            {
                VillainBody = value;
                InvalidateProperties();
            }
        }

        public int VillainHue;

        [CommandProperty(AccessLevel.Owner)]
        public int Villain_Hue
        {
            get { return VillainHue; }
            set
            {
                VillainHue = value;
                InvalidateProperties();
            }
        }

        /////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

        [Constructable]
        public QuestTome()
            : base(0x1A97)
        {
            Name = "lost journal";
            Weight = 1.0;
        }

        public override void AddNameProperties(ObjectPropertyList list)
        {
            base.AddNameProperties(list);
            if (QuestTomeOwner != null)
            {
                list.Add(1049644, "Belongs to " + QuestTomeOwner.Name + "");
            }
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (Deleted || from == null || from.Deleted || from.Backpack == null || ResidentRegistry.IsBody(from))
                return;

            if (!IsChildOf(from.Backpack))
            {
                from.SendLocalizedMessage(1060640); // The item must be in your backpack to use it.
            }
            else if (QuestTomeOwner != from)
            {
                from.SendMessage("This book does not belong and it crumbles to dust!");
                bool remove = true;
                foreach (Account a in Accounts.GetAccounts())
                {
                    if (a == null)
                        break;

                    int index = 0;

                    for (int i = 0; i < a.Length; ++i)
                    {
                        Mobile m = a[i];

                        if (m == null)
                            continue;

                        if (m == QuestTomeOwner)
                        {
                            m.AddToBackpack(this);
                            remove = false;
                        }

                        ++index;
                    }
                }
                if (remove)
                {
                    this.Delete();
                }
            }
            else if (
                QuestTomeGoals > 2
                && from.Region.Name == QuestTomeDungeon
                && QuestTomeCitizen != ""
            )
            {
                if (Active.ContainsKey(this))
                {
                    from.SendMessage("Your quarry is already here.");
                    return;
                }

                Point3D loc;
                if (!WorldActors.TryAdjacentRelease(from, out loc))
                {
                    from.SendMessage("You need room nearby to confront your quarry.");
                    return;
                }

                Type mobType = String.IsNullOrEmpty(VillainType) ? null : ScriptCompiler.FindTypeByName(VillainType);
                if (mobType == null || mobType.IsAbstract || !typeof(BaseCreature).IsAssignableFrom(mobType)
                    || mobType.GetConstructor(Type.EmptyTypes) == null)
                {
                    from.SendMessage("You cannot find your quarry. Your clue is unchanged.");
                    return;
                }

                BaseCreature monster = (BaseCreature)Activator.CreateInstance(mobType);
                SummonPrison.SetDifficultyForMonster(monster);
                Map map = from.Map;
                monster.NameHue = 0x22;
                monster.Hue = VillainHue;
                if (VillainBody > 0)
                {
                    monster.Body = VillainBody;
                }
                monster.Title = VillainTitle;
                monster.Name = VillainName;
                monster.MoveToWorld(loc, map);
                Attach(monster);
                QuestTomeCitizen = "";
                QuestTomeLand = "";
                QuestTomeType = 0;
                monster.Combatant = from;
                monster.Fame = 0;
                monster.Karma = 0;
                Effects.SendLocationParticles(
                    EffectItem.Create(monster.Location, monster.Map, EffectItem.DefaultDuration),
                    0x3728,
                    10,
                    10,
                    2023
                );
                monster.PlaySound(0x1FE);
            }
            else
            {
                from.CloseGump(typeof(QuestTomeGump));
                from.SendGump(new QuestTomeGump(this, from, 0));
            }
        }

        public QuestTome(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);

            writer.Write((Mobile)QuestTomeOwner);
            writer.Write(QuestTomeStoryGood);
            writer.Write(QuestTomeLocateGood);
            writer.Write(QuestTomeWorldGood);
            writer.Write(QuestTomeNPCGood);
            writer.Write(QuestTomeStoryEvil);
            writer.Write(QuestTomeLocateEvil);
            writer.Write(QuestTomeWorldEvil);
            writer.Write(QuestTomeNPCEvil);
            writer.Write(QuestTomeCitizen);
            writer.Write(QuestTomeGoals);
            writer.Write(QuestTomeDungeon);
            writer.Write(QuestTomeLand);
            writer.Write(QuestTomeType);
            writer.Write(GoalItem1);
            writer.Write(GoalItem2);
            writer.Write(GoalItem3);
            writer.Write(GoalItem4);
            writer.Write(VillainCategory);
            writer.Write(VillainType);
            writer.Write(VillainName);
            writer.Write(VillainTitle);
            writer.Write(VillainBody);
            writer.Write(VillainHue);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();

            QuestTomeOwner = reader.ReadMobile();
            QuestTomeStoryGood = reader.ReadString();
            QuestTomeLocateGood = reader.ReadString();
            QuestTomeWorldGood = reader.ReadString();
            QuestTomeNPCGood = reader.ReadString();
            QuestTomeStoryEvil = reader.ReadString();
            QuestTomeLocateEvil = reader.ReadString();
            QuestTomeWorldEvil = reader.ReadString();
            QuestTomeNPCEvil = reader.ReadString();
            QuestTomeCitizen = reader.ReadString();
            QuestTomeGoals = reader.ReadInt();
            QuestTomeDungeon = reader.ReadString();
            QuestTomeLand = reader.ReadString();
            QuestTomeType = reader.ReadInt();
            GoalItem1 = reader.ReadString();
            GoalItem2 = reader.ReadString();
            GoalItem3 = reader.ReadString();
            GoalItem4 = reader.ReadString();
            VillainCategory = reader.ReadString();
            VillainType = reader.ReadString();
            VillainName = reader.ReadString();
            VillainTitle = reader.ReadString();
            VillainBody = reader.ReadInt();
            VillainHue = reader.ReadInt();
        }

        private class QuestTomeGump : Gump
        {
            private readonly CluePlot m_Plot;

            private QuestTome m_Book;

            public QuestTomeGump(QuestTome book, Mobile from, int page)
                : base(50, 50)
            {
                m_Book = book;

                from.SendSound(0x55);

                this.Closable = true;
                this.Disposable = true;
                this.Dragable = true;
                this.Resizable = false;

                AddPage(0);

                string color = "#c6c67b";
                string story = m_Book.QuestTomeStoryGood;
                string locat = m_Book.QuestTomeLocateGood;
                string world = m_Book.QuestTomeWorldGood;
                string names = m_Book.QuestTomeNPCGood;

                if (((PlayerMobile)from).KarmaLocked) // THEY ARE ON AN EVIL PATH
                {
                    color = "#cfa495";
                    story = m_Book.QuestTomeStoryEvil;
                    locat = m_Book.QuestTomeLocateEvil;
                    world = m_Book.QuestTomeWorldEvil;
                    names = m_Book.QuestTomeNPCEvil;
                }

                AddImage(0, 0, 7032, Server.Misc.PlayerSettings.GetGumpHue(from));
                AddHtml(
                    12,
                    12,
                    665,
                    20,
                    @"<BODY><BASEFONT Color=" + color + ">" + m_Book.Name + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );

                string dead = m_Book.Name;
                if (dead.Contains("Journal of "))
                {
                    dead = dead.Replace("Journal of ", "");
                }
                if (story.Contains("DDDDD"))
                {
                    story = story.Replace("DDDDD", dead);
                }

                if (page > 0)
                {
                    AddButton(864, 9, 4017, 4017, 2, GumpButtonType.Reply, 0);
                    AddHtml(
                        12,
                        43,
                        878,
                        548,
                        @"<BODY><BASEFONT Color="
                            + color
                            + ">There are many times when adventurers are given a grand quest to obtain a magical item by slaying a powerful creature and thus using the item for good or evil. You have found the journal of one of these adventurers. What fate became of them, you will never know. Did they lose their journal? Did they perish in their search for "
                            + m_Book.GoalItem4
                            + "?<br><br>Now you possess the journal and you can pursue this quest as it is yours alone. The quest has two forks that you may go down. If your karma is locked, the goal will lead you down the vile path of "
                            + m_Book.QuestTomeNPCEvil
                            + ". Otherwise, your quest will service good for "
                            + m_Book.QuestTomeNPCGood
                            + ". You may only have a single journal quest at any one time. If you find another journal, and choose to take it while you currently have a journal, then you will get a new journal with the same unfinished quest you had before.<br><br>To defeat "
                            + m_Book.VillainName
                            + " "
                            + m_Book.VillainTitle
                            + " and claim "
                            + m_Book.GoalItem4
                            + ", you will have to find 3 unique items to aid you. You have no idea where these items are, so you will have to speak to citizens (orange names) to see if they have heard rumors that can help you. If a citizen does not initially mention anything about your quest, you will have to seek out another. When you finally get a clue, a small tune will play and your journal will be updated with that rumor they gave you. It could be true or it could be false. You won’t know until you pursue it. Sometimes the item may be in a chest or bag on a pedestal in a dungeon, or held by one of the more powerful creatures within that dungeon.<br><br>Once you collect the required relics, you must then figure out where "
                            + m_Book.VillainName
                            + " is. Again, talking to citizens may reveal a hint. Once you learn where "
                            + m_Book.VillainName
                            + " is, make haste to that location and face them in battle. Once you enter the area, find a strategic place you wish to combat them and then open the journal to call them forth to face you. The battle will surely be harsh so you best be prepared. Be sure to slay them so you can take "
                            + m_Book.GoalItem4
                            + " from them. Making them vanish by other means will rob you of your goal, as would leaving the area they are in. If they do manage to escape, you will have to seek out rumors again to determine where "
                            + m_Book.VillainName
                            + " has fled to.<br><br>Slaying "
                            + m_Book.VillainName
                            + " will reveal an abundance of wealth they have taken from other adventurers that failed to be victorious. Feel free to take this treasure for yourself, as "
                            + m_Book.VillainName
                            + " "
                            + m_Book.VillainTitle
                            + " will no longer need it. Once you have acquired "
                            + m_Book.GoalItem4
                            + ", seek out "
                            + m_Book.QuestTomeNPCGood
                            + " or "
                            + m_Book.QuestTomeNPCEvil
                            + " and hand them the journal. Your morality and fame will be affected by your choice of ethics and you will be rewarded with an item of your choosing. When you select your reward, the item will appear in your pack. Each item will appear with a number of points you can spend to enhance your item. This allows you to tailor the item to suit your style. To begin, single click the items and select 'Status'. A menu will appear that you can choose which attributes you want the item to have. Be careful, as you cannot change an attribute once you select it.</BASEFONT></BODY>",
                        (bool)false,
                        (bool)false
                    );
                }
                else
                {
                    AddButton(864, 9, 4017, 4017, 0, GumpButtonType.Reply, 0);
                    AddButton(792, 9, 3610, 3610, 1, GumpButtonType.Reply, 0);

                    AddHtml(
                        12,
                        46,
                        346,
                        20,
                        @"<BODY><BASEFONT Color="
                            + color
                            + ">Quest for "
                            + from.Name
                            + "</BASEFONT></BODY>",
                        (bool)false,
                        (bool)false
                    );

                    if (m_Book.QuestTomeCitizen != "")
                    {
                        story = GetRumor(m_Book, false) + "<br><br>" + story;
                    }

                    AddHtml(
                        12,
                        82,
                        878,
                        358,
                        @"<BODY><BASEFONT Color=" + color + ">" + story + "</BASEFONT></BODY>",
                        (bool)false,
                        (bool)false
                    );

                    bool evil = ((PlayerMobile)from).KarmaLocked;
                    if (!String.IsNullOrEmpty(world) && !String.IsNullOrEmpty(locat) && story.Contains(locat) && story.Contains(world))
                        m_Plot = CluePlot.Add(this, from, book, world + " " + locat,
                            delegate { return book.QuestTomeOwner == from && ((PlayerMobile)from).KarmaLocked == evil &&
                                (evil ? book.QuestTomeLocateEvil : book.QuestTomeLocateGood) == locat; },
                            585, 450, CluePlot.Button, "Plot journal destination");

                    TextInfo cultInfo = new CultureInfo("en-US", false).TextInfo;

                    if (m_Book.QuestTomeGoals < 4)
                    {
                        AddHtml(
                            55,
                            461,
                            346,
                            20,
                            @"<BODY><BASEFONT Color="
                                + color
                                + ">"
                                + cultInfo.ToTitleCase(m_Book.GoalItem1)
                                + "</BASEFONT></BODY>",
                            (bool)false,
                            (bool)false
                        );
                        if (m_Book.QuestTomeGoals > 0)
                        {
                            AddItem(0, 448, 20413);
                        }
                        AddHtml(
                            55,
                            513,
                            346,
                            20,
                            @"<BODY><BASEFONT Color="
                                + color
                                + ">"
                                + cultInfo.ToTitleCase(m_Book.GoalItem2)
                                + "</BASEFONT></BODY>",
                            (bool)false,
                            (bool)false
                        );
                        if (m_Book.QuestTomeGoals > 1)
                        {
                            AddItem(0, 500, 20413);
                        }
                        AddHtml(
                            55,
                            564,
                            346,
                            20,
                            @"<BODY><BASEFONT Color="
                                + color
                                + ">"
                                + cultInfo.ToTitleCase(m_Book.GoalItem3)
                                + "</BASEFONT></BODY>",
                            (bool)false,
                            (bool)false
                        );
                        if (m_Book.QuestTomeGoals > 2)
                        {
                            AddItem(0, 551, 20413);
                        }
                    }
                    else
                    {
                        AddHtml(
                            55,
                            513,
                            346,
                            20,
                            @"<BODY><BASEFONT Color="
                                + color
                                + ">"
                                + cultInfo.ToTitleCase(m_Book.GoalItem4)
                                + "</BASEFONT></BODY>",
                            (bool)false,
                            (bool)false
                        );
                        AddItem(0, 500, 20413);
                    }
                }
            }

            public override void OnResponse(NetState state, RelayInfo info)
            {
                Mobile from = state.Mobile;
                if (info.ButtonID == CluePlot.Button)
                {
                    if (m_Plot != null) m_Plot.Open(from);
                    return;
                }

                if (info.ButtonID == 1)
                {
                    from.SendGump(new QuestTomeGump(m_Book, from, 1));
                }
                else if (info.ButtonID == 2)
                {
                    from.SendGump(new QuestTomeGump(m_Book, from, 0));
                }

                from.SendSound(0x55);
            }
        }

        public static string TellRumor(Mobile player, Mobile citizen)
        {
            string rumor = "";

            if (citizen.Fame == 0 && player.Backpack.FindItemByType(typeof(QuestTome)) != null)
            {
                QuestTome book = (QuestTome)(player.Backpack.FindItemByType(typeof(QuestTome)));

                if (book.QuestTomeOwner == player)
                {
                    if (Utility.RandomMinMax(1, 10) > 1)
                    {
                        citizen.Fame = 1;
                    }

                    if (citizen.Fame == 0 && book.QuestTomeCitizen == "" && book.QuestTomeGoals < 4
                        && !Active.ContainsKey(book))
                    {
                        citizen.Fame = 1;
                        SetRumor(citizen, book);
                        rumor = GetRumor(book, true);
                    }
                }
            }

            return rumor;
        }

        public static string GetRumor(QuestTome book, bool talk)
        {
            int goal = book.QuestTomeType;
            string locate = "held by a powerful creature";
            if (goal == 2)
            {
                locate = "lost somewhere";
            }
            if (book.QuestTomeGoals == 3)
            {
                locate = "found";
                goal = 3;
            }

            string world = book.QuestTomeLand;
            string dungeon = book.QuestTomeDungeon;
            string from = book.QuestTomeCitizen;
            string item = book.GoalItem1;
            if (book.QuestTomeGoals == 1)
            {
                item = book.GoalItem2;
            }
            else if (book.QuestTomeGoals == 2)
            {
                item = book.GoalItem3;
            }
            else if (book.QuestTomeGoals == 3)
            {
                item = book.VillainName + " " + book.VillainTitle;
            }

            if (talk)
            {
                string who = "I heard";
                switch (Utility.RandomMinMax(0, 5))
                {
                    case 0:
                        who = "I heard";
                        break;
                    case 1:
                        who = "I learned";
                        break;
                    case 2:
                        who = "I found out";
                        break;
                    case 3:
                        who =
                            "The "
                            + RandomThings.GetRandomJob()
                            + " in "
                            + RandomThings.GetRandomCity()
                            + " told me";
                        break;
                    case 4:
                        who = "I overheard some " + RandomThings.GetRandomJob() + " say";
                        break;
                    case 5:
                        who = "My friend told me";
                        break;
                }
                return who
                    + " that "
                    + item
                    + " may be "
                    + locate
                    + " within "
                    + dungeon
                    + " in "
                    + world
                    + ".";
            }

            if (world != "")
            {
                return ""
                    + from
                    + " has told you that "
                    + item
                    + " may be "
                    + locate
                    + " within "
                    + dungeon
                    + " in "
                    + world
                    + ".";
            }

            return "";
        }

        public static void SetRumor(Mobile m, QuestTome book)
        {
            book.QuestTomeType = Utility.RandomMinMax(1, 2);

            if (book.QuestTomeGoals > 2)
            {
                book.QuestTomeType = 3;
            }

            string searchLocation = "the Land of Sosaria";

            switch (Utility.RandomMinMax(0, 10))
            {
                case 0:
                    searchLocation = "the Land of Sosaria";
                    break;
                case 1:
                    searchLocation = "the Land of Lodoria";
                    break;
                case 2:
                    searchLocation = "the Serpent Island";
                    break;
                case 3:
                    searchLocation = "the Land of Sosaria";
                    break;
                case 4:
                    searchLocation = "the Land of Lodoria";
                    break;
                case 5:
                    searchLocation = "the Serpent Island";
                    break;
                case 6:
                    searchLocation = "the Island of Umber Veil";
                    break;
                case 7:
                    searchLocation = "the Land of Ambrosia";
                    break;
                case 8:
                    searchLocation = "the Isles of Dread";
                    break;
                case 9:
                    searchLocation = "the Savaged Empire";
                    break;
                case 10:
                    searchLocation = "the Bottle World of Kuldar";
                    break;
            }

            string dungeon = "the Dungeon of Doom";

            int aCount = 0;

            ArrayList targets = new ArrayList();

            if (book.QuestTomeType == 1)
            {
                foreach (Mobile target in World.Mobiles.Values)
                    if (
                        target.Region is DungeonRegion
                        && target.Fame >= 18000
                        && !(
                            target is Exodus
                            || target is CodexGargoyleA
                            || target is CodexGargoyleB
                            || target is Syth
                        )
                    )
                    {
                        if (
                            Server.Misc.Worlds.GetMyWorld(
                                target.Map,
                                target.Location,
                                target.X,
                                target.Y
                            ) == searchLocation
                        )
                        {
                            targets.Add(target);
                            aCount++;
                        }
                    }
            }
            else
            {
                foreach (Item target in World.Items.Values)
                    if (target is SearchBase || target is StealBase)
                    {
                        if (
                            Server.Misc.Worlds.GetMyWorld(
                                target.Map,
                                target.Location,
                                target.X,
                                target.Y
                            ) == searchLocation
                        )
                        {
                            targets.Add(target);
                            aCount++;
                        }
                    }
            }

            aCount = Utility.RandomMinMax(1, aCount);

            int xCount = 0;
            for (int i = 0; i < targets.Count; ++i)
            {
                xCount++;

                if (xCount == aCount)
                {
                    if (book.QuestTomeType == 1)
                    {
                        Mobile finding = (Mobile)targets[i];
                        dungeon = Server.Misc.Worlds.GetRegionName(finding.Map, finding.Location);
                    }
                    else
                    {
                        Item finding = (Item)targets[i];
                        dungeon = Server.Misc.Worlds.GetRegionName(finding.Map, finding.Location);
                    }
                }
            }

            book.QuestTomeLand = searchLocation;
            book.QuestTomeDungeon = dungeon;
            book.QuestTomeCitizen = "" + m.Name + " " + m.Title + "";
        }

        public static bool FoundItem(Mobile player, int type, MajorItemOnCorpse chest)
        {
            if (player == null || player.Deleted || player.Backpack == null || ResidentRegistry.IsBody(player))
            {
                return false;
            }

            QuestTome book = chest == null
                ? player.Backpack.FindItemByType(typeof(QuestTome)) as QuestTome : chest.QuestBook;
            if (book == null || book.Deleted || !book.IsChildOf(player.Backpack))
            {
                return false;
            }

            if (
                chest == null && type == book.QuestTomeType
                && book.QuestTomeDungeon
                    == Server.Misc.Worlds.GetRegionName(player.Map, player.Location)
                && book.QuestTomeOwner == player
                && book.QuestTomeGoals < 3
            )
            {
                if (Utility.RandomMinMax(1, 3) != 1)
                {
                    string relic = book.GoalItem1;
                    if (book.QuestTomeGoals == 1)
                    {
                        relic = book.GoalItem2;
                    }
                    else if (book.QuestTomeGoals == 2)
                    {
                        relic = book.GoalItem3;
                    }

                    player.LocalOverheadMessage(
                        MessageType.Emote,
                        1150,
                        true,
                        "You found " + relic + "."
                    );
                    player.SendSound(0x5B4);
                    book.QuestTomeCitizen = "";
                    book.QuestTomeDungeon = "";
                    book.QuestTomeLand = "";
                    book.QuestTomeType = 0;
                    book.QuestTomeGoals++;

                    return true;
                }
                else
                {
                    player.LocalOverheadMessage(
                        MessageType.Emote,
                        1150,
                        true,
                        book.QuestTomeCitizen + " was either wrong or they lied."
                    );
                    player.SendSound(0x5B3);
                    book.QuestTomeCitizen = "";
                    book.QuestTomeDungeon = "";
                    book.QuestTomeLand = "";
                    book.QuestTomeType = 0;

                    return false;
                }
            }
            else if (
                chest != null && !chest.Deleted && chest.Parent == null
                && chest.Map == player.Map && player.InRange(chest.Location, 5)
                && chest.Claimant == player && book.QuestTomeOwner == player
                && book.QuestTomeGoals == 3
            )
            {
                ApproachObsidian.TitanRiches(player);
                player.LocalOverheadMessage(
                    MessageType.Emote,
                    1150,
                    true,
                    "You found " + book.GoalItem4 + "."
                );
                book.QuestTomeGoals++;
                return true;
            }
            return false;
        }

        public static void BossEscaped(Mobile from, string region)
        {
            if (from == null || from.Deleted)
            {
                return;
            }

            Container pack = from.Backpack;

            if (pack == null || pack.Deleted)
            {
                return;
            }

            Item item = pack.FindItemByType(typeof(QuestTome));

            QuestTome book = item as QuestTome;

            if (book == null)
            {
                return;
            }

            if (
                book.QuestTomeGoals > 2
                && book.QuestTomeDungeon == region
                && book.QuestTomeOwner == from
            )
            {
                book.Withdraw();
            }
        }
    }
}
