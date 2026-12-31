using System;
using System.Collections;
using System.Collections.Generic;
using Server.ContextMenus;
using Server.Custom.Confictura.Inventory;
using Server.Engines.BulkOrders;
using Server.Factions;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Network;
using Server.Regions;

namespace Server.Mobiles
{
    public enum VendorShoeType
    {
        None,
        Shoes,
        Boots,
        Sandals,
        ThighBoots
    }

    public abstract class BaseVendor : BaseCreature, IVendor
    {
        public override ObjectPropertyList GetPropertyListFor(Mobile viewer)
        {
            PlayerMobile player = viewer as PlayerMobile;
            if (player != null && player.GetFlag(PlayerFlag.HideVendorTooltips))
                return null;

            return base.GetPropertyListFor(viewer);
        }

        public DateTime m_NextAction;
        public DateTime NextAction
        {
            get { return m_NextAction; }
            set { m_NextAction = value; }
        }

        private const int MaxSell = 500;

        protected abstract List<SBInfo> SBInfos { get; }

        private ArrayList m_ArmorBuyInfo = new ArrayList();
        private ArrayList m_ArmorSellInfo = new ArrayList();

        private DateTime m_LastRestock;
        private Dictionary<string, ShopShortages.Shelf> m_AbsentStock;
        private bool m_NewShop;
        private ShopShortages.Orders m_Purchases;

        internal ShopShortages.PurchaseOrder OrderFor(Type product)
        {
            return m_Purchases == null ? null : m_Purchases.Find(product);
        }

        internal ShopShortages.PurchaseOrder IronOrder
        {
            get { return OrderFor(typeof(IronIngot)); }
        }

        public override bool CanTeach
        {
            get { return true; }
        }

        public override bool BardImmune
        {
            get { return false; }
        }

        public override bool PlayerRangeSensitive
        {
            get { return true; }
        }

        public virtual bool IsActiveVendor
        {
            get { return true; }
        }
        public virtual bool IsActiveBuyer
        {
            get { return IsActiveVendor; }
        } // response to vendor SELL
        public virtual bool IsActiveSeller
        {
            get { return IsActiveVendor; }
        } // repsonse to vendor BUY

        public virtual NpcGuild NpcGuild
        {
            get { return NpcGuild.None; }
        }

        public virtual bool IsInvulnerable
        {
            get { return false; }
        }
        public override bool Unprovokable
        {
            get { return false; }
        }
        public override bool Uncalmable
        {
            get { return false; }
        }

        public override bool ShowFameTitle
        {
            get { return false; }
        }

        public virtual bool IsValidBulkOrder(Item item)
        {
            return false;
        }

        public virtual Item CreateBulkOrder(Mobile from, bool fromContextMenu)
        {
            return null;
        }

        public virtual bool SupportsBulkOrders(Mobile from)
        {
            return false;
        }

        public virtual TimeSpan GetNextBulkOrder(Mobile from)
        {
            return TimeSpan.Zero;
        }

        public virtual void OnSuccessfulBulkOrderReceive(Mobile from) { }

        #region Faction
        public virtual int GetPriceScalar()
        {
            Town town = Town.FromRegion(this.Region);

            if (town != null)
                return (100 + town.Tax);

            return 100;
        }

        public void UpdateBuyInfo()
        {
            int priceScalar = GetPriceScalar();

            IBuyItemInfo[] buyinfo = (IBuyItemInfo[])m_ArmorBuyInfo.ToArray(typeof(IBuyItemInfo));

            if (buyinfo != null)
            {
                foreach (IBuyItemInfo info in buyinfo)
                    info.PriceScalar = priceScalar;
            }
        }
        #endregion

        private class BulkOrderInfoEntry : ContextMenuEntry
        {
            private Mobile m_From;
            private BaseVendor m_Vendor;

            public BulkOrderInfoEntry(Mobile from, BaseVendor vendor)
                : base(6152)
            {
                m_From = from;
                m_Vendor = vendor;
            }

            public override void OnClick()
            {
                if (m_Vendor.SupportsBulkOrders(m_From))
                {
                    TimeSpan ts = m_Vendor.GetNextBulkOrder(m_From);

                    int totalSeconds = (int)ts.TotalSeconds;
                    int totalHours = (totalSeconds + 3599) / 3600;
                    int totalMinutes = (totalSeconds + 59) / 60;

                    if (((Core.SE) ? totalMinutes == 0 : totalHours == 0))
                    {
                        m_From.SendLocalizedMessage(1049038); // You can get an order now.

                        if (Core.AOS)
                        {
                            Item bulkOrder = m_Vendor.CreateBulkOrder(m_From, true);

                            if (bulkOrder is LargeBOD)
                                m_From.SendGump(
                                    new LargeBODAcceptGump(m_From, (LargeBOD)bulkOrder)
                                );
                            else if (bulkOrder is SmallBOD)
                                m_From.SendGump(
                                    new SmallBODAcceptGump(m_From, (SmallBOD)bulkOrder)
                                );
                        }
                    }
                    else
                    {
                        int oldSpeechHue = m_Vendor.SpeechHue;
                        m_Vendor.SpeechHue = Utility.RandomTalkHue();

                        m_Vendor.SayTo(m_From, 1072058, totalMinutes.ToString()); // An offer may be available in about ~1_minutes~ minutes.

                        m_Vendor.SpeechHue = oldSpeechHue;
                    }
                }
            }
        }

        public BaseVendor(string title)
            : base(AIType.AI_Melee, FightMode.Closest, 15, 1, 0.1, 0.2)
        {
            m_NewShop = true;
            LoadSBInfo();

            this.Title = title;

            SpeechHue = Utility.RandomTalkHue();

            InitBody();
            InitOutfit();

            Container pack;
            //these packs MUST exist, or the client will crash when the packets are sent
            pack = new Backpack();
            pack.Layer = Layer.ShopBuy;
            pack.Movable = false;
            pack.Visible = false;
            AddItem(pack);

            pack = new Backpack();
            pack.Layer = Layer.ShopResale;
            pack.Movable = false;
            pack.Visible = false;
            AddItem(pack);

            m_LastRestock = DateTime.Now;
        }

        public BaseVendor(Serial serial)
            : base(serial) { }

        public static int BeggingPose(Mobile from) // LET US SEE IF THEY ARE BEGGING
        {
            int beggar = 0;
            if (from is PlayerMobile)
            {
                if (((PlayerMobile)from).CharacterBegging > 0)
                {
                    beggar = (int)from.Skills[SkillName.Begging].Value;
                }
            }
            return beggar;
        }

        public static int BeggingKarma(Mobile from) // LET US SEE IF THEY ARE BEGGING
        {
            int charisma = 0;
            if (from.Karma > -2459)
            {
                charisma = 40;
            }
            from.CheckSkill(SkillName.Begging, 0, 125);
            return charisma;
        }

        public static string BeggingWords() // LET US SEE IF THEY ARE BEGGING
        {
            string sSpeak = "Please give me a good price as I am so poor.";
            switch (Utility.RandomMinMax(0, 5))
            {
                case 0:
                    sSpeak = "Please give me a good price as I am so poor.";
                    break;
                case 1:
                    sSpeak = "I have very little gold so whatever you can give...";
                    break;
                case 2:
                    sSpeak = "I have not eaten in days so your gold will surely help.";
                    break;
                case 3:
                    sSpeak = "Will thou give a poor soul more for these?";
                    break;
                case 4:
                    sSpeak = "I have fallen on hard times, will thou be kind?";
                    break;
                case 5:
                    sSpeak = "Whatever you can give for these will surely help.";
                    break;
            }
            return sSpeak;
        }

        public DateTime LastRestock
        {
            get { return m_LastRestock; }
            set { m_LastRestock = value; }
        }

        public virtual TimeSpan RestockDelay
        {
            get { return TimeSpan.FromHours(2); }
        }

        public virtual TimeSpan RestockDelayFull
        {
            get { return TimeSpan.FromMinutes(15); }
        }

        public Container BuyPack
        {
            get
            {
                Container pack = FindItemOnLayer(Layer.ShopBuy) as Container;

                if (pack == null)
                {
                    pack = new Backpack();
                    pack.Layer = Layer.ShopBuy;
                    pack.Visible = false;
                    AddItem(pack);
                }

                return pack;
            }
        }

        public abstract void InitSBInfo();

        private void ReleaseDisplays()
        {
            for (int i = 0; i < m_ArmorBuyInfo.Count; ++i)
            {
                GenericBuyInfo buy = m_ArmorBuyInfo[i] as GenericBuyInfo;

                if (buy != null)
                    buy.DeleteDisplayEntity();
            }
        }

        public override void OnAfterDelete()
        {
            Server.Custom.Confictura.Shardfolk.BuilderWork.Forget(this);
            ReleaseDisplays();
            base.OnAfterDelete();
        }

        protected void LoadSBInfo()
        {
            BuildSBInfo(null, 0);
        }

        private void BuildSBInfo(GenericReader reader, int version)
        {
            m_LastRestock = DateTime.Now;
            ReleaseDisplays();
            m_AbsentStock = null;
            SBInfos.Clear();

            bool restore = reader != null && ShopCatalog.Applies(this);
            if (restore)
                m_AbsentStock = ShopCatalog.Load(this, SBInfos, reader, version, ref m_LastRestock);
            else
            {
                InitSBInfo();
                if (reader != null && version == 3 && GetType() == typeof(Tailor))
                {
                    m_AbsentStock = ShopShortages.ReadTailor(reader, SBInfos, ref m_LastRestock, Serial);
                    restore = true;
                }
                if (reader == null && Map != null && Map != Map.Internal && ShopCatalog.Applies(this) &&
                    !MyServerSettings.SoldResource())
                    CommonStock.Complete(SBInfos, ShelfLimit);
            }

            Server.Custom.Confictura.Shardfolk.BuilderWork.Forget(this);
            m_ArmorBuyInfo.Clear();
            m_ArmorSellInfo.Clear();

            for (int i = 0; i < SBInfos.Count; i++)
            {
                SBInfo sbInfo = (SBInfo)SBInfos[i];
                m_ArmorBuyInfo.AddRange(sbInfo.BuyInfo);
                IShopSellInfo purchases = sbInfo.SellInfo;
                GenericSellInfo terms = purchases as GenericSellInfo;
                if (terms != null)
                    terms.Counter = this;
                m_ArmorSellInfo.Add(purchases);
                Server.Custom.Confictura.Shardfolk.MerchantWork.Observe(sbInfo.BuyInfo);
                Server.Custom.Confictura.Shardfolk.BuilderWork.IndexOffice(this, sbInfo.BuyInfo);
            }

            if (reader != null && !restore)
                m_AbsentStock = ShopShortages.Read(reader, version, SBInfos, ref m_LastRestock);
            if (ShopCatalog.Applies(this))
            {
                m_Purchases = new ShopShortages.Orders(this, SBInfos, m_Purchases);
                if (restore)
                {
                    m_NewShop = false;
                    if (version >= 5)
                        m_Purchases.Read(reader);
                    else
                        m_Purchases.Renew(); // First bounded import. Blacksmith.ReadIron then restores its v1 field.
                }
            }
        }

        public virtual bool GetGender()
        {
            return Utility.RandomBool();
        }

        public virtual void InitBody()
        {
            InitStats(100, 100, 25);

            SpeechHue = Utility.RandomTalkHue();
            Hue = Utility.RandomSkinColor();

            if (IsInvulnerable && !Core.AOS)
                NameHue = 0x35;

            if (this is Roscoe || this is Garth)
            {
                Body = 0x190;
                Name = NameList.RandomName("male");
            }
            else if (this is KungFu)
            {
                if (Female = GetGender())
                {
                    Body = 0x191;
                    Name = NameList.RandomName("tokuno female");
                }
                else
                {
                    Body = 0x190;
                    Name = NameList.RandomName("tokuno male");
                }
            }
            else if (Female = GetGender())
            {
                Body = 0x191;
                Name = NameList.RandomName("female");
            }
            else
            {
                Body = 0x190;
                Name = NameList.RandomName("male");
            }
        }

