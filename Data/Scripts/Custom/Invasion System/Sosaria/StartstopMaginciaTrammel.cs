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
    public class StartStopMaginciatram : Gump
    {
        public static readonly bool DummyMessage = false;

        private Mobile m_Mobile;

        public StartStopMaginciatram(Mobile from)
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
                    from.CloseGump(typeof(StartStopMaginciatram));
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 1:
                {
                    InvasionWave wave = new InvasionWave("MaginciaSosaria");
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
                    /*WayPoint point12 = new WayPoint();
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
                    WayPoint point120 = wave.CreateWayPoint();*/

                    point.Name = "MaginciaInvasionSosaria";
                    point1.Name = "MaginciaInvasionSosaria";
                    point2.Name = "MaginciaInvasionSosaria";
                    point3.Name = "MaginciaInvasionSosaria";
                    point4.Name = "MaginciaInvasionSosaria";
                    point5.Name = "MaginciaInvasionSosaria";
                    point6.Name = "MaginciaInvasionSosaria";
                    point7.Name = "MaginciaInvasionSosaria";
                    point8.Name = "MaginciaInvasionSosaria";
                    point9.Name = "MaginciaInvasionSosaria";

                    point10.Name = "MaginciaInvasionSosaria";
                    point11.Name = "MaginciaInvasionSosaria";
                    /*point12.Name = "MaginciaInvasionSosaria";
                    point13.Name = "MaginciaInvasionSosaria";
                    point14.Name = "MaginciaInvasionSosaria";
                    point15.Name = "MaginciaInvasionSosaria";
                    point16.Name = "MaginciaInvasionSosaria";
                    point17.Name = "MaginciaInvasionSosaria";
                    point18.Name = "MaginciaInvasionSosaria";
                    point19.Name = "MaginciaInvasionSosaria";
        
                    point20.Name = "MaginciaInvasionSosaria";
                    point21.Name = "MaginciaInvasionSosaria";
                    point22.Name = "MaginciaInvasionSosaria";
                    point23.Name = "MaginciaInvasionSosaria";
                    point24.Name = "MaginciaInvasionSosaria";
                    point25.Name = "MaginciaInvasionSosaria";
                    point26.Name = "MaginciaInvasionSosaria";
                    point27.Name = "MaginciaInvasionSosaria";
                    point28.Name = "MaginciaInvasionSosaria";
                    point29.Name = "MaginciaInvasionSosaria";
        
                    point30.Name = "MaginciaInvasionSosaria";
                    point31.Name = "MaginciaInvasionSosaria";
                    point32.Name = "MaginciaInvasionSosaria";
                    point33.Name = "MaginciaInvasionSosaria";
                    point34.Name = "MaginciaInvasionSosaria";
                    point35.Name = "MaginciaInvasionSosaria";
                    point36.Name = "MaginciaInvasionSosaria";
                    point37.Name = "MaginciaInvasionSosaria";
                    point38.Name = "MaginciaInvasionSosaria";
                    point39.Name = "MaginciaInvasionSosaria";
        
                    point40.Name = "MaginciaInvasionSosaria";
                    point41.Name = "MaginciaInvasionSosaria";
                    point42.Name = "MaginciaInvasionSosaria";
                    point43.Name = "MaginciaInvasionSosaria";
                    point44.Name = "MaginciaInvasionSosaria";
                    point45.Name = "MaginciaInvasionSosaria";
                    point46.Name = "MaginciaInvasionSosaria";
                    point47.Name = "MaginciaInvasionSosaria";
                    point48.Name = "MaginciaInvasionSosaria";
                    point49.Name = "MaginciaInvasionSosaria";
        
                    point50.Name = "MaginciaInvasionSosaria";
                    point51.Name = "MaginciaInvasionSosaria";
                    point52.Name = "MaginciaInvasionSosaria";
                    point53.Name = "MaginciaInvasionSosaria";
                    point54.Name = "MaginciaInvasionSosaria";
                    point55.Name = "MaginciaInvasionSosaria";
                    point56.Name = "MaginciaInvasionSosaria";
                    point57.Name = "MaginciaInvasionSosaria";
                    point58.Name = "MaginciaInvasionSosaria";
                    point59.Name = "MaginciaInvasionSosaria";
        
                    point60.Name = "MaginciaInvasionSosaria";
                    point61.Name = "MaginciaInvasionSosaria";
                    point62.Name = "MaginciaInvasionSosaria";
                    point63.Name = "MaginciaInvasionSosaria";
                    point64.Name = "MaginciaInvasionSosaria";
                    point65.Name = "MaginciaInvasionSosaria";
                    point66.Name = "MaginciaInvasionSosaria";
                    point67.Name = "MaginciaInvasionSosaria";
                    point68.Name = "MaginciaInvasionSosaria";
                    point69.Name = "MaginciaInvasionSosaria";
        
                    point70.Name = "MaginciaInvasionSosaria";
                    point71.Name = "MaginciaInvasionSosaria";
                    point72.Name = "MaginciaInvasionSosaria";
                    point73.Name = "MaginciaInvasionSosaria";
                    point74.Name = "MaginciaInvasionSosaria";
                    point75.Name = "MaginciaInvasionSosaria";
                    point76.Name = "MaginciaInvasionSosaria";
                    point77.Name = "MaginciaInvasionSosaria";
                    point78.Name = "MaginciaInvasionSosaria";
                    point79.Name = "MaginciaInvasionSosaria";
                    point80.Name = "MaginciaInvasionSosaria";
                    point81.Name = "MaginciaInvasionSosaria";
        
                    point82.Name = "MaginciaInvasionSosaria";
                    point83.Name = "MaginciaInvasionSosaria";
                    point84.Name = "MaginciaInvasionSosaria";
                    point85.Name = "MaginciaInvasionSosaria";
                    point86.Name = "MaginciaInvasionSosaria";
                    point87.Name = "MaginciaInvasionSosaria";
                    point88.Name = "MaginciaInvasionSosaria";
                    point89.Name = "MaginciaInvasionSosaria";
                    point90.Name = "MaginciaInvasionSosaria";
                    point91.Name = "MaginciaInvasionSosaria";
                    point92.Name = "MaginciaInvasionSosaria";
                    point93.Name = "MaginciaInvasionSosaria";
        
                    point94.Name = "MaginciaInvasionSosaria";
                    point95.Name = "MaginciaInvasionSosaria";
                    point96.Name = "MaginciaInvasionSosaria";
                    point97.Name = "MaginciaInvasionSosaria";
                    point98.Name = "MaginciaInvasionSosaria";
                    point99.Name = "MaginciaInvasionSosaria";
                    point100.Name = "MaginciaInvasionSosaria";
                    point101.Name = "MaginciaInvasionSosaria";
                    point102.Name = "MaginciaInvasionSosaria";
                    point103.Name = "MaginciaInvasionSosaria";
                    point104.Name = "MaginciaInvasionSosaria";
                    point105.Name = "MaginciaInvasionSosaria";
        
                    point106.Name = "MaginciaInvasionSosaria";
                    point107.Name = "MaginciaInvasionSosaria";
                    point108.Name = "MaginciaInvasionSosaria";
                    point109.Name = "MaginciaInvasionSosaria";
                    point110.Name = "MaginciaInvasionSosaria";
                    point111.Name = "MaginciaInvasionSosaria";
                    point112.Name = "MaginciaInvasionSosaria";
                    point113.Name = "MaginciaInvasionSosaria";
                    point114.Name = "MaginciaInvasionSosaria";
                    point115.Name = "MaginciaInvasionSosaria";
                    point116.Name = "MaginciaInvasionSosaria";
                    point117.Name = "MaginciaInvasionSosaria";
                    point118.Name = "MaginciaInvasionSosaria";
                    point119.Name = "MaginciaInvasionSosaria";
                    point120.Name = "MaginciaInvasionSosaria";*/

                    GuardedRegion reg = from.Region as GuardedRegion;

                    if (reg == null)
                    {
                        from.SendMessage(
                            33,
                            "You are not in the guarded part of Magincia, Sosaria."
                        );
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
                    Spawner spawner1 = wave.CreateSpawner(4, 5, 15, 0, 10, "OrcBomber");
                    spawner1.MoveToWorld(new Point3D(3654, 2070, 20), Map.Sosaria);
                    spawner1.WayPoint = point;
                    point.MoveToWorld(new Point3D(3708, 2090, 5), Map.Sosaria);
                    point.NextPoint = point1;
                    point1.MoveToWorld(new Point3D(3707, 2180, 20), Map.Sosaria);
                    point1.NextPoint = point2;
                    point2.MoveToWorld(new Point3D(3675, 2180, 20), Map.Sosaria);
                    point2.NextPoint = point3;
                    point3.MoveToWorld(new Point3D(3675, 2235, 20), Map.Sosaria);
                    point3.NextPoint = point4;
                    point4.MoveToWorld(new Point3D(3741, 2235, 20), Map.Sosaria);
                    point4.NextPoint = point5;
                    point5.MoveToWorld(new Point3D(3741, 2188, 20), Map.Sosaria);
                    point5.NextPoint = point6;
                    point6.MoveToWorld(new Point3D(3707, 2188, 20), Map.Sosaria);
                    point6.NextPoint = point7;
                    point7.MoveToWorld(new Point3D(3707, 2180, 20), Map.Sosaria);
                    point7.NextPoint = point8;
                    point8.MoveToWorld(new Point3D(3675, 2180, 20), Map.Sosaria);
                    point8.NextPoint = point9;
                    point9.MoveToWorld(new Point3D(3675, 2115, 20), Map.Sosaria);
                    point9.NextPoint = point10;
                    point10.MoveToWorld(new Point3D(3754, 2115, 20), Map.Sosaria);
                    point10.NextPoint = point11;
                    point11.MoveToWorld(new Point3D(3708, 2115, 20), Map.Sosaria);
                    point11.NextPoint = point;
                    spawner1.Name = "MaginciaInvasionSosaria";
                    spawner1.Respawn();

                    /*Spawner spawner2 = new Spawner( 4, 5, 15, 0, 15, "Orc" );
                    spawner2.MoveToWorld( new Point3D(  2694, 466, 18  ), Map.Sosaria );
                    spawner2.WayPoint = point12;
                    point12.MoveToWorld( new Point3D(  2662, 469, 15  ), Map.Sosaria );
                    point12.NextPoint = point13;
                    point13.MoveToWorld( new Point3D(  2625, 469, 15  ), Map.Sosaria );
                    point13.NextPoint = point14;
                    point14.MoveToWorld( new Point3D(  2613, 507, 15  ), Map.Sosaria );
                    point14.NextPoint = point15;
                    point15.MoveToWorld( new Point3D(  2558, 513, 15  ), Map.Sosaria );
                    point15.NextPoint = point16;
                    point16.MoveToWorld( new Point3D(  2558, 496, 0  ), Map.Sosaria );
                    point16.NextPoint = point17;
                    point17.MoveToWorld( new Point3D(  2576, 479, 0  ), Map.Sosaria );
                    point17.NextPoint = point18;
                    point18.MoveToWorld( new Point3D(  2558, 496, 0  ), Map.Sosaria );
                    point18.NextPoint = point19;
                    point19.MoveToWorld( new Point3D(  2558, 528, 15  ), Map.Sosaria );
                    point19.NextPoint = point20;
                    point20.MoveToWorld( new Point3D(  2569, 537, 15  ), Map.Sosaria );
                    point20.NextPoint = point21;
                    point21.MoveToWorld( new Point3D(  2599, 531, 15  ), Map.Sosaria );
                    point21.NextPoint = point22;
                    point22.MoveToWorld( new Point3D(  2599, 504, 0  ), Map.Sosaria );
                    point22.NextPoint = point23;
                    point23.MoveToWorld( new Point3D(  2606, 502, 0  ), Map.Sosaria );
                    point23.NextPoint = point24;
                    point24.MoveToWorld( new Point3D(  2604, 496, 20  ), Map.Sosaria );
                    point24.NextPoint = point25;
                    point25.MoveToWorld( new Point3D(  2578, 500, 22  ), Map.Sosaria );
                    point25.NextPoint = point26;
                    point26.MoveToWorld( new Point3D(  2582, 493, 40  ), Map.Sosaria );
                    point26.NextPoint = point27;
                    point27.MoveToWorld( new Point3D(  2609, 469, 40  ), Map.Sosaria );
                    point27.NextPoint = point28;
                    point28.MoveToWorld( new Point3D(  2602, 466, 60  ), Map.Sosaria );
                    point28.NextPoint = point29;
                    point29.MoveToWorld( new Point3D(  2604, 453, 60  ), Map.Sosaria );
                    point29.NextPoint = point30;
                    point30.MoveToWorld( new Point3D(  2591, 457, 60  ), Map.Sosaria );
                    point30.NextPoint = point31;
                    point31.MoveToWorld( new Point3D(  2604, 453, 60  ), Map.Sosaria );
                    point31.NextPoint = point32;
                    point32.MoveToWorld( new Point3D(  2602, 466, 60  ), Map.Sosaria );
                    point32.NextPoint = point33;
                    point33.MoveToWorld( new Point3D(  2609, 469, 40  ), Map.Sosaria );
                    point33.NextPoint = point34;
                    point34.MoveToWorld( new Point3D(  2582, 493, 40   ), Map.Sosaria );
                    point34.NextPoint = point35;
                    point35.MoveToWorld( new Point3D(  2578, 500, 22  ), Map.Sosaria );
                    point35.NextPoint = point36;
                    point36.MoveToWorld( new Point3D(  2604, 496, 20  ), Map.Sosaria );
                    point36.NextPoint = point37;
                    point37.MoveToWorld( new Point3D(  2606, 502, 0  ), Map.Sosaria );
                    point37.NextPoint = point14;
                    spawner2.Name = "MaginciaInvasionSosaria";
                    spawner2.Respawn();
        
                    Spawner spawner3 = wave.CreateSpawner( 6, 5, 15, 0, 10, "Orc" );
                    spawner3.MoveToWorld( new Point3D(  2555, 370, 15  ), Map.Sosaria );
                    spawner3.WayPoint = point38;
                    point38.MoveToWorld( new Point3D(  2532, 389, 15  ), Map.Sosaria );
                    point38.NextPoint = point39;
                    point39.MoveToWorld( new Point3D(  2510, 386, 15  ), Map.Sosaria );
                    point39.NextPoint = point40;
                    point40.MoveToWorld( new Point3D(  2500, 419, 15  ), Map.Sosaria );
                    point40.NextPoint = point41;
                    point41.MoveToWorld( new Point3D(  2445, 419, 15  ), Map.Sosaria );
                    point41.NextPoint = point42;
                    point42.MoveToWorld( new Point3D(  2445, 447, 15  ), Map.Sosaria );
                    point42.NextPoint = point43;
                    point43.MoveToWorld( new Point3D(  2501, 444, 15  ), Map.Sosaria );
                    point43.NextPoint = point44;
                    point44.MoveToWorld( new Point3D(  2501, 485, 15  ), Map.Sosaria );
                    point44.NextPoint = point45;
                    point45.MoveToWorld( new Point3D(  2469, 483, 15  ), Map.Sosaria );
                    point45.NextPoint = point46;
                    point46.MoveToWorld( new Point3D(  2469, 461, 15  ), Map.Sosaria );
                    point46.NextPoint = point47;
                    point47.MoveToWorld( new Point3D(  2476, 461, 15  ), Map.Sosaria );
                    point47.NextPoint = point48;
                    point48.MoveToWorld( new Point3D(  2476, 435, 15  ), Map.Sosaria );
                    point48.NextPoint = point49;
                    point49.MoveToWorld( new Point3D(  2467, 435, 15  ), Map.Sosaria );
                    point49.NextPoint = point50;
                    point50.MoveToWorld( new Point3D(  2467, 418, 15  ), Map.Sosaria );
                    point50.NextPoint = point51;
                    point51.MoveToWorld( new Point3D(  2500, 419, 15  ), Map.Sosaria );
                    point51.NextPoint = point39;
                    spawner3.Name = "MaginciaInvasionSosaria";
                    spawner3.Respawn();
        
                    Spawner spawner4 = wave.CreateSpawner( 4, 5, 15, 0, 50, "Orc" );
                    spawner4.MoveToWorld( new Point3D(  2598, 747, 0  ), Map.Sosaria );
                    spawner4.WayPoint = point52;
                    point52.MoveToWorld( new Point3D(  2579, 690, 0  ), Map.Sosaria );
                    point52.NextPoint = point53;
                    point53.MoveToWorld( new Point3D(  2561, 623, 0  ), Map.Sosaria );
                    point53.NextPoint = point54;
                    point54.MoveToWorld( new Point3D(  2513, 620, 0  ), Map.Sosaria );
                    point54.NextPoint = point55;
                    point55.MoveToWorld( new Point3D(  2517, 562, 0  ), Map.Sosaria );
                    point55.NextPoint = point56;
                    point56.MoveToWorld( new Point3D(  2486, 564, 5  ), Map.Sosaria );
                    point56.NextPoint = point57;
                    point57.MoveToWorld( new Point3D(  2486, 544, 0  ), Map.Sosaria );
                    point57.NextPoint = point58;
                    point58.MoveToWorld( new Point3D(  2465, 543, 0  ), Map.Sosaria );
                    point58.NextPoint = point59;
                    point59.MoveToWorld( new Point3D(  2465, 528, 15  ), Map.Sosaria );
                    point59.NextPoint = point60;
                    point60.MoveToWorld( new Point3D(  2455, 528, 15  ), Map.Sosaria );
                    point60.NextPoint = point61;
                    point61.MoveToWorld( new Point3D(  2455, 513, 15  ), Map.Sosaria );
                    point61.NextPoint = point62;
                    point62.MoveToWorld( new Point3D(  2475, 513, 15  ), Map.Sosaria );
                    point62.NextPoint = point63;
                    point63.MoveToWorld( new Point3D(  2475, 528, 15  ), Map.Sosaria );
                    point63.NextPoint = point60;
                    spawner4.Name = "MaginciaInvasionSosaria";
                    spawner4.Respawn();
        
                    Spawner spawner5 = wave.CreateSpawner( 6, 5, 15, 0, 4, "Orc" );
                    spawner5.MoveToWorld( new Point3D(  2579, 376, 5  ), Map.Sosaria );
                    spawner5.WayPoint = point65;
                    point64.MoveToWorld( new Point3D(  2579, 398, 15  ), Map.Sosaria );
                    point64.NextPoint = point65;
                    point65.MoveToWorld( new Point3D(  2623, 437, 15  ), Map.Sosaria );
                    point65.NextPoint = point66;
                    point66.MoveToWorld( new Point3D(  2617, 506, 15  ), Map.Sosaria );
                    point66.NextPoint = point67;
                    point67.MoveToWorld( new Point3D(  2562, 513, 15  ), Map.Sosaria );
                    point67.NextPoint = point68;
                    point68.MoveToWorld( new Point3D(  2551, 501, 15  ), Map.Sosaria );
                    point68.NextPoint = point69;
                    point69.MoveToWorld( new Point3D(  2525, 501, 15  ), Map.Sosaria );
                    point69.NextPoint = point70;
                    point70.MoveToWorld( new Point3D(  2525, 516, 0  ), Map.Sosaria );
                    point70.NextPoint = point71;
                    point71.MoveToWorld( new Point3D(  2489, 516, 0  ), Map.Sosaria );
                    point71.NextPoint = point72;
                    point72.MoveToWorld( new Point3D(  2489, 482, 15  ), Map.Sosaria );
                    point72.NextPoint = point73;
                    point73.MoveToWorld( new Point3D(  2500, 484, 15  ), Map.Sosaria );
                    point73.NextPoint = point74;
                    point74.MoveToWorld( new Point3D(  2500, 442, 15  ), Map.Sosaria );
                    point74.NextPoint = point75;
                    point75.MoveToWorld( new Point3D(  2514, 442, 15  ), Map.Sosaria );
                    point75.NextPoint = point76;
                    point76.MoveToWorld( new Point3D(  2514, 419, 15  ), Map.Sosaria );
                    point76.NextPoint = point77;
                    point77.MoveToWorld( new Point3D(  2445, 419, 15  ), Map.Sosaria );
                    point77.NextPoint = point78;
                    point78.MoveToWorld( new Point3D(  2444, 444, 15  ), Map.Sosaria );
                    point78.NextPoint = point79;
                    point79.MoveToWorld( new Point3D(  2531, 444, 15  ), Map.Sosaria );
                    point79.NextPoint = point69;
                    spawner5.Name = "MaginciaInvasionSosaria";
                    spawner5.Respawn();
        
                    Spawner spawner6 = wave.CreateSpawner( 1, 5, 15, 0, 0, "OrcishLord" );
                    spawner6.MoveToWorld( new Point3D(  2420, 420, 15  ), Map.Sosaria );
                    spawner6.WayPoint = point80;
                    point80.MoveToWorld( new Point3D(  2489, 419, 15  ), Map.Sosaria );
                    point80.NextPoint = point81;
                    point81.MoveToWorld( new Point3D(  2491, 442, 15  ), Map.Sosaria );
                    point81.NextPoint = point82;
                    point82.MoveToWorld( new Point3D(  2476, 442, 15  ), Map.Sosaria );
                    point82.NextPoint = point83;
                    point83.MoveToWorld( new Point3D(  2475, 460, 15  ), Map.Sosaria );
                    point83.NextPoint = point84;
                    point84.MoveToWorld( new Point3D(  2467, 460, 15  ), Map.Sosaria );
                    point84.NextPoint = point85;
                    point85.MoveToWorld( new Point3D(  2469, 481, 15  ), Map.Sosaria );
                    point85.NextPoint = point86;
                    point86.MoveToWorld( new Point3D(  2491, 481, 15  ), Map.Sosaria );
                    point86.NextPoint = point87;
                    point87.MoveToWorld( new Point3D(  2488, 564, 5  ), Map.Sosaria );
                    point87.NextPoint = point88;
                    point88.MoveToWorld( new Point3D(  2514, 561, 0  ), Map.Sosaria );
                    point88.NextPoint = point89;
                    point89.MoveToWorld( new Point3D(  2516, 529, 0  ), Map.Sosaria );
                    point89.NextPoint = point90;
                    point90.MoveToWorld( new Point3D(  2489, 529, 0  ), Map.Sosaria );
                    point90.NextPoint = point91;
                    point91.MoveToWorld( new Point3D(  2489, 493, 15  ), Map.Sosaria );
                    point91.NextPoint = point92;
                    point92.MoveToWorld( new Point3D(  2504, 482, 15  ), Map.Sosaria );
                    point92.NextPoint = point80;
                    spawner6.Name = "MaginciaInvasionSosaria";
                    spawner6.Respawn();
        
                    Spawner spawner7 = wave.CreateSpawner( 1, 5, 15, 0, 0, "OrcCaptain" );
                    spawner7.MoveToWorld( new Point3D(  1351, 1757, 17  ), Map.Sosaria );
                    spawner7.WayPoint = point93;
                    point93.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point93.NextPoint = point94;
                    point94.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point94.NextPoint = point95;
                    point95.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point95.NextPoint = point96;
                    point96.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point96.NextPoint = point97;
                    point97.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point97.NextPoint = point98;
                    point98.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point98.NextPoint = point99;
                    point99.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point99.NextPoint = point100;
                    point100.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point100.NextPoint = point101;
                    point101.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point101.NextPoint = point102;
                    point102.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point102.NextPoint = point103;
                    spawner7.Name = "MaginciaInvasionSosaria";
                    spawner7.Respawn();
        
                    Spawner spawner8 = wave.CreateSpawner( 1, 10, 20, 0, 10, "OrcBrute" );
                    spawner8.MoveToWorld( new Point3D(  1370, 1749, 3  ), Map.Sosaria );
                    spawner8.WayPoint = point103;
                    point103.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point103.NextPoint = point104;
                    point104.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point104.NextPoint = point105;
                    point105.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point105.NextPoint = point106;
                    point106.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point106.NextPoint = point107;
                    point107.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point107.NextPoint = point108;
                    point108.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point108.NextPoint = point109;
                    point109.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point109.NextPoint = point110;
                    point110.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point110.NextPoint = point111;
                    point111.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point111.NextPoint = point112;
                    point112.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point112.NextPoint = point113;
                    point113.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point113.NextPoint = point114;
                    point114.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point114.NextPoint = point115;
                    point115.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point125.NextPoint = point116;
                    point116.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point116.NextPoint = point117;
                    point117.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point117.NextPoint = point118;
                    point118.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point118.NextPoint = point119;
                    point119.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point119.NextPoint = point120;
                    point120.MoveToWorld( new Point3D(  2491, 419, 15  ), Map.Sosaria );
                    point120.NextPoint = point103;
                    spawner8.Name = "MaginciaInvasionSosaria";
                    spawner8.Respawn();*/

                    World.Broadcast(33, true, "Magincia Sosaria is under invasion.");
                    from.SendGump(new CityInvasion(from));
                    break;
                }
                case 2:
                {
                    if (!InvasionWave.Stop("MaginciaSosaria"))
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
                            "You are not in a The guarded part of Magincia, Sosaria."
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
                            "If you are not in a The guarded part of Magincia, Sosaria."
                        );
                        from.SendMessage(
                            33,
                            "You will have to go there and use [toggleguarded to turn the guards on."
                        );
                    }
                    World.Broadcast(
                        33,
                        true,
                        "Magincia Sosaria's invasion was successfully beaten back. No more invaders are left in the city."
                    );
                    from.SendGump(new CityInvasion(from));
                    break;
                }
            }
        }
    }
}
