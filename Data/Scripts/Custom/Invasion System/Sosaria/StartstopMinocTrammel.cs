using System;
using System.Collections;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Custom.Confictura;
using Server.Regions;

namespace Server.Gumps
{
    public class StartStopMinoctram : Gump
    {
        public static readonly bool DummyMessage = false;

        private Mobile m_Mobile;

        public StartStopMinoctram(Mobile from)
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
                    from.CloseGump(typeof(StartStopMinoctram));
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 1:
                {
                    InvasionWave wave = new InvasionWave("MinocSosaria");
                    Point3D loc = new Point3D(568, 1311, 0);

                    WayPoint point = wave.CreateWayPoint();
                    WayPoint point1 = wave.CreateWayPoint();
                    WayPoint point2 = wave.CreateWayPoint();
                    WayPoint point3 = wave.CreateWayPoint();
                    WayPoint point4 = wave.CreateWayPoint();
                    WayPoint point5 = wave.CreateWayPoint();
                    WayPoint point6 = wave.CreateWayPoint();
                    WayPoint point7 = wave.CreateWayPoint();
                    WayPoint point8 = wave.CreateWayPoint();
                    WayPoint point9 = wave.CreateWayPoint();

                    WayPoint point10 = wave.CreateWayPoint();
                    WayPoint point11 = wave.CreateWayPoint();
                    WayPoint point12 = wave.CreateWayPoint();
                    WayPoint point13 = wave.CreateWayPoint();
                    WayPoint point14 = wave.CreateWayPoint();
                    WayPoint point15 = wave.CreateWayPoint();
                    WayPoint point16 = wave.CreateWayPoint();
                    WayPoint point17 = wave.CreateWayPoint();
                    WayPoint point18 = wave.CreateWayPoint();
                    WayPoint point19 = wave.CreateWayPoint();

                    WayPoint point20 = wave.CreateWayPoint();
                    WayPoint point21 = wave.CreateWayPoint();
                    WayPoint point22 = wave.CreateWayPoint();
                    WayPoint point23 = wave.CreateWayPoint();
                    WayPoint point24 = wave.CreateWayPoint();
                    WayPoint point25 = wave.CreateWayPoint();
                    WayPoint point26 = wave.CreateWayPoint();
                    WayPoint point27 = wave.CreateWayPoint();
                    WayPoint point28 = wave.CreateWayPoint();
                    WayPoint point29 = wave.CreateWayPoint();

                    WayPoint point30 = wave.CreateWayPoint();
                    WayPoint point31 = wave.CreateWayPoint();
                    WayPoint point32 = wave.CreateWayPoint();
                    WayPoint point33 = wave.CreateWayPoint();
                    WayPoint point34 = wave.CreateWayPoint();
                    WayPoint point35 = wave.CreateWayPoint();
                    WayPoint point36 = wave.CreateWayPoint();
                    WayPoint point37 = wave.CreateWayPoint();
                    WayPoint point38 = wave.CreateWayPoint();
                    WayPoint point39 = wave.CreateWayPoint();

                    WayPoint point40 = wave.CreateWayPoint();
                    WayPoint point41 = wave.CreateWayPoint();
                    WayPoint point42 = wave.CreateWayPoint();
                    WayPoint point43 = wave.CreateWayPoint();
                    WayPoint point44 = wave.CreateWayPoint();
                    WayPoint point45 = wave.CreateWayPoint();
                    WayPoint point46 = wave.CreateWayPoint();
                    WayPoint point47 = wave.CreateWayPoint();
                    WayPoint point48 = wave.CreateWayPoint();
                    WayPoint point49 = wave.CreateWayPoint();

                    WayPoint point50 = wave.CreateWayPoint();
                    WayPoint point51 = wave.CreateWayPoint();
                    WayPoint point52 = wave.CreateWayPoint();
                    WayPoint point53 = wave.CreateWayPoint();
                    WayPoint point54 = wave.CreateWayPoint();
                    WayPoint point55 = wave.CreateWayPoint();
                    WayPoint point56 = wave.CreateWayPoint();
                    WayPoint point57 = wave.CreateWayPoint();
                    WayPoint point58 = wave.CreateWayPoint();
                    WayPoint point59 = wave.CreateWayPoint();

                    WayPoint point60 = wave.CreateWayPoint();
                    WayPoint point61 = wave.CreateWayPoint();
                    WayPoint point62 = wave.CreateWayPoint();
                    WayPoint point63 = wave.CreateWayPoint();
                    WayPoint point64 = wave.CreateWayPoint();
                    WayPoint point65 = wave.CreateWayPoint();
                    WayPoint point66 = wave.CreateWayPoint();
                    WayPoint point67 = wave.CreateWayPoint();
                    WayPoint point68 = wave.CreateWayPoint();
                    WayPoint point69 = wave.CreateWayPoint();

                    WayPoint point70 = wave.CreateWayPoint();
                    WayPoint point71 = wave.CreateWayPoint();
                    WayPoint point72 = wave.CreateWayPoint();
                    WayPoint point73 = wave.CreateWayPoint();
                    WayPoint point74 = wave.CreateWayPoint();
                    WayPoint point75 = wave.CreateWayPoint();
                    WayPoint point76 = wave.CreateWayPoint();
                    WayPoint point77 = wave.CreateWayPoint();
                    WayPoint point78 = wave.CreateWayPoint();
                    WayPoint point79 = wave.CreateWayPoint();
                    WayPoint point80 = wave.CreateWayPoint();
                    WayPoint point81 = wave.CreateWayPoint();

                    WayPoint point82 = wave.CreateWayPoint();
                    WayPoint point83 = wave.CreateWayPoint();
                    WayPoint point84 = wave.CreateWayPoint();
                    WayPoint point85 = wave.CreateWayPoint();
                    WayPoint point86 = wave.CreateWayPoint();
                    WayPoint point87 = wave.CreateWayPoint();
                    WayPoint point88 = wave.CreateWayPoint();
                    WayPoint point89 = wave.CreateWayPoint();
                    WayPoint point90 = wave.CreateWayPoint();
                    WayPoint point91 = wave.CreateWayPoint();
                    WayPoint point92 = wave.CreateWayPoint();
                    WayPoint point93 = wave.CreateWayPoint();

                    WayPoint point94 = wave.CreateWayPoint();
                    WayPoint point95 = wave.CreateWayPoint();
                    WayPoint point96 = wave.CreateWayPoint();
                    WayPoint point97 = wave.CreateWayPoint();
                    WayPoint point98 = wave.CreateWayPoint();
                    WayPoint point99 = wave.CreateWayPoint();
                    WayPoint point100 = wave.CreateWayPoint();
                    WayPoint point101 = wave.CreateWayPoint();
                    WayPoint point102 = wave.CreateWayPoint();
                    WayPoint point103 = wave.CreateWayPoint();
                    WayPoint point104 = wave.CreateWayPoint();
                    WayPoint point105 = wave.CreateWayPoint();

                    WayPoint point106 = wave.CreateWayPoint();
                    WayPoint point107 = wave.CreateWayPoint();
                    WayPoint point108 = wave.CreateWayPoint();
                    WayPoint point109 = wave.CreateWayPoint();
                    WayPoint point110 = wave.CreateWayPoint();
                    WayPoint point111 = wave.CreateWayPoint();
                    WayPoint point112 = wave.CreateWayPoint();
                    WayPoint point113 = wave.CreateWayPoint();
                    WayPoint point114 = wave.CreateWayPoint();
                    WayPoint point115 = wave.CreateWayPoint();
                    WayPoint point116 = wave.CreateWayPoint();
                    WayPoint point117 = wave.CreateWayPoint();
                    WayPoint point118 = wave.CreateWayPoint();
                    WayPoint point119 = wave.CreateWayPoint();
                    WayPoint point120 = wave.CreateWayPoint();

                    point.Name = "MinocInvasionSosaria";
                    point1.Name = "MinocInvasionSosaria";
                    point2.Name = "MinocInvasionSosaria";
                    point3.Name = "MinocInvasionSosaria";
                    point4.Name = "MinocInvasionSosaria";
                    point5.Name = "MinocInvasionSosaria";
                    point6.Name = "MinocInvasionSosaria";
                    point7.Name = "MinocInvasionSosaria";
                    point8.Name = "MinocInvasionSosaria";
                    point9.Name = "MinocInvasionSosaria";

                    point10.Name = "MinocInvasionSosaria";
                    point11.Name = "MinocInvasionSosaria";
                    point12.Name = "MinocInvasionSosaria";
                    point13.Name = "MinocInvasionSosaria";
                    point14.Name = "MinocInvasionSosaria";
                    point15.Name = "MinocInvasionSosaria";
                    point16.Name = "MinocInvasionSosaria";
                    point17.Name = "MinocInvasionSosaria";
                    point18.Name = "MinocInvasionSosaria";
                    point19.Name = "MinocInvasionSosaria";

                    point20.Name = "MinocInvasionSosaria";
                    point21.Name = "MinocInvasionSosaria";
                    point22.Name = "MinocInvasionSosaria";
                    point23.Name = "MinocInvasionSosaria";
                    point24.Name = "MinocInvasionSosaria";
                    point25.Name = "MinocInvasionSosaria";
                    point26.Name = "MinocInvasionSosaria";
                    point27.Name = "MinocInvasionSosaria";
                    point28.Name = "MinocInvasionSosaria";
                    point29.Name = "MinocInvasionSosaria";

                    point30.Name = "MinocInvasionSosaria";
                    point31.Name = "MinocInvasionSosaria";
                    point32.Name = "MinocInvasionSosaria";
                    point33.Name = "MinocInvasionSosaria";
                    point34.Name = "MinocInvasionSosaria";
                    point35.Name = "MinocInvasionSosaria";
                    point36.Name = "MinocInvasionSosaria";
                    point37.Name = "MinocInvasionSosaria";
                    point38.Name = "MinocInvasionSosaria";
                    point39.Name = "MinocInvasionSosaria";

                    point40.Name = "MinocInvasionSosaria";
                    point41.Name = "MinocInvasionSosaria";
                    point42.Name = "MinocInvasionSosaria";
                    point43.Name = "MinocInvasionSosaria";
                    point44.Name = "MinocInvasionSosaria";
                    point45.Name = "MinocInvasionSosaria";
                    point46.Name = "MinocInvasionSosaria";
                    point47.Name = "MinocInvasionSosaria";
                    point48.Name = "MinocInvasionSosaria";
                    point49.Name = "MinocInvasionSosaria";

                    point50.Name = "MinocInvasionSosaria";
                    point51.Name = "MinocInvasionSosaria";
                    point52.Name = "MinocInvasionSosaria";
                    point53.Name = "MinocInvasionSosaria";
                    point54.Name = "MinocInvasionSosaria";
                    point55.Name = "MinocInvasionSosaria";
                    point56.Name = "MinocInvasionSosaria";
                    point57.Name = "MinocInvasionSosaria";
                    point58.Name = "MinocInvasionSosaria";
                    point59.Name = "MinocInvasionSosaria";

                    point60.Name = "MinocInvasionSosaria";
                    point61.Name = "MinocInvasionSosaria";
                    point62.Name = "MinocInvasionSosaria";
                    point63.Name = "MinocInvasionSosaria";
                    point64.Name = "MinocInvasionSosaria";
                    point65.Name = "MinocInvasionSosaria";
                    point66.Name = "MinocInvasionSosaria";
                    point67.Name = "MinocInvasionSosaria";
                    point68.Name = "MinocInvasionSosaria";
                    point69.Name = "MinocInvasionSosaria";

                    point70.Name = "MinocInvasionSosaria";
                    point71.Name = "MinocInvasionSosaria";
                    point72.Name = "MinocInvasionSosaria";
                    point73.Name = "MinocInvasionSosaria";
                    point74.Name = "MinocInvasionSosaria";
                    point75.Name = "MinocInvasionSosaria";
                    point76.Name = "MinocInvasionSosaria";
                    point77.Name = "MinocInvasionSosaria";
                    point78.Name = "MinocInvasionSosaria";
                    point79.Name = "MinocInvasionSosaria";
                    point80.Name = "MinocInvasionSosaria";
                    point81.Name = "MinocInvasionSosaria";

                    point82.Name = "MinocInvasionSosaria";
                    point83.Name = "MinocInvasionSosaria";
                    point84.Name = "MinocInvasionSosaria";
                    point85.Name = "MinocInvasionSosaria";
                    point86.Name = "MinocInvasionSosaria";
                    point87.Name = "MinocInvasionSosaria";
                    point88.Name = "MinocInvasionSosaria";
                    point89.Name = "MinocInvasionSosaria";
                    point90.Name = "MinocInvasionSosaria";
                    point91.Name = "MinocInvasionSosaria";
                    point92.Name = "MinocInvasionSosaria";
                    point93.Name = "MinocInvasionSosaria";

                    point94.Name = "MinocInvasionSosaria";
                    point95.Name = "MinocInvasionSosaria";
                    point96.Name = "MinocInvasionSosaria";
                    point97.Name = "MinocInvasionSosaria";
                    point98.Name = "MinocInvasionSosaria";
                    point99.Name = "MinocInvasionSosaria";
                    point100.Name = "MinocInvasionSosaria";
                    point101.Name = "MinocInvasionSosaria";
                    point102.Name = "MinocInvasionSosaria";
                    point103.Name = "MinocInvasionSosaria";
                    point104.Name = "MinocInvasionSosaria";
                    point105.Name = "MinocInvasionSosaria";

                    point106.Name = "MinocInvasionSosaria";
                    point107.Name = "MinocInvasionSosaria";
                    point108.Name = "MinocInvasionSosaria";
                    point109.Name = "MinocInvasionSosaria";
                    point110.Name = "MinocInvasionSosaria";
                    point111.Name = "MinocInvasionSosaria";
                    point112.Name = "MinocInvasionSosaria";
                    point113.Name = "MinocInvasionSosaria";
                    point114.Name = "MinocInvasionSosaria";
                    point115.Name = "MinocInvasionSosaria";
                    point116.Name = "MinocInvasionSosaria";
                    point117.Name = "MinocInvasionSosaria";
                    point118.Name = "MinocInvasionSosaria";
                    point119.Name = "MinocInvasionSosaria";
                    point120.Name = "MinocInvasionSosaria";

                    GuardedRegion reg = from.Region as GuardedRegion;

                    if (reg == null)
                    {
                        from.SendMessage(33, "You are not in the guarded part of Minoc, Sosaria.");
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards off."
                        );
                    }
                    else if (reg.Disabled)
                    {
                        from.SendMessage(3, "The guards in this region have not changed.");
                    }
                    else if (!reg.Disabled)
                    {
                        reg.Disabled = !reg.Disabled;
                        from.SendMessage(3, "The guards in this region have been disabled.");
                    }
                    if (DummyMessage && reg != null)
                    {
                        from.SendMessage(
                            33,
                            "If you are not in the guarded part of Magincia, Sosaria."
                        );
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards off."
                        );
                    }
                    Spawner spawner1 = wave.CreateSpawner(4, 5, 15, 20, 10, "JukaLord");
                    spawner1.MoveToWorld(new Point3D(2575, 647, 0), Map.Sosaria);
                    spawner1.WayPoint = point;
                    point.MoveToWorld(new Point3D(2518, 581, 0), Map.Sosaria);
                    point.NextPoint = point1;
                    point1.MoveToWorld(new Point3D(2518, 530, 0), Map.Sosaria);
                    point1.NextPoint = point2;
                    point2.MoveToWorld(new Point3D(2510, 530, 0), Map.Sosaria);
                    point2.NextPoint = point3;
                    point3.MoveToWorld(new Point3D(2510, 518, 0), Map.Sosaria);
                    point3.NextPoint = point4;
                    point4.MoveToWorld(new Point3D(2490, 518, 0), Map.Sosaria);
                    point4.NextPoint = point5;
                    point5.MoveToWorld(new Point3D(2489, 545, 0), Map.Sosaria);
                    point5.NextPoint = point6;
                    point6.MoveToWorld(new Point3D(2433, 545, 0), Map.Sosaria);
                    point6.NextPoint = point7;
                    point7.MoveToWorld(new Point3D(2489, 545, 0), Map.Sosaria);
                    point7.NextPoint = point8;
                    point8.MoveToWorld(new Point3D(2489, 482, 15), Map.Sosaria);
                    point8.NextPoint = point9;
                    point9.MoveToWorld(new Point3D(2490, 518, 0), Map.Sosaria);
                    point9.NextPoint = point10;
                    point10.MoveToWorld(new Point3D(2505, 518, 0), Map.Sosaria);
                    point10.NextPoint = point11;
                    point11.MoveToWorld(new Point3D(2518, 530, 0), Map.Sosaria);
                    point11.NextPoint = point;
                    spawner1.Name = "MinocInvasionSosaria";
                    spawner1.Respawn();

