using System;
using Server.Custom.Confictura;
using Server.Gumps;
using Server.Network;

namespace Server.Mobiles
{
    internal sealed class TrainingQuoteGump : ParchmentGump
    {
        private readonly PlayerMobile m_Student;
        private readonly BaseCreature m_Trainer;
        private readonly SkillName m_Skill;
        private readonly int m_Start;
        private readonly int m_Price;
        private bool m_Answered;

        internal TrainingQuoteGump(PlayerMobile student, BaseCreature trainer, SkillName skill, int price)
            : base(65, 60)
        {
            m_Student = student;
            m_Trainer = trainer;
            m_Skill = skill;
            m_Start = student.Skills[skill].BaseFixedPoint;
            m_Price = price;

            AddParchment(464, 328, "A lesson in " + Utility.FixHtml(student.Skills[skill].Name));
            AddInk(38, 78, 385, Sepia, "Instructor: " + trainer.Name);
            AddInk(38, 107, 385, Ink, String.Format("Base skill: {0:F1} to {1:F1}", m_Start / 10.0, (m_Start + price) / 10.0));
            AddInk(38, 135, 385, Ink, "Price for the full lesson: " + price + " gold");
            AddInk(38, 165, 385, Ink, "Payment uses coins from your pack first, then your bank.");
            AddInk(38, 193, 385, Ink, "For a shorter lesson, hand the trainer fewer coins.");
            AddButton(39, 240, 4005, 4007, 1, GumpButtonType.Reply, 0);
            AddInk(75, 240, 180, Sepia, "Pay " + price + " gold");
            AddButton(257, 240, 4017, 4019, 0, GumpButtonType.Reply, 0);
            AddInk(294, 240, 115, Ink, "Close");
        }

        internal int Price { get { return m_Price; } }

        internal bool Matches(BaseCreature trainer, SkillName learning)
        {
            return trainer == m_Trainer && learning == m_Skill;
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            if (sender == null || sender.Mobile != m_Student || m_Student.NetState != sender
                || m_Student.TrainingQuote != this || m_Answered || info.ButtonID != 1)
                return;

            m_Answered = true;
            int points = 0;
            if (m_Trainer.Deleted || !m_Trainer.Alive || m_Student.Map != m_Trainer.Map
                || !m_Student.InRange(m_Trainer.Location, 3) || !m_Student.CanSee(m_Trainer)
                || !m_Student.InLOS(m_Trainer) || m_Trainer.Combatant != null
                || !Matches(m_Trainer, m_Student.Learning) || m_Student.Skills[m_Skill].BaseFixedPoint != m_Start
                || m_Trainer.CheckTeachSkills(m_Skill, m_Student, 0, ref points, false) != BaseCreature.TeachResult.Success
                || points != m_Price)
            {
                m_Student.TrainingQuote = null;
                m_Student.Learning = (SkillName)(-1);
                m_Student.SendMessage("The lesson is no longer available at that price. Ask the trainer for a new quote.");
                return;
            }

            TownsfolkPayment payment = TownsfolkPayment.Prepare(m_Student, m_Price);
            if (payment == null)
            {
                m_Student.SendMessage("You lack the gold for the full lesson. You can still hand the trainer a smaller amount.");
                return;
            }

            if (m_Trainer.Teach(m_Skill, m_Student, m_Price, true))
            {
                payment.Collect();
                m_Student.SendMessage("Training paid: {0} gold from your pack and {1} from your bank.", payment.PackAmount, payment.BankAmount);
            }
        }
    }
}
