/*************************************************************
 * File: CloneOfflinePlayerCharacters.cs
 * Description: Entry point that manages the lifecycle of offline
 *              player character clones.
 *************************************************************/
using Server.Mobiles;
using Server.Regions;
using System;
using System.Collections.Generic;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    /// <summary>
    /// Coordinates clone creation and removal when players log in or out
    /// and offers utility helpers for mass clone synchronization.
    /// </summary>
    public static class CloneOfflinePlayerCharacters
    {
        // Keep all links until reconciliation so that duplicate records cannot hide one another.
        private static readonly Dictionary<Mobile, List<CharacterClone>> Copies =
            new Dictionary<Mobile, List<CharacterClone>>();

        internal static void Link(CharacterClone clone, Mobile original)
        {
            if (original == null || clone.Deleted)
                return;

            List<CharacterClone> list;
            if (!Copies.TryGetValue(original, out list))
                Copies.Add(original, list = new List<CharacterClone>());
            if (!list.Contains(clone))
                list.Add(clone);
        }

        internal static void Unlink(CharacterClone clone, Mobile original)
        {
            List<CharacterClone> list;
            if (original == null || !Copies.TryGetValue(original, out list))
                return;

            list.Remove(clone);
            if (list.Count == 0)
                Copies.Remove(original);
        }

        public static void Initialize()
        {
            CharacterClone.LoadedHires();
            EventSink.Logout += OnLogout;
            EventSink.Disconnected += OnDisconnected;
            EventSink.Connected += OnConnected;
            EventSink.Login += OnLogin;
            CheckFirstRun();
        }

        private static bool Permitted(Region region)
        {
            return region != null && !region.IsPartOf(typeof(StartRegion))
                && !region.IsPartOf(typeof(PublicRegion)) && !region.IsPartOf(typeof(CrashRegion))
                && !region.IsPartOf(typeof(PrisonArea)) && !region.IsPartOf(typeof(SafeRegion));
        }

        public static bool IsValidRegion(PlayerMobile player)
        {
            return player != null && Permitted(player.Region);
        }

        private static bool HasSlot(PlayerMobile player)
        {
            if (player.Account == null)
                return false;

            for (int i = 0; i < player.Account.Length; ++i)
                if (player.Account[i] == player)
                    return true;

            return false;
        }

        private static bool Eligible(PlayerMobile player, bool logout, out Map map, out Point3D site)
        {
            // LogoutTimer raises Logout immediately before capturing the point and internalizing.
            // A disconnected player elsewhere is still waiting out that timer and can reconnect.
            map = logout ? player.Map : player.LogoutMap;
            site = logout ? player.Location : player.LogoutLocation;
            return !player.Deleted && player.Player && player.Alive && player.AccessLevel == AccessLevel.Player
                && player.NetState == null && (logout ? player.Map != Map.Internal : player.Map == Map.Internal)
                && map != null && map != Map.Internal && site.X >= 0 && site.X < map.Width
                && site.Y >= 0 && site.Y < map.Height && HasSlot(player) && Permitted(Region.Find(site, map));
        }

        internal static bool IsCurrent(CharacterClone body)
        {
            PlayerMobile player = Server.Custom.Confictura.Shardfolk.ResidentRegistry.AsOriginal(body.Original);
            Map map;
            Point3D site;
            List<CharacterClone> list;
            return player != null && !body.Deleted && body.Alive && !body.Player && body.Account == null
                && body.NetState == null && Copies.TryGetValue(player, out list) && list.Count == 1
                && list[0] == body && Eligible(player, false, out map, out site);
        }

        internal static void ReturnFree(CharacterClone body)
        {
            PlayerMobile player = Server.Custom.Confictura.Shardfolk.ResidentRegistry.AsOriginal(body.Original);
            Map map;
            Point3D site;
            if (player != null && body.Map == Map.Internal && !body.Deleted && body.Alive
                && !body.Controlled && !body.Paid && Eligible(player, false, out map, out site))
                body.MoveToWorld(site, map);
        }

        // A staff CloneMe double uses the same mobile class. A live population check must leave it alone.
        private static bool Reconcile(Mobile mobile, bool logout)
        {
            int needed = 0;
            return Reconcile(mobile, logout, ref needed);
        }

        private static bool Reconcile(Mobile mobile, bool logout, ref int needed)
        {
            PlayerMobile player = Server.Custom.Confictura.Shardfolk.ResidentRegistry.AsOriginal(mobile);
            if (player == null || player.AccessLevel != AccessLevel.Player)
                return false;

            Point3D site;
            Map map;
            if (!Eligible(player, logout, out map, out site))
            {
                DeleteClonesOf(player);
                return false;
            }

            List<CharacterClone> copies;
            CharacterClone keep = null;
            if (Copies.TryGetValue(player, out copies))
            {
                foreach (CharacterClone c in copies.ToArray())
                {
                    if (c.Deleted || c.Original != player)
                    {
                        Unlink(c, player);
                        continue;
                    }

                    if (!c.Alive || (!c.Controlled && !c.IsHired && (c.Map == Map.Internal || !Permitted(c.Region))))
                    {
                        c.Delete();
                        continue;
                    }

                    if (keep == null)
                        keep = c;
                    else if (Prefer(c, keep))
                    {
                        keep.Delete();
                        keep = c;
                    }
                    else
                        c.Delete();
                }
            }

            if (keep != null)
            {
                if (keep.RaceID != 0)
                    keep.HueMod = 0;
                return false;
            }

            ++needed;
            CharacterClone clone = CloneThings.CreateClone(player);
            if (clone == null)
                return false;

            try
            {
                CloneThings.CloneMobileProperties(player, clone, site, map);
                CloneThings.CloneMobileItems(player, clone);
                CloneThings.CloneMobileBackpack(player, clone);
                CloneThings.CloneMobileMount(player, clone);
                return true;
            }
            catch
            {
                clone.Delete();
                throw;
            }
        }

        private static bool Prefer(CharacterClone candidate, CharacterClone current)
        {
            if (candidate.IsHired != current.IsHired)
                return candidate.IsHired;
            if (candidate.Controlled != current.Controlled)
                return candidate.Controlled;
            return candidate.Serial.Value < current.Serial.Value;
        }

        public static void CreateCloneOf(Mobile mobile)
        {
            Reconcile(mobile, false);
        }

        public static void DeleteClonesOf(Mobile mobile)
        {
            List<CharacterClone> copies;
            if (mobile == null || !Copies.TryGetValue(mobile, out copies))
                return;
            foreach (CharacterClone c in copies.ToArray())
                if (c.Original == mobile && !c.Deleted)
                    c.Delete();
        }

        public static void CheckFirstRun()
        {
            int created = 0, needed = 0;
            foreach (Mobile mobile in new List<Mobile>(World.Mobiles.Values))
                if (mobile is PlayerMobile && Reconcile(mobile, false, ref needed))
                    ++created;

            Console.WriteLine("Cloning Offline Players... {0}/{1}", created, needed);
        }

        private static void OnLogout(LogoutEventArgs e)
        {
            if (e != null && e.Mobile != null)
                Reconcile(e.Mobile, true);
        }

        private static void OnDisconnected(DisconnectedEventArgs e)
        {
            if (e != null && e.Mobile != null)
                CharacterClone.Disconnect(e.Mobile);
        }

        private static void OnConnected(ConnectedEventArgs e)
        {
            if (e != null && e.Mobile != null)
                DeleteClonesOf(e.Mobile);
        }

        private static void OnLogin(LoginEventArgs e)
        {
            if (e == null || e.Mobile == null)
                return;

            DeleteClonesOf(e.Mobile);
            CharacterClone.ReturnToService(e.Mobile);
        }
    }
}