        public virtual int GetRandomHue()
        {
            switch (Utility.Random(5))
            {
                default:
                case 0:
                    return Utility.RandomBlueHue();
                case 1:
                    return Utility.RandomGreenHue();
                case 2:
                    return Utility.RandomRedHue();
                case 3:
                    return Utility.RandomYellowHue();
                case 4:
                    return Utility.RandomNeutralHue();
            }
        }

        public virtual int GetShoeHue()
        {
            if (0.1 > Utility.RandomDouble())
                return 0;

            return Utility.RandomNeutralHue();
        }

        public virtual VendorShoeType ShoeType
        {
            get { return VendorShoeType.Shoes; }
        }

        public virtual int RandomBrightHue()
        {
            if (0.1 > Utility.RandomDouble())
                return Utility.RandomList(0x62, 0x71);

            return Utility.RandomList(0x03, 0x0D, 0x13, 0x1C, 0x21, 0x30, 0x37, 0x3A, 0x44, 0x59);
        }

        public static void DoJokes(Mobile m)
        {
            int act = Utility.Random(28);
            if (m is PlayerMobile)
            {
                act = Utility.Random(22);
            }
            switch (act)
            {
                case 0:
                    m.Say("Why did the king go to the dentist? To get his teeth crowned.");
                    break;
                case 1:
                    m.Say(
                        "When a knight in armor was killed in battle, what sign did they put on his grave? Rust in peace!"
                    );
                    break;
                case 2:
                    m.Say("What do you call a mosquito in a tin suit? A bite in shining armor.");
                    break;
                case 3:
                    m.Say(
                        "There are many castles in the world, but who is strong enough to move one? Any chess player"
                    );
                    break;
                case 4:
                    m.Say(
                        "What king was famous because he spent so many nights at his Round Table writing books? King Author!"
                    );
                    break;
                case 5:
                    m.Say("How do you find a princess? You follow the foot prince.");
                    break;
                case 6:
                    m.Say(
                        "Why were the early days called the dark ages? Because there were so many knights!"
                    );
                    break;
                case 7:
                    m.Say("Why did Arthur have a round table? So no one could corner him!");
                    break;
                case 8:
                    m.Say("Who invented King Arthur's round table? Sir Cumference!");
                    break;
                case 9:
                    m.Say(
                        "Why did the knight run about shouting for a tin opener? He had a bee in his suit of armor!"
                    );
                    break;
                case 10:
                    m.Say("What was Camelot famous for? It's knight life!");
                    break;
                case 11:
                    m.Say(
                        "What did the toad say when the princess would not kiss him? Warts the matter with you?"
                    );
                    break;
                case 12:
                    m.Say(
                        "What do you call the young royal who keeps falling down? Prince Harming!"
                    );
                    break;
                case 13:
                    m.Say("What do you call a cat that flies over the castle wall? A cat-a-pult!");
                    break;
                case 14:
                    m.Say("What game do the fish play in the moat? Trout or dare!");
                    break;
                case 15:
                    m.Say(
                        "What did the fish say to the other when the horse fell in the moat? See horse!"
                    );
                    break;
                case 16:
                    m.Say(
                        "What do you call an angry princess just awakened from a long sleep? Slapping beauty!"
                    );
                    break;
                case 17:
                    m.Say(
                        "How did the prince get into the castle when the drawbridge was broken? He used a rowmoat!"
                    );
                    break;
                case 18:
                    m.Say(
                        "How did the girl dragon win the beauty contest? She was the beast of the show!"
                    );
                    break;
                case 19:
                    m.Say(
                        "Why did the dinosaur live longer than the dragon? Because it didn’t smoke!"
                    );
                    break;
                case 20:
                    m.Say(
                        "What did the dragon say when it saw the Knight? 'Not more tinned food!'"
                    );
                    break;
                case 21:
                    m.Say("What do you do with a green dragon? Wait until it ripens!");
                    break;
                case 22:
                    m.PlaySound(m.Female ? 780 : 1051);
                    m.Say("*claps*");
                    break;
                case 23:
                    m.Say("*bows*");
                    m.Animate(32, 5, 1, true, false, 0);
                    break;
                case 24:
                    m.PlaySound(m.Female ? 794 : 1066);
                    m.Say("*giggles*");
                    break;
                case 25:
                    m.PlaySound(m.Female ? 801 : 1073);
                    m.Say("*laughs*");
                    break;
                case 26:
                    m.PlaySound(792);
                    m.Say("*sticks out tongue*");
                    break;
                case 27:
                    m.PlaySound(m.Female ? 783 : 1054);
                    m.Say("*woohoo!*");
                    break;
            }
            ;

            if (act < 22 && Utility.RandomBool())
            {
                switch (Utility.Random(6))
                {
                    case 0:
                        m.PlaySound(m.Female ? 780 : 1051);
                        break;
                    case 1:
                        m.Animate(32, 5, 1, true, false, 0);
                        break;
                    case 2:
                        m.PlaySound(m.Female ? 794 : 1066);
                        break;
                    case 3:
                        m.PlaySound(m.Female ? 801 : 1073);
                        break;
                    case 4:
                        m.PlaySound(792);
                        break;
                    case 5:
                        m.PlaySound(m.Female ? 783 : 1054);
                        break;
                }
                ;
            }
        }

        public override void OnThink()
        {
            bool ran = false;
            if (
                DateTime.Now >= m_NextAction
                && (this is Jester || (this.Location == this.Home && this.RangeHome == 0))
            )
            {
                int range = 1;
                if (this is Fisherman || this is Ranger || this is Bowyer)
                    range = 7;

                m_NextAction = (DateTime.Now + TimeSpan.FromSeconds(Utility.RandomMinMax(5, 15)));

                if (this is Jester)
                {
                    DoJokes(this);
                    m_NextAction = (
                        DateTime.Now + TimeSpan.FromSeconds(Utility.RandomMinMax(25, 35))
                    );
                    ran = true;
                }
                else
                {
                    IPooledEnumerable eable = this.GetItemsInRange(range);

                    try
                    {
                        foreach (Item act in eable)
                        {
                            if (
                                act.Map == this.Map
                                && act is ArcheryButte
                                && (this is Ranger || this is Bowyer)
                                && (act.X == X || act.Y == Y)
                            )
                            {
                                Server.Items.Actions.EquipVendor(this, "bow");
                                ran = true;
                                if (this is Bowyer)
                                {
                                    this.Title = "the archer";
                                }
                                act.OnDoubleClick(this);
                            }
                            else if (act.Map == this.Map && act is TrainingDummy && this is Fighter)
                            {
                                ran = true;
                                act.OnDoubleClick(this);
                            }
                            else if (act.Map == this.Map && act is Actions)
                            {
                                int z = Z - act.Z;
                                if (z < 0)
                                    z = act.Z - Z;

                                if (z < 15)
                                {
                                    ran = true;
                                    act.OnDoubleClick(this);
                                }
                            }
                        }
                    }
                    finally
                    {
                        eable.Free();
                    }
                }

                if (!ran)
                    m_NextAction = (DateTime.Now).AddYears(1);
            }

            base.OnThink();

            if (PlayersInSight())
                this.CantWalk = true;
            else
                this.CantWalk = false;
        }

        private bool PlayersInSight()
        {
            int players = 0;
            bool enemies = false;

            IPooledEnumerable eable = GetMobilesInRange(6);

            try
            {
                foreach (Mobile player in eable)
                {
                    if (player is PlayerMobile)
                    {
                        if (CanSee(player) && InLOS(player))
                        {
                            ++players;
                        }
                    }

                    if (IsEnemy(player))
                        enemies = true;
                }
            }
            finally
            {
                eable.Free();
            }

            if (players > 0 && !enemies)
                return true;

            return false;
        }

        public override void OnAfterSpawn()
        {
            base.OnAfterSpawn();

            Region reg = Region.Find(this.Location, this.Map);

            if (!Server.Items.EssenceBase.ColorCitizen(this))
            {
                Server.Misc.MorphingTime.CheckMorph(this);
            }

            if (this is BaseVendor && reg.Name == "the Grey Archeological Dig")
            {
                Item candle = new HeldLight();
                candle.Name = "lantern";
                candle.ItemID = 0xA22;
                candle.Light = LightType.Circle300;
                AddItem(candle);
            }

            if (
                (
                    reg.Name == "the Basement"
                    || reg.Name == "the Dungeon Room"
                    || reg.Name == "the Camping Tent"
                )
                && this is Provisioner
            )
            {
                this.Title = "the merchant";
            }
            else if (Server.Misc.Worlds.IsSeaTown(this.Location, this.Map))
            {
                if (this is Provisioner && reg.Name != "the Port")
                {
                    this.Title = "the dock worker";
                    if (Utility.RandomBool())
                    {
                        this.Title = "the merchant";
                    }
                }
                else if (this is Fisherman && reg.Name != "the Port")
                {
                    this.Title = "the sailor";
                }
                else if (this is Carpenter && reg.Name != "the Port")
                {
                    this.Title = "the cooper";
                }
                else if (this is Waiter)
                {
                    this.Title = "the cabin boy";
                    if (this.Female)
                    {
                        this.Title = "the serving wench";
                    }
                }
                else if (this is Weaponsmith && reg.Name != "the Port")
                {
                    this.Title = "the master-at-arms";
                }
                else if (this is Ranger)
                {
                    this.Title = "the harpooner";
                    if (this.FindItemOnLayer(Layer.OneHanded) != null)
                    {
                        this.FindItemOnLayer(Layer.OneHanded).Delete();
                    }
                    if (this.FindItemOnLayer(Layer.TwoHanded) != null)
                    {
                        this.FindItemOnLayer(Layer.TwoHanded).Delete();
                    }
                    if (this.FindItemOnLayer(Layer.Helm) != null)
                    {
                        this.FindItemOnLayer(Layer.Helm).Delete();
                    }
                    if (this.FindItemOnLayer(Layer.Helm) != null)
                    {
                        this.FindItemOnLayer(Layer.Helm).Delete();
                    }
                    if (Utility.RandomBool())
                    {
                        this.AddItem(new SkullCap(Utility.RandomDyedHue()));
                    }
                    this.AddItem(new Harpoon());
                }
                else if (this is Shipwright && reg.Name != "the Port")
                {
                    this.Title = "the boatswain";
                }

                if (!(this is Shipwright && reg.Name == "the Port"))
                {
                    if (!(this is Jester) && !(this is Druid) && !(this is VarietyDealer))
                    {
                        if (this.FindItemOnLayer(Layer.Helm) != null)
                        {
                            this.FindItemOnLayer(Layer.Helm).Delete();
                        }
                        if (Utility.RandomBool())
                        {
                            this.AddItem(new SkullCap());
                        }
                        else
                        {
                            this.AddItem(new Bandana());
                        }
                        MorphingTime.ColorMixClothes(this);
                    }
                }
            }
            else if (reg.Name == "the Thieves Guild" && this is Provisioner)
            {
                this.Title = "the fence";
            }
            else if (reg.Name == "the Ship's Lower Deck" && !(this is Jester))
            {
                if (this is Provisioner)
                {
                    this.Title = "the quartermaster";
                }
                else if (this is Waiter)
                {
                    this.Title = "the cabin boy";
                    if (this.Female)
                    {
                        this.Title = "the serving wench";
                    }
                }
                if (this.FindItemOnLayer(Layer.Helm) != null)
                {
                    this.FindItemOnLayer(Layer.Helm).Delete();
                }
                if (Utility.RandomBool())
                {
                    this.AddItem(new SkullCap());
                }
                else
                {
                    this.AddItem(new Bandana());
                }
                MorphingTime.ColorOnlyClothes(this, Utility.RandomColor(0), 0);
            }
            else if (reg.Name == "the Wizards Guild" && this is Waiter && this.Body == 400)
            {
                this.Title = "the butler";
            }
            else if (reg.Name == "the Wizards Guild" && this is Waiter && this.Body == 401)
            {
                this.Title = "the maid";
            }

            if (Title.Contains("mistress") && !Female)
                Title = Title.Replace("mistress", "master");
            else if (Title.Contains("master") && Female)
                Title = Title.Replace("master", "mistress");
        }

