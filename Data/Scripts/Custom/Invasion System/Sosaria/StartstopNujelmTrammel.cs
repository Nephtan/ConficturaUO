using System;
using System.Collections;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Custom.Confictura;

namespace Server.Gumps
{
    public class StartStopNujelmtram : Gump
    {
        private Mobile m_Mobile;

        public StartStopNujelmtram(Mobile from)
            : base(0, 0)
        {
            m_Mobile = from;
            Closable = false;
            Dragable = true;

            AddPage(0);

            AddImage(112, 73, 39);
            AddButton(135, 123, 9804, 9806, 1, GumpButtonType.Reply, 1);
            AddButton(138, 194, 9804, 9806, 2, GumpButtonType.Reply, 2);
            AddButton(277, 311, 2453, 2455, 0, GumpButtonType.Reply, 0);
            AddLabel(216, 140, 0, "Start an Invasion");
            AddLabel(218, 208, 0, "Stop an Invasion");
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            if (info == null || !InvasionWave.Authorized(state, m_Mobile))
                return;

            Mobile from = state.Mobile;
            switch (info.ButtonID)
            {
                case 0:
                {
                    from.CloseGump(typeof(StartStopNujelmtram));
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 1:
                {
                    InvasionWave wave = new InvasionWave("NujelmSosaria");
                    Point3D loc = new Point3D(568, 1311, 0);
                    WayPoint point = wave.CreateWayPoint();
                    WayPoint point1 = wave.CreateWayPoint();
                    WayPoint point2 = wave.CreateWayPoint();
                    //WayPoint point3 = new WayPoint();

                    point.Name = "NujelmInvasionSosaria";
                    point1.Name = "NujelmInvasionSosaria";
                    point2.Name = "NujelmInvasionSosaria";

                    Spawner spawner1 = wave.CreateSpawner(1, 1440, 1441, 0, 6, "HeadlessOne");
                    spawner1.MoveToWorld(new Point3D(950, 284, -90), Map.Sosaria);
                    spawner1.WayPoint = point;
                    point.MoveToWorld(new Point3D(950, 265, -90), Map.Sosaria);
                    point.NextPoint = point2;
                    point2.MoveToWorld(new Point3D(950, 275, -90), Map.Sosaria);
                    spawner1.Name = "NujelmInvasionSosaria";
                    spawner1.Respawn();

                    Spawner spawner2 = wave.CreateSpawner(1, 1440, 1441, 0, 6, "Mongbat");
                    spawner2.MoveToWorld(new Point3D(952, 284, -90), Map.Sosaria);
                    spawner2.WayPoint = point1;
                    point1.MoveToWorld(new Point3D(952, 265, -90), Map.Sosaria);
                    spawner2.Name = "NujelmInvasionSosaria";
                    spawner2.Respawn();

                    Spawner spawner3 = wave.CreateSpawner(1, 1440, 1441, 0, 6, "Skeleton");
                    spawner3.MoveToWorld(new Point3D(950, 244, -90), Map.Sosaria);
                    spawner3.WayPoint = point;
                    spawner3.Name = "NujelmInvasionSosaria";
                    spawner3.Respawn();

                    Spawner spawner4 = wave.CreateSpawner(1, 1440, 1441, 0, 6, "Shade");
                    spawner4.MoveToWorld(new Point3D(952, 244, -90), Map.Sosaria);
                    spawner4.WayPoint = point1;
                    spawner4.Name = "NujelmInvasionSosaria";
                    spawner4.Respawn();

                    World.Broadcast(33, true, "Nujel'm Sosaria is under invasion.");
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 2:
                {
                    if (!InvasionWave.Stop("NujelmSosaria"))
                    {
                        from.SendMessage("No active invasion is registered here.");
                        from.SendGump(new CityInvasion(from));
                        break;
                    }

                    World.Broadcast(
                        33,
                        true,
                        "Nujel'm Sosaria's invasion was successfully beaten back. No more invaders are left in the city."
                    );
                    from.SendGump(new CityInvasion(from));
                    break;
                }
            }
        }
    }
}