                    Spawner spawner9 = wave.CreateSpawner(10, 20, 20, 20, 20, "JukaWarrior");
                    spawner9.MoveToWorld(new Point3D(2575, 647, 0), Map.Sosaria);
                    spawner9.Name = "MinocInvasionSosaria";
                    spawner9.Respawn();

                    Spawner spawner2 = wave.CreateSpawner(4, 5, 15, 20, 15, "JukaWarrior");
                    spawner2.MoveToWorld(new Point3D(2694, 466, 18), Map.Sosaria);
                    spawner2.WayPoint = point12;
                    point12.MoveToWorld(new Point3D(2662, 469, 15), Map.Sosaria);
                    point12.NextPoint = point13;
                    point13.MoveToWorld(new Point3D(2625, 469, 15), Map.Sosaria);
                    point13.NextPoint = point14;
                    point14.MoveToWorld(new Point3D(2613, 507, 15), Map.Sosaria);
                    point14.NextPoint = point15;
                    point15.MoveToWorld(new Point3D(2558, 513, 15), Map.Sosaria);
                    point15.NextPoint = point16;
                    point16.MoveToWorld(new Point3D(2558, 496, 0), Map.Sosaria);
                    point16.NextPoint = point17;
                    point17.MoveToWorld(new Point3D(2576, 479, 0), Map.Sosaria);
                    point17.NextPoint = point18;
                    point18.MoveToWorld(new Point3D(2558, 496, 0), Map.Sosaria);
                    point18.NextPoint = point19;
                    point19.MoveToWorld(new Point3D(2558, 528, 15), Map.Sosaria);
                    point19.NextPoint = point20;
                    point20.MoveToWorld(new Point3D(2569, 537, 15), Map.Sosaria);
                    point20.NextPoint = point21;
                    point21.MoveToWorld(new Point3D(2599, 531, 15), Map.Sosaria);
                    point21.NextPoint = point22;
                    point22.MoveToWorld(new Point3D(2599, 504, 0), Map.Sosaria);
                    point22.NextPoint = point23;
                    point23.MoveToWorld(new Point3D(2606, 502, 0), Map.Sosaria);
                    point23.NextPoint = point24;
                    point24.MoveToWorld(new Point3D(2604, 496, 20), Map.Sosaria);
                    point24.NextPoint = point25;
                    point25.MoveToWorld(new Point3D(2578, 500, 22), Map.Sosaria);
                    point25.NextPoint = point26;
                    point26.MoveToWorld(new Point3D(2582, 493, 40), Map.Sosaria);
                    point26.NextPoint = point27;
                    point27.MoveToWorld(new Point3D(2609, 469, 40), Map.Sosaria);
                    point27.NextPoint = point28;
                    point28.MoveToWorld(new Point3D(2602, 466, 60), Map.Sosaria);
                    point28.NextPoint = point29;
                    point29.MoveToWorld(new Point3D(2604, 453, 60), Map.Sosaria);
                    point29.NextPoint = point30;
                    point30.MoveToWorld(new Point3D(2591, 457, 60), Map.Sosaria);
                    point30.NextPoint = point31;
                    point31.MoveToWorld(new Point3D(2604, 453, 60), Map.Sosaria);
                    point31.NextPoint = point32;
                    point32.MoveToWorld(new Point3D(2602, 466, 60), Map.Sosaria);
                    point32.NextPoint = point33;
                    point33.MoveToWorld(new Point3D(2609, 469, 40), Map.Sosaria);
                    point33.NextPoint = point34;
                    point34.MoveToWorld(new Point3D(2582, 493, 40), Map.Sosaria);
                    point34.NextPoint = point35;
                    point35.MoveToWorld(new Point3D(2578, 500, 22), Map.Sosaria);
                    point35.NextPoint = point36;
                    point36.MoveToWorld(new Point3D(2604, 496, 20), Map.Sosaria);
                    point36.NextPoint = point37;
                    point37.MoveToWorld(new Point3D(2606, 502, 0), Map.Sosaria);
                    point37.NextPoint = point14;
                    spawner2.Name = "MinocInvasionSosaria";
                    spawner2.Respawn();

