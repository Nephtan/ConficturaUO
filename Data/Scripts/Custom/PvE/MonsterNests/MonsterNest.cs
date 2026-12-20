using System; // Line 1
using System.Collections;
using System.Collections.Generic;
using System.IO;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;

// Namespace declaration aligns with Server.Items to extend the game's item functionalities.
namespace Server.Items
{
    // Defines a MonsterNest item, which acts as a spawner for creatures within the game.
    public class MonsterNest : Item, ISpawner
    {
        private Timer m_SpawnTimer;
        private Timer m_RegenTimer;
        private bool m_Destroying;

        bool ISpawner.UnlinkOnTaming { get { return true; } }
        Point3D ISpawner.HomeLocation { get { return Location; } }
        int ISpawner.HomeRange { get { return RangeHome; } }

        void ISpawner.Remove(ISpawnable spawn)
        {
            if (m_Spawn != null)
                m_Spawn.Remove(spawn);
        }

        private static bool FreeDefender(BaseCreature creature)
        {
            return creature != null && !creature.Deleted && creature.Alive && !creature.Player &&
                creature.Account == null && creature.NetState == null && creature.AccessLevel == AccessLevel.Player &&
                !creature.Controlled && !creature.Summoned && !creature.IsStabled && !creature.IsBonded &&
                creature.ControlMaster == null && creature.SummonMaster == null && creature.LastOwner == null &&
                creature.SpawnerID == 0 && !(creature is MonsterNestEntity);
        }

        internal bool OwnsDefender(BaseCreature creature)
        {
            return FreeDefender(creature) && creature.Spawner == this && m_Spawn != null && m_Spawn.Contains(creature);
        }

        private void RefreshDefenders(bool loading)
        {
            if (m_Spawn == null)
                m_Spawn = new ArrayList();

            // Mobile.Spawner is transient. Only a saved member without another owner may reconnect.
            for (int i = m_Spawn.Count - 1; i >= 0; --i)
            {
                BaseCreature creature = m_Spawn[i] as BaseCreature;
                bool free = FreeDefender(creature);
                if (loading && free && creature.Spawner == null)
                    creature.Spawner = this;
                if (!free || creature.Spawner != this)
                {
                    if (creature != null && creature.Spawner == this)
                        creature.Spawner = null;
                    m_Spawn.RemoveAt(i);
                }
                else if (loading && m_Spawn.IndexOf(creature) != i)
                    m_Spawn.RemoveAt(i);
            }
        }

        private bool HasProxy
        {
            get
            {
                MonsterNestEntity entity = m_Entity as MonsterNestEntity;
                return entity != null && !entity.Deleted && entity.OwnerNest == this;
            }
        }

        private bool Placed
        {
            get { return !Deleted && Parent == null && Map != null && Map != Map.Internal; }
        }

        // Fields to hold the nest's configuration.
        public string m_NestSpawnType; // Specifies the type of creature to spawn.
        public int m_MaxCount; // The maximum number of creatures the nest can spawn.
        public TimeSpan m_RespawnTime; // The interval between spawn attempts.
        public ArrayList m_Spawn; // Tracks the creatures spawned by this nest.
        public int m_HitsMax; // The maximum health of the nest.
        public int m_Hits; // The current health of the nest.
        public int m_RangeHome; // The maximum distance spawned creatures can wander from the nest.
        public DateTime m_Attackable; // Unused: potentially could track when the nest becomes attackable.
        public int m_LootLevel; // Influences the quality of loot dropped when the nest is destroyed.
        public Mobile m_Entity; // A mobile entity that represents the nest in combat scenarios.

