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
    class MoonSearch
    {
        public static void Initialize()
        {
            CommandSystem.Register(
                "magicgate",
                AccessLevel.Player,
                new CommandEventHandler(Moon_OnCommand)
            );
        }

        public static void Register(string command, AccessLevel access, CommandEventHandler handler)
        {
            CommandSystem.Register(command, access, handler);
        }

        [Usage("magicgate")]
        [Description("Directs a character to the nearest magical gate.")]
        public static void Moon_OnCommand(CommandEventArgs e)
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

            Item nearest = null;
            int distance = Int32.MaxValue;
            IPooledEnumerable nearby = from.GetItemsInRange(1000);
            try
            {
                foreach (Item lunar in nearby)
                {
                    if (!(lunar is GateMoon || lunar is moongates || lunar is Moongate)
                        || !GhostHelper.SameArea(from, lunar))
                        continue;

                    int current = HowFar(from.X, from.Y, lunar.X, lunar.Y);
                    if (current < distance)
                    {
                        nearest = lunar;
                        distance = current;
                    }
                }
            }
            finally
            {
                nearby.Free();
            }

            if (nearest != null)
                from.QuestArrow = new MoonArrow(from, nearest, distance * 2);
            else
                from.SendMessage("There is no nearby magical gate in this area!");
        }

        public static bool SameArea(Mobile from, Mobile healer)
        {
            return GhostHelper.SameArea(from, healer);
        }

        public static int HowFar(int x1, int y1, int x2, int y2)
        {
            int xDelta = Math.Abs(x1 - x2);
            int yDelta = Math.Abs(y1 - y2);
            return (int)(Math.Sqrt(Math.Pow(xDelta, 2) + Math.Pow(yDelta, 2)));
        }
    }

    public class MoonArrow : QuestArrow
    {
        private Mobile m_From;
        private Timer m_Timer;

        public MoonArrow(Mobile from, Mobile target, int range)
            : this(from, (IEntity)target, range) { }

        internal MoonArrow(Mobile from, IEntity target, int range)
            : base(from, target)
        {
            m_From = from;
            m_Timer = new MoonTimer(from, target, range, this);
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

    public class MoonTimer : Timer
    {
        private Mobile m_From;
        private IEntity m_Target;
        private DateTime m_Expires;
        private int m_Range;
        private int m_LastX = -1,
            m_LastY = -1;
        private QuestArrow m_Arrow;

        public MoonTimer(Mobile from, Mobile target, int range, QuestArrow arrow)
            : this(from, (IEntity)target, range, arrow) { }

        internal MoonTimer(Mobile from, IEntity target, int range, QuestArrow arrow)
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
    public class MoonCritter : BaseCreature
    {
        [Constructable]
        public MoonCritter()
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

        public MoonCritter(Serial serial)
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
