using System;
using System.Collections;
using System.Collections.Generic;
using Server;
using Server.Accounting;
using Server.Commands;
using Server.Commands.Generic;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Network;
using Server.Regions;

namespace Server.Misc
{
    class CorpseSearch
    {
        public static void Initialize()
        {
            CommandSystem.Register(
                "corpse",
                AccessLevel.Player,
                new CommandEventHandler(Corpse_OnCommand)
            );
        }

        public static void Register(string command, AccessLevel access, CommandEventHandler handler)
        {
            CommandSystem.Register(command, access, handler);
        }

        [Usage("corpse")]
        [Description("Directs a character to their corpse.")]
        public static void Corpse_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!from.Alive)
            {
                from.SendMessage("You are dead and cannot do that!");
                return;
            }

            Map map = from.Map;

            if (map == null)
                return;

            Corpse nearest = null;
            int distance = Int32.MaxValue;
            List<Corpse> empty = new List<Corpse>();
            IPooledEnumerable nearby = from.GetItemsInRange(1000);
            try
            {
                foreach (Item item in nearby)
                {
                    Corpse body = item as Corpse;
                    if (body == null || body.Deleted || body.Owner != from)
                        continue;

                    if (body.Items.Count == 0)
                    {
                        empty.Add(body);
                        continue;
                    }

                    if (!GhostHelper.SameArea(from, body))
                        continue;

                    int current = GhostHelper.HowFar(from.X, from.Y, body.X, body.Y);
                    if (current < distance)
                    {
                        nearest = body;
                        distance = current;
                    }
                }
            }
            finally
            {
                nearby.Free();
            }

            // An unreachable corpse can still contain the player's belongings.
            foreach (Corpse body in empty)
            {
                if (!body.Deleted && body.Owner == from && body.EmptyAndSettled && !body.AwaitingClaim)
                    body.Delete();
            }

            if (nearest != null && !nearest.Deleted)
                from.QuestArrow = new CorpseArrow(from, nearest, distance * 2);
            else
                from.SendMessage("You have no nearby corpse in this area!");
        }
    }

    class CorpseClear
    {
        public static void Initialize()
        {
            CommandSystem.Register(
                "corpseclear",
                AccessLevel.Player,
                new CommandEventHandler(Corpse_OnCommand)
            );
        }

        public static void Register(string command, AccessLevel access, CommandEventHandler handler)
        {
            CommandSystem.Register(command, access, handler);
        }

        [Usage("corpseclear")]
        [Description("Clears your empty corpses from boats once all items have been taken.")]
        public static void Corpse_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!from.Alive)
            {
                from.SendMessage("You are dead and cannot do that!");
                return;
            }

            Map map = from.Map;

            if (map == null)
                return;

            ArrayList targets = new ArrayList();
            foreach (Item body in World.Items.Values)
                if (body is Corpse)
                {
                    Corpse cadaver = (Corpse)body;
                    if (!cadaver.Deleted && cadaver.Owner == from && cadaver.EmptyAndSettled &&
                        !cadaver.AwaitingClaim && Server.Misc.Worlds.ItemOnBoat(body))
                        targets.Add(cadaver);
                }
            for (int i = 0; i < targets.Count; ++i)
            {
                Item cadavers = (Item)targets[i];
                cadavers.Delete();
            }

            if (targets.Count == 0)
                from.SendMessage("You have no empty corpses to clear from boats.");
            else
                from.SendMessage("Your corpses deleted near boats: {0}.", targets.Count);
        }
    }

    public class CorpseArrow : QuestArrow
    {
        private Mobile m_From;
        private Timer m_Timer;

        public CorpseArrow(Mobile from, Mobile target, int range)
            : this(from, (IEntity)target, range) { }

        internal CorpseArrow(Mobile from, IEntity target, int range)
            : base(from, target)
        {
            m_From = from;
            m_Timer = new CorpseTimer(from, target, range, this);
            m_Timer.Start();
        }

        public override void OnClick(bool rightClick)
        {
            if (rightClick)
            {
                m_From = null;
                Stop();
            }
        }

        public override void OnStop()
        {
            m_Timer.Stop();
        }
    }

    public class CorpseTimer : Timer
    {
        private Mobile m_From;
        private IEntity m_Target;
        private DateTime m_Expires;
        private int m_Range;
        private int m_LastX = -1,
            m_LastY = -1;
        private QuestArrow m_Arrow;

        public CorpseTimer(Mobile from, Mobile target, int range, QuestArrow arrow)
            : this(from, (IEntity)target, range, arrow) { }

        internal CorpseTimer(Mobile from, IEntity target, int range, QuestArrow arrow)
            : base(TimeSpan.FromSeconds(0.25), TimeSpan.FromSeconds(2.5))
        {
            m_From = from;
            m_Target = target;
            m_Expires = target is Item ? DateTime.UtcNow.AddMinutes(10) : DateTime.MaxValue;
            m_Range = range;

            m_Arrow = arrow;
        }

        protected override void OnTick()
        {
            if (!m_Arrow.Running)
            {
                Stop();
                return;
            }
            else if (
                m_From.NetState == null
                || !m_From.Alive
                || m_From.Deleted
                || DateTime.UtcNow >= m_Expires
                || !GhostHelper.SameArea(m_From, m_Target)
                || !m_From.InRange(m_Target.Location, m_Range)
                || (m_Target is Corpse && (((Corpse)m_Target).Owner != m_From
                    || ((Corpse)m_Target).Items.Count == 0))
            )
            {
                m_Arrow.Stop();
                Stop();
                return;
            }

            if (m_LastX != m_Target.X || m_LastY != m_Target.Y)
            {
                m_LastX = m_Target.X;
                m_LastY = m_Target.Y;

                m_Arrow.Update();
            }
        }
    }
}

namespace Server.Mobiles
{
    [CorpseName("target")]
    public class CorpseCritter : BaseCreature
    {
        [Constructable]
        public CorpseCritter()
            : base(AIType.AI_Animal, FightMode.Aggressor, 10, 1, 0.2, 0.4)
        {
            Name = "target";
            Body = 0;
            BaseSoundID = 0;
            Hidden = true;
            CantWalk = true;
            Timer.DelayCall(TimeSpan.FromMinutes(10.0), new TimerCallback(Delete));

            SetSkill(SkillName.Hiding, 500.0);
            SetSkill(SkillName.Stealth, 500.0);
        }

        public override bool DeleteCorpseOnDeath
        {
            get { return true; }
        }

        public CorpseCritter(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            Timer.DelayCall(TimeSpan.FromSeconds(1.0), new TimerCallback(Delete));
        }
    }
}