                    Spawner spawner10 = wave.CreateSpawner(6, 20, 20, 20, 20, "JukaLord");
                    spawner10.MoveToWorld(new Point3D(2694, 466, 18), Map.Sosaria);
                    spawner10.Name = "MinocInvasionSosaria";
                    spawner10.Respawn();

                    Spawner spawner3 = wave.CreateSpawner(6, 5, 15, 20, 10, "JukaWarrior");
                    spawner3.MoveToWorld(new Point3D(2555, 370, 15), Map.Sosaria);
                    spawner3.WayPoint = point38;
                    point38.MoveToWorld(new Point3D(2532, 389, 15), Map.Sosaria);
                    point38.NextPoint = point39;
                    point39.MoveToWorld(new Point3D(2510, 386, 15), Map.Sosaria);
                    point39.NextPoint = point40;
                    point40.MoveToWorld(new Point3D(2500, 419, 15), Map.Sosaria);
                    point40.NextPoint = point41;
                    point41.MoveToWorld(new Point3D(2445, 419, 15), Map.Sosaria);
                    point41.NextPoint = point42;
                    point42.MoveToWorld(new Point3D(2445, 447, 15), Map.Sosaria);
                    point42.NextPoint = point43;
                    point43.MoveToWorld(new Point3D(2501, 444, 15), Map.Sosaria);
                    point43.NextPoint = point44;
                    point44.MoveToWorld(new Point3D(2501, 485, 15), Map.Sosaria);
                    point44.NextPoint = point45;
                    point45.MoveToWorld(new Point3D(2469, 483, 15), Map.Sosaria);
                    point45.NextPoint = point46;
                    point46.MoveToWorld(new Point3D(2469, 461, 15), Map.Sosaria);
                    point46.NextPoint = point47;
                    point47.MoveToWorld(new Point3D(2476, 461, 15), Map.Sosaria);
                    point47.NextPoint = point48;
                    point48.MoveToWorld(new Point3D(2476, 435, 15), Map.Sosaria);
                    point48.NextPoint = point49;
                    point49.MoveToWorld(new Point3D(2467, 435, 15), Map.Sosaria);
                    point49.NextPoint = point50;
                    point50.MoveToWorld(new Point3D(2467, 418, 15), Map.Sosaria);
                    point50.NextPoint = point51;
                    point51.MoveToWorld(new Point3D(2500, 419, 15), Map.Sosaria);
                    point51.NextPoint = point39;
                    spawner3.Name = "MinocInvasionSosaria";
                    spawner3.Respawn();

