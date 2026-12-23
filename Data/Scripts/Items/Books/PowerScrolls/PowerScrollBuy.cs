using System;
using System.Collections;
using Server;
using Server.Accounting;
using Server.Gumps;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Regions;

namespace Server
{
    public class PowerGump : Gump
    {
        private Mobile m_Merchant;
        private int m_Price;

        public PowerGump(string msg, Mobile from, Mobile merchant)
            : base(50, 50)
        {
            string color = "#81aabf";
            int display = 60;
            int line = 0;

            m_Merchant = merchant;

            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;

            AddPage(0);

            int tier = Tier(merchant);
            string skill = (105 + tier * 5).ToString();
            string cat = Titles[tier].ToUpperInvariant();
            m_Price = Price(tier);

            AddImage(0, 0, 9592, Server.Misc.PlayerSettings.GetGumpHue(from));
            AddButton(962, 11, 4017, 4017, 0, GumpButtonType.Reply, 0);
            AddHtml(
                12,
                12,
                727,
                20,
                @"<BODY><BASEFONT Color=" + color + ">CASTLE OF KNOWLEDGE</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );
            AddHtml(
                12,
                46,
                976,
                20,
                @"<BODY><BASEFONT Color="
                    + color
                    + ">CHOOSE A "
                    + cat
                    + " ("
                    + skill
                    + " SKILL) SCROLL TO PURCHASE FOR "
                    + m_Price
                    + " GOLD</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );
            AddHtml(
                12,
                80,
                976,
                20,
                @"<BODY><BASEFONT Color=" + color + ">" + msg + "</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );

            while (display > 0)
            {
                display--;
                line++;

                GetLine(line);
            }
        }

        public void GetLine(int val)
        {
            string color = "#81aabf";
            string txt = "";

            if (val == 1)
            {
                txt = "Alchemy";
            }
            else if (val == 2)
            {
                txt = "Anatomy";
            }
            else if (val == 3)
            {
                txt = "Arms Lore";
            }
            else if (val == 4)
            {
                txt = "Blacksmithing";
            }
            else if (val == 5)
            {
                txt = "Bludgeoning";
            }
            else if (val == 6)
            {
                txt = "Bowcrafting";
            }
            else if (val == 7)
            {
                txt = "Bushido";
            }
            else if (val == 8)
            {
                txt = "Carpentry";
            }
            else if (val == 9)
            {
                txt = "Cartography";
            }
            else if (val == 10)
            {
                txt = "Cooking";
            }
            else if (val == 11)
            {
                txt = "Discordance";
            }
            else if (val == 12)
            {
                txt = "Druidism";
            }
            else if (val == 13)
            {
                txt = "Elementalism";
            }
            else if (val == 14)
            {
                txt = "Fencing";
            }
            else if (val == 15)
            {
                txt = "Fist Fighting";
            }
            else if (val == 16)
            {
                txt = "Focus";
            }
            else if (val == 17)
            {
                txt = "Healing";
            }
            else if (val == 18)
            {
                txt = "Herding";
            }
            else if (val == 19)
            {
                txt = "Hiding";
            }
            else if (val == 20)
            {
                txt = "Inscription";
            }
            else if (val == 21)
            {
                txt = "Knightship";
            }
            else if (val == 22)
            {
                txt = "Lockpicking";
            }
            else if (val == 23)
            {
                txt = "Lumberjacking";
            }
            else if (val == 24)
            {
                txt = "Magery";
            }
            else if (val == 25)
            {
                txt = "Magic Resistance";
            }
            else if (val == 26)
            {
                txt = "Marksmanship";
            }
            else if (val == 27)
            {
                txt = "Meditation";
            }
            else if (val == 28)
            {
                txt = "Mining";
            }
            else if (val == 29)
            {
                txt = "Musicianship";
            }
            else if (val == 30)
            {
                txt = "Necromancy";
            }
            else if (val == 31)
            {
                txt = "Ninjitsu";
            }
            else if (val == 32)
            {
                txt = "Parrying";
            }
            else if (val == 33)
            {
                txt = "Peacemaking";
            }
            else if (val == 34)
            {
                txt = "Poisoning";
            }
            else if (val == 35)
            {
                txt = "Provocation";
            }
            else if (val == 36)
            {
                txt = "Psychology";
            }
            else if (val == 37)
            {
                txt = "Remove Trap";
            }
            else if (val == 38)
            {
                txt = "Seafaring";
            }
            else if (val == 39)
            {
                txt = "Searching";
            }
            else if (val == 40)
            {
                txt = "Snooping";
            }
            else if (val == 41)
            {
                txt = "Spiritualism";
            }
            else if (val == 42)
            {
                txt = "Stealing";
            }
            else if (val == 43)
            {
                txt = "Stealth";
            }
            else if (val == 44)
            {
                txt = "Swordsmanship";
            }
            else if (val == 45)
            {
                txt = "Tactics";
            }
            else if (val == 46)
            {
                txt = "Tailoring";
            }
            else if (val == 47)
            {
                txt = "Taming";
            }
            else if (val == 48)
            {
                txt = "Tinkering";
            }
            else if (val == 49)
            {
                txt = "Tracking";
            }
            else if (val == 50)
            {
                txt = "Veterinary";
            }

            if (txt != "")
            {
                int x;
                int y;

                if (val < 18)
                {
                    x = 31;
                    y = 25 + (val * 28);
                }
                else if (val < 35)
                {
                    x = 371;
                    y = 25 + ((val - 17) * 28);
                }
                else
                {
                    x = 706;
                    y = 25 + ((val - 34) * 28);
                }

                AddButton(x, y + 77, 4011, 4011, val, GumpButtonType.Reply, 0);
                AddHtml(
                    x + 50,
                    y + 77,
                    252,
                    20,
                    @"<BODY><BASEFONT Color=" + color + ">" + txt + "</BASEFONT></BODY>",
                    (bool)false,
                    (bool)false
                );
            }
        }

        private static readonly string[] Titles = { "Wonderous", "Exalted", "Mythical", "Legendary", "Power" };

        private static int Tier(Mobile merchant)
        {
            if (merchant is ExaltedDealer)
                return 1;
            if (merchant is MythicalDealer)
                return 2;
            if (merchant is LegendaryDealer)
                return 3;
            if (merchant is PowerDealer)
                return 4;
            return 0;
        }

        private static int Price(int tier)
        {
            return 10000 << tier;
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            if (!BuyScroll(from, m_Merchant, info.ButtonID))
                return;

            string msg = "You paid " + m_Price + " gold for the " + Titles[Tier(m_Merchant)]
                + " Scroll of " + GetTxt(info.ButtonID) + "!";
            from.SendGump(new PowerGump(msg, from, m_Merchant));
        }

        internal static bool BuyScroll(Mobile from, Mobile merchant, int button)
        {
            if (!(from is PlayerMobile) || from.Deleted || merchant == null || merchant.Deleted ||
                button < 1 || button > 50 || !from.Region.IsPartOf("the Castle of Knowledge"))
                return false;

            // A resident has no client to perform the teacher's context-menu checks.
            ResidentMobile resident = from as ResidentMobile;
            if (resident != null && (ResidentRegistry.ActiveProfile(resident) == null || !resident.Alive ||
                resident.Map != merchant.Map || !resident.InRange(merchant, 3) ||
                !resident.CanSee(merchant) || !resident.InLOS(merchant)))
                return false;

            int tier = Tier(merchant);
            if (tier == 0 && !(merchant is WonderousDealer))
                return false;

            int amount = Price(tier);
            Container bank = from.FindBankNoCreate();
            if (bank == null || bank.GetAmount(typeof(Gold)) < amount)
            {
                merchant.SayTo(from, 500191);
                return false;
            }

            // AddToBackpack can put a purchase on the floor. Require the exact
            // nonstackable scroll in the buyer's pack before consuming any gold.
            Container pack = from.Backpack;
            Item scroll = CreateScroll(button + tier * 50);
            if (scroll == null)
                return false;

            bool paid = false;
            try
            {
                if (pack == null || scroll.Stackable || !pack.TryDropItem(from, scroll, false) ||
                    scroll.Deleted || scroll.Parent != pack || pack != from.Backpack)
                {
                    if (resident == null)
                        from.SendMessage("Make room in your backpack for the scroll. You have not been charged.");
                    return false;
                }

                if (bank != from.FindBankNoCreate() || !bank.ConsumeTotal(typeof(Gold), amount))
                {
                    merchant.SayTo(from, 500191);
                    return false;
                }
                paid = true;
            }
            finally
            {
                if (!paid && !scroll.Deleted)
                    scroll.Delete();
            }
            from.PlaySound(0x32);
            return true;
        }

        public void GiveScroll(Mobile from, int choice)
        {
            Item scroll = CreateScroll(choice);
            if (scroll != null)
                from.AddToBackpack(scroll);
        }

        private static Item CreateScroll(int choice)
        {
            switch (choice)
            {
                case 1: return new DJ_SW_Alchemy();
                case 2: return new DJ_SW_Anatomy();
                case 3: return new DJ_SW_ArmsLore();
                case 4: return new DJ_SW_Blacksmith();
                case 5: return new DJ_SW_Macing();
                case 6: return new DJ_SW_Fletching();
                case 7: return new DJ_SW_Bushido();
                case 8: return new DJ_SW_Carpentry();
                case 9: return new DJ_SW_Cartography();
                case 10: return new DJ_SW_Cooking();
                case 11: return new DJ_SW_Discordance();
                case 12: return new DJ_SW_AnimalLore();
                case 13: return new DJ_SW_Elementalism();
                case 14: return new DJ_SW_Fencing();
                case 15: return new DJ_SW_Wrestling();
                case 16: return new DJ_SW_Focus();
                case 17: return new DJ_SW_Healing();
                case 18: return new DJ_SW_Herding();
                case 19: return new DJ_SW_Hiding();
                case 20: return new DJ_SW_Inscribe();
                case 21: return new DJ_SW_Chivalry();
                case 22: return new DJ_SW_Lockpicking();
                case 23: return new DJ_SW_Lumberjacking();
                case 24: return new DJ_SW_Magery();
                case 25: return new DJ_SW_MagicResist();
                case 26: return new DJ_SW_Archery();
                case 27: return new DJ_SW_Meditation();
                case 28: return new DJ_SW_Mining();
                case 29: return new DJ_SW_Musicianship();
                case 30: return new DJ_SW_Necromancy();
                case 31: return new DJ_SW_Ninjitsu();
                case 32: return new DJ_SW_Parry();
                case 33: return new DJ_SW_Peacemaking();
                case 34: return new DJ_SW_Poisoning();
                case 35: return new DJ_SW_Provocation();
                case 36: return new DJ_SW_EvalInt();
                case 37: return new DJ_SW_RemoveTrap();
                case 38: return new DJ_SW_Fishing();
                case 39: return new DJ_SW_DetectHidden();
                case 40: return new DJ_SW_Snooping();
                case 41: return new DJ_SW_SpiritSpeak();
                case 42: return new DJ_SW_Stealing();
                case 43: return new DJ_SW_Stealth();
                case 44: return new DJ_SW_Swords();
                case 45: return new DJ_SW_Tactics();
                case 46: return new DJ_SW_Tailoring();
                case 47: return new DJ_SW_AnimalTaming();
                case 48: return new DJ_SW_Tinkering();
                case 49: return new DJ_SW_Tracking();
                case 50: return new DJ_SW_Veterinary();
                case 51: return new DJ_SE_Alchemy();
                case 52: return new DJ_SE_Anatomy();
                case 53: return new DJ_SE_ArmsLore();
                case 54: return new DJ_SE_Blacksmith();
                case 55: return new DJ_SE_Macing();
                case 56: return new DJ_SE_Fletching();
                case 57: return new DJ_SE_Bushido();
                case 58: return new DJ_SE_Carpentry();
                case 59: return new DJ_SE_Cartography();
                case 60: return new DJ_SE_Cooking();
                case 61: return new DJ_SE_Discordance();
                case 62: return new DJ_SE_AnimalLore();
                case 63: return new DJ_SE_Elementalism();
                case 64: return new DJ_SE_Fencing();
                case 65: return new DJ_SE_Wrestling();
                case 66: return new DJ_SE_Focus();
                case 67: return new DJ_SE_Healing();
                case 68: return new DJ_SE_Herding();
                case 69: return new DJ_SE_Hiding();
                case 70: return new DJ_SE_Inscribe();
                case 71: return new DJ_SE_Chivalry();
                case 72: return new DJ_SE_Lockpicking();
                case 73: return new DJ_SE_Lumberjacking();
                case 74: return new DJ_SE_Magery();
                case 75: return new DJ_SE_MagicResist();
                case 76: return new DJ_SE_Archery();
                case 77: return new DJ_SE_Meditation();
                case 78: return new DJ_SE_Mining();
                case 79: return new DJ_SE_Musicianship();
                case 80: return new DJ_SE_Necromancy();
                case 81: return new DJ_SE_Ninjitsu();
                case 82: return new DJ_SE_Parry();
                case 83: return new DJ_SE_Peacemaking();
                case 84: return new DJ_SE_Poisoning();
                case 85: return new DJ_SE_Provocation();
                case 86: return new DJ_SE_EvalInt();
                case 87: return new DJ_SE_RemoveTrap();
                case 88: return new DJ_SE_Fishing();
                case 89: return new DJ_SE_DetectHidden();
                case 90: return new DJ_SE_Snooping();
                case 91: return new DJ_SE_SpiritSpeak();
                case 92: return new DJ_SE_Stealing();
                case 93: return new DJ_SE_Stealth();
                case 94: return new DJ_SE_Swords();
                case 95: return new DJ_SE_Tactics();
                case 96: return new DJ_SE_Tailoring();
                case 97: return new DJ_SE_AnimalTaming();
                case 98: return new DJ_SE_Tinkering();
                case 99: return new DJ_SE_Tracking();
                case 100: return new DJ_SE_Veterinary();
                case 101: return new DJ_SM_Alchemy();
                case 102: return new DJ_SM_Anatomy();
                case 103: return new DJ_SM_ArmsLore();
                case 104: return new DJ_SM_Blacksmith();
                case 105: return new DJ_SM_Macing();
                case 106: return new DJ_SM_Fletching();
                case 107: return new DJ_SM_Bushido();
                case 108: return new DJ_SM_Carpentry();
                case 109: return new DJ_SM_Cartography();
                case 110: return new DJ_SM_Cooking();
                case 111: return new DJ_SM_Discordance();
                case 112: return new DJ_SM_AnimalLore();
                case 113: return new DJ_SM_Elementalism();
                case 114: return new DJ_SM_Fencing();
                case 115: return new DJ_SM_Wrestling();
                case 116: return new DJ_SM_Focus();
                case 117: return new DJ_SM_Healing();
                case 118: return new DJ_SM_Herding();
                case 119: return new DJ_SM_Hiding();
                case 120: return new DJ_SM_Inscribe();
                case 121: return new DJ_SM_Chivalry();
                case 122: return new DJ_SM_Lockpicking();
                case 123: return new DJ_SM_Lumberjacking();
                case 124: return new DJ_SM_Magery();
                case 125: return new DJ_SM_MagicResist();
                case 126: return new DJ_SM_Archery();
                case 127: return new DJ_SM_Meditation();
                case 128: return new DJ_SM_Mining();
                case 129: return new DJ_SM_Musicianship();
                case 130: return new DJ_SM_Necromancy();
                case 131: return new DJ_SM_Ninjitsu();
                case 132: return new DJ_SM_Parry();
                case 133: return new DJ_SM_Peacemaking();
                case 134: return new DJ_SM_Poisoning();
                case 135: return new DJ_SM_Provocation();
                case 136: return new DJ_SM_EvalInt();
                case 137: return new DJ_SM_RemoveTrap();
                case 138: return new DJ_SM_Fishing();
                case 139: return new DJ_SM_DetectHidden();
                case 140: return new DJ_SM_Snooping();
                case 141: return new DJ_SM_SpiritSpeak();
                case 142: return new DJ_SM_Stealing();
                case 143: return new DJ_SM_Stealth();
                case 144: return new DJ_SM_Swords();
                case 145: return new DJ_SM_Tactics();
                case 146: return new DJ_SM_Tailoring();
                case 147: return new DJ_SM_AnimalTaming();
                case 148: return new DJ_SM_Tinkering();
                case 149: return new DJ_SM_Tracking();
                case 150: return new DJ_SM_Veterinary();
                case 151: return new DJ_SL_Alchemy();
                case 152: return new DJ_SL_Anatomy();
                case 153: return new DJ_SL_ArmsLore();
                case 154: return new DJ_SL_Blacksmith();
                case 155: return new DJ_SL_Macing();
                case 156: return new DJ_SL_Fletching();
                case 157: return new DJ_SL_Bushido();
                case 158: return new DJ_SL_Carpentry();
                case 159: return new DJ_SL_Cartography();
                case 160: return new DJ_SL_Cooking();
                case 161: return new DJ_SL_Discordance();
                case 162: return new DJ_SL_AnimalLore();
                case 163: return new DJ_SL_Elementalism();
                case 164: return new DJ_SL_Fencing();
                case 165: return new DJ_SL_Wrestling();
                case 166: return new DJ_SL_Focus();
                case 167: return new DJ_SL_Healing();
                case 168: return new DJ_SL_Herding();
                case 169: return new DJ_SL_Hiding();
                case 170: return new DJ_SL_Inscribe();
                case 171: return new DJ_SL_Chivalry();
                case 172: return new DJ_SL_Lockpicking();
                case 173: return new DJ_SL_Lumberjacking();
                case 174: return new DJ_SL_Magery();
                case 175: return new DJ_SL_MagicResist();
                case 176: return new DJ_SL_Archery();
                case 177: return new DJ_SL_Meditation();
                case 178: return new DJ_SL_Mining();
                case 179: return new DJ_SL_Musicianship();
                case 180: return new DJ_SL_Necromancy();
                case 181: return new DJ_SL_Ninjitsu();
                case 182: return new DJ_SL_Parry();
                case 183: return new DJ_SL_Peacemaking();
                case 184: return new DJ_SL_Poisoning();
                case 185: return new DJ_SL_Provocation();
                case 186: return new DJ_SL_EvalInt();
                case 187: return new DJ_SL_RemoveTrap();
                case 188: return new DJ_SL_Fishing();
                case 189: return new DJ_SL_DetectHidden();
                case 190: return new DJ_SL_Snooping();
                case 191: return new DJ_SL_SpiritSpeak();
                case 192: return new DJ_SL_Stealing();
                case 193: return new DJ_SL_Stealth();
                case 194: return new DJ_SL_Swords();
                case 195: return new DJ_SL_Tactics();
                case 196: return new DJ_SL_Tailoring();
                case 197: return new DJ_SL_AnimalTaming();
                case 198: return new DJ_SL_Tinkering();
                case 199: return new DJ_SL_Tracking();
                case 200: return new DJ_SL_Veterinary();
                case 201: return new DJ_SP_Alchemy();
                case 202: return new DJ_SP_Anatomy();
                case 203: return new DJ_SP_ArmsLore();
                case 204: return new DJ_SP_Blacksmith();
                case 205: return new DJ_SP_Macing();
                case 206: return new DJ_SP_Fletching();
                case 207: return new DJ_SP_Bushido();
                case 208: return new DJ_SP_Carpentry();
                case 209: return new DJ_SP_Cartography();
                case 210: return new DJ_SP_Cooking();
                case 211: return new DJ_SP_Discordance();
                case 212: return new DJ_SP_AnimalLore();
                case 213: return new DJ_SP_Elementalism();
                case 214: return new DJ_SP_Fencing();
                case 215: return new DJ_SP_Wrestling();
                case 216: return new DJ_SP_Focus();
                case 217: return new DJ_SP_Healing();
                case 218: return new DJ_SP_Herding();
                case 219: return new DJ_SP_Hiding();
                case 220: return new DJ_SP_Inscribe();
                case 221: return new DJ_SP_Chivalry();
                case 222: return new DJ_SP_Lockpicking();
                case 223: return new DJ_SP_Lumberjacking();
                case 224: return new DJ_SP_Magery();
                case 225: return new DJ_SP_MagicResist();
                case 226: return new DJ_SP_Archery();
                case 227: return new DJ_SP_Meditation();
                case 228: return new DJ_SP_Mining();
                case 229: return new DJ_SP_Musicianship();
                case 230: return new DJ_SP_Necromancy();
                case 231: return new DJ_SP_Ninjitsu();
                case 232: return new DJ_SP_Parry();
                case 233: return new DJ_SP_Peacemaking();
                case 234: return new DJ_SP_Poisoning();
                case 235: return new DJ_SP_Provocation();
                case 236: return new DJ_SP_EvalInt();
                case 237: return new DJ_SP_RemoveTrap();
                case 238: return new DJ_SP_Fishing();
                case 239: return new DJ_SP_DetectHidden();
                case 240: return new DJ_SP_Snooping();
                case 241: return new DJ_SP_SpiritSpeak();
                case 242: return new DJ_SP_Stealing();
                case 243: return new DJ_SP_Stealth();
                case 244: return new DJ_SP_Swords();
                case 245: return new DJ_SP_Tactics();
                case 246: return new DJ_SP_Tailoring();
                case 247: return new DJ_SP_AnimalTaming();
                case 248: return new DJ_SP_Tinkering();
                case 249: return new DJ_SP_Tracking();
                case 250: return new DJ_SP_Veterinary();
            }

            return null;
        }

        public string GetTxt(int val)
        {
            string txt = "";

            if (val == 1)
            {
                txt = "Alchemy";
            }
            else if (val == 2)
            {
                txt = "Anatomy";
            }
            else if (val == 3)
            {
                txt = "Arms Lore";
            }
            else if (val == 4)
            {
                txt = "Blacksmithing";
            }
            else if (val == 5)
            {
                txt = "Bludgeoning";
            }
            else if (val == 6)
            {
                txt = "Bowcrafting";
            }
            else if (val == 7)
            {
                txt = "Bushido";
            }
            else if (val == 8)
            {
                txt = "Carpentry";
            }
            else if (val == 9)
            {
                txt = "Cartography";
            }
            else if (val == 10)
            {
                txt = "Cooking";
            }
            else if (val == 11)
            {
                txt = "Discordance";
            }
            else if (val == 12)
            {
                txt = "Druidism";
            }
            else if (val == 13)
            {
                txt = "Elementalism";
            }
            else if (val == 14)
            {
                txt = "Fencing";
            }
            else if (val == 15)
            {
                txt = "Fist Fighting";
            }
            else if (val == 16)
            {
                txt = "Focus";
            }
            else if (val == 17)
            {
                txt = "Healing";
            }
            else if (val == 18)
            {
                txt = "Herding";
            }
            else if (val == 19)
            {
                txt = "Hiding";
            }
            else if (val == 20)
            {
                txt = "Inscription";
            }
            else if (val == 21)
            {
                txt = "Knightship";
            }
            else if (val == 22)
            {
                txt = "Lockpicking";
            }
            else if (val == 23)
            {
                txt = "Lumberjacking";
            }
            else if (val == 24)
            {
                txt = "Magery";
            }
            else if (val == 25)
            {
                txt = "Magic Resistance";
            }
            else if (val == 26)
            {
                txt = "Marksmanship";
            }
            else if (val == 27)
            {
                txt = "Meditation";
            }
            else if (val == 28)
            {
                txt = "Mining";
            }
            else if (val == 29)
            {
                txt = "Musicianship";
            }
            else if (val == 30)
            {
                txt = "Necromancy";
            }
            else if (val == 31)
            {
                txt = "Ninjitsu";
            }
            else if (val == 32)
            {
                txt = "Parrying";
            }
            else if (val == 33)
            {
                txt = "Peacemaking";
            }
            else if (val == 34)
            {
                txt = "Poisoning";
            }
            else if (val == 35)
            {
                txt = "Provocation";
            }
            else if (val == 36)
            {
                txt = "Psychology";
            }
            else if (val == 37)
            {
                txt = "Remove Trap";
            }
            else if (val == 38)
            {
                txt = "Seafaring";
            }
            else if (val == 39)
            {
                txt = "Searching";
            }
            else if (val == 40)
            {
                txt = "Snooping";
            }
            else if (val == 41)
            {
                txt = "Spiritualism";
            }
            else if (val == 42)
            {
                txt = "Stealing";
            }
            else if (val == 43)
            {
                txt = "Stealth";
            }
            else if (val == 44)
            {
                txt = "Swordsmanship";
            }
            else if (val == 45)
            {
                txt = "Tactics";
            }
            else if (val == 46)
            {
                txt = "Tailoring";
            }
            else if (val == 47)
            {
                txt = "Taming";
            }
            else if (val == 48)
            {
                txt = "Tinkering";
            }
            else if (val == 49)
            {
                txt = "Tracking";
            }
            else if (val == 50)
            {
                txt = "Veterinary";
            }

            return txt;
        }
    }
}
