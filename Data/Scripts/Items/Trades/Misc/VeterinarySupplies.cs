using System;
using System.Collections.Generic;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class VeterinarySupplies : Item
    {
        private int m_UsesRemaining;

        public override double DefaultWeight { get { return 5.0; } }

        [CommandProperty(AccessLevel.GameMaster)]
        public int UsesRemaining
        {
            get { return m_UsesRemaining; }
            set
            {
                m_UsesRemaining = Math.Max(0, value);
                InvalidateProperties();
            }
        }

        [Constructable]
        public VeterinarySupplies() : base(0x1E21)
        {
            Name = "veterinary supplies";
            Hue = 0x3A;
            m_UsesRemaining = 200;
        }

        public VeterinarySupplies(Serial serial) : base(serial) { }

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);
            list.Add(1060584, m_UsesRemaining.ToString()); // uses remaining: ~1_val~
            list.Add("Tend your pets within 2 tiles using Veterinary and Druidism.");
        }

        public override void OnDoubleClick(Mobile from)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || !owner.CheckAlive())
                return;

            if (Deleted || m_UsesRemaining <= 0 || owner.Backpack == null || !IsChildOf(owner.Backpack))
            {
                owner.SendMessage("You need veterinary supplies with uses remaining in your backpack.");
                return;
            }

            if (owner.Blessed || BandageContext.GetContext(owner) != null)
            {
                owner.SendMessage("You cannot use veterinary supplies while protected or applying bandages.");
                return;
            }

            if (owner.AllFollowers.Count == 0)
            {
                owner.SendMessage("You have no followers to tend.");
                return;
            }

            if (!owner.BeginAction(typeof(VeterinarySupplies)))
            {
                owner.SendMessage("Wait until you finish tending your pets before using more supplies.");
                return;
            }

            double veterinary = owner.Skills.Veterinary.Value;
            double druidism = owner.Skills[SkillName.Druidism].Value;
            double dex = Math.Min(150, Math.Max(10, owner.Dex));
            TimeSpan delay = TimeSpan.FromSeconds(9.0 - 4.5 * (dex - 10.0) / 140.0);
            bool prepared = Utility.RandomDouble() < (veterinary + druidism) / 250.0;
            owner.RevealingAction();
            if (prepared)
                owner.SendMessage("You begin tending to your nearby pets ({0:0.0} seconds).", delay.TotalSeconds);
            else
                owner.SendMessage("You fumble with the veterinary supplies.");

            NetState connection = owner.NetState;
            Timer.DelayCall(delay, delegate
            {
                try
                {
                    if (prepared && !Deleted && !owner.Deleted && owner.Alive && !owner.Blessed
                        && owner.NetState == connection && owner.Map != null && owner.Map != Map.Internal
                        && owner.Backpack != null && IsChildOf(owner.Backpack)
                        && !TurnBasedCombatBridge.IsParticipant(owner))
                        TendFollowers(owner);
                }
                finally
                {
                    owner.EndAction(typeof(VeterinarySupplies));
                }
            });
        }

        private void TendFollowers(PlayerMobile owner)
        {
            bool treated = false;
            double veterinary = owner.Skills.Veterinary.Value;
            double druidism = owner.Skills[SkillName.Druidism].Value;
            List<Mobile> followers = new List<Mobile>(owner.AllFollowers);
            foreach (Mobile follower in followers)
            {
                if (Deleted || m_UsesRemaining <= 0)
                    break;
                BaseCreature pet = follower as BaseCreature;
                if (pet == null || pet.Deleted || !pet.Controlled || pet.ControlMaster != owner
                    || pet.IsStabled || pet.Map != owner.Map || !owner.InRange(pet, 2)
                    || !owner.CanSee(pet) || !owner.InLOS(pet) || !owner.CanBeBeneficial(pet, false, true)
                    || pet is Golem || pet is Robot || pet.IsAnimatedDead || TurnBasedCombatBridge.IsParticipant(pet))
                    continue;

                if (!TreatPet(owner, pet, veterinary, druidism))
                    continue;

                treated = true;
                owner.DoBeneficial(pet);
                owner.CheckSkill(SkillName.Veterinary, 0.0, 120.0);
                owner.CheckSkill(SkillName.Druidism, 0.0, 120.0);
                UsesRemaining--;
                if (m_UsesRemaining == 0)
                {
                    owner.SendMessage("You have used the last of your veterinary supplies.");
                    Delete();
                    break;
                }
            }
            if (!treated)
                owner.SendMessage("None of your nearby pets could be treated.");
        }

        private static bool TreatPet(PlayerMobile owner, BaseCreature pet, double veterinary, double druidism)
        {
            double average = (veterinary + druidism) / 2.0;
            if (pet.IsDeadPet)
            {
                if (!pet.IsBonded || veterinary <= 80.0 || druidism <= 80.0
                    || !pet.Map.CanFit(pet.Location, 16, false, false)
                    || (pet.Region != null && pet.Region.IsPartOf("Khaldun"))
                    || Utility.RandomDouble() >= average / 200.0)
                    return false;

                BandageContext.ResurrectOwnedPet(pet);
                pet.FixedEffect(0x376A, 10, 16);
                pet.PlaySound(0x214);
                owner.SendMessage("You resurrect {0}.", pet.Name);
                return true;
            }

            if (!pet.Alive)
                return false;

            bool cured = pet.Poisoned && veterinary > 60.0 && druidism > 60.0
                && Utility.RandomDouble() < average / 150.0 && pet.CurePoison(owner);
            int before = pet.Hits;
            if (before < pet.HitsMax && !pet.Poisoned && !MortalStrike.IsWounded(pet)
                && Utility.RandomDouble() < average / 100.0)
                pet.Heal((int)(average + 25.0 + Utility.RandomDouble() * 25.0), owner, false);

            int healed = pet.Hits - before;
            if (!cured && healed <= 0)
                return false;

            if (cured)
                owner.SendMessage("You cure {0} of poison.", pet.Name);
            if (healed > 0)
                owner.SendMessage("You heal {0} for {1} hit points.", pet.Name, healed);
            pet.FixedEffect(0x376A, 10, 16);
            return true;
        }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
            writer.Write(m_UsesRemaining);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            m_UsesRemaining = reader.ReadInt();
        }
    }
}