        protected override void OnMapChange(Map oldMap)
        {
            base.OnMapChange(oldMap);

            if (!Server.Items.EssenceBase.ColorCitizen(this))
            {
                Server.Misc.MorphingTime.CheckMorph(this);
            }

            LoadSBInfo();
            if (m_NewShop && Map != null && Map != Map.Internal)
            {
                m_NewShop = false;
                if (m_Purchases != null)
                    m_Purchases.Renew();
            }
        }

        public virtual int GetHairHue()
        {
            return Utility.RandomHairHue();
        }

        public virtual void InitOutfit()
        {
            Server.Misc.IntelligentAction.DressUpMerchants(this);

            int hairHue = GetHairHue();

            Utility.AssignRandomHair(this, hairHue);

            if (!Female)
            {
                FacialHairItemID = Utility.RandomList(0, 8254, 8255, 8256, 8257, 8267, 8268, 8269);
                FacialHairHue = hairHue;
            }

            int money1 = 30;
            int money2 = 120;

            double w1 = money1 * (MyServerSettings.GetGoldCutRate() * .01);
            double w2 = money2 * (MyServerSettings.GetGoldCutRate() * .01);

            money1 = (int)w1;
            money2 = (int)w2;

            PackGold(money1, money2);
        }

        public virtual void Restock()
        {
            m_LastRestock = DateTime.Now;

            LoadSBInfo();

            Container cont = this.Backpack;
            if (cont != null)
            {
                Gold m_Gold = (Gold)this.Backpack.FindItemByType(typeof(Gold));
                int m_Amount = this.Backpack.GetAmount(typeof(Gold));
                cont.ConsumeTotal(typeof(Gold), m_Amount);

                int money1 = 30;
                int money2 = 120;

                double w1 = money1 * (MyServerSettings.GetGoldCutRate() * .01);
                double w2 = money2 * (MyServerSettings.GetGoldCutRate() * .01);

                money1 = (int)w1;
                money2 = (int)w2;

                this.PackGold(money1, money2);
            }
        }

        public override bool OnBeforeDeath()
        {
            Server.Misc.MorphingTime.TurnToSomethingOnDeath(this);

            Mobile killer = this.LastKiller;

            if (killer is BaseCreature)
            {
                BaseCreature bc_killer = (BaseCreature)killer;
                if (bc_killer.Summoned)
                {
                    if (bc_killer.SummonMaster != null)
                        killer = bc_killer.SummonMaster;
                }
                else if (bc_killer.Controlled)
                {
                    if (bc_killer.ControlMaster != null)
                        killer = bc_killer.ControlMaster;
                }
                else if (bc_killer.BardProvoked)
                {
                    if (bc_killer.BardMaster != null)
                        killer = bc_killer.BardMaster;
                }
            }

            if (killer is PlayerMobile)
            {
                killer.Criminal = true;
                killer.Kills = killer.Kills + 1;
                Server.Items.DisguiseTimers.RemoveDisguise(killer);
            }

            if (!base.OnBeforeDeath())
                return false;

            string bSay = "Help! Guards!";
            this.PublicOverheadMessage(MessageType.Regular, 0, false, string.Format(bSay));

            return true;
        }

        public override bool IsEnemy(Mobile m)
        {
            if (!IntelligentAction.GetMyEnemies(m, this, true))
                return false;

            if (m.Region != this.Region && !(m is PlayerMobile))
                return false;

            return true;
        }

        public override void OnGaveMeleeAttack(Mobile defender)
        {
            switch (Utility.Random(4))
            {
                case 0:
                    Say("Leave this place!");
                    break;
                case 1:
                    Say("" + defender.Name + ", we have heard of you!");
                    break;
                case 2:
                    Say("We have been told to watch for you, " + defender.Name + "!");
                    break;
                case 3:
                    Say("Guards, " + defender.Name + " is here!");
                    break;
            }
            ;
        }

        private static TimeSpan InventoryDecayTime = TimeSpan.FromHours(2.0);

        protected virtual bool ExpiredStock(Item item)
        {
            return item.LastMoved + InventoryDecayTime <= DateTime.Now;
        }

        internal int ShelfLimit { get { return this is Sage ? 500 : 250; } }

        internal bool AtCounter(Mobile customer)
        {
            return customer is PlayerMobile && !customer.Deleted && customer.Alive && !Deleted && Alive &&
                Map != null && Map != Map.Internal && customer.Map == Map && customer.InRange(Location, 10);
        }

        internal void RefreshShop(Mobile from)
        {
            if (m_Purchases != null && !AtCounter(from))
                return;
            if (
                DateTime.Now - m_LastRestock > RestockDelay
                || (
                    from.Region.IsPartOf(typeof(PublicRegion))
                    && DateTime.Now - m_LastRestock > RestockDelayFull
                )
                || (this is BaseGuildmaster && DateTime.Now - m_LastRestock > RestockDelay)
            )
            {
                List<SBInfo> previous = m_Purchases != null && !MyServerSettings.SoldResource()
                    ? new List<SBInfo>(SBInfos) : null;
                Dictionary<string, ShopShortages.Shelf> absent = m_AbsentStock;
                Restock();
                if (previous != null)
                    ShopShortages.Replenish(previous, absent, SBInfos);
                // A catalog rebuild alone (including staff restock or relocation) is not a new period.
                if (m_Purchases != null && AtCounter(from))
                    m_Purchases.Renew();
            }
        }

        public virtual void VendorBuy(Mobile from)
        {
            if (!IsActiveSeller)
                return;

            if (!from.CheckAlive())
                return;

            if (!CheckVendorAccess(from))
            {
                //Say( 501522 ); // I shall not treat with scum like thee!
                this.Say("I have no business with you.");
                return;
            }

            RefreshShop(from);

            UpdateBuyInfo();

            int count = 0;
            List<BuyItemState> list;
            IBuyItemInfo[] buyInfo = this.GetBuyInfo();
            IShopSellInfo[] sellInfo = this.GetSellInfo();

            list = new List<BuyItemState>(buyInfo.Length);
            Container cont = this.BuyPack;

            List<ObjectPropertyList> opls = null;

            for (int idx = 0; idx < buyInfo.Length; idx++)
            {
                IBuyItemInfo buyItem = (IBuyItemInfo)buyInfo[idx];

                if (buyItem.Amount <= 0 || list.Count >= ShelfLimit)
                    continue;

                // NOTE: Only GBI supported; if you use another implementation of IBuyItemInfo, this will crash
                GenericBuyInfo gbi = (GenericBuyInfo)buyItem;
                IEntity disp = gbi.GetDisplayEntity();

                list.Add(
                    new BuyItemState(
                        buyItem.Name,
                        cont.Serial,
                        disp == null ? (Serial)0x7FC0FFEE : disp.Serial,
                        buyItem.Price,
                        buyItem.Amount,
                        buyItem.ItemID,
                        buyItem.Hue
                    )
                );
                count++;

                if (opls == null)
                {
                    opls = new List<ObjectPropertyList>();
                }

                if (disp is Item)
                {
                    opls.Add(((Item)disp).PropertyList);
                }
                else if (disp is Mobile)
                {
                    opls.Add(((Mobile)disp).PropertyList);
                }
            }

            List<Item> playerItems = cont.Items;

            for (int i = playerItems.Count - 1; i >= 0; --i)
            {
                if (i >= playerItems.Count)
                    continue;

                Item item = playerItems[i];

                if (ExpiredStock(item))
                    item.Delete();
            }

            for (int i = 0; i < playerItems.Count; ++i)
            {
                Item item = playerItems[i];

                int price = 0;
                string name = null;

                foreach (IShopSellInfo ssi in sellInfo)
                {
                    if (ssi.IsSellable(item))
                    {
                        price = ssi.GetBuyPriceFor(item);
                        name = ssi.GetNameFor(item);
                        break;
                    }
                }

                if (name != null && list.Count < 250)
                {
                    list.Add(
                        new BuyItemState(
                            name,
                            cont.Serial,
                            item.Serial,
                            price,
                            item.Amount,
                            item.ItemID,
                            item.Hue
                        )
                    );
                    count++;

                    if (opls == null)
                    {
                        opls = new List<ObjectPropertyList>();
                    }

                    opls.Add(item.PropertyList);
                }
            }

            //one (not all) of the packets uses a byte to describe number of items in the list.  Osi = dumb.
            //if ( list.Count > 255 )
            //	Console.WriteLine( "Vendor Warning: Vendor {0} has more than 255 buy items, may cause client errors!", this );

            if (list.Count > 0)
            {
                list.Sort(new BuyItemStateComparer());

                SendPacksTo(from);

                NetState ns = from.NetState;

                if (ns == null)
                    return;

                if (ns.ContainerGridLines)
                    from.Send(new VendorBuyContent6017(list));
                else
                    from.Send(new VendorBuyContent(list));

                from.Send(new VendorBuyList(this, list));

                if (ns.HighSeas)
                    from.Send(new DisplayBuyListHS(this));
                else
                    from.Send(new DisplayBuyList(this));

                from.Send(new MobileStatusExtended(from)); //make sure their gold amount is sent

                if (opls != null)
                {
                    for (int i = 0; i < opls.Count; ++i)
                    {
                        from.Send(opls[i]);
                    }
                }

                if (this is Sage)
                    SayTo(from, "Have a look, but you cannot buy the priceless research items!");
                else
                    SayTo(from, 500186); // Greetings.  Have a look around.
            }
            else if (from.NetState != null && AtCounter(from))
            {
                SayTo(from, "I have no goods for sale right now.");
            }
        }

        public virtual void SendPacksTo(Mobile from)
        {
            Item pack = FindItemOnLayer(Layer.ShopBuy);

            if (pack == null)
            {
                pack = new Backpack();
                pack.Layer = Layer.ShopBuy;
                pack.Movable = false;
                pack.Visible = false;
                AddItem(pack);
            }

            from.Send(new EquipUpdate(pack));

            pack = FindItemOnLayer(Layer.ShopSell);

            if (pack != null)
                from.Send(new EquipUpdate(pack));

            pack = FindItemOnLayer(Layer.ShopResale);

            if (pack == null)
            {
                pack = new Backpack();
                pack.Layer = Layer.ShopResale;
                pack.Movable = false;
                pack.Visible = false;
                AddItem(pack);
            }

            from.Send(new EquipUpdate(pack));
        }

        internal int SaleBarter(Mobile seller, out bool begging)
        {
            int barter = (int)seller.Skills[SkillName.Mercantile].Value;
            PlayerMobile player = seller as PlayerMobile;
            bool guildPrice = barter < 100 && player != null && NpcGuild != NpcGuild.None && NpcGuild == player.NpcGuild;
            begging = !guildPrice && BeggingPose(seller) > 0;
            if (begging)
                return (int)seller.Skills[SkillName.Begging].Value;
            return guildPrice ? 100 : barter;
        }

