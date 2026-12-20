using System;
using System.Collections;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Custom.Confictura;

namespace Server.Gumps
{
    public class StartStopBuccaneersDentram : Gump
    {
        private Mobile m_Mobile;

        public StartStopBuccaneersDentram(Mobile from)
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
                    from.CloseGump(typeof(StartStopBuccaneersDentram));
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 1:
                {
                    InvasionWave wave = new InvasionWave("BuccaneersDenSosaria");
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

                    point.Name = "BuccaneersDenInvasionSosaria";
                    point1.Name = "BuccaneersDenInvasionSosaria";
                    point2.Name = "BuccaneersDenInvasionSosaria";
                    point3.Name = "BuccaneersDenInvasionSosaria";
                    point4.Name = "BuccaneersDenInvasionSosaria";
                    point5.Name = "BuccaneersDenInvasionSosaria";
                    point6.Name = "BuccaneersDenInvasionSosaria";
                    point7.Name = "BuccaneersDenInvasionSosaria";
                    point8.Name = "BuccaneersDenInvasionSosaria";
                    point9.Name = "BuccaneersDenInvasionSosaria";

                    point10.Name = "BuccaneersDenInvasionSosaria";
                    point11.Name = "BuccaneersDenInvasionSosaria";
                    point12.Name = "BuccaneersDenInvasionSosaria";
                    point13.Name = "BuccaneersDenInvasionSosaria";
                    point14.Name = "BuccaneersDenInvasionSosaria";
                    point15.Name = "BuccaneersDenInvasionSosaria";
                    point16.Name = "BuccaneersDenInvasionSosaria";
                    point17.Name = "BuccaneersDenInvasionSosaria";
                    point18.Name = "BuccaneersDenInvasionSosaria";
                    point19.Name = "BuccaneersDenInvasionSosaria";

                    point20.Name = "BuccaneersDenInvasionSosaria";
                    point21.Name = "BuccaneersDenInvasionSosaria";
                    point22.Name = "BuccaneersDenInvasionSosaria";
                    point23.Name = "BuccaneersDenInvasionSosaria";
                    point24.Name = "BuccaneersDenInvasionSosaria";
                    point25.Name = "BuccaneersDenInvasionSosaria";
                    point26.Name = "BuccaneersDenInvasionSosaria";
                    point27.Name = "BuccaneersDenInvasionSosaria";
                    point28.Name = "BuccaneersDenInvasionSosaria";
                    point29.Name = "BuccaneersDenInvasionSosaria";

                    point30.Name = "BuccaneersDenInvasionSosaria";
                    point31.Name = "BuccaneersDenInvasionSosaria";
                    point32.Name = "BuccaneersDenInvasionSosaria";
                    point33.Name = "BuccaneersDenInvasionSosaria";
                    point34.Name = "BuccaneersDenInvasionSosaria";
                    point35.Name = "BuccaneersDenInvasionSosaria";
                    point36.Name = "BuccaneersDenInvasionSosaria";
                    point37.Name = "BuccaneersDenInvasionSosaria";
                    point38.Name = "BuccaneersDenInvasionSosaria";
                    point39.Name = "BuccaneersDenInvasionSosaria";

                    point40.Name = "BuccaneersDenInvasionSosaria";
                    point41.Name = "BuccaneersDenInvasionSosaria";
                    point42.Name = "BuccaneersDenInvasionSosaria";
                    point43.Name = "BuccaneersDenInvasionSosaria";
                    point44.Name = "BuccaneersDenInvasionSosaria";
                    point45.Name = "BuccaneersDenInvasionSosaria";
                    point46.Name = "BuccaneersDenInvasionSosaria";
                    point47.Name = "BuccaneersDenInvasionSosaria";
                    point48.Name = "BuccaneersDenInvasionSosaria";
                    point49.Name = "BuccaneersDenInvasionSosaria";

                    point50.Name = "BuccaneersDenInvasionSosaria";
                    point51.Name = "BuccaneersDenInvasionSosaria";
                    point52.Name = "BuccaneersDenInvasionSosaria";
                    point53.Name = "BuccaneersDenInvasionSosaria";
                    point54.Name = "BuccaneersDenInvasionSosaria";
                    point55.Name = "BuccaneersDenInvasionSosaria";
                    point56.Name = "BuccaneersDenInvasionSosaria";
                    point57.Name = "BuccaneersDenInvasionSosaria";
                    point58.Name = "BuccaneersDenInvasionSosaria";
                    point59.Name = "BuccaneersDenInvasionSosaria";

                    point60.Name = "BuccaneersDenInvasionSosaria";
                    point61.Name = "BuccaneersDenInvasionSosaria";
                    point62.Name = "BuccaneersDenInvasionSosaria";
                    point63.Name = "BuccaneersDenInvasionSosaria";
                    point64.Name = "BuccaneersDenInvasionSosaria";
                    point65.Name = "BuccaneersDenInvasionSosaria";
                    point66.Name = "BuccaneersDenInvasionSosaria";
                    point67.Name = "BuccaneersDenInvasionSosaria";
                    point68.Name = "BuccaneersDenInvasionSosaria";
                    point69.Name = "BuccaneersDenInvasionSosaria";

                    point70.Name = "BuccaneersDenInvasionSosaria";
                    point71.Name = "BuccaneersDenInvasionSosaria";
                    point72.Name = "BuccaneersDenInvasionSosaria";
                    point73.Name = "BuccaneersDenInvasionSosaria";
                    point74.Name = "BuccaneersDenInvasionSosaria";
                    point75.Name = "BuccaneersDenInvasionSosaria";
                    point76.Name = "BuccaneersDenInvasionSosaria";
                    point77.Name = "BuccaneersDenInvasionSosaria";
                    point78.Name = "BuccaneersDenInvasionSosaria";
                    point79.Name = "BuccaneersDenInvasionSosaria";
                    point80.Name = "BuccaneersDenInvasionSosaria";
                    point81.Name = "BuccaneersDenInvasionSosaria";

                    Spawner spawner1 = wave.CreateSpawner(4, 5, 15, 0, 4, "OrcBomber");
                    spawner1.MoveToWorld(new Point3D(2734, 1978, 0), Map.Sosaria);
                    spawner1.WayPoint = point;
                    point.MoveToWorld(new Point3D(2744, 2098, 15), Map.Sosaria);
                    point.NextPoint = point1;
                    point1.MoveToWorld(new Point3D(2726, 2160, 0), Map.Sosaria);
                    point1.NextPoint = point2;
                    point2.MoveToWorld(new Point3D(2703, 2164, 0), Map.Sosaria);
                    point2.NextPoint = point3;
                    point3.MoveToWorld(new Point3D(2685, 2164, 0), Map.Sosaria);
                    point3.NextPoint = point4;
                    point4.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point4.NextPoint = point5;
                    point5.MoveToWorld(new Point3D(2673, 2215, 0), Map.Sosaria);
                    point5.NextPoint = point6;
                    point6.MoveToWorld(new Point3D(2746, 2240, 0), Map.Sosaria);
                    point6.NextPoint = point7;
                    point7.MoveToWorld(new Point3D(2703, 2240, 0), Map.Sosaria);
                    point7.NextPoint = point8;
                    point8.MoveToWorld(new Point3D(2630, 2308, 0), Map.Sosaria);
                    point8.NextPoint = point9;
                    point9.MoveToWorld(new Point3D(2620, 2171, 0), Map.Sosaria);
                    point9.NextPoint = point;
                    spawner1.Name = "BuccaneersDenInvasionSosaria";
                    spawner1.Respawn();

                    Spawner spawner2 = wave.CreateSpawner(4, 5, 15, 0, 20, "Orc");
                    spawner2.MoveToWorld(new Point3D(2809, 2253, 0), Map.Sosaria);
                    spawner2.WayPoint = point10;
                    point10.MoveToWorld(new Point3D(2746, 2237, 0), Map.Sosaria);
                    point10.NextPoint = point11;
                    point11.MoveToWorld(new Point3D(2673, 2215, 0), Map.Sosaria);
                    point11.NextPoint = point12;
                    point12.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point12.NextPoint = point13;
                    point13.MoveToWorld(new Point3D(2687, 2164, 0), Map.Sosaria);
                    point13.NextPoint = point14;
                    point14.MoveToWorld(new Point3D(2722, 2164, 0), Map.Sosaria);
                    point14.NextPoint = point15;
                    point15.MoveToWorld(new Point3D(2718, 2115, 0), Map.Sosaria);
                    point15.NextPoint = point16;
                    point16.MoveToWorld(new Point3D(2685, 2115, 0), Map.Sosaria);
                    point16.NextPoint = point17;
                    point17.MoveToWorld(new Point3D(2639, 2099, 10), Map.Sosaria);
                    point17.NextPoint = point18;
                    point18.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point18.NextPoint = point19;
                    point19.MoveToWorld(new Point3D(2673, 2215, 0), Map.Sosaria);
                    point19.NextPoint = point10;
                    spawner2.Name = "BuccaneersDenInvasionSosaria";
                    spawner2.Respawn();

                    Spawner spawner3 = wave.CreateSpawner(6, 5, 15, 0, 20, "Orc");
                    spawner3.MoveToWorld(new Point3D(2622, 2315, 0), Map.Sosaria);
                    spawner3.WayPoint = point20;
                    point20.MoveToWorld(new Point3D(2717, 2237, 0), Map.Sosaria);
                    point20.NextPoint = point21;
                    point21.MoveToWorld(new Point3D(2673, 2215, 0), Map.Sosaria);
                    point21.NextPoint = point22;
                    point22.MoveToWorld(new Point3D(2674, 2168, 0), Map.Sosaria);
                    point22.NextPoint = point23;
                    point23.MoveToWorld(new Point3D(2690, 2164, 0), Map.Sosaria);
                    point23.NextPoint = point24;
                    point24.MoveToWorld(new Point3D(2745, 2057, 28), Map.Sosaria);
                    point24.NextPoint = point25;
                    point25.MoveToWorld(new Point3D(2686, 2045, 0), Map.Sosaria);
                    point25.NextPoint = point26;
                    point26.MoveToWorld(new Point3D(2681, 2115, 0), Map.Sosaria);
                    point26.NextPoint = point27;
                    point27.MoveToWorld(new Point3D(2731, 2116, 0), Map.Sosaria);
                    point27.NextPoint = point28;
                    point28.MoveToWorld(new Point3D(2711, 2163, 0), Map.Sosaria);
                    point28.NextPoint = point29;
                    point29.MoveToWorld(new Point3D(2687, 2164, 0), Map.Sosaria);
                    point29.NextPoint = point30;
                    point30.MoveToWorld(new Point3D(2673, 2194, 0), Map.Sosaria);
                    point30.NextPoint = point20;
                    spawner3.Name = "BuccaneersDenInvasionSosaria";
                    spawner3.Respawn();

                    Spawner spawner4 = wave.CreateSpawner(6, 5, 15, 0, 40, "Orc");
                    spawner4.MoveToWorld(new Point3D(2812, 2322, 0), Map.Sosaria);
                    spawner4.WayPoint = point31;
                    point31.MoveToWorld(new Point3D(2757, 2234, 0), Map.Sosaria);
                    point31.NextPoint = point32;
                    point32.MoveToWorld(new Point3D(2673, 2211, 0), Map.Sosaria);
                    point32.NextPoint = point33;
                    point33.MoveToWorld(new Point3D(2635, 2103, 9), Map.Sosaria);
                    point33.NextPoint = point34;
                    point34.MoveToWorld(new Point3D(2689, 2116, 0), Map.Sosaria);
                    point34.NextPoint = point35;
                    point35.MoveToWorld(new Point3D(2728, 2116, 0), Map.Sosaria);
                    point35.NextPoint = point36;
                    point36.MoveToWorld(new Point3D(2770, 2136, 0), Map.Sosaria);
                    point36.NextPoint = point37;
                    point37.MoveToWorld(new Point3D(2720, 2136, 0), Map.Sosaria);
                    point37.NextPoint = point38;
                    point38.MoveToWorld(new Point3D(2703, 2164, 0), Map.Sosaria);
                    point38.NextPoint = point39;
                    point39.MoveToWorld(new Point3D(2652, 2162, 7), Map.Sosaria);
                    point39.NextPoint = point40;
                    point40.MoveToWorld(new Point3D(2683, 2100, 0), Map.Sosaria);
                    point40.NextPoint = point41;
                    point41.MoveToWorld(new Point3D(2687, 2160, 0), Map.Sosaria);
                    point41.NextPoint = point42;
                    point42.MoveToWorld(new Point3D(2673, 2194, 0), Map.Sosaria);
                    point42.NextPoint = point31;
                    spawner4.Name = "BuccaneersDenInvasionSosaria";
                    spawner4.Respawn();

                    Spawner spawner5 = wave.CreateSpawner(5, 5, 15, 0, 30, "Orc");
                    spawner5.MoveToWorld(new Point3D(2600, 2048, 0), Map.Sosaria);
                    spawner5.WayPoint = point43;
                    point43.MoveToWorld(new Point3D(2634, 2094, 10), Map.Sosaria);
                    point43.NextPoint = point44;
                    point44.MoveToWorld(new Point3D(2685, 2115, 0), Map.Sosaria);
                    point44.NextPoint = point45;
                    point45.MoveToWorld(new Point3D(2735, 2115, 0), Map.Sosaria);
                    point45.NextPoint = point46;
                    point46.MoveToWorld(new Point3D(2723, 2187, 0), Map.Sosaria);
                    point46.NextPoint = point47;
                    point47.MoveToWorld(new Point3D(2699, 2162, 0), Map.Sosaria);
                    point47.NextPoint = point48;
                    point48.MoveToWorld(new Point3D(2685, 2164, 0), Map.Sosaria);
                    point48.NextPoint = point49;
                    point49.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point49.NextPoint = point50;
                    point50.MoveToWorld(new Point3D(2673, 2215, 0), Map.Sosaria);
                    point50.NextPoint = point51;
                    point51.MoveToWorld(new Point3D(2706, 2237, 0), Map.Sosaria);
                    point51.NextPoint = point52;
                    point52.MoveToWorld(new Point3D(2609, 2280, 6), Map.Sosaria);
                    point52.NextPoint = point43;
                    spawner5.Name = "BuccaneersDenInvasionSosaria";
                    spawner5.Respawn();

                    Spawner spawner6 = wave.CreateSpawner(1, 5, 15, 0, 10, "OrcishLord");
                    spawner6.MoveToWorld(new Point3D(2840, 2112, 0), Map.Sosaria);
                    spawner6.WayPoint = point53;
                    point53.MoveToWorld(new Point3D(2759, 2126, 0), Map.Sosaria);
                    point53.NextPoint = point54;
                    point54.MoveToWorld(new Point3D(2707, 2116, 0), Map.Sosaria);
                    point54.NextPoint = point55;
                    point55.MoveToWorld(new Point3D(2681, 2115, 0), Map.Sosaria);
                    point55.NextPoint = point56;
                    point56.MoveToWorld(new Point3D(2685, 2164, 0), Map.Sosaria);
                    point56.NextPoint = point57;
                    point57.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point57.NextPoint = point58;
                    point58.MoveToWorld(new Point3D(2673, 2211, 0), Map.Sosaria);
                    point58.NextPoint = point59;
                    point59.MoveToWorld(new Point3D(2757, 2234, 0), Map.Sosaria);
                    point59.NextPoint = point60;
                    point60.MoveToWorld(new Point3D(2673, 2211, 0), Map.Sosaria);
                    point60.NextPoint = point61;
                    point61.MoveToWorld(new Point3D(2673, 2191, 0), Map.Sosaria);
                    point61.NextPoint = point62;
                    point62.MoveToWorld(new Point3D(2689, 2164, 0), Map.Sosaria);
                    point62.NextPoint = point63;
                    point63.MoveToWorld(new Point3D(2723, 2187, 0), Map.Sosaria);
                    point63.NextPoint = point64;
                    point64.MoveToWorld(new Point3D(2725, 2193, 0), Map.Sosaria);
                    point64.NextPoint = point65;
                    point65.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point65.NextPoint = point66;
                    point66.MoveToWorld(new Point3D(2731, 2187, 0), Map.Sosaria);
                    point66.NextPoint = point67;
                    point67.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point67.NextPoint = point68;
                    point68.MoveToWorld(new Point3D(2725, 2193, 0), Map.Sosaria);
                    point68.NextPoint = point69;
                    point69.MoveToWorld(new Point3D(2723, 2127, 0), Map.Sosaria);
                    point69.NextPoint = point53;
                    spawner6.Name = "BuccaneersDenInvasionSosaria";
                    spawner6.Respawn();

                    Spawner spawner7 = wave.CreateSpawner(1, 5, 15, 0, 0, "OrcCaptain");
                    spawner7.MoveToWorld(new Point3D(2734, 2039, 0), Map.Sosaria);
                    spawner7.WayPoint = point70;
                    point70.MoveToWorld(new Point3D(2721, 2186, 0), Map.Sosaria);
                    point70.NextPoint = point71;
                    point71.MoveToWorld(new Point3D(2725, 2193, 0), Map.Sosaria);
                    point71.NextPoint = point72;
                    point72.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point72.NextPoint = point73;
                    point73.MoveToWorld(new Point3D(2731, 2187, 0), Map.Sosaria);
                    point73.NextPoint = point74;
                    point74.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point74.NextPoint = point75;
                    point75.MoveToWorld(new Point3D(2725, 2193, 0), Map.Sosaria);
                    point75.NextPoint = point70;
                    spawner7.Name = "BuccaneersDenInvasionSosaria";
                    spawner7.Respawn();

                    Spawner spawner8 = wave.CreateSpawner(1, 10, 20, 0, 10, "OrcBrute");
                    spawner8.MoveToWorld(new Point3D(2750, 1972, 0), Map.Sosaria);
                    spawner8.WayPoint = point76;
                    point76.MoveToWorld(new Point3D(2720, 2185, 0), Map.Sosaria);
                    point76.NextPoint = point77;
                    point77.MoveToWorld(new Point3D(2724, 2192, 0), Map.Sosaria);
                    point77.NextPoint = point78;
                    point78.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point78.NextPoint = point79;
                    point79.MoveToWorld(new Point3D(2731, 2187, 0), Map.Sosaria);
                    point79.NextPoint = point80;
                    point80.MoveToWorld(new Point3D(2731, 2193, 0), Map.Sosaria);
                    point80.NextPoint = point81;
                    point81.MoveToWorld(new Point3D(2724, 2192, 0), Map.Sosaria);
                    point81.NextPoint = point76;
                    spawner8.Name = "BuccaneersDenInvasionSosaria";
                    spawner8.Respawn();

                    Spawner spawner9 = wave.CreateSpawner(1, 5, 15, 0, 1, "OrcCamp");
                    spawner9.MoveToWorld(new Point3D(2642, 2170, 16), Map.Sosaria);
                    spawner9.Name = "BuccaneersDenInvasionSosaria";
                    spawner9.Respawn();

                    Spawner spawner10 = wave.CreateSpawner(1, 5, 15, 0, 1, "OrcCamp");
                    spawner10.MoveToWorld(new Point3D(2722, 2158, 0), Map.Sosaria);
                    spawner10.Name = "BuccaneersDenInvasionSosaria";
                    spawner10.Respawn();

                    World.Broadcast(33, true, "Buccaneer's Den Sosaria is under invasion.");
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 2:
                {
                    if (!InvasionWave.Stop("BuccaneersDenSosaria"))
                    {
                        from.SendMessage("No active invasion is registered here.");
                        from.SendGump(new CityInvasion(from));
                        break;
                    }

                    World.Broadcast(
                        33,
                        true,
                        "Buccaneer's Den Sosaria's invasion was successfully beaten back. No more invaders are left in the city."
                    );
                    from.SendGump(new CityInvasion(from));
                    break;
                }
            }
        }
    }
}
