using System;
using System.Collections.Generic;
using System.Reflection;
using Server;
using Server.Accounting;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Commands
{
    public class ConvertPlayers
    {
        public static void Initialize()
        {
            CommandSystem.Register(
                "ConvertPlayers",
                AccessLevel.Administrator,
                new CommandEventHandler(Convert_OnCommand)
            );
        }

        public static void Convert_OnCommand(CommandEventArgs e)
        {
            CommandLogging.WriteLine(e.Mobile, "{0} beginning ConvertPlayers migration", CommandLogging.Format(e.Mobile));
            Dictionary<Serial, Replacement> changes = new Dictionary<Serial, Replacement>();
            foreach (Mobile body in World.Mobiles.Values)
                if (body.Player && !(body is PlayerMobile))
                    changes.Add(body.Serial, new Replacement(body));

            if (changes.Count == 0)
            {
                e.Mobile.SendMessage("Couldn't find any Players to convert.");
                return;
            }
            if (!Replacement.Verify(changes, false))
            {
                e.Mobile.SendMessage("Conversion canceled. Check account slots, bank ownership, stabled pets and virtues.");
                return;
            }
            if (!CanConvert())
            {
                e.Mobile.SendMessage("Conversion canceled before any changes. Check the save diagnostics.");
                return;
            }

            // Disconnect callbacks can save. Drain them with every original still
            // present. The queue may be processed in batches or logout may be delayed.
            List<NetState> leaving = new List<NetState>();
            foreach (NetState client in NetState.Instances)
                if (client.Mobile != null && changes.ContainsKey(client.Mobile.Serial))
                    leaving.Add(client);
            foreach (NetState client in leaving)
                client.Dispose();
            if (leaving.Count != 0)
                NetState.ProcessDisposedQueue();
            foreach (NetState client in NetState.Instances)
                if (leaving.Contains(client) || (client.Mobile != null && changes.ContainsKey(client.Mobile.Serial)))
                {
                    e.Mobile.SendMessage("Conversion canceled. A character is still disconnecting.");
                    return;
                }
            if (!Replacement.Verify(changes, true) || !CanConvert())
            {
                e.Mobile.SendMessage("Conversion canceled. Verify complete logout, character custody and save eligibility.");
                return;
            }

            List<Replacement> touched = new List<Replacement>();
            try
            {
                foreach (Replacement change in changes.Values)
                {
                    touched.Add(change);
                    change.Apply();
                }
            }
            catch
            {
                Restore(touched);
                throw;
            }

            string notice;
            if (!Misc.AutoSave.ConfirmSave(World.Save, false, out notice))
            {
                if (!Restore(touched))
                    throw new InvalidOperationException("Conversion custody could not be restored. Recovery required.");
                string warning = ResidentStore.Failure == null ?
                    "Restart canceled. Original characters restored in memory. Save completion unverified." :
                    "Restart canceled. Original characters restored in memory. Disk recovery required.";
                Console.WriteLine("{0} {1}", warning, notice);
                e.Mobile.SendMessage(warning);
                return;
            }

            Console.WriteLine(
                "{0} players have been converted to PlayerMobile. {1}.",
                changes.Count,
                Core.Service
                    ? "The server is now restarting"
                    : "Press any key to restart the server"
            );

            if (!Core.Service)
                Console.ReadKey(true);
            Core.Kill(true);
        }

        private static bool Restore(List<Replacement> touched)
        {
            bool complete = true;
            for (int i = touched.Count - 1; i >= 0; --i)
            {
                try
                {
                    complete &= touched[i].Restore();
                }
                catch (Exception e)
                {
                    complete = false;
                    Console.WriteLine("Conversion reversal failed. {0}", e.GetType().Name);
                }
            }
            if (!complete)
                Console.WriteLine("Conversion custody unverified. Recovery required.");
            return complete;
        }

        private static bool CanConvert()
        {
            World.WaitForWriteCompletion();
            return !Core.Closing && !World.Saving && !Misc.AutoRestart.Restarting &&
                ResidentStore.Failure == null && World.VerifySaveAllowed();
        }

        private sealed class Replacement
        {
            internal readonly Mobile Original;
            private readonly IAccount m_Account;
            private int m_Slot = -1;
            private List<Item> m_Items;
            private PlayerMobile m_New;
            private Item m_Transferring;

            internal Replacement(Mobile original)
            {
                Original = original;
                m_Account = original.Account;
            }

            internal static bool Verify(Dictionary<Serial, Replacement> changes, bool disconnected)
            {
                // Account load resolves slots by serial. The last binding alone
                // cannot reveal a duplicate in another account.
                Dictionary<Serial, bool> seen = new Dictionary<Serial, bool>();
                foreach (IAccount account in Accounts.GetAccounts())
                    for (int i = 0; i < account.Length; ++i)
                    {
                        Mobile occupant = account[i];
                        Replacement change;
                        if (occupant == null || !changes.TryGetValue(occupant.Serial, out change))
                            continue;
                        if (change.Original != occupant || change.m_Account != account ||
                            seen.ContainsKey(occupant.Serial) || (disconnected && change.m_Slot != i))
                            return false;
                        change.m_Slot = i;
                        seen.Add(occupant.Serial, true);
                    }

                foreach (Replacement change in changes.Values)
                {
                    Mobile body = change.Original;
                    BankBox box = body.FindBankNoCreate();
                    if (body.Deleted || !body.Player || World.FindMobile(body.Serial) != body ||
                        body.Account != change.m_Account || seen.ContainsKey(body.Serial) != (body.Account != null) ||
                        (box != null && box.Owner != body) || body.Stabled.Count != 0 ||
                        (disconnected && (body.NetState != null || body.Map != Map.Internal)))
                        return false;
                    // These values are serialized but the generic property setter
                    // does not transfer them. Leave such characters untouched.
                    if (body.Virtues.Values != null)
                        foreach (int value in body.Virtues.Values)
                            if (value != 0)
                                return false;
                }
                return true;
            }

            internal void Apply()
            {
                m_New = PlayerMobile.ForConversion(Original.Serial);
                m_Items = new List<Item>(Original.Items);
                foreach (Item item in m_Items)
                {
                    m_Transferring = item;
                    m_New.AddItem(item);
                    m_Transferring = null;
                    if (item.Deleted || item.Parent != m_New || !m_New.Items.Contains(item))
                        throw new InvalidOperationException("Item transfer failed during conversion.");
                }
                CopyProps(m_New, Original);
                for (int i = 0; i < Original.Skills.Length; i++)
                {
                    m_New.Skills[i].Base = Original.Skills[i].Base;
                    m_New.Skills[i].SetLockNoRelay(Original.Skills[i].Lock);
                }
                World.Mobiles[Original.Serial] = m_New;
                if (m_Account != null)
                    m_Account[m_Slot] = m_New;
            }

            internal bool Restore()
            {
                // Both references use the same serial. Deleting either would remove
                // the live one. The old bank still names the original until reload.
                if (m_New == null)
                    return World.FindMobile(Original.Serial) == Original;
                if (m_New.Map != Map.Internal)
                    m_New.Internalize();
                World.Mobiles[Original.Serial] = Original;
                if (m_Account != null)
                    m_Account[m_Slot] = Original;
                bool ok = Original.Account == m_Account && (m_Account == null || m_Account[m_Slot] == Original);
                if (m_Items != null)
                    foreach (Item item in m_Items)
                    {
                        // RemoveItem clears Parent before invoking OnRemoved. Only
                        // the exact interrupted item may be reclaimed parentless.
                        if (item.Deleted || World.FindItem(item.Serial) != item)
                        {
                            ok = false;
                            continue;
                        }
                        if (item.Parent == m_New || (item == m_Transferring && item.Parent == null))
                            Original.AddItem(item);
                        ok &= item.Parent == Original && Original.Items.Contains(item);
                    }
                return ok;
            }
        }

        private static void CopyProps(Mobile to, Mobile from)
        {
            Type type = typeof(Mobile);

            PropertyInfo[] props = type.GetProperties(BindingFlags.Public | BindingFlags.Instance);

            for (int p = 0; p < props.Length; p++)
            {
                PropertyInfo prop = props[p];

                if (prop.CanRead && prop.CanWrite && prop.Name != "Account" && prop.Name != "NetState")
                {
                    try
                    {
                        prop.SetValue(to, prop.GetValue(from, null), null);
                    }
                    catch { }
                }
            }
        }
    }
}