                    Spawner spawner11 = wave.CreateSpawner(8, 20, 20, 20, 20, "JukaMage");
                    spawner11.MoveToWorld(new Point3D(2555, 370, 15), Map.Sosaria);
                    spawner11.Name = "MinocInvasionSosaria";
                    spawner11.Respawn();

                    Spawner spawner4 = wave.CreateSpawner(4, 5, 15, 20, 50, "JukaMage");
                    spawner4.MoveToWorld(new Point3D(2598, 747, 0), Map.Sosaria);
                    spawner4.WayPoint = point52;
                    point52.MoveToWorld(new Point3D(2579, 690, 0), Map.Sosaria);
                    point52.NextPoint = point53;
                    point53.MoveToWorld(new Point3D(2561, 623, 0), Map.Sosaria);
                    point53.NextPoint = point54;
                    point54.MoveToWorld(new Point3D(2513, 620, 0), Map.Sosaria);
                    point54.NextPoint = point55;
                    point55.MoveToWorld(new Point3D(2517, 562, 0), Map.Sosaria);
                    point55.NextPoint = point56;
                    point56.MoveToWorld(new Point3D(2486, 564, 5), Map.Sosaria);
                    point56.NextPoint = point57;
                    point57.MoveToWorld(new Point3D(2486, 544, 0), Map.Sosaria);
                    point57.NextPoint = point58;
                    point58.MoveToWorld(new Point3D(2465, 543, 0), Map.Sosaria);
                    point58.NextPoint = point59;
                    point59.MoveToWorld(new Point3D(2465, 528, 15), Map.Sosaria);
                    point59.NextPoint = point60;
                    point60.MoveToWorld(new Point3D(2455, 528, 15), Map.Sosaria);
                    point60.NextPoint = point61;
                    point61.MoveToWorld(new Point3D(2455, 513, 15), Map.Sosaria);
                    point61.NextPoint = point62;
                    point62.MoveToWorld(new Point3D(2475, 513, 15), Map.Sosaria);
                    point62.NextPoint = point63;
                    point63.MoveToWorld(new Point3D(2475, 528, 15), Map.Sosaria);
                    point63.NextPoint = point60;
                    spawner4.Name = "MinocInvasionSosaria";
                    spawner4.Respawn();