        public virtual void VendorSell(Mobile from)
        {
            if (BeggingPose(from) > 0) // LET US SEE IF THEY ARE BEGGING
            {
                from.Say(BeggingWords());
            }

            if (!IsActiveBuyer)
                return;

            if (!from.CheckAlive())
                return;

            if (!CheckVendorAccess(from))
            {
                //Say( 501522 ); // I shall not treat with scum like thee!
                this.Say("I have no business with you.");
                return;
            }

            RefreshShop(from);

            Container pack = from.Backpack;

            if (pack != null)
            {
                IShopSellInfo[] info = GetSaleOffers();

                Hashtable table = new Hashtable();

                foreach (IShopSellInfo ssi in info)
                {
                    Item[] items = pack.FindItemsByType(ssi.Types);

                    foreach (Item item in items)
                    {
                        LockableContainer parentcon = item.ParentEntity as LockableContainer;

                        if (item is Container && ((Container)item).Items.Count != 0)
                            continue;

                        if (parentcon != null && parentcon.Locked == true)
                            continue;

                        if (item.IsStandardLoot() && item.Movable && SaleLine(ssi, item))
                        {
                            bool begging;
                            int barter = SaleBarter(from, out begging);
                            if (begging)
                            {
                                Titles.AwardKarma(from, -BeggingKarma(from), true);
                                barter = (int)from.Skills[SkillName.Begging].Value;
                            }

                            table[item] = new SellItemState(
                                item,
                                ssi.GetSellPriceFor(item, barter),
                                ssi.GetNameFor(item)
                            );
                        }
                    }
                }

                LimitSaleList(table, from);
                if (table.Count > 0)
                {
                    SendPacksTo(from);

                    from.Send(new VendorSellList(this, table));
                }
                else
                {
                    Say(true, "You have nothing I would be interested in.");
                }
            }
        }

