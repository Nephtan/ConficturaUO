/*************************************************************
 * File: CharacterClone.cs
 * Description: Defines the mobile that represents an offline
 *              player's temporary, independent double.
 *************************************************************/
using Server.Items;
using Server.Network;
using Server.Mobiles;
using System;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    /// <summary>
    /// Replica of a logged-out player. A party seat never confers pet ownership.
    /// </summary>
    public partial class CharacterClone : BaseCreature
    {
        public CharacterClone(Mobile original)
            : base(
                AIType.AI_Melee,
                FightMode.Aggressor,
                18,
                CalculateRangeFight(original),
                0.2,
                0.3
            )
        {
            Original = original;
            ControlSlots = 0;
            Player = false;
        }

        public CharacterClone(Serial serial)
            : base(serial)
        {
        }

        private Mobile m_Original;

        [CommandProperty(AccessLevel.GameMaster)]
        public Mobile Original
        {
            get { return m_Original; }
            set
            {
                if (value == m_Original)
                    return;

                if (m_Original != null)
                    Withdraw();
                CloneOfflinePlayerCharacters.Unlink(this, m_Original);
                m_Original = value;
                CloneOfflinePlayerCharacters.Link(this, value);
            }
        }

        public override void OnDelete()
        {
            Withdraw();
            RemoveMemorial();
            CloneOfflinePlayerCharacters.Unlink(this, Original);

            IMount mount = Mount;
            if (mount != null && mount.Rider == this)
            {
                mount.Rider = null;
                if (mount is MountClone)
                    ((MountClone)mount).Delete();
                else if (mount is EtherealMountClone)
                    ((EtherealMountClone)mount).Delete();
            }

            base.OnDelete();
        }

        internal bool OfflineDouble
        {
            get { return Original != null && Original.Player && Original.AccessLevel == AccessLevel.Player; }
        }

        internal bool Available
        {
            get
            {
                return !Controlled && ControlMaster == null && !Summoned && SummonMaster == null &&
                    !IsStabled && StableCustodian == null && !IsDeadPet && ControlSlots == 0 &&
                    CloneOfflinePlayerCharacters.IsCurrent(this);
            }
        }

        // A loaded player can still have a human base body until the first location
        // change reapplies the racial costume. Resolve its appearance on the double only.
        internal void RestoreRaceBody()
        {
            if (!OfflineDouble || Original.RaceID <= 0 || !Original.Alive)
                return;

            BaseRace skin = Original.FindItemOnLayer(Layer.Special) as BaseRace;
            int form = skin == null ? Original.RaceID : skin.SpeciesID;
            if (BaseRace.GetID(form) == 0)
                return;

            if (Fallen)
                m_LiveBody = form;
            else if (!IsBodyMod)
            {
                BodyValue = form;
                HueMod = 0;
            }
        }

        public void FinalizeClone()
        {
            SetHits(Str * 2);
            SetStam(Dex * 2);
            SetMana(Int * 2);

            CalculateBaseDamage();

            Hits = HitsMax;
            Stam = StamMax;
            Mana = ManaMax;

            ControlSlots = 0;

            if (Map == Map.Internal)
            {
                Map = LogoutMap;
            }
        }

        protected override BaseAI ForcedAI
        {
            get { return new OmniAI(this); }
        }

        public override int GetMaxResistance(ResistanceType type)
        {
            return 70;
        }

        public override void OnDoubleClick(Mobile from)
        {
            DisplayPaperdollTo(from);
            base.OnDoubleClick(from);
        }

        public override void OnThink()
        {
            if (Fallen)
                return;
            base.OnThink();

            if (Deleted || Original == null || Original.Deleted)
                return;

            int newRangeFight = CalculateRangeFight(this);

            if (newRangeFight != RangeFight)
            {
                RangeFight = newRangeFight;
            }

            CalculateBaseDamage();
        }

        public override bool OnBeforeDeath()
        {
            if (OfflineDouble)
            {
                Withdraw();
                m_LiveBody = BodyValue;
                // The standard creature hook can generate treasure and award kill credit.
                return true;
            }
            return base.OnBeforeDeath();
        }

        public override DeathMoveResult GetParentMoveResultFor(Item item)
        {
            return OfflineDouble ? DeathMoveResult.RemainEquiped : base.GetParentMoveResultFor(item);
        }

        public override DeathMoveResult GetInventoryMoveResultFor(Item item)
        {
            return OfflineDouble ? DeathMoveResult.RemainEquiped : base.GetInventoryMoveResultFor(item);
        }

        public override void OnDeath(Container container)
        {
            if (!OfflineDouble)
            {
                base.OnDeath(container);
                return;
            }

            // Mobile.Kill has already cleared combat, poison, hits and mana. Do not
            // create a ghost or pass through the creature reward/deletion pipeline.
            if (container != null)
                container.Delete();
            Fall();
        }

        public override void GetProperties(ObjectPropertyList list)
        {
            if (Original != null)
            {
                Original.GetProperties(list);
                if (Original.Player && Original.AccessLevel == AccessLevel.Player)
                    list.Add("Offline double");
            }
            else
            {
                base.GetProperties(list);
            }
        }

        public override bool CanRegenHits
        {
            get { return !m_Fallen; }
        }

        public override bool CanTeach
        {
            get { return true; }
        }

        internal Bandage Cloth()
        {
            if (!Available || !(Backpack is BackpackClone) || Backpack.Parent != this)
                return null;
            Bandage cloth = Backpack.FindItemByType(typeof(Bandage)) as Bandage;
            return cloth != null && !cloth.Deleted && cloth.Amount > 0 && cloth.RootParent == this &&
                cloth.GetBounce() == null && cloth.IsAccessibleTo(this) ? cloth : null;
        }

        internal BandageContext TreatSelf()
        {
            if (Target != null || Spell != null || Holding != null || BandageContext.GetClockContext(this) != null)
                return null;
            Bandage cloth = Cloth();
            if (cloth == null)
                return null;
            Use(cloth);
            if (Target != null)
                Target.Invoke(this, this);
            return BandageContext.GetContext(this);
        }

        public override bool CheckItemUse(Mobile from, Item item)
        {
            return (!OfflineDouble || from == this) && base.CheckItemUse(from, item);
        }

        public override bool CheckLift(Mobile from, Item item, ref LRReason reject)
        {
            return !OfflineDouble && base.CheckLift(from, item, ref reject);
        }

        public override bool CheckNonlocalDrop(Mobile from, Item item, Item target)
        {
            return (!OfflineDouble || from == this) && base.CheckNonlocalDrop(from, item, target);
        }

        public override bool AllowEquipFrom(Mobile from)
        {
            return (!OfflineDouble || from == this) && base.AllowEquipFrom(from);
        }

        public override Mobile GetDamageMaster(Mobile damagee)
        {
            return OfflineDouble ? null : base.GetDamageMaster(damagee);
        }

        public override bool OnDragDrop(Mobile from, Item item)
        {
            return item is Gold && OnGoldGiven(from, (Gold)item);
        }

        public override bool OnGoldGiven(Mobile from, Gold dropped)
        {
            return Available && from != null && CheckTeachingMatch(from) && AcceptLessonGold(from, dropped);
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write(1);
            writer.Write(Original);
            writer.Write(Fallen);
            if (Fallen)
            {
                writer.Write((Item)Memorial);
                writer.Write(m_LiveBody);
            }
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            Original = reader.ReadMobile();
            if (version >= 1 && reader.ReadBool())
            {
                m_Fallen = true;
                Memorial = reader.ReadItem() as DoubleTombstone;
                m_LiveBody = reader.ReadInt();
            }

            if (Original == null)
            {
                Delete();
            }
        }

        private static int CalculateRangeFight(Mobile original)
        {
            int maxRangeFight = 1;
            Item weapon =
                original.FindItemOnLayer(Layer.OneHanded)
                ?? original.FindItemOnLayer(Layer.TwoHanded);

            double meleeSkillSum =
                original.Skills[SkillName.Swords].Value
                + original.Skills[SkillName.Bludgeoning].Value
                + original.Skills[SkillName.Fencing].Value
                + original.Skills[SkillName.Bushido].Value
                + original.Skills[SkillName.Ninjitsu].Value
                + original.Skills[SkillName.Knightship].Value;

            double marksmanshipSkill = original.Skills[SkillName.Marksmanship].Value;
            double magerySkill = original.Skills[SkillName.Magery].Value;

            if (
                marksmanshipSkill >= meleeSkillSum
                && marksmanshipSkill >= magerySkill
                && weapon is BaseRanged
            )
            {
                maxRangeFight = 10;
            }
            else if (
                meleeSkillSum >= marksmanshipSkill
                && meleeSkillSum >= magerySkill
                && weapon is BaseMeleeWeapon
            )
            {
                maxRangeFight = 1;
            }
            else if (magerySkill > 0.0)
            {
                maxRangeFight = 9;
            }

            return maxRangeFight;
        }

        private void CalculateBaseDamage()
        {
            double tactics = Skills[SkillName.Tactics].Value;
            double anatomy = Skills[SkillName.Anatomy].Value;
            double lumberjacking = Skills[SkillName.Lumberjacking].Value;
            double strength = Str;

            double tacticsBonus = tactics >= 100 ? (tactics / 1.6) + 6.25 : tactics / 1.6;
            double anatomyBonus = anatomy >= 100 ? (anatomy / 2) + 5 : anatomy / 2;
            double lumberjackingBonus =
                lumberjacking >= 100 ? (lumberjacking / 5) + 10 : lumberjacking / 5;
            double strengthBonus = strength >= 100 ? (strength * 0.3) + 5 : strength * 0.3;

            double totalDamageBonus =
                tacticsBonus + anatomyBonus + lumberjackingBonus + strengthBonus;

            Item weapon = FindItemOnLayer(Layer.OneHanded) ?? FindItemOnLayer(Layer.TwoHanded);
            int minBaseDamage = 5;
            int maxBaseDamage = 10;

            if (weapon is BaseWeapon)
            {
                BaseWeapon baseWeapon = weapon as BaseWeapon;
                minBaseDamage = baseWeapon.MinDamage;
                maxBaseDamage = baseWeapon.MaxDamage;
            }

            int minFinalDamage = (int)(minBaseDamage + (minBaseDamage * totalDamageBonus / 100));
            int maxFinalDamage = (int)(maxBaseDamage + (maxBaseDamage * totalDamageBonus / 100));

            SetDamage(minFinalDamage, maxFinalDamage);
        }
    }
}
