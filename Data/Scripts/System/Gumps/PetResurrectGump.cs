using System;
using Server;
using Server.Gumps;
using Server.Mobiles;
using Server.Network;

namespace Server.Gumps
{
    public class PetResurrectGump : Gump
    {
        private const int Accept = 1;
        private const int Decline = 2;
        private const int Cancel = 3;

        private readonly Mobile m_Helper;
        private readonly Mobile m_Recipient;
        private readonly int m_DeathNumber;

        // All eight cursors have range one, even though their Target methods also check two.
        // Bandages retain the separate Veterinary rules for owners and friends.
        internal static bool CanOffer(Mobile helper, BaseCreature pet)
        {
            if (pet == null || pet.Deleted || !pet.IsDeadPet || !pet.IsBonded ||
                !pet.Controlled || pet.Summoned || pet.Map == null || pet.Map == Map.Internal ||
                helper == null || helper.Deleted || !helper.Alive || helper.Map != pet.Map ||
                !helper.InRange(pet, 1) || !helper.CanSee(pet) || !helper.InLOS(pet) ||
                !helper.CanBeBeneficial(pet, false, true))
                return false;

            Mobile owner = pet.ControlMaster;
            if (owner == null || owner.Deleted || !owner.Alive || owner.NetState == null ||
                owner.Map != pet.Map || !owner.InRange(pet, 3))
            {
                helper.SendLocalizedMessage(1049670); // The pet's owner must be nearby.
                return false;
            }

            if (pet.Region != null && pet.Region.IsPartOf("Khaldun"))
            {
                helper.SendLocalizedMessage(1010395);
                return false;
            }

            return pet.Map.CanFit(pet.Location, 16, false, false);
        }

        internal static bool Offer(Mobile helper, BaseCreature pet)
        {
            if (!CanOffer(helper, pet))
                return false;

            Mobile owner = pet.ControlMaster;
            owner.SendGump(new PetResurrectGump(owner, pet, 0.0, helper));
            return true;
        }

        private BaseCreature m_Pet;
        private double m_HitsScalar;

        public PetResurrectGump(Mobile from, BaseCreature pet)
            : this(from, pet, 0.0) { }

        public PetResurrectGump(Mobile from, BaseCreature pet, double hitsScalar)
            : this(from, pet, hitsScalar, null) { }

        private PetResurrectGump(Mobile from, BaseCreature pet, double hitsScalar, Mobile helper)
            : base(50, 50)
        {
            from.SendSound(0x0F8);
            string color = "#b7cbda";
            from.CloseGump(typeof(PetResurrectGump));

            m_Pet = pet;
            m_Helper = helper;
            m_Recipient = from;
            m_DeathNumber = pet.PetDeathNumber;
            m_HitsScalar = hitsScalar;

            this.Closable = true;
            this.Disposable = true;
            this.Dragable = true;
            this.Resizable = false;

            AddPage(0);

            int img = 9586;
            if (from.Karma < 0)
            {
                img = 9587;
            }

            AddImage(0, 0, img, Server.Misc.PlayerSettings.GetGumpHue(from));
            AddHtml(
                10,
                11,
                349,
                20,
                @"<BODY><BASEFONT Color=" + color + ">RESURRECTION</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );
            AddButton(368, 10, 4017, 4017, Cancel, GumpButtonType.Reply, 0);

            AddHtml(
                11,
                41,
                385,
                141,
                @"<BODY><BASEFONT Color="
                    + color
                    + ">Wilt thou sanctify the resurrection of "
                    + pet.Name
                    + "</BASEFONT></BODY>",
                (bool)false,
                (bool)false
            );

            AddButton(10, 225, 4023, 4023, Accept, GumpButtonType.Reply, 0);
            AddButton(367, 225, 4020, 4020, Decline, GumpButtonType.Reply, 0);
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            if (info == null || info.ButtonID <= 0 || state == null || state.Mobile == null ||
                state.Mobile.Deleted || m_Pet == null || m_Pet.Deleted || !m_Pet.IsBonded || !m_Pet.IsDeadPet)
                return;

            Mobile from = state.Mobile;

            switch (info.ButtonID)
            {
                case Decline:
                case Cancel:
                default:
                    return;
                case Accept:
                    break;
            }

            if (m_Helper != null && (from != m_Recipient || from != m_Pet.ControlMaster ||
                m_Pet.PetDeathNumber != m_DeathNumber || !CanOffer(m_Helper, m_Pet)))
            {
                from.SendLocalizedMessage(503256);
                return;
            }

            Revive(from);
        }

        private void Revive(Mobile from)
        {
            if (m_Pet.Map == null || !m_Pet.Map.CanFit(m_Pet.Location, 16, false, false))
            {
                from.SendLocalizedMessage(503256); // You fail to resurrect the creature.
                return;
            }
            else if (m_Pet.Region != null && m_Pet.Region.IsPartOf("Khaldun")) //TODO: Confirm for pets, as per Bandage's script.
            {
                from.SendLocalizedMessage(1010395); // The veil of death in this area is too strong and resists thy efforts to restore life.
                return;
            }

            m_Pet.PlaySound(0x214);
            m_Pet.FixedEffect(0x376A, 10, 16);
            m_Pet.ResurrectPet();
            if (m_Pet.Deleted || m_Pet.IsDeadPet)
                return;

            double decreaseAmount;

            if (from == m_Pet.ControlMaster)
                decreaseAmount = 0.1;
            else
                decreaseAmount = 0.2;

            for (int i = 0; i < m_Pet.Skills.Length; ++i) //Decrease all skills on pet.
                m_Pet.Skills[i].Base -= decreaseAmount;

            if (!m_Pet.IsDeadPet && m_HitsScalar > 0)
                m_Pet.Hits = (int)(m_Pet.HitsMax * m_HitsScalar);
        }
    }
}
