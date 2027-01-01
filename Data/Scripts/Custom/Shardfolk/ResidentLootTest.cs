using System;
using System.Collections.Generic;
using System.IO;
using Server.Commands;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // A single disposable encounter. Never introduce test gold to a copied or loaded economy.
    internal sealed class ResidentLootTest
    {
        private static readonly Type[] Types = { typeof(Orc), typeof(Skeleton), typeof(Zombie), typeof(Mongbat),
            typeof(HeadlessOne), typeof(Lizardman), typeof(Ratman) };
        private static bool Fresh, Used;
        private static ResidentLootTest Pending;
        private readonly Mobile Staff;
        private readonly ResidentWatch Watch;
        private readonly Type Species;
        private readonly DateTime Expires;
        private Timer Expiration;

        private ResidentLootTest(Mobile staff, Type species)
        {
            Staff = staff;
            Watch = ResidentWatch.Current(staff);
            Species = species;
            Expires = DateTime.UtcNow.AddMinutes(3);
        }

        public static void Configure()
        {
            Fresh = Core.Service && Environment.GetEnvironmentVariable("SF_LAB_FIXTURE") == "synthetic" &&
                Environment.GetEnvironmentVariable("SF_LAB_ROOT") == Environment.CurrentDirectory &&
                File.Exists("_lab/synthetic.dpapi") && !File.Exists("_lab/origin") &&
                !Directory.Exists("Saves") && !Directory.Exists("ShardfolkState");
        }

        private static bool Available()
        {
            return Fresh && ResidentCommands.Development && !Used && !World.Saving && !World.Loading &&
                !Core.Closing && ResidentRegistry.Healthy && !ResidentRegistry.Paused && ResidentEconomy.Terms.Enabled &&
                !DialogueProvider.Available && !File.Exists("_lab/origin");
        }

        private static bool Ready(ResidentMobile body)
        {
            ResidentRecord profile = ResidentRegistry.ActiveProfile(body);
            return profile != null && (profile.Job == "Adventurer" || profile.Job == "Mage") &&
                body.Hunt == null && body.Unseen == null && ResidentTravel.CanTravel(body, profile) &&
                HuntingTrip.Equipped(body, profile);
        }

        internal static string Resolve(string text, out ResidentMobile chosen, out Type species)
        {
            chosen = null;
            species = typeof(Orc);
            string name = text.Trim();
            if (name.Length == 0)
                return "Usage: [BotLootTest <resident name> [creature]";
            for (int pass = 0; pass < 2; ++pass)
            {
                foreach (ResidentMobile body in ResidentRegistry.DirectoryBodies())
                {
                    if (!String.Equals(name, body.Name, StringComparison.OrdinalIgnoreCase))
                        continue;
                    if (chosen != null)
                        return "More than one resident by that name.";
                    chosen = body;
                }
                if (chosen != null)
                    return Ready(chosen) ? null : "Choose a free, living and equipped solo hunter.";

                int end = name.LastIndexOf(' ');
                if (end <= 0 || pass != 0)
                    break;
                string suffix = name.Substring(end + 1);
                species = Array.Find(Types, delegate(Type type)
                {
                    return String.Equals(type.Name, suffix, StringComparison.OrdinalIgnoreCase);
                });
                if (species == null)
                    return "Check the name. Test foes are Orc, Skeleton, Zombie, Mongbat, HeadlessOne, Lizardman and Ratman.";
                name = name.Substring(0, end).TrimEnd();
            }
            return "No active resident by that name.";
        }

        [Usage("BotLootTest <resident name> [creature]")]
        [Description("Watch the next solo dungeon hunt with 100 test gold. Development in a fresh synthetic world only.")]
        internal static void Command(CommandEventArgs e)
        {
            if (e == null || !ResidentCommands.Development || !ResidentDesk.Allowed(e.Mobile))
                return;
            Mobile from = e.Mobile;
            if (!Available())
            {
                from.SendMessage(Used ? "This world's test encounter has been used." :
                    "Requires an active, fresh synthetic test world with local dialogue.");
                return;
            }
            if (Pending != null && !Pending.Current())
                Pending.Cancel();
            if (Pending != null)
            {
                from.SendMessage("A test is already waiting. Its observer can cancel with [BotWatch off.");
                return;
            }

            ResidentMobile chosen;
            Type species;
            string error = Resolve(e.ArgString, out chosen, out species);
            if (error != null)
            {
                from.SendMessage(error);
                return;
            }
            from.SendMessage(ResidentWatch.Change(from, chosen));
            Pending = new ResidentLootTest(from, species);
            HuntRound.Searching += Pending.Search;
            Pending.Expiration = Timer.DelayCall(TimeSpan.FromMinutes(3), Pending.Expire);
            from.SendMessage("{0} with 100 gold queued for {1}. Observe the next solo hunt within 3 minutes.", species.Name, chosen.Name);
        }

        private bool Current()
        {
            return Pending == this && DateTime.UtcNow < Expires && Available() &&
                Watch != null && ResidentWatch.Current(Staff) == Watch;
        }

        private void Cancel()
        {
            Expiration.Stop();
            HuntRound.Searching -= Search;
            Pending = null;
        }

        private void Expire()
        {
            if (Pending != this)
                return;
            Cancel();
            if (ResidentWatch.Current(Staff) == Watch)
                Staff.SendMessage("Test encounter expired. No creature was added.");
        }

        private static Point3D? Floor(ResidentMobile body, DungeonRoad road)
        {
            Map map = body.Map;
            for (int r = 2; r <= 5; ++r)
                for (int dx = -r; dx <= r; ++dx)
                    for (int dy = -r; dy <= r; ++dy)
                    {
                        int x = body.X + dx, y = body.Y + dy;
                        if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != r || x < 0 || x >= map.Width || y < 0 || y >= map.Height)
                            continue;
                        foreach (Point3D p in StandingSpots.Levels(map, x, y, body.Z))
                            if (p != road.Outward.Entrance && p != road.Inward.Exit && road.Contains(map, p) &&
                                !SiteScan.Guarded(map, p) && StandingSpots.Available(map, p, body, DateTime.UtcNow) &&
                                body.InLOS(p) && map.CanFit(p, 16, true, true))
                                return p;
                    }
            return null;
        }

        private void Search(ResidentMobile body, DungeonRoad road, BaseCreature existing)
        {
            if (!Current())
            {
                Cancel();
                return;
            }
            if (body != Watch.Body)
                return;
            Cancel();
            Point3D? floor = Floor(body, road);
            if (existing != null || !floor.HasValue || !Ready(body) || Staff.Map != body.Map ||
                !Staff.InRange(body, 15) || !Staff.CanSee(body) || !Staff.InLOS(body))
            {
                Staff.SendMessage("No creature added. Observe a free hunt on a clear floor within 15 tiles.");
                return;
            }

            PremiumSpawner host = new PremiumSpawner(Species.Name);
            bool accepted = false;
            try
            {
                host.HomeRange = 0;
                host.MoveToWorld(floor.Value, body.Map);
                host.Spawn(0);
                host.Stop();
                Dictionary<Mobile, bool> children = new Dictionary<Mobile, bool>();
                host.CollectLivingChildren(children);
                foreach (Mobile child in children.Keys)
                {
                    BaseCreature foe = child as BaseCreature;
                    if (children.Count != 1 || foe == null || foe.GetType() != Species || foe.Map != body.Map ||
                        DungeonRoad.Source(foe) != host || foe.Backpack == null)
                        break;
                    foe.MoveToWorld(floor.Value, body.Map);
                    foe.Hidden = false;
                    foe.CantWalk = false;
                    foe.Hits = foe.HitsMax;
                    if (HuntChoice.Nearest(body, road) != foe)
                        break;

                    foe.Backpack.DropItem(new Gold(100));
                    Used = accepted = true;
                    Staff.SendMessage("{0} at {1}, danger {2:F2}. Use [BotWatch for the fight and loot.",
                        Species.Name, foe.Location, ResidentDefense.Danger(body, foe));
                    ResidentWatch.Record(body, Species.Name + " with 100 test gold");
                    Timer.DelayCall(TimeSpan.FromSeconds(1), delegate { Release(host, body, foe); });
                }
            }
            finally
            {
                if (!accepted)
                {
                    host.Delete();
                    Staff.SendMessage("No eligible test opponent. No test gold issued.");
                }
            }
        }

        private static void Release(PremiumSpawner host, ResidentMobile body, BaseCreature foe)
        {
            if (host.Deleted)
                return;
            if (!World.Saving && (foe.Deleted || !foe.Alive || body.Hunt == null || body.Hunt.Foe != foe))
                host.Delete();
            else
                Timer.DelayCall(TimeSpan.FromSeconds(1), delegate { Release(host, body, foe); });
        }
    }
}