                    Spawner spawner12 = wave.CreateSpawner(6, 20, 20, 20, 20, "JukaLord");
                    spawner12.MoveToWorld(new Point3D(2598, 747, 0), Map.Sosaria);
                    spawner12.Name = "MinocInvasionSosaria";
                    spawner12.Respawn();

                    Spawner spawner5 = wave.CreateSpawner(6, 5, 15, 20, 4, "JukaWarrior");
                    spawner5.MoveToWorld(new Point3D(2579, 376, 5), Map.Sosaria);
                    spawner5.WayPoint = point65;
                    point64.MoveToWorld(new Point3D(2579, 398, 15), Map.Sosaria);
                    point64.NextPoint = point65;
                    point65.MoveToWorld(new Point3D(2623, 437, 15), Map.Sosaria);
                    point65.NextPoint = point66;
                    point66.MoveToWorld(new Point3D(2617, 506, 15), Map.Sosaria);
                    point66.NextPoint = point67;
                    point67.MoveToWorld(new Point3D(2562, 513, 15), Map.Sosaria);
                    point67.NextPoint = point68;
                    point68.MoveToWorld(new Point3D(2551, 501, 15), Map.Sosaria);
                    point68.NextPoint = point69;
                    point69.MoveToWorld(new Point3D(2525, 501, 15), Map.Sosaria);
                    point69.NextPoint = point70;
                    point70.MoveToWorld(new Point3D(2525, 516, 0), Map.Sosaria);
                    point70.NextPoint = point71;
                    point71.MoveToWorld(new Point3D(2489, 516, 0), Map.Sosaria);
                    point71.NextPoint = point72;
                    point72.MoveToWorld(new Point3D(2489, 482, 15), Map.Sosaria);
                    point72.NextPoint = point73;
                    point73.MoveToWorld(new Point3D(2500, 484, 15), Map.Sosaria);
                    point73.NextPoint = point74;
                    point74.MoveToWorld(new Point3D(2500, 442, 15), Map.Sosaria);
                    point74.NextPoint = point75;
                    point75.MoveToWorld(new Point3D(2514, 442, 15), Map.Sosaria);
                    point75.NextPoint = point76;
                    point76.MoveToWorld(new Point3D(2514, 419, 15), Map.Sosaria);
                    point76.NextPoint = point77;
                    point77.MoveToWorld(new Point3D(2445, 419, 15), Map.Sosaria);
                    point77.NextPoint = point78;
                    point78.MoveToWorld(new Point3D(2444, 444, 15), Map.Sosaria);
                    point78.NextPoint = point79;
                    point79.MoveToWorld(new Point3D(2531, 444, 15), Map.Sosaria);
                    point79.NextPoint = point69;
                    spawner5.Name = "MinocInvasionSosaria";
                    spawner5.Respawn();

                    Spawner spawner13 = wave.CreateSpawner(10, 20, 20, 20, 20, "JukaWarrior");
                    spawner13.MoveToWorld(new Point3D(2579, 376, 5), Map.Sosaria);
                    spawner13.Name = "MinocInvasionSosaria";
                    spawner13.Respawn();

