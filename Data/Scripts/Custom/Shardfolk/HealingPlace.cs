using System;
using System.Collections.Generic;
using Server.Misc;
using Server.Items;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Engines.PartySystem;
using Server.Mobiles;
using Server.Regions;

namespace Server.Custom.Confictura.Shardfolk
{
    // One patient per slice. Rebuild routes from the actual ghost and its
    // current death on load. Never reserve a living worker's tile or turn.
    internal sealed class HealingPlace
    {
        private static readonly LinkedList<HealingPlace> Waiting = new LinkedList<HealingPlace>();
        private static readonly Dictionary<Mobile, LinkedListNode<HealingPlace>> Ghosts =
            new Dictionary<Mobile, LinkedListNode<HealingPlace>>();

        private readonly Mobile m_Body;
        private readonly ResidentMobile m_Resident;
        private DateTime m_Next, m_Look;
        private IEntity m_Goal;
        private Map m_Map;
        private Point3D m_Target, m_Expected;
        private RoadGraph.Search m_Search;
        private int m_Alternate;
        private int m_Direction;

        private HealingPlace(Mobile body)
        {
            m_Body = body;
            m_Resident = body as ResidentMobile;
            m_Direction = (int)body.Serial & 7;
        }

        internal static void Track(Mobile body)
        {
            if (body != null && !body.Deleted && !body.Alive && !Ghosts.ContainsKey(body))
                Ghosts.Add(body, Waiting.AddLast(new HealingPlace(body)));
        }

        internal static void Release(Mobile body)
        {
            LinkedListNode<HealingPlace> entry;
            if (Ghosts.TryGetValue(body, out entry))
            {
                Waiting.Remove(entry);
                Ghosts.Remove(body);
            }
        }

        internal static void Slice(DateTime now)
        {
            if (Waiting.Count == 0 || ResidentRegistry.Paused || World.Saving || World.Loading)
                return;
            LinkedListNode<HealingPlace> entry = Waiting.First;
            Waiting.RemoveFirst();
            Waiting.AddLast(entry);
            HealingPlace trip = entry.Value;
            if (trip.m_Body.Deleted || trip.m_Body.Alive)
                Release(trip.m_Body);
            else if (trip.m_Next <= now)
            {
                trip.m_Next = now.AddSeconds(0.6);
                try
                {
                    trip.Advance(now);
                }
                catch (Exception error)
                {
                    ResidentRegistry.Quarantine("Ghost recovery stopped. Check the last matched save. " + error.GetType().Name);
                }
            }
        }

        private static bool Allowed(Mobile body, Point3D point)
        {
            return RoadGraph.PublicFloor(body.Map, point) && RoadGraph.CanVisit(body, body.Map, point) &&
                !Region.Find(point, body.Map).IsPartOf(typeof(Jail));
        }

        private static bool SameLand(Mobile body, Point3D point)
        {
            Map map = body.Map;
            return Worlds.GetMyWorld(map, point, point.X, point.Y) == Worlds.GetMyWorld(map, body.Location, body.X, body.Y) &&
                GhostHelper.SameArea(body, point);
        }

        private static bool Ready(Mobile body, ResidentRecord profile, DateTime now)
        {
            if (body == null || body.Alive || body.Deleted || body.Frozen || body.Paralyzed || body.Hidden ||
                body.CantWalk || TurnBasedCombatBridge.IsParticipant(body) || Party.Get(body) != null ||
                !Allowed(body, body.Location))
                return false;
            ResidentMobile resident = body as ResidentMobile;
            if (resident != null)
                return ResidentLoss.Eligible(resident, profile) && profile.DiedUtc > 0 && profile.Controller == 0 &&
                    (resident.MemorialSerial == 0 || (resident.Memorial != null && resident.Memorial.Current));
            CharacterClone copy = body as CharacterClone;
            return copy != null && copy.Fallen && !copy.Controlled && !copy.Summoned && copy.Memorial != null &&
                copy.Memorial.Current;
        }

