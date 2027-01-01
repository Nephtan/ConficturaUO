using System;
using System.Collections;
using System.Collections.Generic;
using System.ComponentModel;
using System.Xml;
using Server;
using Server.Commands;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Mobiles;
using Server.Spells;

namespace Server.Regions
{
    public class GuardedRegion : BaseRegion
    {
        private static object[] m_GuardParams = new object[1];
        private Type m_GuardType;
        private bool m_Disabled;

        public bool Disabled
        {
            get { return m_Disabled; }
            set { m_Disabled = value; }
        }

        public virtual bool IsDisabled()
        {
            return m_Disabled;
        }

        public static void Initialize()
        {
            CommandSystem.Register(
                "CheckGuarded",
                AccessLevel.GameMaster,
                new CommandEventHandler(CheckGuarded_OnCommand)
            );
            CommandSystem.Register(
                "SetGuarded",
                AccessLevel.Administrator,
                new CommandEventHandler(SetGuarded_OnCommand)
            );
            CommandSystem.Register(
                "ToggleGuarded",
                AccessLevel.Administrator,
                new CommandEventHandler(ToggleGuarded_OnCommand)
            );
        }

        [Usage("CheckGuarded")]
        [Description("Returns a value indicating if the current region is guarded or not.")]
        private static void CheckGuarded_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;
            GuardedRegion reg = (GuardedRegion)from.Region.GetRegion(typeof(GuardedRegion));

            if (reg == null)
                from.SendMessage("You are not in a guardable region.");
            else if (reg.Disabled)
                from.SendMessage("The guards in this region have been disabled.");
            else
                from.SendMessage("This region is actively guarded.");
        }