                    Spawner spawner6 = wave.CreateSpawner(1, 5, 15, 20, 0, "JukaLord");
                    spawner6.MoveToWorld(new Point3D(2420, 420, 15), Map.Sosaria);
                    spawner6.WayPoint = point80;
                    point80.MoveToWorld(new Point3D(2489, 419, 15), Map.Sosaria);
                    point80.NextPoint = point81;
                    point81.MoveToWorld(new Point3D(2491, 442, 15), Map.Sosaria);
                    point81.NextPoint = point82;
                    point82.MoveToWorld(new Point3D(2476, 442, 15), Map.Sosaria);
                    point82.NextPoint = point83;
                    point83.MoveToWorld(new Point3D(2475, 460, 15), Map.Sosaria);
                    point83.NextPoint = point84;
                    point84.MoveToWorld(new Point3D(2467, 460, 15), Map.Sosaria);
                    point84.NextPoint = point85;
                    point85.MoveToWorld(new Point3D(2469, 481, 15), Map.Sosaria);
                    point85.NextPoint = point86;
                    point86.MoveToWorld(new Point3D(2491, 481, 15), Map.Sosaria);
                    point86.NextPoint = point87;
                    point87.MoveToWorld(new Point3D(2488, 564, 5), Map.Sosaria);
                    point87.NextPoint = point88;
                    point88.MoveToWorld(new Point3D(2514, 561, 0), Map.Sosaria);
                    point88.NextPoint = point89;
                    point89.MoveToWorld(new Point3D(2516, 529, 0), Map.Sosaria);
                    point89.NextPoint = point90;
                    point90.MoveToWorld(new Point3D(2489, 529, 0), Map.Sosaria);
                    point90.NextPoint = point91;
                    point91.MoveToWorld(new Point3D(2489, 493, 15), Map.Sosaria);
                    point91.NextPoint = point92;
                    point92.MoveToWorld(new Point3D(2504, 482, 15), Map.Sosaria);
                    point92.NextPoint = point80;
                    spawner6.Name = "MinocInvasionSosaria";
                    spawner6.Respawn();

                    Spawner spawner14 = wave.CreateSpawner(6, 20, 20, 20, 20, "Swampdragon");
                    spawner14.MoveToWorld(new Point3D(2420, 420, 15), Map.Sosaria);
                    spawner14.Name = "MinocInvasionSosaria";
                    spawner14.Respawn();

                    Spawner spawner7 = wave.CreateSpawner(6, 5, 15, 20, 0, "JukaMage");
                    spawner7.MoveToWorld(new Point3D(2534, 624, 0), Map.Sosaria);
                    spawner7.WayPoint = point93;
                    point93.MoveToWorld(new Point3D(2513, 620, 0), Map.Sosaria);
                    point93.NextPoint = point94;
                    point94.MoveToWorld(new Point3D(2517, 562, 0), Map.Sosaria);
                    point94.NextPoint = point95;
                    point95.MoveToWorld(new Point3D(2504, 562, 0), Map.Sosaria);
                    point95.NextPoint = point96;
                    point96.MoveToWorld(new Point3D(2504, 547, 0), Map.Sosaria);
                    point96.NextPoint = point97;
                    point97.MoveToWorld(new Point3D(2501, 547, 0), Map.Sosaria);
                    point97.NextPoint = point98;
                    point98.MoveToWorld(new Point3D(2504, 547, 0), Map.Sosaria);
                    point98.NextPoint = point99;
                    point99.MoveToWorld(new Point3D(2504, 562, 0), Map.Sosaria);
                    point99.NextPoint = point100;
                    point100.MoveToWorld(new Point3D(2492, 562, 0), Map.Sosaria);
                    point100.NextPoint = point101;
                    point101.MoveToWorld(new Point3D(2491, 540, 0), Map.Sosaria);
                    point101.NextPoint = point102;
                    point102.MoveToWorld(new Point3D(2517, 539, 0), Map.Sosaria);
                    point102.NextPoint = point94;
                    spawner7.Name = "MinocInvasionSosaria";
                    spawner7.Respawn();

                    Spawner spawner15 = wave.CreateSpawner(5, 20, 20, 20, 20, "JukaMage");
                    spawner15.MoveToWorld(new Point3D(2534, 624, 0), Map.Sosaria);
                    spawner15.Name = "MinocInvasionSosaria";
                    spawner15.Respawn();

                    Spawner spawner18 = wave.CreateSpawner(5, 20, 20, 20, 20, "JukaLord");
                    spawner18.MoveToWorld(new Point3D(2534, 624, 0), Map.Sosaria);
                    spawner18.Name = "MinocInvasionSosaria";
                    spawner18.Respawn();

                    Spawner spawner8 = wave.CreateSpawner(3, 10, 20, 20, 10, "JukaLord");
                    spawner8.MoveToWorld(new Point3D(2638, 652, 0), Map.Sosaria);
                    spawner8.WayPoint = point103;
                    point103.MoveToWorld(new Point3D(2591, 647, 0), Map.Sosaria);
                    point103.NextPoint = point104;
                    point104.MoveToWorld(new Point3D(2586, 641, 0), Map.Sosaria);
                    point104.NextPoint = point105;
                    point105.MoveToWorld(new Point3D(2584, 622, 0), Map.Sosaria);
                    point105.NextPoint = point106;
                    point106.MoveToWorld(new Point3D(2513, 620, 0), Map.Sosaria);
                    point106.NextPoint = point107;
                    point107.MoveToWorld(new Point3D(2517, 562, 0), Map.Sosaria);
                    point107.NextPoint = point108;
                    point108.MoveToWorld(new Point3D(2489, 563, 1), Map.Sosaria);
                    point108.NextPoint = point109;
                    point109.MoveToWorld(new Point3D(2489, 535, 0), Map.Sosaria);
                    point109.NextPoint = point110;
                    point110.MoveToWorld(new Point3D(2517, 535, 0), Map.Sosaria);
                    point110.NextPoint = point111;
                    point111.MoveToWorld(new Point3D(2514, 561, 0), Map.Sosaria);
                    point111.NextPoint = point112;
                    point112.MoveToWorld(new Point3D(2504, 562, 0), Map.Sosaria);
                    point112.NextPoint = point113;
                    point113.MoveToWorld(new Point3D(2504, 555, 0), Map.Sosaria);
                    point113.NextPoint = point114;
                    point114.MoveToWorld(new Point3D(2504, 562, 0), Map.Sosaria);
                    point114.NextPoint = point115;
                    point115.MoveToWorld(new Point3D(2540, 562, 0), Map.Sosaria);
                    point115.NextPoint = point116;
                    point116.MoveToWorld(new Point3D(2487, 570, 5), Map.Sosaria);
                    point116.NextPoint = point117;
                    point117.MoveToWorld(new Point3D(2473, 570, 5), Map.Sosaria);
                    point117.NextPoint = point118;
                    point118.MoveToWorld(new Point3D(2473, 565, 5), Map.Sosaria);
                    point118.NextPoint = point119;
                    point119.MoveToWorld(new Point3D(2473, 570, 5), Map.Sosaria);
                    point119.NextPoint = point120;
                    point120.MoveToWorld(new Point3D(2490, 570, 5), Map.Sosaria);
                    point120.NextPoint = point108;
                    spawner8.Name = "MinocInvasionSosaria";
                    spawner8.Respawn();