        private static bool Service(Mobile body, IEntity service)
        {
            if (service == null || service.Map != body.Map || !GhostHelper.SameArea(body, service) ||
                !Allowed(body, service.Location) || !SameLand(body, service.Location))
                return false;
            Item shrine = service as Item;
            if (shrine != null)
                return GhostHelper.Shrine(shrine) && shrine.Visible && !shrine.Movable &&
                    (!body.Criminal || !Region.Find(shrine.Location, shrine.Map).IsPartOf(typeof(VillageRegion)));

            BaseVendor healer = service as BaseVendor;
            long generation;
            return healer != null && healer.Alive && !healer.Hidden && healer.AccessLevel == AccessLevel.Player &&
                (healer is BaseHealer ? ((BaseHealer)healer).AcceptsGhost(body, healer.Region) :
                (healer is NecromancerGuildmaster && ((NecromancerGuildmaster)healer).CanAttend(body))) &&
                (WorldActors.Resolve(healer, out generation) & (Capability.Heal | Capability.Controlled | Capability.Summon))
                    == Capability.Heal;
        }

        private bool Near(Point3D point, DateTime now)
        {
            return m_Goal != null && StandingSpots.Near(m_Map, point, m_Target, m_Goal is Item ? Ankhs.ResurrectRange : 6) &&
                Allowed(m_Body, point) && SameLand(m_Body, point);
        }

        private bool Find(DateTime now)
        {
            List<IEntity> options = new List<IEntity>();
            IPooledEnumerable people = m_Body.GetMobilesInRange(200);
            try
            {
                foreach (Mobile other in people)
                    if ((other is BaseHealer || other is NecromancerGuildmaster) && Service(m_Body, other))
                        options.Add(other);
            }
            finally
            {
                people.Free();
            }
            IPooledEnumerable items = m_Body.GetItemsInRange(200);
            try
            {
                foreach (Item item in items)
                    if (GhostHelper.Shrine(item) && Service(m_Body, item))
                        options.Add(item);
            }
            finally
            {
                items.Free();
            }
            if (options.Count == 0)
            {
                m_Look = now.AddSeconds(10);
                return false;
            }
            options.Sort(delegate(IEntity a, IEntity b)
            {
                int order = RoadGraph.Distance(a.Location, m_Body.Location).CompareTo(RoadGraph.Distance(b.Location, m_Body.Location));
                return order != 0 ? order : ((int)a.Serial).CompareTo((int)b.Serial);
            });
            m_Goal = options[m_Alternate % options.Count];
            m_Map = m_Body.Map;
            m_Expected = m_Body.Location;
            m_Target = m_Goal.Location;
            return true;
        }

        private void Miss(DateTime now)
        {
            m_Goal = null;
            m_Search = null;
            ++m_Alternate;
            m_Look = now.AddSeconds(4);
        }

        private bool Step(Direction direction, RoadGraph.Link wanted, DateTime now)
        {
            Map map = m_Body.Map;
            RoadGraph graph = RoadGraph.For(map);
            RoadGraph.Link step = graph == null ? null : graph.Probe(m_Body, m_Body.Location, direction, null);
            if (step == null || (wanted != null && step.End != wanted.End) || !Allowed(m_Body, step.End) ||
                !SameLand(m_Body, step.End) || RoadGraph.Occupied(map, step.End, m_Body) ||
                StandingSpots.Reserved(map, step.End, m_Resident, now))
                return false;
            if (step.Door != null)
            {
                if (wanted == null || !RoadGraph.PublicDoor(step.Door) || !m_Body.InRange(step.Door, 1) ||
                    !m_Body.CanSee(step.Door) || !step.Door.IsAccessibleTo(m_Body))
                    return false;
                m_Body.Use(step.Door);
                graph.Invalidate(step.End);
                return step.Door.Open;
            }
            m_Body.Direction = step.Heading;
            if (!m_Body.Move(step.Heading) || m_Body.Location != step.End || m_Body.Map != map)
                return false;
            if (wanted != null)
                m_Search.Path.Dequeue();
            m_Expected = step.End;
            return true;
        }