        public override bool OnDragDrop(Mobile from, Item dropped)
        {
            if (from.Blessed)
            {
                string sSay = "I cannot deal with you while you are in that state.";
                this.PrivateOverheadMessage(MessageType.Regular, 1153, false, sSay, from.NetState);
                return false;
            }
            else if (IntelligentAction.GetMyEnemies(from, this, false))
            {
                string sSay = "I don't think I should accept that from you.";
                this.PrivateOverheadMessage(MessageType.Regular, 1153, false, sSay, from.NetState);
                return false;
            }
            else
            {
                PlayerMobile pm = (PlayerMobile)from;

                int RelicValue = 0;

                if (Server.Misc.RelicItems.RelicValue(dropped, this) > 0)
                {
                    RelicValue = Server.Misc.RelicItems.RelicValue(dropped, this);
                }
                else if (dropped is BaseQuiver && (this is Bowyer || this is ArcherGuildmaster))
                {
                    if (dropped.ItemID == 0x5770)
                    {
                        dropped.ItemID = Utility.RandomList(0x2B02, 0x2B03);
                    }
                    else
                    {
                        dropped.ItemID = 0x5770;
                    }

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        "Let me fix that quiver for you.",
                        from.NetState
                    );
                    Effects.PlaySound(from.Location, from.Map, 0x55);
                    return false;
                }
                else if (
                    (dropped is DrakkhenEggRed || dropped is DrakkhenEggBlack)
                    && (this is Druid || this is DruidTree || this is DruidGuildmaster)
                )
                {
                    if (dropped is DrakkhenEggRed)
                    {
                        return Server.Items.DrakkhenEggRed.ProcessDrakkhenEgg(from, this, dropped);
                    }
                    else if (dropped is DrakkhenEggBlack)
                    {
                        return Server.Items.DrakkhenEggBlack.ProcessDrakkhenEgg(from, this, dropped);
                    }
                }
                else if (dropped is GolemManual && (this is Tinker || this is TinkerGuildmaster))
                {
                    Server.Items.GolemManual.ProcessGolemBook(from, this, dropped);
                }
                else if (dropped is OrbOfTheAbyss && (this is Tinker || this is TinkerGuildmaster))
                {
                    Server.Items.OrbOfTheAbyss.ChangeOrb(from, this, dropped);
                }
                else if (
                    dropped is RobotSchematics
                    && (this is Tinker || this is TinkerGuildmaster)
                )
                {
                    Server.Items.RobotSchematics.ProcessRobotBook(from, this, dropped);
                }
                else if (dropped is AlienEgg && (this is AnimalTrainer || this is Veterinarian))
                {
                    return Server.Items.AlienEgg.ProcessAlienEgg(from, this, dropped);
                }
                else if (dropped is DragonEgg && (this is AnimalTrainer || this is Veterinarian))
                {
                    return Server.Items.DragonEgg.ProcessDragonEgg(from, this, dropped);
                }
                else if (dropped is DracolichSkull && (this is NecromancerGuildmaster))
                {
                    return Server.Items.DracolichSkull.ProcessDracolichSkull(from, this, dropped);
                }
                else if (
                    dropped is DemonPrison
                    && (
                        this is NecromancerGuildmaster
                        || this is MageGuildmaster
                        || this is Mage
                        || this is NecroMage
                        || this is Necromancer
                        || this is Witches
                    )
                )
                {
                    return Server.Items.DemonPrison.ProcessDemonPrison(from, this, dropped);
                }

                if (RelicValue > 0)
                {
                    int GuildMember = 0;

                    int gBonus = (int)
                        Math.Round(
                            ((from.Skills[SkillName.Mercantile].Value * RelicValue) / 100),
                            0
                        );

                    if (this.NpcGuild != NpcGuild.None && this.NpcGuild == pm.NpcGuild)
                    {
                        gBonus = gBonus + (int)Math.Round(((100.00 * RelicValue) / 100), 0);
                        GuildMember = 1;
                    } // FOR GUILD MEMBERS

                    if (BeggingPose(from) > 0 && GuildMember == 0) // LET US SEE IF THEY ARE BEGGING
                    {
                        Titles.AwardKarma(from, -BeggingKarma(from), true);
                        from.Say(BeggingWords());
                        gBonus = (int)
                            Math.Round(
                                ((from.Skills[SkillName.Begging].Value * RelicValue) / 100),
                                0
                            );
                    }
                    gBonus = gBonus + RelicValue;
                    from.SendSound(0x3D);
                    PayForSale(from, dropped.Amount, gBonus);
                    string sMessage = "";
                    switch (Utility.RandomMinMax(0, 9))
                    {
                        case 0:
                            sMessage =
                                "I have been looking for something like this. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 1:
                            sMessage =
                                "I have heard of this item before. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 2:
                            sMessage =
                                "I never thought I would see one of these. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 3:
                            sMessage =
                                "I have never seen one of these. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 4:
                            sMessage =
                                "What a rare item. Here is " + gBonus.ToString() + " gold for you.";
                            break;
                        case 5:
                            sMessage =
                                "This is quite rare. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 6:
                            sMessage =
                                "This will go nicely in my collection. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 7:
                            sMessage =
                                "I have only heard tales about such items. Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 8:
                            sMessage =
                                "How did you come across this? Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                        case 9:
                            sMessage =
                                "Where did you find this? Here is "
                                + gBonus.ToString()
                                + " gold for you.";
                            break;
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }
                else if (dropped is Cargo)
                {
                    Server.Items.Cargo.GiveCargo((Cargo)dropped, this, from);
                }
                else if (dropped is Museums && this is VarietyDealer)
                {
                    Server.Items.Museums.GiveAntique((Museums)dropped, this, from);
                }
                else if (
                    Server.Multis.BaseBoat.isRolledCarpet(dropped)
                    && (this is Tailor || this is TailorGuildmaster)
                )
                {
                    Item carpet = null;

                    if (dropped is MagicDockedCarpetA || dropped is MagicCarpetADeed)
                    {
                        carpet = new MagicCarpetBDeed();
                    }
                    else if (dropped is MagicDockedCarpetB || dropped is MagicCarpetBDeed)
                    {
                        carpet = new MagicCarpetCDeed();
                    }
                    else if (dropped is MagicDockedCarpetC || dropped is MagicCarpetCDeed)
                    {
                        carpet = new MagicCarpetDDeed();
                    }
                    else if (dropped is MagicDockedCarpetD || dropped is MagicCarpetDDeed)
                    {
                        carpet = new MagicCarpetEDeed();
                    }
                    else if (dropped is MagicDockedCarpetE || dropped is MagicCarpetEDeed)
                    {
                        carpet = new MagicCarpetFDeed();
                    }
                    else if (dropped is MagicDockedCarpetF || dropped is MagicCarpetFDeed)
                    {
                        carpet = new MagicCarpetGDeed();
                    }
                    else if (dropped is MagicDockedCarpetG || dropped is MagicCarpetGDeed)
                    {
                        carpet = new MagicCarpetHDeed();
                    }
                    else if (dropped is MagicDockedCarpetH || dropped is MagicCarpetHDeed)
                    {
                        carpet = new MagicCarpetIDeed();
                    }
                    else if (dropped is MagicDockedCarpetI || dropped is MagicCarpetIDeed)
                    {
                        carpet = new MagicCarpetADeed();
                    }

                    dropped.Delete();
                    carpet.Hue = dropped.Hue;
                    from.AddToBackpack(carpet);
                    SayTo(from, "I altered your magic carpet.");
                    Effects.PlaySound(from.Location, from.Map, 0x248);
                }
                else if (
                    dropped is Gold
                    && dropped.Amount == 1000
                    && (this is Mapmaker || this is CartographersGuildmaster)
                )
                {
                    if (
                        from.Map == Map.Sosaria
                        && from.X > 5124
                        && from.Y > 3041
                        && from.X < 6147
                        && from.Y < 4092
                    )
                        from.AddToBackpack(new WorldMapAmbrosia());
                    else if (
                        from.Map == Map.Sosaria
                        && from.X > 859
                        && from.Y > 3181
                        && from.X < 2133
                        && from.Y < 4092
                    )
                        from.AddToBackpack(new WorldMapUmber());
                    else if (from.Map == Map.SerpentIsland && from.X < 1870)
                        from.AddToBackpack(new WorldMapSerpent());
                    else if (from.Map == Map.IslesDread)
                        from.AddToBackpack(new WorldMapIslesOfDread());
                    else if (
                        from.Map == Map.SavagedEmpire
                        && from.X > 132
                        && from.Y > 4
                        && from.X < 1165
                        && from.Y < 1798
                    )
                        from.AddToBackpack(new WorldMapSavage());
                    else if (
                        from.Map == Map.Sosaria
                        && from.X < 6125
                        && from.Y < 824
                        && from.X < 7175
                        && from.Y < 2746
                    )
                        from.AddToBackpack(new WorldMapBottle());
                    else if (from.Map == Map.Lodor && from.X < 5420 && from.Y < 4096)
                        from.AddToBackpack(new WorldMapLodor());
                    else
                        from.AddToBackpack(new WorldMapSosaria());

                    string sMessage = "Thank you. Here is your world map.";
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }
                else if (
                    dropped is DugUpCoal
                    && this is Blacksmith
                    && Server.Misc.Worlds.GetMyWorld(from.Map, from.Location, from.X, from.Y)
                        == "the Savaged Empire"
                )
                {
                    string sMessage = "";

                    if (!(Server.Items.DugUpCoal.CheckForDugUpCoal(from, dropped.Amount, false)))
                    {
                        sMessage = "You don't have enough iron ore for me to make steel from this.";
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                    }
                    else
                    {
                        sMessage = "Let's turn this into bars of steel you can use.";
                        Server.Items.DugUpCoal.CheckForDugUpCoal(from, dropped.Amount, true);
                        PlayerOutputBags.AddToPack(from, OutputKind.Craft, new SteelIngot(dropped.Amount));
                        dropped.Delete();
                        from.PlaySound(0x208);
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                        return true;
                    }

                    return false;
                }
                else if (
                    dropped is DugUpZinc
                    && this is Blacksmith
                    && Server.Misc.Worlds.GetMyWorld(from.Map, from.Location, from.X, from.Y)
                        == "the Island of Umber Veil"
                )
                {
                    string sMessage = "";

                    if (!(Server.Items.DugUpZinc.CheckForDugUpZinc(from, dropped.Amount, false)))
                    {
                        sMessage =
                            "You don't have enough copper ore for me to make brass from this.";
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                    }
                    else
                    {
                        sMessage = "Let's turn this into bars of brass you can use.";
                        Server.Items.DugUpZinc.CheckForDugUpZinc(from, dropped.Amount, true);
                        PlayerOutputBags.AddToPack(from, OutputKind.Craft, new BrassIngot(dropped.Amount));
                        dropped.Delete();
                        from.PlaySound(0x208);
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                        return true;
                    }

                    return false;
                }
                else if (
                    (dropped is DDCopper || dropped is DDSilver)
                    && (this is Minter || this is Banker)
                )
                {
                    int nRate = 5;
                    string sCoin = "silver";
                    if (dropped is DDCopper)
                    {
                        nRate = 10;
                        sCoin = "copper";
                    }

                    int nCoins = dropped.Amount;
                    int nGold = (int)Math.Floor((decimal)(dropped.Amount / nRate));
                    int nChange = dropped.Amount - (nGold * nRate);

                    string sMessage =
                        "Sorry, you do not have enough here to exchange for even a single gold coin.";

                    if ((nGold > 0) && (nChange > 0))
                    {
                        sMessage =
                            "Here is "
                            + nGold.ToString()
                            + " gold for you, and "
                            + nChange.ToString()
                            + " "
                            + sCoin
                            + " back in change.";
                        from.AddToBackpack(new Gold(nGold));
                    }
                    else if (nGold > 0)
                    {
                        sMessage = "Here is " + nGold.ToString() + " gold for you.";
                        from.AddToBackpack(new Gold(nGold));
                    }

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    if ((nChange > 0) && (dropped is DDCopper))
                    {
                        from.AddToBackpack(new DDCopper(nChange));
                    }
                    else if ((nChange > 0) && (dropped is DDSilver))
                    {
                        from.AddToBackpack(new DDSilver(nChange));
                    }

                    dropped.Delete();
                    return true;
                }
                else if ((dropped is DDXormite) && (this is Minter || this is Banker))
                {
                    int nGold = dropped.Amount * 3;

                    string sMessage = "Here is " + nGold.ToString() + " gold for you.";
                    from.AddToBackpack(new Gold(nGold));

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    dropped.Delete();
                    return true;
                }
                else if ((dropped is Crystals) && (this is Minter || this is Banker))
                {
                    int nGold = dropped.Amount * 5;

                    string sMessage = "Here is " + nGold.ToString() + " gold for you.";
                    PayForSale(from, dropped.Amount, nGold);

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    dropped.Delete();
                    return true;
                }
                else if ((dropped is DDJewels) && (this is Minter || this is Banker))
                {
                    int nGold = dropped.Amount * 2;

                    string sMessage = "Here is " + nGold.ToString() + " gold for you.";
                    PayForSale(from, dropped.Amount, nGold);

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    dropped.Delete();
                    return true;
                }
                else if ((dropped is DDGemstones) && (this is Minter || this is Banker))
                {
                    int nGold = dropped.Amount * 2;

                    string sMessage = "Here is " + nGold.ToString() + " gold for you.";
                    PayForSale(from, dropped.Amount, nGold);

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    dropped.Delete();
                    return true;
                }
                else if ((dropped is DDGoldNuggets) && (this is Minter || this is Banker))
                {
                    int nGold = dropped.Amount;

                    string sMessage = "Here is " + nGold.ToString() + " gold for you.";
                    PayForSale(from, dropped.Amount, nGold);

                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    dropped.Delete();
                    return true;
                }
                else if (
                    this is ThiefGuildmaster
                    && pm.NpcGuild == NpcGuild.ThievesGuild
                    && ( // TOMB RAIDING
                        dropped is RockArtifact
                        || dropped is SkullCandleArtifact
                        || dropped is BottleArtifact
                        || dropped is DamagedBooksArtifact
                        || dropped is StretchedHideArtifact
                        || dropped is BrazierArtifact
                        || dropped is LampPostArtifact
                        || dropped is BooksNorthArtifact
                        || dropped is BooksWestArtifact
                        || dropped is BooksFaceDownArtifact
                        || dropped is StuddedLeggingsArtifact
                        || dropped is EggCaseArtifact
                        || dropped is SkinnedGoatArtifact
                        || dropped is GruesomeStandardArtifact
                        || dropped is BloodyWaterArtifact
                        || dropped is TarotCardsArtifact
                        || dropped is BackpackArtifact
                        || dropped is StuddedTunicArtifact
                        || dropped is CocoonArtifact
                        || dropped is SkinnedDeerArtifact
                        || dropped is SaddleArtifact
                        || dropped is LeatherTunicArtifact
                        || dropped is RuinedPaintingArtifact
                    )
                )
                {
                    int TombRaid = 8000;

                    if (
                        dropped is RockArtifact
                        || dropped is SkullCandleArtifact
                        || dropped is BottleArtifact
                        || dropped is DamagedBooksArtifact
                    )
                    {
                        TombRaid = 5000;
                    }
                    else if (dropped is StretchedHideArtifact || dropped is BrazierArtifact)
                    {
                        TombRaid = 6000;
                    }
                    else if (
                        dropped is LampPostArtifact
                        || dropped is BooksNorthArtifact
                        || dropped is BooksWestArtifact
                        || dropped is BooksFaceDownArtifact
                    )
                    {
                        TombRaid = 7000;
                    }
                    else if (dropped is StuddedTunicArtifact || dropped is CocoonArtifact)
                    {
                        TombRaid = 9000;
                    }
                    else if (dropped is SkinnedDeerArtifact)
                    {
                        TombRaid = 10000;
                    }
                    else if (dropped is SaddleArtifact || dropped is LeatherTunicArtifact)
                    {
                        TombRaid = 11000;
                    }
                    else if (dropped is RuinedPaintingArtifact)
                    {
                        TombRaid = 12000;
                    }

                    PayForSale(from, dropped.Amount, TombRaid);
                    string sMessage = "";
                    switch (Utility.RandomMinMax(0, 9))
                    {
                        case 0:
                            sMessage =
                                "Hmmmm...someone has been busy. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 1:
                            sMessage =
                                "I'll take that. Here is " + TombRaid.ToString() + " gold for you.";
                            break;
                        case 2:
                            sMessage =
                                "I assume the traps were well avoided? Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 3:
                            sMessage =
                                "You are better than some of the thieves I have met. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 4:
                            sMessage =
                                "This is a good one you stole here. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 5:
                            sMessage =
                                "Keep this up and we will both be rich. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 6:
                            sMessage =
                                "How did you manage to steal this one? Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 7:
                            sMessage =
                                "You seem to be avoiding the dangers out there. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 8:
                            sMessage =
                                "I haven't seen one like this before. Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                        case 9:
                            sMessage =
                                "Why earn when you can take? Here is "
                                + TombRaid.ToString()
                                + " gold for you.";
                            break;
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        sMessage,
                        from.NetState
                    );

                    Titles.AwardFame(from, TombRaid, true);
                    Titles.AwardKarma(from, -TombRaid, true);

                    dropped.Delete();
                    return true;
                }
                else if (dropped is Item && !(dropped is Gold) && this is Thief)
                {
                    int GuildMember = 0;

                    int iAmThief = (int)from.Skills[SkillName.Stealing].Value;

                    if (iAmThief < 10)
                    {
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            "I only deal with fellow thieves.",
                            from.NetState
                        );
                    }
                    else if (dropped is StealBox || dropped is StealMetalBox || dropped is StealBag)
                    {
                        int gBonus = (int)
                            Math.Round(((from.Skills[SkillName.Mercantile].Value * 500) / 100), 0);
                        if (this.NpcGuild != NpcGuild.None && this.NpcGuild == pm.NpcGuild)
                        {
                            gBonus = gBonus + (int)Math.Round(((100.00 * 500) / 100), 0);
                            GuildMember = 1;
                        } // FOR GUILD MEMBERS
                        if (BeggingPose(from) > 0 && GuildMember == 0) // LET US SEE IF THEY ARE BEGGING
                        {
                            Titles.AwardKarma(from, -BeggingKarma(from), true);
                            from.Say(BeggingWords());
                            gBonus = (int)
                                Math.Round(((from.Skills[SkillName.Begging].Value * 500) / 100), 0);
                        }
                        gBonus = gBonus + 500;
                        PayForSale(from, dropped.Amount, gBonus);
                        string sMessage = "";
                        switch (Utility.RandomMinMax(0, 9))
                        {
                            case 0:
                                sMessage =
                                    "Hmmmm...someone has been busy. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 1:
                                sMessage =
                                    "I'll take that. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 2:
                                sMessage =
                                    "I assume the traps were well avoided? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 3:
                                sMessage =
                                    "You are better than some of the thieves I have met. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 4:
                                sMessage =
                                    "This is a good one you stole here. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 5:
                                sMessage =
                                    "Keep this up and we will both be rich. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 6:
                                sMessage =
                                    "How did you manage to steal this one? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 7:
                                sMessage =
                                    "You seem to be avoiding the dangers out there. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 8:
                                sMessage =
                                    "I have seen one like this before. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 9:
                                sMessage =
                                    "Why earn when you can take? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                        }
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                        dropped.Delete();
                        return true;
                    }
                    else if (dropped is StolenChest)
                    {
                        StolenChest sRipoff = (StolenChest)dropped;
                        int vRipoff = sRipoff.ContainerValue;
                        int gBonus = (int)
                            Math.Round(
                                ((from.Skills[SkillName.Mercantile].Value * vRipoff) / 100),
                                0
                            );
                        if (this.NpcGuild != NpcGuild.None && this.NpcGuild == pm.NpcGuild)
                        {
                            gBonus = gBonus + (int)Math.Round(((100.00 * vRipoff) / 100), 0);
                            GuildMember = 1;
                        } // FOR GUILD MEMBERS

                        if (BeggingPose(from) > 0 && GuildMember == 0) // LET US SEE IF THEY ARE BEGGING
                        {
                            Titles.AwardKarma(from, -BeggingKarma(from), true);
                            from.Say(BeggingWords());
                            gBonus = (int)
                                Math.Round(
                                    ((from.Skills[SkillName.Begging].Value * vRipoff) / 100),
                                    0
                                );
                        }
                        gBonus = gBonus + vRipoff;
                        PayForSale(from, dropped.Amount, gBonus);
                        string sMessage = "";
                        switch (Utility.RandomMinMax(0, 9))
                        {
                            case 0:
                                sMessage =
                                    "Hmmmm...someone has been busy. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 1:
                                sMessage =
                                    "I'll take that. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 2:
                                sMessage =
                                    "I assume the traps were well avoided? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 3:
                                sMessage =
                                    "You are better than some of the thieves I have met. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 4:
                                sMessage =
                                    "This is a good one you stole here. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 5:
                                sMessage =
                                    "Keep this up and we will both be rich. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 6:
                                sMessage =
                                    "How did you manage to steal this one? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 7:
                                sMessage =
                                    "You seem to be avoiding the dangers out there. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 8:
                                sMessage =
                                    "I have seen one like this before. Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                            case 9:
                                sMessage =
                                    "Why earn when you can take? Here is "
                                    + gBonus.ToString()
                                    + " gold for you.";
                                break;
                        }
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                        dropped.Delete();
                        return true;
                    }
                }
                else if (
                    (
                        dropped is HenchmanFighterItem
                        || dropped is HenchmanArcherItem
                        || dropped is HenchmanWizardItem
                    ) && (this is InnKeeper || this is TavernKeeper || this is Barkeeper)
                )
                {
                    int fairTrade = 1;
                    string sMessage = "";
                    switch (Utility.RandomMinMax(0, 7))
                    {
                        case 0:
                            sMessage = "So, this follower is not working out for you?";
                            break;
                        case 1:
                            sMessage = "Looking for a replacement henchman eh?";
                            break;
                        case 2:
                            sMessage = "Well...this one is looking for fame and fortune.";
                            break;
                        case 3:
                            sMessage = "Maybe this one will be a better fit in your group.";
                            break;
                        case 4:
                            sMessage = "Not all relationships work out.";
                            break;
                        case 5:
                            sMessage = "At you least you parted ways amiably.";
                            break;
                        case 6:
                            sMessage = "This one has been hanging out around here.";
                            break;
                        case 7:
                            sMessage = "This one also seeks great treasure.";
                            break;
                    }
                    if (dropped is HenchmanFighterItem)
                    {
                        HenchmanFighterItem myFollower = (HenchmanFighterItem)dropped;
                        if (myFollower.HenchDead > 0)
                        {
                            fairTrade = 0;
                        }
                        else
                        {
                            HenchmanFighterItem newFollower = new HenchmanFighterItem();
                            newFollower.HenchTimer = myFollower.HenchTimer;
                            newFollower.HenchBandages = myFollower.HenchBandages;
                            from.AddToBackpack(newFollower);
                        }
                    }
                    else if (dropped is HenchmanWizardItem)
                    {
                        HenchmanWizardItem myFollower = (HenchmanWizardItem)dropped;
                        if (myFollower.HenchDead > 0)
                        {
                            fairTrade = 0;
                        }
                        else
                        {
                            HenchmanWizardItem newFollower = new HenchmanWizardItem();
                            newFollower.HenchTimer = myFollower.HenchTimer;
                            newFollower.HenchBandages = myFollower.HenchBandages;
                            from.AddToBackpack(newFollower);
                        }
                    }
                    else if (dropped is HenchmanArcherItem)
                    {
                        HenchmanArcherItem myFollower = (HenchmanArcherItem)dropped;
                        if (myFollower.HenchDead > 0)
                        {
                            fairTrade = 0;
                        }
                        else
                        {
                            HenchmanArcherItem newFollower = new HenchmanArcherItem();
                            newFollower.HenchTimer = myFollower.HenchTimer;
                            newFollower.HenchBandages = myFollower.HenchBandages;
                            from.AddToBackpack(newFollower);
                        }
                    }
                    if (fairTrade == 1)
                    {
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            sMessage,
                            from.NetState
                        );
                        dropped.Delete();
                        return true;
                    }
                    else
                    {
                        this.PrivateOverheadMessage(
                            MessageType.Regular,
                            1153,
                            false,
                            "This is not a graveyard! Bury them somewhere else!",
                            from.NetState
                        );
                    }
                }
                else if (
                    dropped is BookBox
                    && (
                        this is Mage
                        || this is KeeperOfChivalry
                        || this is Witches
                        || this is Necromancer
                        || this is MageGuildmaster
                        || this is HolyMage
                        || this is NecroMage
                    )
                )
                {
                    Container pack = (Container)dropped;
                    List<Item> items = new List<Item>();
                    foreach (Item item in pack.Items)
                    {
                        items.Add(item);
                    }
                    foreach (Item item in items)
                    {
                        from.AddToBackpack(item);
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        "The curse has been lifted from the books.",
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }
                else if (
                    dropped is CurseItem
                    && (
                        this is Mage
                        || this is KeeperOfChivalry
                        || this is Witches
                        || this is Necromancer
                        || this is MageGuildmaster
                        || this is HolyMage
                        || this is NecroMage
                    )
                )
                {
                    Container pack = (Container)dropped;
                    List<Item> items = new List<Item>();
                    foreach (Item item in pack.Items)
                    {
                        items.Add(item);
                    }
                    foreach (Item item in items)
                    {
                        from.AddToBackpack(item);
                    }
                    string curseName = dropped.Name;
                    if (curseName == "")
                    {
                        curseName = "item";
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        "The curse has been lifted from the " + curseName + ".",
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }
                else if (
                    (dropped is SewageItem || dropped is SlimeItem)
                    && (
                        this is InnKeeper
                        || this is TavernKeeper
                        || this is Barkeeper
                        || this is Waiter
                    )
                )
                {
                    Container pack = (Container)dropped;
                    List<Item> items = new List<Item>();
                    foreach (Item item in pack.Items)
                    {
                        items.Add(item);
                    }
                    foreach (Item item in items)
                    {
                        from.AddToBackpack(item);
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        "The item has been cleaned.",
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }
                else if (dropped is WeededItem && (this is Alchemist || this is Herbalist))
                {
                    Container pack = (Container)dropped;
                    List<Item> items = new List<Item>();
                    foreach (Item item in pack.Items)
                    {
                        items.Add(item);
                    }
                    foreach (Item item in items)
                    {
                        from.AddToBackpack(item);
                    }
                    this.PrivateOverheadMessage(
                        MessageType.Regular,
                        1153,
                        false,
                        "The weeds have been removed.",
                        from.NetState
                    );
                    dropped.Delete();
                    return true;
                }

                //////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

                /* TODO: Thou art giving me? and fame/karma for gold gifts */

                if (dropped is SmallBOD || dropped is LargeBOD)
                {
                    if (Core.ML)
                    {
                        if (((PlayerMobile)from).NextBODTurnInTime > DateTime.Now)
                        {
                            SayTo(from, 1079976); //
                            return false;
                        }
                    }

                    if (!IsValidBulkOrder(dropped) || !SupportsBulkOrders(from))
                    {
                        SayTo(from, 1045130); // That order is for some other shopkeeper.
                        return false;
                    }
                    else if (
                        (dropped is SmallBOD && !((SmallBOD)dropped).Complete)
                        || (dropped is LargeBOD && !((LargeBOD)dropped).Complete)
                    )
                    {
                        SayTo(from, 1045131); // You have not completed the order yet.
                        return false;
                    }

                    Item reward;
                    int gold,
                        fame;

                    if (dropped is SmallBOD)
                        ((SmallBOD)dropped).GetRewards(out reward, out gold, out fame);
                    else
                        ((LargeBOD)dropped).GetRewards(out reward, out gold, out fame);

                    from.SendSound(0x3D);

                    SayTo(from, 1045132); // Thank you so much!  Here is a reward for your effort.

                    if (reward != null)
                        from.AddToBackpack(reward);

                    if (gold > 1000)
                        from.AddToBackpack(new BankCheck(gold));
                    else if (gold > 0)
                        from.AddToBackpack(new Gold(gold));

                    Titles.AwardFame(from, fame, true);

                    OnSuccessfulBulkOrderReceive(from);

                    if (Core.ML)
                    {
                        ((PlayerMobile)from).NextBODTurnInTime =
                            DateTime.Now + TimeSpan.FromSeconds(10.0);
                    }

                    dropped.Delete();
                    return true;
                }
            }

            if (VendorBagSale.TryDrop(from, this, dropped as Container))
                return false;

            return base.OnDragDrop(from, dropped);
        }

        private GenericBuyInfo LookupDisplayObject(object obj)
        {
            IBuyItemInfo[] buyInfo = this.GetBuyInfo();

            for (int i = 0; i < buyInfo.Length; ++i)
            {
                GenericBuyInfo gbi = (GenericBuyInfo)buyInfo[i];

                if (gbi.GetDisplayEntity() == obj)
                    return gbi;
            }

            return null;
        }

        private bool ProcessSinglePurchase(
            BuyItemResponse buy,
            IBuyItemInfo bii,
            List<BuyItemResponse> validBuy,
            ref int controlSlots,
            ref bool fullPurchase,
            ref int totalCost
        )
        {
            int amount = buy.Amount;

            if (amount > bii.Amount)
                amount = bii.Amount;

            if (amount <= 0)
                return true;

            int cost = totalCost;
            if (!ShopOrder.AddCost(bii.Price, amount, ref cost))
                return false;

            long slots = (long)bii.ControlSlots * amount;

            if (slots < 0)
                return false;

            if (controlSlots >= slots)
            {
                controlSlots -= (int)slots;
            }
            else
            {
                fullPurchase = false;
                return true;
            }

            totalCost = cost;
            validBuy.Add(buy);
            return true;
        }

        private void DeliverAnimals(int amount, GenericBuyInfo stock, Mobile buyer)
        {
            if (amount < 1)
                return;

            stock.Amount -= amount;
            for (int i = 0; i < amount; ++i)
            {
                Mobile m = stock.GetEntity() as Mobile;
                if (m == null)
                    continue;
                m.Direction = (Direction)Utility.Random(8);
                m.MoveToWorld(buyer.Location, buyer.Map);
                if (i == 0)
                    m.PlaySound(m.GetIdleSound());

                if (m is BaseCreature)
                {
                    ((BaseCreature)m).SetControlMaster(buyer);
                    ((BaseCreature)m).Tamable = true;
                    ((BaseCreature)m).MinTameSkill = 29.1;
                }
            }
        }

        public virtual bool OnBuyItems(Mobile buyer, List<BuyItemResponse> list)
        {
            if (!AtCounter(buyer) || list == null)
                return false;

            // Quote each stock entry once, before either payment or delivery changes it.
            Dictionary<Serial, bool> seen = new Dictionary<Serial, bool>();
            foreach (BuyItemResponse buy in list)
            {
                if (buy == null || buy.Amount < 0 || seen.ContainsKey(buy.Serial))
                    return false;

                seen.Add(buy.Serial, true);
            }

            if (!IsActiveSeller)
                return false;

            if (!buyer.CheckAlive())
                return false;

            if (!CheckVendorAccess(buyer))
            {
                //Say( 501522 ); // I shall not treat with scum like thee!
                this.Say("I have no business with you.");
                return false;
            }

            UpdateBuyInfo();

            IBuyItemInfo[] buyInfo = this.GetBuyInfo();
            IShopSellInfo[] info = GetSellInfo();
            int totalCost = 0;
            List<BuyItemResponse> validBuy = new List<BuyItemResponse>(list.Count);
            Container cont;
            bool fromBank;
            bool fullPurchase = true;
            int controlSlots = buyer.FollowersMax - buyer.Followers;
            bool tryGettingArty = false;

            foreach (BuyItemResponse buy in list)
            {
                Serial ser = buy.Serial;
                int amount = buy.Amount;

                if (ser.IsItem)
                {
                    Item item = World.FindItem(ser);

                    if (Server.Misc.Arty.isArtifact(item))
                    {
                        item = null;
                        tryGettingArty = true;
                    }

                    if (item == null)
                        continue;

                    GenericBuyInfo gbi = LookupDisplayObject(item);

                    if (gbi != null)
                    {
                        if (!ProcessSinglePurchase(
                            buy,
                            gbi,
                            validBuy,
                            ref controlSlots,
                            ref fullPurchase,
                            ref totalCost
                        ))
                            return false;
                    }
                    else if (item != this.BuyPack && item.IsChildOf(this.BuyPack))
                    {
                        if (amount > item.Amount)
                            amount = item.Amount;

                        if (amount <= 0)
                            continue;

                        foreach (IShopSellInfo ssi in info)
                        {
                            if (ssi.IsSellable(item))
                            {
                                if (ssi.IsResellable(item))
                                {
                                    if (!ShopOrder.AddCost(ssi.GetBuyPriceFor(item), amount, ref totalCost))
                                        return false;
                                    validBuy.Add(buy);
                                    break;
                                }
                            }
                        }
                    }
                }
                else if (ser.IsMobile)
                {
                    Mobile mob = World.FindMobile(ser);

                    if (mob == null)
                        continue;

                    GenericBuyInfo gbi = LookupDisplayObject(mob);

                    if (gbi != null)
                        if (!ProcessSinglePurchase(
                            buy,
                            gbi,
                            validBuy,
                            ref controlSlots,
                            ref fullPurchase,
                            ref totalCost
                        ))
                            return false;
                }
            } //foreach

            if (tryGettingArty)
            {
                SayTo(buyer, true, "No! Those are research items and not actual artifacts!");
                this.PlaySound(this.Female ? 802 : 1074);
            }
            else if (fullPurchase && validBuy.Count == 0)
                SayTo(buyer, 500190); // Thou hast bought nothing!
            else if (validBuy.Count == 0)
                SayTo(buyer, 500187); // Your order cannot be fulfilled, please try again.

            if (validBuy.Count == 0 || tryGettingArty)
                return false;

            using (ShopOrder order = new ShopOrder(this, buyer, false))
            {
                foreach (BuyItemResponse buy in validBuy)
                {
                    if (!buy.Serial.IsItem)
                        continue;
                    Item item = World.FindItem(buy.Serial);
                    if (item == null || item.Deleted)
                        return false;
                    GenericBuyInfo stock = LookupDisplayObject(item);
                    if (stock != null && !order.Add(stock, Math.Min(buy.Amount, stock.Amount)))
                        return false;
                }

                if (!order.Prepare(totalCost) || !order.Complete())
                    return false;
                fromBank = order.FromBank;
            }
            buyer.PlaySound(0x32);

            cont = buyer.Backpack;
            if (cont == null)
                cont = buyer.BankBox;

            foreach (BuyItemResponse buy in validBuy)
            {
                Serial ser = buy.Serial;
                int amount = buy.Amount;

                if (amount < 1)
                    continue;

                if (ser.IsItem)
                {
                    Item item = World.FindItem(ser);

                    if (item == null)
                        continue;

                    GenericBuyInfo gbi = LookupDisplayObject(item);

                    if (gbi == null)
                    {
                        if (amount > item.Amount)
                            amount = item.Amount;

                        foreach (IShopSellInfo ssi in info)
                        {
                            if (ssi.IsSellable(item))
                            {
                                if (ssi.IsResellable(item))
                                {
                                    Item buyItem;
                                    if (amount >= item.Amount)
                                    {
                                        buyItem = item;
                                    }
                                    else
                                    {
                                        buyItem = Mobile.LiftItemDupe(item, item.Amount - amount);

                                        if (buyItem == null)
                                            buyItem = item;
                                    }

                                    if (buyItem is Spear)
                                    {
                                        buyItem.ItemID = 0xF62;
                                    }
                                    else if (buyItem is Club)
                                    {
                                        buyItem.ItemID = 0x13B4;
                                    }
                                    else if (buyItem is Cleaver)
                                    {
                                        buyItem.ItemID = 0xEC3;
                                    }

                                    if (cont == null || !cont.TryDropItem(buyer, buyItem, false))
                                        buyItem.MoveToWorld(buyer.Location, buyer.Map);

                                    break;
                                }
                            }
                        }
                    }
                }
                else if (ser.IsMobile)
                {
                    Mobile mob = World.FindMobile(ser);

                    if (mob == null)
                        continue;

                    GenericBuyInfo gbi = LookupDisplayObject(mob);

                    if (gbi != null)
                        DeliverAnimals(Math.Min(amount, gbi.Amount), gbi, buyer);
                }
            } //foreach

            if (fullPurchase)
            {
                if (buyer.AccessLevel >= AccessLevel.GameMaster)
                    SayTo(
                        buyer,
                        true,
                        "I would not presume to charge thee anything.  Here are the goods you requested."
                    );
                else if (fromBank)
                    SayTo(
                        buyer,
                        true,
                        "The total of thy purchase is {0} gold, which has been withdrawn from your bank account.  My thanks for the patronage.",
                        totalCost
                    );
                else
                    SayTo(
                        buyer,
                        true,
                        "The total of thy purchase is {0} gold.  My thanks for the patronage.",
                        totalCost
                    );
            }
            else
            {
                if (buyer.AccessLevel >= AccessLevel.GameMaster)
                    SayTo(
                        buyer,
                        true,
                        "I would not presume to charge thee anything.  Unfortunately, I could not sell you all the goods you requested."
                    );
                else if (fromBank)
                    SayTo(
                        buyer,
                        true,
                        "The total of thy purchase is {0} gold, which has been withdrawn from your bank account.  My thanks for the patronage.  Unfortunately, I could not sell you all the goods you requested.",
                        totalCost
                    );
                else
                    SayTo(
                        buyer,
                        true,
                        "The total of thy purchase is {0} gold.  My thanks for the patronage.  Unfortunately, I could not sell you all the goods you requested.",
                        totalCost
                    );
            }

            return true;
        }

        public virtual bool CheckVendorAccess(Mobile from)
        {
            PlayerMobile pm = (PlayerMobile)from;

            if (from.Blessed)
                return false;

            if (IntelligentAction.GetMyEnemies(from, this, false))
                return false;

            if (this is BaseGuildmaster && this.NpcGuild != pm.NpcGuild) // ONLY GUILD MEMBERS CAN BUY FROM GUILD MASTERS
                return false;

            return true;
        }

        internal static void PayForSale(Mobile seller, long quantity, long payout)
        {
            long remaining = payout;
            while (remaining > 0)
            {
                int stack = (int)Math.Min(remaining, 60000);
                seller.AddToBackpack(new Gold(stack));
                remaining -= stack;
            }

            SendSaleReceipt(seller, quantity, payout);
        }

        internal static void SendSaleReceipt(Mobile seller, long quantity, long payout)
        {
            seller.SendMessage("You sold {0:N0} {1} for {2:N0} gold.", quantity, quantity == 1 ? "item" : "items", payout);
        }

        private static bool SelectedCommon(SellItemResponse line)
        {
            return line != null && line.Item != null && CommonStock.Retail(line.Item.GetType()) > 0;
        }

        private static bool ReleasesSlot(Item item, Container pack)
        {
            // A carried housing crate reports zero contents and absorbs their removal.
            // Only count a slot when every ancestor passes its item count to the pack.
            if (item.IsVirtualItem)
                return false;
            for (Container bag = item.Parent as Container; bag != pack; bag = bag.Parent as Container)
            {
                if (bag == null || bag.IsVirtualItem || bag.TotalItems <= 0)
                    return false;
            }
            return true;
        }

        private static bool PaymentFits(Mobile seller, long gold, int freed, int lighter)
        {
            if (seller.Backpack == null || gold <= 0 || gold > Int32.MaxValue)
                return false;

            // CheckHold runs before stacking. Allow for every pile PayForSale creates,
            // including the final one, and only space actually released by this sale.
            int prior = (int)((gold - 1) / 60000);
            Gold coins = new Gold((int)gold - prior * 60000);
            try
            {
                int weight = prior * (int)Math.Ceiling(coins.Weight * 60000);
                return seller.Backpack.CheckHold(seller, coins, false, true, prior - freed, weight - lighter);
            }
            finally
            {
                coins.Delete();
            }
        }

        public virtual bool OnSellItems(Mobile seller, List<SellItemResponse> list)
        {
            if (!AtCounter(seller) || !IsActiveBuyer || list == null)
                return false;

            if (!seller.CheckAlive())
                return false;

            if (!CheckVendorAccess(seller))
            {
                //Say( 501522 ); // I shall not treat with scum like thee!
                this.Say("I have no business with you.");
                return false;
            }

            seller.PlaySound(0x32);

            IShopSellInfo[] info = GetSaleOffers();
            IBuyItemInfo[] buyInfo = this.GetBuyInfo();
            long payout = 0;
            long soldQuantity = 0;
            ShopShortages.Basket basket = null;
            Dictionary<Serial, int> selection = null;
            int released = 0, lighter = 0, rate = 0;
            long projected = 0;
            if (m_Purchases != null && list.Exists(SelectedCommon))
            {
                selection = new Dictionary<Serial, int>();
                basket = new ShopShortages.Basket();
                bool begging;
                rate = SaleBarter(seller, out begging);
                if (begging)
                    rate = 100; // The native sale can train Begging before pricing a line.
            }
            List<KeyValuePair<Item, int>> deliveries = null;
            bool refill = IsActiveSeller && Server.Custom.Confictura.Shardfolk.TownTrade.Regular(this);
            int Sold = 0;
            Container cont;

            foreach (SellItemResponse resp in list)
            {
                if (
                    resp == null || resp.Item == null || resp.Item.Deleted
                    || resp.Item.RootParent != seller
                    || resp.Amount <= 0
                    || !resp.Item.IsStandardLoot()
                    || !resp.Item.Movable
                    || (resp.Item is Container && ((Container)resp.Item).Items.Count != 0)
                )
                    continue;

                foreach (IShopSellInfo ssi in info)
                {
                    if (SaleLine(ssi, resp.Item))
                    {
                        if (selection != null)
                        {
                            Item item = resp.Item;
                            if (!refill || resp.Amount > item.Amount || selection.ContainsKey(item.Serial) ||
                                seller.Backpack == null || !item.IsChildOf(seller.Backpack) || !item.Visible ||
                                !item.IsAccessibleTo(seller) || item.Nontransferable || item.InSecureTrade ||
                                !(ssi is GenericSellInfo) || ssi.IsResellable(item))
                                break;
                            if (basket.Allocate(OrderFor(item.GetType()), item, resp.Amount) != resp.Amount)
                                break;
                            selection.Add(item.Serial, resp.Amount);
                            projected += (long)ssi.GetSellPriceFor(item, rate) * resp.Amount;
                            if (resp.Amount == item.Amount && ReleasesSlot(item, seller.Backpack))
                                ++released;
                            // Weight-reducing containers need not pass the full delta up to the pack.
                            if (item.Parent == seller.Backpack && !item.IsVirtualItem)
                                lighter += item.PileWeight - (int)Math.Ceiling(item.Weight * (item.Amount - resp.Amount));
                        }
                        Sold++;
                        break;
                    }
                }
            }

            if (selection != null && Sold != list.Count)
            {
                seller.SendMessage("Check the selected items and the merchant's current offer. Nothing sold.");
                return false;
            }
            if (Sold > MaxSell)
            {
                SayTo(seller, true, "You may only sell {0} items at a time!", MaxSell);
                return false;
            }
            else if (Sold == 0)
            {
                return true;
            }

            if (selection != null && !PaymentFits(seller, projected, released, lighter))
            {
                seller.SendMessage("Make room for the gold in your backpack. Nothing sold.");
                return false;
            }

            foreach (SellItemResponse resp in list)
            {
                if (
                    resp == null || resp.Item == null || resp.Item.Deleted
                    || resp.Item.RootParent != seller
                    || resp.Amount <= 0
                    || !resp.Item.IsStandardLoot()
                    || !resp.Item.Movable
                    || (resp.Item is Container && ((Container)resp.Item).Items.Count != 0)
                )
                    continue;

                if (BeggingPose(seller) > 0) // LET US SEE IF THEY ARE BEGGING
                {
                    Titles.AwardKarma(seller, -BeggingKarma(seller), true);
                }

                foreach (IShopSellInfo ssi in info)
                {
                    if (SaleLine(ssi, resp.Item))
                    {
                        int amount = resp.Amount;
                        if (selection != null)
                        {
                            int accepted;
                            if (!selection.TryGetValue(resp.Item.Serial, out accepted) ||
                                accepted != amount || amount > resp.Item.Amount)
                                break;
                            selection.Remove(resp.Item.Serial);
                        }

                        if (amount > resp.Item.Amount)
                            amount = resp.Item.Amount;

                        if (ssi.IsResellable(resp.Item))
                        {
                            bool found = false;

                            foreach (IBuyItemInfo bii in buyInfo)
                            {
                                if (bii.Restock(resp.Item, amount))
                                {
                                    resp.Item.Consume(amount);
                                    found = true;

                                    break;
                                }
                            }

                            if (!found)
                            {
                                cont = this.BuyPack;

                                if (amount < resp.Item.Amount)
                                {
                                    Item item = Mobile.LiftItemDupe(
                                        resp.Item,
                                        resp.Item.Amount - amount
                                    );

                                    if (item != null)
                                    {
                                        item.SetLastMoved();
                                        cont.DropItem(item);
                                    }
                                    else
                                        break;
                                }
                                else
                                {
                                    resp.Item.SetLastMoved();
                                    cont.DropItem(resp.Item);
                                }
                            }
                        }
                        else
                        {
                            int before = resp.Item.Amount;
                            bool ordinary = refill && ssi is GenericSellInfo && resp.Item.Visible &&
                                !resp.Item.Nontransferable && !(resp.Item is Gold) && !(resp.Item is BankCheck);
                            if (amount < before)
                            {
                                resp.Item.Amount -= amount;
                                if (resp.Item.Deleted || resp.Item.Amount != before - amount)
                                    break;
                            }
                            else
                            {
                                resp.Item.Delete();
                                if (!resp.Item.Deleted)
                                    break;
                            }

                            if (ordinary)
                            {
                                if (deliveries == null)
                                    deliveries = new List<KeyValuePair<Item, int>>();
                                deliveries.Add(new KeyValuePair<Item, int>(resp.Item, amount));
                            }
                        }

                        bool begging;
                        int barter = SaleBarter(seller, out begging);
                        if (begging)
                        {
                            seller.CheckSkill(SkillName.Begging, 0, 125);
                            barter = (int)seller.Skills[SkillName.Begging].Value;
                        }

                        soldQuantity += amount;
                        int price = ssi.GetSellPriceFor(resp.Item, barter);
                        payout += (long)price * amount;
                        if (basket != null && price > 0)
                            basket.Paid(OrderFor(resp.Item.GetType()), amount);
                        break;
                    }
                }
            }

            if (soldQuantity > 0)
            {
                PayForSale(seller, soldQuantity, payout);
                if (payout > 0)
                {
                    ShopShortages.Deliver(buyInfo, deliveries);
                    if (basket != null)
                        basket.Reconcile();
                }
            }

            if (payout > 0)
            {
                seller.PlaySound(0x0037); //Gold dropping sound

                if (!(seller is Server.Custom.Confictura.Shardfolk.ResidentMobile) && SupportsBulkOrders(seller))
                {
                    Item bulkOrder = CreateBulkOrder(seller, false);

                    if (bulkOrder is LargeBOD)
                        seller.SendGump(new LargeBODAcceptGump(seller, (LargeBOD)bulkOrder));
                    else if (bulkOrder is SmallBOD)
                        seller.SendGump(new SmallBODAcceptGump(seller, (SmallBOD)bulkOrder));
                }
            }

            return true;
        }

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);

            string sTitle = GetPlayerInfo.GetNPCGuild(this);
            if (sTitle != "")
            {
                list.Add(Utility.FixHtml(sTitle));
            }
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);

