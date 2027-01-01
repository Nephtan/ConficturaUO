using System;
using Server.Gumps; // UNIQUE NAMING SYSTEM
using Server.Mobiles;
using Server.Network;

namespace Server.Misc
{
    public class LoginStats
    {
        public static void Initialize()
        {
            // Register our event handler
            EventSink.Login += new LoginEventHandler(EventSink_Login);
        }

        internal static void CollectBackTaxes(PlayerMobile pm)
        {
            if (pm == null || pm.Deleted || !pm.OwesBackTaxes || pm is Server.Custom.Confictura.Shardfolk.ResidentMobile)
                return;

            if (pm.City == null || pm.City.Deleted)
            {
                pm.OwesBackTaxes = false;
                pm.BackTaxesAmount = 0;
                return;
            }

            int paid = Math.Min(Banker.GetBalance(pm), pm.BackTaxesAmount);
            if (paid <= 0 || pm.City.CityTreasury > Int32.MaxValue - paid || !Banker.Withdraw(pm, paid))
                return;

            pm.City.CityTreasury += paid;
            pm.BackTaxesAmount -= paid;
            pm.OwesBackTaxes = pm.BackTaxesAmount > 0;
            if (pm.OwesBackTaxes)
                pm.SendMessage("You have paid {0} in back taxes. You still owe {1}.", paid, pm.BackTaxesAmount);
            else
                pm.SendMessage("You have paid your back taxes in full from the money in your bank account.");
        }

        private static void EventSink_Login(LoginEventArgs args)
        {
            if (args == null || args.Mobile == null || args.Mobile.Deleted)
                return;

            int userCount = NetState.Instances.Count;
            int itemCount = World.Items.Count;
            int mobileCount = World.Mobiles.Count;

            Mobile m = args.Mobile;

            if (m.AccessLevel >= AccessLevel.GameMaster)
                m.SendMessage("You can type '[helpadmin' to learn the commands for this server.");
            else
                m.SendMessage(
                    "You can use the 'Help' button on your paperdoll for more information."
                );

            PlayerMobile pm = m as PlayerMobile;

            if (pm == null)
                return;

            CollectBackTaxes(pm);

            //Unique Naming System//
            #region CheckName
            if (
                (
                    m.Name == CharacterCreation.GENERIC_NAME
                    || !CharacterCreation.CheckDupe(m, m.Name)
                )
                && m.AccessLevel < AccessLevel.GameMaster
            )
            {
                m.CantWalk = true;
                m.SendGump(new NameChangeGump(m));
            }
            #endregion
            //Unique Naming System//
        }
    }
}