                    Spawner spawner16 = wave.CreateSpawner(10, 20, 20, 20, 20, "JukaWarrior");
                    spawner16.MoveToWorld(new Point3D(2638, 652, 0), Map.Sosaria);
                    spawner16.Name = "MinocInvasionSosaria";
                    spawner16.Respawn();

                    Spawner spawner17 = wave.CreateSpawner(10, 20, 20, 20, 20, "JukaWarrior");
                    spawner17.MoveToWorld(new Point3D(2476, 416, 15), Map.Sosaria);
                    spawner17.Name = "MinocInvasionSosaria";
                    spawner17.Respawn();

                    Spawner spawner19 = wave.CreateSpawner(5, 20, 20, 20, 20, "JukaMage");
                    spawner19.MoveToWorld(new Point3D(2500, 463, 15), Map.Sosaria);
                    spawner19.Name = "MinocInvasionSosaria";
                    spawner19.Respawn();

                    Spawner spawner20 = wave.CreateSpawner(3, 20, 20, 20, 20, "JukaLord");
                    spawner20.MoveToWorld(new Point3D(2500, 463, 15), Map.Sosaria);
                    spawner20.Name = "MinocInvasionSosaria";
                    spawner20.Respawn();

                    Spawner spawner21 = wave.CreateSpawner(5, 20, 20, 20, 20, "JukaWarrior");
                    spawner21.MoveToWorld(new Point3D(2525, 479, 15), Map.Sosaria);
                    spawner21.Name = "MinocInvasionSosaria";
                    spawner21.Respawn();

                    Spawner spawner22 = wave.CreateSpawner(2, 2, 2, 20, 2, "JukaLord");
                    spawner22.MoveToWorld(new Point3D(2539, 501, 30), Map.Sosaria);
                    spawner22.Name = "MinocInvasionSosaria";
                    spawner22.Respawn();

                    Spawner spawner23 = wave.CreateSpawner(4, 20, 20, 20, 20, "JukaLord");
                    spawner23.MoveToWorld(new Point3D(2487, 518, 0), Map.Sosaria);
                    spawner23.Name = "MinocInvasionSosaria";
                    spawner23.Respawn();

                    Spawner spawner24 = wave.CreateSpawner(6, 20, 20, 20, 20, "JukaWarrior");
                    spawner24.MoveToWorld(new Point3D(2526, 512, 7), Map.Sosaria);
                    spawner24.Name = "MinocInvasionSosaria";
                    spawner24.Respawn();

                    Spawner spawner25 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner25.MoveToWorld(new Point3D(2526, 512, 7), Map.Sosaria);
                    spawner25.Name = "MinocInvasionSosaria";
                    spawner25.Respawn();

                    Spawner spawner26 = wave.CreateSpawner(4, 20, 20, 20, 20, "JukaLord");
                    spawner26.MoveToWorld(new Point3D(2508, 379, 0), Map.Sosaria);
                    spawner26.Name = "MinocInvasionSosaria";
                    spawner26.Respawn();

                    Spawner spawner27 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner27.MoveToWorld(new Point3D(2556, 342, 15), Map.Sosaria);
                    spawner27.Name = "MinocInvasionSosaria";
                    spawner27.Respawn();

                    Spawner spawner28 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner28.MoveToWorld(new Point3D(2527, 440, 15), Map.Sosaria);
                    spawner28.Name = "MinocInvasionSosaria";
                    spawner28.Respawn();

                    Spawner spawner29 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaLord");
                    spawner29.MoveToWorld(new Point3D(2496, 572, 3), Map.Sosaria);
                    spawner29.Name = "MinocInvasionSosaria";
                    spawner29.Respawn();

                    Spawner spawner30 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaMage");
                    spawner30.MoveToWorld(new Point3D(2496, 572, 3), Map.Sosaria);
                    spawner30.Name = "MinocInvasionSosaria";
                    spawner30.Respawn();

                    Spawner spawner31 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner31.MoveToWorld(new Point3D(2501, 619, 0), Map.Sosaria);
                    spawner31.Name = "MinocInvasionSosaria";
                    spawner31.Respawn();

                    Spawner spawner32 = wave.CreateSpawner(7, 20, 20, 20, 20, "JukaWarrior");
                    spawner32.MoveToWorld(new Point3D(2519, 672, 0), Map.Sosaria);
                    spawner32.Name = "MinocInvasionSosaria";
                    spawner32.Respawn();

                    Spawner spawner33 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaLord");
                    spawner33.MoveToWorld(new Point3D(2553, 706, 0), Map.Sosaria);
                    spawner33.Name = "MinocInvasionSosaria";
                    spawner33.Respawn();