            bool catalog = ShopCatalog.Applies(this);
            writer.Write(catalog ? 5 : 3); // version
            ShopShortages.Write(writer, SBInfos, m_AbsentStock, m_LastRestock);
            if (catalog)
            {
                ShopCatalog.Write(writer, SBInfos);
                m_Purchases.Write(writer);
            }
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);

            int version = reader.ReadInt();
            BuildSBInfo(reader, version);

            if (IsParagon)
                IsParagon = false;

            if (Core.AOS && NameHue == 0x35)
                NameHue = -1;
        }

        public override void AddCustomContextEntries(Mobile from, List<ContextMenuEntry> list)
        {
            if (from.Alive && IsActiveVendor)
            {
                if (SupportsBulkOrders(from))
                    list.Add(new BulkOrderInfoEntry(from, this));

                if (IsActiveSeller)
                    list.Add(new VendorBuyEntry(from, this));

                if (IsActiveBuyer)
                    list.Add(new VendorSellEntry(from, this));
            }

            if (
                (
                    from.Skills[SkillName.Forensics].Value >= 50
                    && (
                        this is Undertaker
                        || this is NecroMage
                        || this is Witches
                        || this is Necromancer
                        || this is NecromancerGuildmaster
                    )
                )
                || (
                    from.Skills[SkillName.Druidism].Value >= 50
                    && (
                        this is Herbalist
                        || this is DruidTree
                        || this is Druid
                        || this is DruidGuildmaster
                    )
                )
                || (
                    from.Skills[SkillName.Alchemy].Value >= 50
                    && (this is Alchemist || this is AlchemistGuildmaster)
                )
                || (
                    from.Skills[SkillName.Blacksmith].Value >= 50
                    && (this is Blacksmith || this is BlacksmithGuildmaster)
                )
                || (
                    from.Skills[SkillName.Bowcraft].Value >= 50
                    && (this is Bowyer || this is ArcherGuildmaster)
                )
                || (
                    from.Skills[SkillName.Carpentry].Value >= 50
                    && (this is Carpenter || this is CarpenterGuildmaster)
                )
                || (
                    from.Skills[SkillName.Cartography].Value >= 50
                    && (this is Mapmaker || this is CartographersGuildmaster)
                )
                || (
                    from.Skills[SkillName.Cooking].Value >= 50
                    && (this is Cook || this is Baker || this is CulinaryGuildmaster)
                )
                || (
                    from.Skills[SkillName.Inscribe].Value >= 50
                    && (this is Scribe || this is Sage || this is LibrarianGuildmaster)
                )
                || (
                    from.Skills[SkillName.Tailoring].Value >= 50
                    && (
                        this is Weaver
                        || this is Tailor
                        || this is LeatherWorker
                        || this is TailorGuildmaster
                    )
                )
                || (
                    from.Skills[SkillName.Tinkering].Value >= 50
                    && (this is Tinker || this is TinkerGuildmaster)
                )
            )
            {
                list.Add(new SetupShoppeEntry(from, this));
            }

            base.AddCustomContextEntries(from, list);
        }

        public virtual IShopSellInfo[] GetSellInfo()
        {
            return (IShopSellInfo[])m_ArmorSellInfo.ToArray(typeof(IShopSellInfo));
        }

        internal bool SaleLine(IShopSellInfo line, Item item)
        {
            if (Server.Custom.Confictura.Shardfolk.PersonalKit.Personal(item))
                return false;
            ShopShortages.PurchaseOrder order = OrderFor(item.GetType());
            if (order != null)
                return IsActiveSeller && IsActiveBuyer && line == order.Line && order.Accepts(item);
            return line.IsSellable(item);
        }

        internal bool TakesLot(Item item, int count)
        {
            ShopShortages.PurchaseOrder order = OrderFor(item.GetType());
            return order == null || (count == item.Amount && count <= order.Available(item));
        }

        // Stack quantities share one preview. Separately priced equipment can
        // compete for the same place. Only the selected basket can spend it.
        internal void LimitSaleList(Hashtable table, Mobile from = null)
        {
            if (m_Purchases == null)
                return;

            List<SellItemState> lots = new List<SellItemState>();
            foreach (SellItemState state in table.Values)
            {
                if (OrderFor(state.Item.GetType()) != null)
                    lots.Add(state);
            }
            if (lots.Count == 0)
                return;
            lots.Sort(delegate(SellItemState a, SellItemState b)
            {
                return a.Item.Serial.Value.CompareTo(b.Item.Serial.Value);
            });

            Dictionary<int, ShopShortages.Basket> choices = new Dictionary<int, ShopShortages.Basket>();
            ShopShortages.Basket combined = new ShopShortages.Basket();
            Dictionary<Type, bool> warned = new Dictionary<Type, bool>();
            foreach (SellItemState state in lots)
            {
                Item item = state.Item;
                Type product = item.GetType();
                ShopShortages.PurchaseOrder order = OrderFor(product);
                int price = item.Stackable ? 0 : state.Price;
                ShopShortages.Basket basket;
                if (!choices.TryGetValue(price, out basket))
                    choices.Add(price, basket = new ShopShortages.Basket());
                int units = basket.Allocate(order, item, state.Amount);
                if (units == 0)
                {
                    table.Remove(item);
                    continue;
                }
                if (units < state.Amount)
                    table[item] = new SellItemState(item, state.Price, state.Name, units);
                if (from != null && combined.Allocate(order, item, units) < units && !warned.ContainsKey(product))
                {
                    warned.Add(product, true);
                    string shared = String.Format("All {0} offers share a limit of {1}.",
                        VendorBagSale.ProductName(product), order.Room);
                    if (item is IUsesRemaining && order.Remaining < order.Room)
                        shared += String.Format(" This includes at most {0} worn.", order.Remaining);
                    from.SendMessage(shared + " Choose which to sell.");
                }
            }
        }

        // Occupation surveys and recipe estimates use standing terms. A delivery
        // quote and its actual settlement must also see today's unfilled quantity.
        internal IShopSellInfo[] GetSaleOffers()
        {
            GenericSellInfo refill = IronOrder == null || IronOrder.Standing ? null : IronOrder.Line;
            if (refill == null || refill.Room == 0 || !IsActiveSeller || !IsActiveBuyer)
                return GetSellInfo();

            IShopSellInfo[] lines = new IShopSellInfo[m_ArmorSellInfo.Count + 1];
            m_ArmorSellInfo.CopyTo(lines);
            lines[lines.Length - 1] = refill;
            return lines;
        }

        public virtual IBuyItemInfo[] GetBuyInfo()
        {
            return (IBuyItemInfo[])m_ArmorBuyInfo.ToArray(typeof(IBuyItemInfo));
        }

        public override bool CanBeDamaged()
        {
            return !IsInvulnerable;
        }
    }
}