        // Properties expose the nest's configurable attributes to the server's administration tools.
        // Allows game masters to adjust the nest's settings in-game.
        [CommandProperty(AccessLevel.GameMaster)]
        public string NestSpawnType
        {
            get { return m_NestSpawnType; }
            set { m_NestSpawnType = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int MaxCount
        {
            get { return m_MaxCount; }
            set { m_MaxCount = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public TimeSpan RespawnTime
        {
            get { return m_RespawnTime; }
            set { m_RespawnTime = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int HitsMax
        {
            get { return m_HitsMax; }
            set { m_HitsMax = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int Hits
        {
            get { return m_Hits; }
            set { m_Hits = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int RangeHome
        {
            get { return m_RangeHome; }
            set { m_RangeHome = value; }
        }

        [CommandProperty(AccessLevel.GameMaster)]
        public int LootLevel
        {
            get { return m_LootLevel; }
            set { m_LootLevel = value; }
        }

        // Constructor sets up the nest with default properties and initializes timers for spawning and regeneration.
        [Constructable]
        public MonsterNest()
            : base(4962) // Base constructor call sets the item ID to represent the nest visually.
        {
            // Initialization of fields with default values.
            m_NestSpawnType = null;
            Name = "Monster Nest"; // Default name for the nest.
            m_Spawn = new ArrayList(); // Initialize the list to track spawned creatures.
            Weight = 0.1; // Set a nominal weight for the item.
            Hue = 1818; // Default color for the nest.
            HitsMax = 300; // Set default maximum health.
            Hits = 300; // Initialize current health to max.
            RangeHome = 10; // Default wander range for spawned creatures.
            RespawnTime = TimeSpan.FromSeconds(15.0); // Set the default respawn time for creatures.

            // Start the timers for spawning creatures and regenerating health.
            StartSpawnTimer();
            StartRegenTimer();

            // Spawn entity to represent the nest in combat.
            Movable = false; // Ensure the nest cannot be moved.
        }

        private void StartSpawnTimer()
        {
            m_SpawnTimer = new InternalTimer(this);
            m_SpawnTimer.Start();
        }

        private void StartRegenTimer()
        {
            m_RegenTimer = new RegenTimer(this);
            m_RegenTimer.Start();
        }

        public override void OnAfterDelete()
        {
            if (m_SpawnTimer != null)
            {
                m_SpawnTimer.Stop();
                m_SpawnTimer = null;
            }

            if (m_RegenTimer != null)
            {
                m_RegenTimer.Stop();
                m_RegenTimer = null;
            }

            base.OnAfterDelete();
        }

        public void UpdateEntityHealth()
        {
            if (HasProxy)
            {
                m_Entity.Hits = this.Hits;
            }
        }

        protected void InitializeMonsterNestEntity()
        {
            if (m_Entity == null)
            {
                m_Entity = new MonsterNestEntity(this);
                m_Entity.MoveToWorld(this.Location, this.Map);
            }
            UpdateEntityHealth();
        }

        public override void OnAfterSpawn()
        {
            base.OnAfterSpawn();
            UpdateEntityPosition();
        }

        private void UpdateEntityPosition()
        {
            if (!HasProxy)
                return;

            if (Placed)
            {
                if (m_Entity.Location != Location || m_Entity.Map != Map)
                    m_Entity.MoveToWorld(Location, Map);
            }
            else if (m_Entity.Map != Map.Internal)
                m_Entity.Internalize();
        }

        // Cleanup logic to ensure spawned creatures and the combat entity are properly removed when the nest is deleted.
        public override void OnDelete()
        {
            base.OnDelete(); // Call base deletion logic.

            ReleaseDefenders(false);
            if (HasProxy)
                m_Entity.Delete();
        }

        private void ReleaseDefenders(bool killed)
        {
            RefreshDefenders(false);
            // Mobile.Delete calls ISpawner.Remove, so iterate a snapshot.
            foreach (BaseCreature creature in m_Spawn.ToArray())
            {
                if (!OwnsDefender(creature))
                    continue;
                if (killed)
                    creature.Kill();
                if (OwnsDefender(creature))
                    creature.Delete();
            }
        }

        // Allows the nest to take damage and potentially be destroyed if health drops to zero.
        public void Damage(int damage)
        {
            if (!Placed || m_Destroying || damage <= 0)
                return;

            this.Hits -= damage; // Subtract damage from the nest's health.
            this.PublicOverheadMessage(MessageType.Regular, 0x22, false, damage.ToString()); // Show damage feedback.

            if (this.Hits <= 0)
                this.Destroy(); // Destroy the nest if health is depleted.
        }

        // Initiates combat with the nest when it is double-clicked by a player.
        public override void OnDoubleClick(Mobile from)
        {
            if (!Placed || m_Destroying || !HasProxy || from == null || from.Deleted ||
                from.Map != Map || !from.Alive || !from.CanSee(this))
                return;

            UpdateEntityPosition();
            if (!from.CanBeHarmful(m_Entity, false))
                return;

            from.SendMessage(0, "You begin to attack the object.");
            from.Combatant = m_Entity;
        }

        // Adds loot to the game world at the nest's location upon its destruction.
        public virtual void AddLoot()
        {
            MonsterNestLoot loot = new MonsterNestLoot(
                6585,
                this.Hue,
                this.m_LootLevel,
                "Monster Nest remains"
            );
            loot.MoveToWorld(this.Location, this.Map);
        }

        // Handles the destruction of the nest, killing all spawned monsters and dropping loot.
        public void Destroy()
        {
            if (!Placed || m_Destroying)
                return;

            m_Destroying = true;
            AddLoot();
            ReleaseDefenders(true);
            Delete();
        }

        internal void CollectLivingDefenders(Dictionary<Mobile, bool> defenders)
        {
            RefreshDefenders(false);
            foreach (BaseCreature defender in m_Spawn)
                if (defender.Map == Map)
                    defenders[defender] = true;
        }

        public int Count()
        {
            RefreshDefenders(false);
            return m_Spawn.Count;
        }

        // Allows derived nests to provide mixed-family spawn pools while preserving the
        // legacy single-type string spawning path used by existing nests.
        protected virtual BaseCreature CreateSpawnMobile()
        {
            if (this.NestSpawnType == null)
                return null;

            Type type = SpawnerType.GetType(this.NestSpawnType); // Resolve the configured type name.

            if (type == null || type.IsAbstract || !typeof(BaseCreature).IsAssignableFrom(type) ||
                type.GetConstructor(Type.EmptyTypes) == null)
                return null;

            return (BaseCreature)Activator.CreateInstance(type);
        }

        public void DoSpawn()
        {
            UpdateEntityPosition();
            if (!Placed || m_Destroying || Count() >= MaxCount)
                return;

            BaseCreature creature = null;
            try
            {
                creature = CreateSpawnMobile();
                if (creature == null)
                    return;

                creature.OnBeforeSpawn(Location, Map);
                creature.MoveToWorld(Location, Map);
                creature.Home = Location;
                creature.RangeHome = RangeHome;
                if (FreeDefender(creature) && creature.Spawner == null)
                {
                    creature.Spawner = this;
                    m_Spawn.Add(creature);
                }
            }
            catch (Exception ex)
            {
                if (FreeDefender(creature) && creature.Spawner == null)
                    creature.Delete();
                Console.WriteLine("Monster nest {0} failed to spawn ({1}).", Serial, ex.GetType().Name);
            }
        }

        // Constructor for deserialization. Required for saving and loading nest objects from data files.
        public MonsterNest(Serial serial)
            : base(serial) { }

        // Serializes the MonsterNest object's state, allowing it to be saved to a data file.
        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer); // Call the base class Serialize method.

            writer.Write((int)0); // Version number for future compatibility.
            writer.Write((string)m_NestSpawnType);
            writer.WriteMobileList(m_Spawn); // Serialize the list of spawned creatures.
            writer.Write((int)m_MaxCount);
            writer.Write((TimeSpan)m_RespawnTime);
            writer.Write((int)m_HitsMax);
            writer.Write((int)m_Hits);
            writer.Write((int)m_RangeHome);
            writer.Write((int)m_LootLevel);
            writer.Write((Mobile)m_Entity); // Serialize the combat entity.
        }

        // Deserializes the MonsterNest object's state, allowing it to be loaded from a data file.
        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader); // Call the base class Deserialize method.

            int version = reader.ReadInt(); // Version number for future compatibility.
            m_NestSpawnType = reader.ReadString();
            m_Spawn = reader.ReadMobileList();
            m_MaxCount = reader.ReadInt();
            m_RespawnTime = reader.ReadTimeSpan();
            m_HitsMax = reader.ReadInt();
            m_Hits = reader.ReadInt();
            m_RangeHome = reader.ReadInt();
            m_LootLevel = reader.ReadInt();
            m_Entity = reader.ReadMobile();

            Timer.DelayCall(TimeSpan.Zero, ResumeTimers);
        }

        private void ResumeTimers()
        {
            if (Deleted)
                return;

            RefreshDefenders(true);
            UpdateEntityPosition();
            StartSpawnTimer();
            StartRegenTimer();
        }

        // RegenTimer handles periodic regeneration of the nest's hit points.
        private class RegenTimer : Timer
        {
            private MonsterNest nest; // Reference to the nest object.

            public RegenTimer(MonsterNest n)
                : base(TimeSpan.FromMinutes(1.0)) // Set the timer to tick every minute.
            {
                nest = n;
            }

            protected override void OnTick()
            {
                if (nest != null && !nest.Deleted)
                {
                    nest.Hits += nest.HitsMax / 10; // Regenerate 10% of the nest's max hit points.

                    // Ensure hit points do not exceed maximum.
                    if (nest.Hits > nest.HitsMax)
                        nest.Hits = nest.HitsMax;

                    nest.StartRegenTimer(); // Restart the timer for continuous regeneration.
                }
            }
        }

        // InternalTimer handles the periodic spawning of creatures from the nest.
        private class InternalTimer : Timer
        {
            private MonsterNest nest; // Reference to the nest object.

            public InternalTimer(MonsterNest n)
                : base(n.RespawnTime) // Timer interval is based on the nest's respawn time.
            {
                nest = n;
            }

            protected override void OnTick()
            {
                if (nest != null && !nest.Deleted)
                {
                    nest.DoSpawn(); // Attempt to spawn a creature.
                    if (!nest.Deleted)
                        nest.StartSpawnTimer(); // Restart the timer to continue spawning.
                }
            }
        }
    }
}
