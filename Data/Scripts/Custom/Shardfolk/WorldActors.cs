using System;
using System.Collections.Generic;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    [Flags]
    internal enum Capability
    {
        None = 0, Perception = 1, Resident = 2, Clone = 4, Contract = 8, Familiar = 16,
        Citizen = 32, Trade = 64, Bank = 128, Heal = 256, Guard = 512, PlayerShop = 1024,
        Controlled = 2048, Summon = 4096, Mount = 8192, Teacher = 16384
    }

    // Derived index only. A route or conversation cannot acquire ownership from this table.
    internal static class WorldActors
    {
        private sealed class Binding
        {
            public Mobile Body;
            public Map Facet;
            public long Generation;
            public Capability Kind;
        }

        private static readonly Dictionary<int, Binding> Index = new Dictionary<int, Binding>();
        private static readonly int[] Populated = new int[7];
        private static long m_Sequence;
        private static bool m_Ready;

        internal static event Action<Mobile> Released;

        public static void Initialize()
        {
            if (m_Ready)
                return;

            m_Ready = true;
            Mobile.WorldPresenceChanged += Refresh;
            foreach (Mobile m in World.Mobiles.Values)
                Refresh(m);
        }

        // Read the current index without acquiring a binding or changing a routine.
        // Separate placed and spawned regular mobiles by their live spawner link.
        internal sealed class Population
        {
            internal int Residents, Clones, Contracts, Familiars, Followers, Spawns, Others;
        }

        internal static Population Census()
        {
            Population counts = new Population();
            foreach (Binding b in Index.Values)
            {
                Mobile m = b.Body;
                if (m.Deleted || !m.Alive || m.IsDeadBondedPet || m.Map != b.Facet ||
                    m.Player || m.Account != null || m.NetState != null)
                    continue;
                BaseCreature c = m as BaseCreature;
                if ((b.Kind & Capability.Resident) != 0)
                {
                    if (ResidentRegistry.ActiveProfile((ResidentMobile)m) != null)
                        ++counts.Residents;
                }
                else if ((b.Kind & Capability.Clone) != 0)
                    ++counts.Clones;
                else if ((b.Kind & Capability.Contract) != 0)
                    ++counts.Contracts;
                else if ((b.Kind & Capability.Familiar) != 0)
                    ++counts.Familiars;
                else if (c != null && (c.Controlled || c.ControlMaster != null || c.Summoned || c.SummonMaster != null))
                    ++counts.Followers;
                else if (m.Spawner != null)
                    ++counts.Spawns;
                else
                    ++counts.Others;
            }
            return counts;
        }

        internal static int Count(Map map)
        {
            return Playable(map) ? Populated[map.MapIndex] : 0;
        }

        internal static bool Playable(Map map)
        {
            return map != null && map != Map.Internal && map.MapIndex >= 0 &&
                map.MapIndex < Populated.Length && Map.Maps[map.MapIndex] == map;
        }

        // Look from the user's actual floor. The item's Z may be a container offset.
        internal static bool TryAdjacentRelease(Mobile from, out Point3D site)
        {
            site = Point3D.Zero;
            if (from == null || from.Deleted || !from.Alive || !Playable(from.Map))
                return false;

            int first = Utility.Random(8);
            for (int i = 0; i < 8; ++i)
            {
                Direction direction = (Direction)((first + i) & 7);
                int x = from.X, y = from.Y, z;
                Server.Movement.Movement.Offset(direction, ref x, ref y);
                if (x < 0 || y < 0 || x >= from.Map.Width || y >= from.Map.Height ||
                    !Server.Movement.Movement.CheckMovement(from, direction, out z))
                    continue;

                Point3D p = new Point3D(x, y, z);
                if (ReleaseSite(from, p))
                {
                    site = p;
                    return true;
                }
            }
            return false;
        }

        // Stored contracts may still point to a retiring body during the native reload grace period.
        internal static bool TryCompanionSite(Mobile from, Item token, int link, out Point3D site)
        {
            site = Point3D.Zero;
            if (from == null || from.Deleted || !from.Alive || token == null || token.Deleted ||
                from.Backpack == null || !token.IsChildOf(from.Backpack))
                return false;

            BaseCreature current = link > 0 ? World.FindMobile(link) as BaseCreature : null;
            bool henchman = token is Server.Items.HenchmanItem && (current is HenchmanArcher ||
                current is HenchmanFighter || current is HenchmanWizard || current is HenchmanMonster);
            if (!token.Visible || (current != null && !current.Deleted && current.Controlled &&
                (henchman || current.ControlMaster == from)))
            {
                from.SendMessage("That companion is already active.");
                return false;
            }

            if (TryAdjacentRelease(from, out site))
                return true;

            from.SendMessage("There is no room for a companion beside you.");
            return false;
        }

        internal static bool ReleaseSite(Mobile from, Point3D p)
        {
            return Region.Find(p, from.Map) == from.Region && from.Region.AllowSpawn()
                && from.Map.CanFit(p, 16, true, true);
        }

        private static bool Eligible(Mobile actor)
        {
            if (actor == null || actor.Deleted || actor.Player || actor.Account != null || actor.NetState != null ||
                !Playable(actor.Map) || actor.IsDeadBondedPet || !actor.Alive || World.FindMobile(actor.Serial) != actor)
                return false;

            ResidentMobile body = actor as ResidentMobile;
            if (body != null)
                return ResidentRegistry.ActiveProfile(body) != null;

            return !(actor is PlayerMobile) && !(actor is CharacterStatue);
        }

        private static Capability Classify(Mobile actor)
        {
            Capability result = Capability.Perception;
            if (actor is ResidentMobile)
                return result | Capability.Resident;
            if (actor is CharacterClone)
                result |= Capability.Clone;
            if (actor is HenchmanArcher || actor is HenchmanFighter || actor is HenchmanMonster || actor is HenchmanWizard)
                result |= Capability.Contract;
            if (actor is HenchmanFamiliar)
                result |= Capability.Familiar;
            if (actor is PlayerVendor)
                result |= Capability.PlayerShop;
            if (actor is Citizens)
                result |= Capability.Citizen;
            if (actor is Banker)
                result |= Capability.Bank;
            if (actor is BaseHealer || actor is NecromancerGuildmaster)
                result |= Capability.Heal;
            if (actor is TownGuards)
                result |= Capability.Guard;
            if (actor is IMount)
                result |= Capability.Mount;
            return result;
        }

        private static void Drop(Binding binding)
        {
            Index.Remove(binding.Body.Serial);
            --Populated[binding.Facet.MapIndex];
            Action<Mobile> release = Released;
            if (release != null)
                release(binding.Body);
        }

        private static void Refresh(Mobile actor)
        {
            if (!m_Ready || actor == null || World.Loading)
                return;

            Binding existing;
            bool valid = Eligible(actor);
            if (Index.TryGetValue(actor.Serial, out existing))
            {
                if (existing.Body != actor && World.FindMobile(actor.Serial) != actor)
                    return;
                if (valid && existing.Body == actor && existing.Facet == actor.Map)
                    return;
                Drop(existing);
            }

            if (!valid)
                return;

            Binding fresh = new Binding();
            fresh.Body = actor;
            fresh.Facet = actor.Map;
            fresh.Generation = ++m_Sequence;
            fresh.Kind = Classify(actor);
            Index.Add(actor.Serial, fresh);
            ++Populated[actor.Map.MapIndex];
            ResidentMobile resident = actor as ResidentMobile;
            if (resident != null)
                ActorRoutine.RegisterResident(resident);
        }

        internal static Capability Resolve(Mobile actor, out long generation)
        {
            generation = 0;
            if (!m_Ready || actor == null || World.Loading)
                return Capability.None;

            Binding binding;
            if (!Index.TryGetValue(actor.Serial, out binding) || binding.Body != actor ||
                binding.Facet != actor.Map || !Eligible(actor))
            {
                Refresh(actor);
                if (!Index.TryGetValue(actor.Serial, out binding) || binding.Body != actor)
                    return Capability.None;
            }

            generation = binding.Generation;
            Capability result = binding.Kind;
            BaseCreature creature = actor as BaseCreature;
            if (creature != null)
            {
                if (creature.Controlled || creature.ControlMaster != null)
                    result |= Capability.Controlled;
                if (creature.Summoned || creature.SummonMaster != null)
                    result |= Capability.Summon;
                if (creature.CanTeach)
                    result |= Capability.Teacher;
            }
            BaseVendor vendor = actor as BaseVendor;
            if (vendor != null && vendor.IsActiveVendor)
                result |= Capability.Trade;
            return result;
        }
    }
}