namespace Server.ContextMenus
{
    public class SetupShoppeEntry : ContextMenuEntry
    {
        private BaseVendor m_Vendor;
        private Mobile m_From;

        public SetupShoppeEntry(Mobile from, BaseVendor vendor)
            : base(6164, 3)
        {
            m_Vendor = vendor;
            m_From = from;
            Enabled = vendor.CheckVendorAccess(from);
        }

        public override void OnClick()
        {
            if (!m_From.HasGump(typeof(Server.Items.ExplainShopped)))
            {
                m_From.SendGump(new Server.Items.ExplainShopped(m_From, m_Vendor));
            }
        }
    }

    public class VendorBuyEntry : ContextMenuEntry
    {
        private BaseVendor m_Vendor;

        public VendorBuyEntry(Mobile from, BaseVendor vendor)
            : base(6103, 8)
        {
            m_Vendor = vendor;
            Enabled = vendor.CheckVendorAccess(from);
        }

        public override void OnClick()
        {
            m_Vendor.VendorBuy(this.Owner.From);
        }
    }

    public class VendorSellEntry : ContextMenuEntry
    {
        private BaseVendor m_Vendor;

        public VendorSellEntry(Mobile from, BaseVendor vendor)
            : base(6104, 8)
        {
            m_Vendor = vendor;
            Enabled = vendor.CheckVendorAccess(from);
        }

        public override void OnClick()
        {
            m_Vendor.VendorSell(this.Owner.From);
        }
    }
}

namespace Server
{
    public interface IShopSellInfo
    {
        //get display name for an item
        string GetNameFor(Item item);

        //get price for an item which the player is selling
        int GetSellPriceFor(Item item, int barter);

        //get price for an item which the player is buying
        int GetBuyPriceFor(Item item);

        //can we sell this item to this vendor?
        bool IsSellable(Item item);

        //What do we sell?
        Type[] Types { get; }

        //does the vendor resell this item?
        bool IsResellable(Item item);
    }

    public interface IBuyItemInfo
    {
        //get a new instance of an object (we just bought it)
        IEntity GetEntity();

        int ControlSlots { get; }

        int PriceScalar { get; set; }

        //display price of the item
        int Price { get; }

        //display name of the item
        string Name { get; }

        //display hue
        int Hue { get; }

        //display id
        int ItemID { get; }

        //amount in stock
        int Amount { get; set; }

        //max amount in stock
        int MaxAmount { get; }

        //Attempt to restock with item, (return true if restock sucessful)
        bool Restock(Item item, int amount);

        //called when its time for the whole shop to restock
        void OnRestock();
    }
}