                    Spawner spawner34 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaMage");
                    spawner34.MoveToWorld(new Point3D(2553, 706, 0), Map.Sosaria);
                    spawner34.Name = "MinocInvasionSosaria";
                    spawner34.Respawn();

                    Spawner spawner35 = wave.CreateSpawner(10, 20, 20, 20, 20, "JukaWarrior");
                    spawner35.MoveToWorld(new Point3D(2587, 685, 0), Map.Sosaria);
                    spawner35.Name = "MinocInvasionSosaria";
                    spawner35.Respawn();

                    Spawner spawner36 = wave.CreateSpawner(5, 20, 20, 20, 20, "Swampdragon");
                    spawner36.MoveToWorld(new Point3D(2607, 669, 0), Map.Sosaria);
                    spawner36.Name = "MinocInvasionSosaria";
                    spawner36.Respawn();

                    Spawner spawner37 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner37.MoveToWorld(new Point3D(2453, 544, 0), Map.Sosaria);
                    spawner37.Name = "MinocInvasionSosaria";
                    spawner37.Respawn();

                    Spawner spawner38 = wave.CreateSpawner(8, 20, 20, 20, 10, "JukaWarrior");
                    spawner38.MoveToWorld(new Point3D(2417, 506, 15), Map.Sosaria);
                    spawner38.Name = "MinocInvasionSosaria";
                    spawner38.Respawn();

                    Spawner spawner39 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaLord");
                    spawner39.MoveToWorld(new Point3D(2426, 456, 15), Map.Sosaria);
                    spawner39.Name = "MinocInvasionSosaria";
                    spawner39.Respawn();

                    Spawner spawner40 = wave.CreateSpawner(3, 20, 20, 20, 10, "JukaMage");
                    spawner40.MoveToWorld(new Point3D(2426, 456, 15), Map.Sosaria);
                    spawner40.Name = "MinocInvasionSosaria";
                    spawner40.Respawn();

                    Spawner spawner41 = wave.CreateSpawner(7, 20, 20, 20, 20, "JukaWarrior");
                    spawner41.MoveToWorld(new Point3D(2446, 400, 15), Map.Sosaria);
                    spawner41.Name = "MinocInvasionSosaria";
                    spawner41.Respawn();

                    Spawner spawner42 = wave.CreateSpawner(7, 20, 20, 20, 10, "JukaWarrior");
                    spawner42.MoveToWorld(new Point3D(2451, 469, 15), Map.Sosaria);
                    spawner42.Name = "MinocInvasionSosaria";
                    spawner42.Respawn();

                    Spawner spawner43 = wave.CreateSpawner(5, 20, 20, 20, 10, "JukaWarrior");
                    spawner43.MoveToWorld(new Point3D(2511, 387, 15), Map.Sosaria);
                    spawner43.Name = "MinocInvasionSosaria";
                    spawner43.Respawn();

                    Spawner spawner44 = wave.CreateSpawner(1, 2, 2, 20, 1, "TheSavageGeneral");
                    spawner44.MoveToWorld(new Point3D(2454, 477, 15), Map.Sosaria);
                    spawner44.Name = "MinocInvasionSosaria";
                    spawner44.Respawn();

                    Spawner spawner45 = wave.CreateSpawner(1, 1, 1, 20, 1, "JukaMage");
                    spawner45.MoveToWorld(new Point3D(2449, 486, 15), Map.Sosaria);
                    spawner45.Name = "MinocInvasionSosaria";
                    spawner45.Respawn();

                    Spawner spawner46 = wave.CreateSpawner(1, 1, 1, 20, 1, "JukaMage");
                    spawner46.MoveToWorld(new Point3D(2455, 493, 15), Map.Sosaria);
                    spawner46.Name = "MinocInvasionSosaria";
                    spawner46.Respawn();

                    Spawner spawner47 = wave.CreateSpawner(1, 1, 1, 20, 1, "JukaMage");
                    spawner47.MoveToWorld(new Point3D(2458, 487, 15), Map.Sosaria);
                    spawner47.Name = "MinocInvasionSosaria";
                    spawner47.Respawn();

                    Spawner spawner48 = wave.CreateSpawner(2, 2, 2, 20, 2, "JukaLord");
                    spawner48.MoveToWorld(new Point3D(2458, 487, 15), Map.Sosaria);
                    spawner48.Name = "MinocInvasionSosaria";
                    spawner48.Respawn();

                    World.Broadcast(33, true, "Minoc Sosaria is under invasion.");
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 2:
                {
                    if (!InvasionWave.Stop("MinocSosaria"))
                    {
                        from.SendMessage("No active invasion is registered here.");
                        from.SendGump(new CityInvasion(from));
                        break;
                    }

                    GuardedRegion reg = from.Region as GuardedRegion;

                    if (reg == null)
                    {
                        from.SendMessage(
                            33,
                            "You are not in a The guarded part of Minoc, Sosaria."
                        );
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards on."
                        );
                    }
                    else if (DummyMessage)
                    {
                        from.SendMessage(
                            33,
                            "If you are not in a The guarded part of Minoc, Sosaria."
                        );
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards on."
                        );
                    }
                    else if (!reg.Disabled)
                    {
                        from.SendMessage(3, "The guards in THIS region have not changed.");
                    }
                    else if (reg.Disabled)
                    {
                        reg.Disabled = !reg.Disabled;
                        from.SendMessage(3, "The guards in THIS region have been enabled.");
                    }
                    if (DummyMessage && reg != null)
                    {
                        from.SendMessage(
                            33,
                            "If you are not in the guarded part of Magincia, Sosaria."
                        );
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards off."
                        );
                    }
                    World.Broadcast(
                        33,
                        true,
                        "Minoc Sosaria's invasion was successfully beaten back. No more invaders are left in the city."
                    );
                    from.SendGump(new CityInvasion(from));
                    break;
                }
            }
        }
    }
}