        private void Wander(DateTime now)
        {
            m_Next = now.AddSeconds(2);
            for (int i = 0; i < 8; ++i)
            {
                m_Direction = (m_Direction + 1) & 7;
                if (Step((Direction)m_Direction, null, now))
                    break;
            }
        }

        // Ghosts have no living AI binding, job or tile lease. Keep their only
        // journey inside the normal recovery turn, one native step at a time.
        internal sealed class ExitWalk
        {
            internal ResidentPortal.Crossing Gate;
            internal RoadGraph.Search Search;
            internal Point3D Expected;
            internal long Death;
            internal bool Crossing;
        }

        internal static bool PermitsExit(ResidentMobile body, ResidentRecord person, ResidentPortal.Crossing gate)
        {
            ExitWalk walk = body.GhostWalk;
            DateTime now = DateTime.UtcNow;
            return walk != null && walk.Crossing && person != null && walk.Death == person.DiedUtc &&
                walk.Expected == body.Location && Ready(body, person, now) &&
                (walk.Gate.Portal == gate.Portal || ResidentPortal.EquivalentStep(walk.Gate.Portal, gate.Portal)) &&
                DungeonRoad.Available(walk.Gate) && HuntingTrip.ExitAfterDeath(body, person, now) == walk.Gate &&
                ResidentPortal.Approach(gate, body, body.Location) &&
                !RoadGraph.Occupied(body.Map, gate.Entrance, body) &&
                !RoadGraph.Occupied(gate.To, gate.Exit, body) && !StandingSpots.Reserved(gate.To, gate.Exit, body, now);
        }

        private static bool WalkOut(ResidentMobile body, ResidentRecord person, DateTime now)
        {
            if (!Ready(body, person, now))
                return false;
            ResidentPortal.Crossing gate = HuntingTrip.ExitAfterDeath(body, person, now);
            if (gate == null)
                return false;
            ExitWalk walk = body.GhostWalk;
            if (walk == null)
            {
                Point3D stand;
                if (!StandingSpots.ApproachPoint(body, gate, now, out stand))
                    return false;
                walk = new ExitWalk { Gate = gate, Expected = body.Location, Death = person.DiedUtc,
                    Search = RoadGraph.Search.Passage(body, stand, delegate(Point3D p, DateTime t)
                    {
                        return StandingSpots.Available(body.Map, p, body, t) && ResidentPortal.Approach(gate, body, p);
                    }) };
                walk.Search.PublicDoorsOnly = true;
                body.GhostWalk = walk;
            }
            if (walk.Gate != gate || walk.Expected != body.Location || walk.Death != person.DiedUtc)
                return false;
            if (walk.Crossing)
                return ResidentPortal.Waiting(body);

            RoadGraph.Search route = walk.Search;
            if (!route.Finished)
                route.Advance(28, now);
            if (!route.Finished)
                return true;
            if (route.Path == null)
                return false;
            if (route.Path.Count == 0)
            {
                walk.Crossing = true;
                if (!PermitsExit(body, person, gate))
                    return false;
                if (gate.Use)
                    body.Use(gate.Portal);
                else
                {
                    body.Direction = body.GetDirectionTo(gate.Entrance);
                    body.Move(body.Direction);
                }
                return ResidentPortal.Waiting(body);
            }

            RoadGraph.Link wanted = route.Path.Peek();
            RoadGraph graph = RoadGraph.For(body.Map);
            RoadGraph.Link step = graph.Probe(body, body.Location, wanted.Heading, null);
            if (step == null || step.End != wanted.End || !Allowed(body, step.End) ||
                DungeonRoad.Area(body.Map, step.End) != DungeonRoad.Area(gate.From, gate.Entrance) ||
                RoadGraph.Occupied(body.Map, step.End, body) || StandingSpots.Reserved(body.Map, step.End, body, now))
                return false;
            if (step.Door != null)
            {
                if (!RoadGraph.PublicDoor(step.Door) || !body.InRange(step.Door, 1) ||
                    !body.CanSee(step.Door) || !step.Door.IsAccessibleTo(body))
                    return false;
                body.Use(step.Door);
                graph.Invalidate(step.End);
                return step.Door.Open;
            }
            body.Direction = step.Heading;
            if (!body.Move(step.Heading) || body.Location != step.End || body.Map != gate.From)
                return false;
            route.Path.Dequeue();
            walk.Expected = body.Location;
            return true;
        }