        [Usage("SetGuarded <true|false>")]
        [Description("Enables or disables guards for the current region.")]
        private static void SetGuarded_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (e.Length == 1)
            {
                GuardedRegion reg = (GuardedRegion)from.Region.GetRegion(typeof(GuardedRegion));

                if (reg == null)
                {
                    from.SendMessage("You are not in a guardable region.");
                }
                else
                {
                    reg.Disabled = !e.GetBoolean(0);

                    if (reg.Disabled)
                        from.SendMessage("The guards in this region have been disabled.");
                    else
                        from.SendMessage("The guards in this region have been enabled.");
                }
            }
            else
            {
                from.SendMessage("Format: SetGuarded <true|false>");
            }
        }

        [Usage("ToggleGuarded")]
        [Description("Toggles the state of guards for the current region.")]
        private static void ToggleGuarded_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;
            GuardedRegion reg = (GuardedRegion)from.Region.GetRegion(typeof(GuardedRegion));

            if (reg == null)
            {
                from.SendMessage("You are not in a guardable region.");
            }
            else
            {
                reg.Disabled = !reg.Disabled;

                if (reg.Disabled)
                    from.SendMessage("The guards in this region have been disabled.");
                else
                    from.SendMessage("The guards in this region have been enabled.");
            }
        }

        public static GuardedRegion Disable(GuardedRegion reg)
        {
            reg.Disabled = true;
            return reg;
        }

        public virtual bool AllowReds
        {
            get { return Core.AOS; }
        }

        public virtual bool CheckVendorAccess(BaseVendor vendor, Mobile from)
        {
            if (from.AccessLevel >= AccessLevel.GameMaster || IsDisabled())
                return true;

            return (from.Kills < 5);
        }

        public virtual Type DefaultGuardType
        {
            get
            {
                if (this.Map == Map.Underworld || this.Map == Map.SerpentIsland)
                    return typeof(TownGuards);
                else
                    return typeof(TownGuards);
            }
        }

        // Existing constructor
        public GuardedRegion(XmlElement xml, Map map, Region parent)
            : base(xml, map, parent)
        {
            XmlElement el = xml["guards"];

            if (ReadType(el, "type", ref m_GuardType, false))
            {
                if (!typeof(Mobile).IsAssignableFrom(m_GuardType))
                {
                    Console.WriteLine("Invalid guard type for region '{0}'", this);
                    m_GuardType = DefaultGuardType;
                }
            }
            else
            {
                m_GuardType = DefaultGuardType;
            }

            bool disabled = false;
            if (ReadBoolean(el, "disabled", ref disabled, false))
                this.Disabled = disabled;
        }

        // New constructor
        public GuardedRegion(string name, Map map, int priority, Rectangle3D[] area)
            : base(name, map, priority, area)
        {
            m_GuardType = DefaultGuardType;
        }

        public GuardedRegion(string name, Map map, int priority, params Rectangle2D[] area)
            : base(name, map, priority, area)
        {
            m_GuardType = DefaultGuardType;
        }

        public override bool OnBeginSpellCast(Mobile m, ISpell s)
        {
            if (!IsDisabled() && !s.OnCastInTown(this))
            {
                m.SendLocalizedMessage(500946); // You cannot cast this in town!
                return false;
            }

            return base.OnBeginSpellCast(m, s);
        }

        public override bool AllowHousing(Mobile from, Point3D p)
        {
            return false;
        }

        // City dues buy call dispatch only. IsDisabled also governs staff, spells and vendors.
        private bool CityWatch
        {
            get { return this is PlayerCityRegion || this is CityMarketRegion; }
        }

        private bool WatchEnabled
        {
            get
            {
                if (IsDisabled())
                    return false;

                if (!CityWatch)
                    return true;

                CityManagementStone stone = this is PlayerCityRegion
                    ? ((PlayerCityRegion)this).Stone
                    : ((CityMarketRegion)this).Stone;
                return Registered && stone != null && !stone.Deleted && stone.Level >= 3 && stone.IsGuarded;
            }
        }

        private bool TryPatrol(Mobile focus)
        {
            if (!IsGuardCandidate(focus))
                return false;

            IPooledEnumerable nearby = focus.GetMobilesInRange(8);
            try
            {
                foreach (Mobile mobile in nearby)
                {
                    TownGuards guard = mobile as TownGuards;
                    if (guard == null || guard.Deleted || !guard.Alive || guard.IsDeadBondedPet
                        || guard.Region != this || guard.Hidden || guard.Frozen || guard.Paralyzed
                        || guard.Controlled || guard.ControlMaster != null || guard.Summoned
                        || guard.SummonMaster != null || guard.IsStabled || guard.BardPacified
                        || guard.BardProvoked || guard.AIObject == null || guard.FocusMob != null
                        || guard.Combatant != null || !guard.CanBeHarmful(focus, false))
                        continue;

                    // IsEnemy checks visibility, disguise and jurisdiction, and can start combat.
                    if (!guard.IsEnemy(focus))
                        continue;

                    guard.Combatant = focus;
                    if (guard.Combatant != focus)
                        continue;

                    guard.AIObject.Action = ActionType.Combat;
                    return true;
                }
            }
            finally
            {
                nearby.Free();
            }

            return false;
        }

        private bool Dispatch(Mobile focus)
        {
            if (CityWatch)
                return TryPatrol(focus);

            MakeGuard(focus);
            return true;
        }

        public override void MakeGuard(Mobile focus)
        {
            if (CityWatch)
            {
                TryPatrol(focus);
                return;
            }

            TownGuards useGuard = null;

            IPooledEnumerable eable = focus.GetMobilesInRange(8);
            foreach (Mobile m in eable)
            {
                if (m is TownGuards)
                {
                    TownGuards g = (TownGuards)m;

                    if (g.FocusMob == null) // idling
                    {
                        useGuard = g;
                        break;
                    }
                }
            }

            eable.Free();

            if (useGuard == null)
            {
                m_GuardParams[0] = focus;

                try
                {
                    Activator.CreateInstance(m_GuardType, m_GuardParams);
                }
                catch { }
            }
            else
                useGuard.FocusMob = focus;
        }

        public override void OnEnter(Mobile m)
        {
            if (IsDisabled())
                return;

            if (!AllowReds && m.Kills >= 5)
                CheckGuardCandidate(m);
        }

        public override void OnExit(Mobile m)
        {
            if (CityWatch)
                ClearCandidate(m, false);
        }

        public override void OnSpeech(SpeechEventArgs args)
        {
            base.OnSpeech(args);

            if (IsDisabled())
                return;

            if (args.Mobile.Alive && args.HasKeyword(0x0007)) // *guards*
                CallGuards(args.Mobile.Location, args.Mobile);
        }

        public override void OnAggressed(Mobile aggressor, Mobile aggressed, bool criminal)
        {
            base.OnAggressed(aggressor, aggressed, criminal);

            if (!IsDisabled() && aggressor != aggressed && criminal)
                CheckGuardCandidate(aggressor);
        }

        public override void OnGotBeneficialAction(Mobile helper, Mobile helped)
        {
            base.OnGotBeneficialAction(helper, helped);

            if (IsDisabled())
                return;

            int noto = Notoriety.Compute(helper, helped);

            if (helper != helped && (noto == Notoriety.Criminal || noto == Notoriety.Murderer))
                CheckGuardCandidate(helper);
        }

        public override void OnCriminalAction(Mobile m, bool message)
        {
            base.OnCriminalAction(m, message);

            if (!IsDisabled())
                CheckGuardCandidate(m);
        }

        private Dictionary<Mobile, GuardTimer> m_GuardCandidates =
            new Dictionary<Mobile, GuardTimer>();

        public void CheckGuardCandidate(Mobile m)
        {
            if (IsDisabled())
                return;

            if (IsGuardCandidate(m))
            {
                GuardTimer timer = null;
                m_GuardCandidates.TryGetValue(m, out timer);

                if (timer == null)
                {
                    timer = new GuardTimer(m, m_GuardCandidates);
                    timer.Start();

                    m_GuardCandidates[m] = timer;
                    m.SendLocalizedMessage(502275); // Guards can now be called on you!

                    Map map = m.Map;

                    if (map != null)
                    {
                        Mobile fakeCall = null;
                        double prio = 0.0;

                        IPooledEnumerable eable = m.GetMobilesInRange(8);
                        try
                        {
                            foreach (Mobile v in eable)
                            {
                                if (
                                    !v.Player
                                    && v != m
                                    && (!CityWatch || (v.Alive && v.Region == this && !ResidentRegistry.IsBody(v)))
                                    && !IsGuardCandidate(v)
                                    && (
                                        (v is BaseCreature)
                                            ? ((BaseCreature)v).IsHumanInTown()
                                            : (v.Body.IsHuman && v.Region.IsPartOf(this))
                                    )
                                )
                                {
                                    double dist = m.GetDistanceToSqrt(v);

                                    if (fakeCall == null || dist < prio)
                                    {
                                        fakeCall = v;
                                        prio = dist;
                                    }
                                }
                            }
                        }
                        finally
                        {
                            eable.Free();
                        }

                        if (fakeCall != null)
                        {
                            fakeCall.Say(
                                Utility.RandomList(
                                    1007037,
                                    501603,
                                    1013037,
                                    1013038,
                                    1013039,
                                    1013041,
                                    1013042,
                                    1013043,
                                    1013052
                                )
                            );
                            if (Dispatch(m))
                                ClearCandidate(m, true);
                        }
                    }
                }
                else
                {
                    timer.Stop();
                    timer.Start();
                }
            }
        }

        private void ClearCandidate(Mobile m, bool notify)
        {
            GuardTimer timer;
            if (m_GuardCandidates.TryGetValue(m, out timer))
            {
                timer.Stop();
                m_GuardCandidates.Remove(m);
            }

            if (notify)
                m.SendLocalizedMessage(502276); // Guards can no longer be called on you.
        }

        public void CallGuards(Point3D p)
        {
            CallGuards(p, null);
        }

        private void CallGuards(Point3D p, Mobile caller)
        {
            if (!WatchEnabled || (CityWatch && caller != null && caller.Region != this))
                return;

            IPooledEnumerable eable = Map.GetMobilesInRange(p, 14);
            bool waiting = false;
            try
            {
                foreach (Mobile m in eable)
                {
                    if (!IsGuardCandidate(m)
                        || !((!AllowReds && m.Kills >= 5 && m.Region.IsPartOf(this))
                            || m_GuardCandidates.ContainsKey(m)))
                        continue;

                    // Leave a missed report eligible for the rest of its existing 15-second window.
                    if (!Dispatch(m))
                    {
                        waiting = true;
                        continue;
                    }

                    ClearCandidate(m, true);
                    return;
                }
            }
            finally
            {
                eable.Free();
            }

            if (waiting && caller != null)
                caller.SendMessage("No guard is available.");
        }

        public bool IsGuardCandidate(Mobile m)
        {
            if (
                m == null
                || m.Deleted
                || m is TownGuards
                || (CityWatch && (m.Region != this || m.Map != Map))
                || !m.Alive
                || m.AccessLevel > AccessLevel.Player
                || m.Blessed
                || (m is BaseCreature && ((BaseCreature)m).Blessed)
                || !WatchEnabled
            )
                return false;

            return (!AllowReds && m.Kills >= 5) || m.Criminal;
        }

        private class GuardTimer : Timer
        {
            private Mobile m_Mobile;
            private Dictionary<Mobile, GuardTimer> m_Table;

            public GuardTimer(Mobile m, Dictionary<Mobile, GuardTimer> table)
                : base(TimeSpan.FromSeconds(15.0))
            {
                Priority = TimerPriority.TwoFiftyMS;

                m_Mobile = m;
                m_Table = table;
            }

            protected override void OnTick()
            {
                if (m_Table.ContainsKey(m_Mobile))
                {
                    m_Table.Remove(m_Mobile);
                    m_Mobile.SendLocalizedMessage(502276); // Guards can no longer be called on you.
                }
            }
        }
    }
}
