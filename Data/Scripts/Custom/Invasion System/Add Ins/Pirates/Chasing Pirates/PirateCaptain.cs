using System;
using Server.Custom.Confictura.Shardfolk;
using System.IO;
using System.Text;
using Server.Items;
using Server.Multis;
using Server.Targeting;

namespace Server.Mobiles
{
    public class PirateCaptainInvader : BaseCreature
    {
        private PirateShip_Boat m_PirateShip_Boat;

        #region Pirate Can Say Random Phrases From A [.txt] File

        public bool active;

        public static string path = "Data/The Pirate Captain Invader/Speech.txt";

        private DateTime nextAbilityTime;

        private StreamReader text;

        private string curspeech;

        public override bool InitialInnocent
        {
            get { return true; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public bool Active
        {
            get { return active; }
            set
            {
                if (!value)
                {
                    CloseStream();
                }

                active = value;
            }
        }

        #endregion Pirate Can Say Random Phrases From A [.txt] File

        [Constructable]
        public PirateCaptainInvader()
            : base(AIType.AI_Archer, FightMode.Closest, 15, 1, 0.2, 0.4)
        {
            Hue = Utility.RandomSkinHue();

            if (this.Female = Utility.RandomBool())
            {
                Body = 0x191;
                Name = NameList.RandomName("female");
            }
            else
            {
                Body = 0x190;
                Name = NameList.RandomName("male");
            }

            Title = "[Captain]";

            #region Pirate Can Say Random Phrases From A [.txt] File

            SpeechHue = Utility.RandomDyedHue();

            #endregion Pirate Can Say Random Phrases From A [.txt] File

            AddItem(new ThighBoots());
            AddItem(new TricorneHat(Utility.RandomRedHue()));

            Item hair = new Item(Utility.RandomList(0x203B, 0x2049, 0x2048, 0x204A));
            hair.Hue = Utility.RandomNondyedHue();
            hair.Layer = Layer.Hair;
            hair.Movable = false;
            AddItem(hair);

            if (Utility.RandomBool() && !this.Female)
            {
                Item beard = new Item(
                    Utility.RandomList(0x203E, 0x203F, 0x2040, 0x2041, 0x204B, 0x204C, 0x204D)
                );

                beard.Hue = hair.Hue;
                beard.Layer = Layer.FacialHair;
                beard.Movable = false;

                AddItem(beard);

                Item necklace = new Necklace();
                necklace.Name = "A Pirates Medallion";
                necklace.Movable = false;
                necklace.Hue = 38;

                AddItem(necklace);
            }

            SetStr(578, 620);
            SetDex(450, 500);
            SetInt(200, 300);

            SetHits(3000, 5000);
            SetDamage(30, 45);

            SetDamageType(ResistanceType.Physical, 100, 100);
            SetDamageType(ResistanceType.Fire, 25, 50);
            SetDamageType(ResistanceType.Cold, 25, 50);
            SetDamageType(ResistanceType.Energy, 25, 50);
            SetDamageType(ResistanceType.Poison, 25, 50);

            SetResistance(ResistanceType.Physical, 100, 100);
            SetResistance(ResistanceType.Fire, 25, 50);
            SetResistance(ResistanceType.Cold, 25, 50);
            SetResistance(ResistanceType.Energy, 25, 50);
            SetResistance(ResistanceType.Poison, 25, 50);

            SetSkill(SkillName.Fencing, 86.0, 97.5);
            SetSkill(SkillName.Bludgeoning, 85.0, 87.5);
            SetSkill(SkillName.MagicResist, 55.0, 67.5);
            SetSkill(SkillName.Swords, 85.0, 87.5);
            SetSkill(SkillName.Tactics, 85.0, 87.5);
            SetSkill(SkillName.FistFighting, 35.0, 37.5);
            SetSkill(SkillName.Marksmanship, 85.0, 87.5);

            #region Pirate Can Say Random Phrases From A [.txt] File

            active = true;

            #endregion Pirate Can Say Random Phrases From A [.txt] File

            CanSwim = true;

            Tamable = false;
            Fame = 5000;
            Karma = -5000;
            VirtualArmor = 66;
            {
                switch (Utility.Random(1))
                {
                    case 0:
                        AddItem(new LongPants(Utility.RandomRedHue()));
                        break;
                    case 1:
                        AddItem(new ShortPants(Utility.RandomRedHue()));
                        break;
                }

                switch (Utility.Random(3))
                {
                    case 0:
                        AddItem(new FancyShirt(Utility.RandomRedHue()));
                        break;
                    case 1:
                        AddItem(new Shirt(Utility.RandomRedHue()));
                        break;
                    case 2:
                        AddItem(new Doublet(Utility.RandomRedHue()));
                        break;
                }

                switch (Utility.Random(5))
                {
                    case 0:
                        AddItem(new Bow());
                        break;
                    case 1:
                        AddItem(new CompositeBow());
                        break;
                    case 2:
                        AddItem(new Crossbow());
                        break;
                    case 3:
                        AddItem(new RepeatingCrossbow());
                        break;
                    case 4:
                        AddItem(new HeavyCrossbow());
                        break;
                }
            }
        }

        public override void GenerateLoot()
        {
            AddLoot(LootPack.Rich);
        }

        public override bool IsScaredOfScaryThings
        {
            get { return false; }
        }
        public override bool AlwaysMurderer
        {
            get { return true; }
        }
        public override Poison PoisonImmune
        {
            get { return Poison.Regular; }
        }
        public override bool AutoDispel
        {
            get { return true; }
        }
        public override bool CanRummageCorpses
        {
            get { return true; }
        }

        #region Pirate Can Say Random Phrases From A [.txt] File

        public void Emote()
        {
            switch (Utility.Random(85))
            {
                case 1:
                    PlaySound(Female ? 785 : 1056);
                    Say("*cough!*");
                    break;
                case 2:
                    PlaySound(Female ? 818 : 1092);
                    Say("*sniff*");
                    break;
                default:
                    break;
            }
        }

        public void CloseStream()
        {
            if (text != null)
            {
                try
                {
                    text.Close();
                    text = null;
                }
                catch { }
                ;
            }
        }

        public void Talk()
        {
            if (text == null)
                return;

            try
            {
                curspeech = text.ReadLine();

                if (curspeech == null)
                    throw (new ArgumentNullException());

                Say(curspeech);
            }
            catch
            {
                CloseStream();
            }
        }

        public override void OnDeath(Container c)
        {
            CloseStream();
            base.OnDeath(c);
        }

        #endregion Pirate Can Say Random Phrases From A [.txt] File

        public override bool PlayerRangeSensitive
        {
            get { return false; }
        }

        private bool boatspawn;
        private DateTime m_NextPickup;
        private BaseBoat m_enemyboat;

        public override void OnThink()
        {
            #region Pirate Can Say Random Phrases From A [.txt] File

            if (DateTime.Now >= nextAbilityTime && Combatant == null && active == true)
            {
                nextAbilityTime = DateTime.Now + TimeSpan.FromSeconds(Utility.RandomMinMax(4, 6));

                if (text == null)
                {
                    try
                    {
                        text = new StreamReader(path, System.Text.Encoding.Default, false);
                    }
                    catch { }
                }
                Talk();
                Emote();
            }

            #endregion Pirate Can Say Random Phrases From A [.txt] File

            if (boatspawn == false)
            {
                Map map = this.Map;
                if (map == null)
                    return;
                this.Z = 0;
                m_PirateShip_Boat = new PirateShip_Boat();
                Point3D loc = this.Location;
                Point3D loccrew = this.Location;

                loc = new Point3D(this.X, this.Y - 1, Map.GetAverageZ(this.X, this.Y));
                loccrew = new Point3D(this.X, this.Y - 1, loc.Z + 1);

                m_PirateShip_Boat.MoveToWorld(loc, map);
                boatspawn = true;

                for (int i = 0; i < 5; ++i)
                {
                    PirateCrewInvader m_PirateCrewInvader = new PirateCrewInvader();
                    ShipCompany.Enlist(m_PirateShip_Boat, m_PirateCrewInvader);
                    m_PirateCrewInvader.MoveToWorld(loccrew, map);
                }
            }

            base.OnThink();
            if (DateTime.Now < m_NextPickup)
                return;

            m_enemyboat = null;
            if (m_PirateShip_Boat == null || m_PirateShip_Boat.Deleted)
                return;

            m_NextPickup = DateTime.Now + TimeSpan.FromSeconds(Utility.RandomMinMax(1, 2));
            if (!Deleted && Alive && WorldActors.Playable(Map) && Map == m_PirateShip_Boat.Map)
            {
                IPooledEnumerable nearbyItems = GetItemsInRange(200);
                try
                {
                    foreach (Item enemy in nearbyItems)
                    {
                        BaseBoat boat = enemy as BaseBoat;
                        if (boat == null || boat.Deleted || boat is PirateShip_Boat ||
                            boat.Map != Map || !HasSailor(boat))
                            continue;

                        m_enemyboat = boat;
                        break;
                    }
                }
                finally
                {
                    nearbyItems.Free();
                }
            }

            if (m_enemyboat == null || InRange(m_enemyboat, 10))
            {
                if (m_PirateShip_Boat.IsMoving)
                    m_PirateShip_Boat.StopMove(false);
                return;
            }

            Direction facing = GetDirectionTo(m_enemyboat);
            if (facing == Direction.Right || facing == Direction.Down)
                facing = Direction.East;
            else if (facing == Direction.Left || facing == Direction.Up)
                facing = Direction.West;
            if (m_PirateShip_Boat.Facing != facing)
                m_PirateShip_Boat.Facing = facing;
            m_PirateShip_Boat.StartMove(Direction.North, true);
        }

        private static bool HasSailor(BaseBoat boat)
        {
            IPooledEnumerable nearby = boat.GetMobilesInRange(16);
            try
            {
                foreach (Mobile m in nearby)
                    if (ResidentRegistry.IsHumanOnline(m) && m is PlayerMobile && m.Map == boat.Map)
                        return true;
            }
            finally
            {
                nearby.Free();
            }
            return false;
        }

        public override void OnDelete()
        {
            ShipCompany.Depart(m_PirateShip_Boat);
            CloseStream();
            base.OnDelete();
        }

        public override void OnDamagedBySpell(Mobile caster)
        {
            if (caster == this)
                return;

            SpawnPirate(caster);
        }

        public void SpawnPirate(Mobile target)
        {
            Map map = Map;
            if (Deleted || !Alive || target == null || target.Deleted || !target.Alive || target == this ||
                !WorldActors.Playable(map) || target.Map != map || !CanBeHarmful(target, false) ||
                m_PirateShip_Boat == null || m_PirateShip_Boat.Deleted || m_PirateShip_Boat.Map != map)
                return;

            int pirates = 0;

            IPooledEnumerable eable = this.GetMobilesInRange(10);

            try
            {
                foreach (Mobile m in eable)
                {
                    if (m is PirateCrewInvader)
                        ++pirates;
                }
            }
            finally
            {
                eable.Free();
            }

            if (pirates < 10 && Utility.RandomDouble() <= 0.25)
            {
                Point3D spot;
                if (!TryLanding(target, out spot))
                    return;

                PirateCrewInvader reinforcement = new PirateCrewInvader();
                ShipCompany.Enlist(m_PirateShip_Boat, reinforcement);
                reinforcement.MoveToWorld(spot, map);
                if (reinforcement.Deleted)
                    return;
                if (reinforcement.Map != map || reinforcement.Location != spot || target.Map != map ||
                    target.Deleted || !target.Alive || !reinforcement.CanBeHarmful(target, false))
                {
                    if (!reinforcement.Controlled && !reinforcement.Summoned)
                        reinforcement.Delete();
                    return;
                }
                reinforcement.Combatant = target;
            }
        }

        private static bool TryLanding(Mobile target, out Point3D spot)
        {
            Map map = target.Map;
            BaseBoat deck = BaseBoat.FindBoatAt(target.Location, map);
            int first = Utility.Random(9);
            for (int i = 0; i < 9; ++i)
            {
                int offset = (first + i) % 9;
                int x = target.X + offset % 3 - 1;
                int y = target.Y + offset / 3 - 1;
                if (x < 0 || y < 0 || x >= map.Width || y >= map.Height || offset == 4)
                    continue;
                for (int dz = 0; dz <= 4; ++dz)
                {
                    int z = target.Z + ((dz & 1) == 0 ? dz / 2 : -(dz + 1) / 2);
                    Point3D p = new Point3D(x, y, z);
                    if (BaseBoat.FindBoatAt(p, map) != deck || !map.CanFit(p, 16, true, true) ||
                        RoadGraph.Occupied(map, p, null) || !Region.Find(p, map).AllowSpawn() ||
                        (deck == null && !RoadGraph.Standing(map, p)) ||
                        !map.LineOfSight(new Point3D(x, y, z + 14), new Point3D(target.X, target.Y, target.Z + 14)))
                        continue;
                    spot = p;
                    return true;
                }
            }
            spot = Point3D.Zero;
            return false;
        }

        public override bool OnBeforeDeath()
        {
            // OnDelete starts sinking once after death is committed.
            return true;
        }

        public PirateCaptainInvader(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((Item)m_PirateShip_Boat);
            writer.Write((bool)boatspawn);
            writer.Write((int)0);

            #region Pirate Can Say Random Phrases From A [.txt] File

            writer.Write((bool)active);

            #endregion Pirate Can Say Random Phrases From A [.txt] File
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            m_PirateShip_Boat = reader.ReadItem() as PirateShip_Boat;
            boatspawn = reader.ReadBool();
            int version = reader.ReadInt();

            #region Pirate Can Say Random Phrases From A [.txt] File

            active = reader.ReadBool();

            #endregion Pirate Can Say Random Phrases From A [.txt] File
        }
    }
}