        // An arrival and an ordinary shrine movement callback can occur on
        // the same step. Only the still-bound death can be settled.
        internal static bool Attend(Mobile body, IEntity source)
        {
            ResidentMobile resident = body as ResidentMobile;
            ResidentRecord person = resident == null ? null : ResidentRegistry.ActiveProfile(resident);
            DateTime now = DateTime.UtcNow;
            if (!Ready(body, person, now) || !Service(body, source) ||
                !StandingSpots.Near(body.Map, body.Location, source.Location, source is Item ? Ankhs.ResurrectRange : 6) ||
                !body.InLOS(source) || !ResurrectionTarget.Fits(body, null))
                return false;
            BaseHealer healer = source as BaseHealer;
            if (healer != null && (!healer.InLOS(body) || !healer.AcceptsGhost(body, body.Region)))
                return false;
            if (resident == null)
            {
                CharacterClone copy = (CharacterClone)body;
                bool hardship = copy.Skills.Total > 2000 && Death.HasImmediatePenalty(copy);
                if (!copy.RaiseAt(copy.Memorial))
                    return false;
                if (hardship)
                    Death.Penalty(copy, true);
                copy.PlaySound(0x214);
                copy.FixedEffect(0x376A, 10, 16);
                return true;
            }
            RevivalTerms terms = new RevivalTerms(resident, 0);
            if (!terms.Revive(resident, null))
                return false;
            person.ReturnFees += terms.Gold;
            ResidentStats.Add(ResidentEvent.Healers, terms.Gold);
            person.ResumeUtc = Math.Max(person.ResumeUtc, now.AddSeconds(5).Ticks);
            ActorRoutine.Trace(resident, null, source is Item ? "return-shrine" : "return-healer");
            return true;
        }

        private void Advance(DateTime now)
        {
            ResidentRecord profile = m_Resident == null ? null : ResidentRegistry.ActiveProfile(m_Resident);
            if (!Ready(m_Body, profile, now))
                return;
            if (!m_Body.Warmode)
                m_Body.Warmode = true;

            if (m_Resident != null && m_Resident.GhostWalk != null)
            {
                if (!WalkOut(m_Resident, profile, now))
                {
                    ResidentPortal.Release(m_Resident);
                    m_Resident.GhostWalk = null;
                }
                return;
            }
            if (m_Goal == null && (now < m_Look || !Find(now)))
            {
                if (m_Resident == null || !WalkOut(m_Resident, profile, now))
                {
                    if (m_Resident != null)
                        m_Resident.GhostWalk = null;
                    Wander(now);
                }
                return;
            }

            if (m_Body.Map != m_Map || m_Body.Location != m_Expected ||
                m_Goal.Location != m_Target || !Service(m_Body, m_Goal))
            {
                Miss(now);
                return;
            }
            if (Near(m_Body.Location, now))
            {
                if (!Attend(m_Body, m_Goal))
                    Miss(now);
                return;
            }

            if (m_Search == null)
                m_Search = RoadGraph.Search.Aid(m_Body, m_Target, Near);
            if (!m_Search.Finished)
                m_Search.Advance(28, now);
            if (!m_Search.Finished)
                return;
            if (m_Search.Path == null || m_Search.Path.Count == 0)
            {
                Miss(now);
                return;
            }
            RoadGraph.Link next = m_Search.Path.Peek();
            if (!Step(next.Heading, next, now))
                Miss(now);
            else if (!m_Body.Alive && Near(m_Body.Location, now))
                Attend(m_Body, m_Goal);
        }
    }
}
