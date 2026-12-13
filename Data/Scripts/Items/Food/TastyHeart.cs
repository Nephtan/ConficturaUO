using System;
using System.Collections;
using Server.Network;
using Server.Prompts;
using Server.Targeting;

namespace Server.Items
{
    public class TastyHeart : Item
    {
        private string HeartName;

        [CommandProperty(AccessLevel.GameMaster)]
        public string Heart_Name
        {
            get { return HeartName; }
            set { HeartName = value; }
        }

        [Constructable]
        public TastyHeart()
            : this(null) { }

        [Constructable]
        public TastyHeart(string sName)
            : base(0x1CED)
        {
            if (sName != null)
            {
                HeartName = "the heart of " + sName;
            }
            else
            {
                HeartName = "heart";
            }
            Name = HeartName;
            Weight = 0.1;
        }

        private const int FillPerServing = 3;

        public override void GetProperties(ObjectPropertyList list)
        {
            base.GetProperties(list);
            list.Add("Hunger per serving: {0}", FillPerServing);
            list.Add("Blood drinkers and brain eaters also gain {0} thirst.", FillPerServing);
        }

        public override void OnDoubleClick(Mobile from)
        {
            if (from == null || from.Deleted || Deleted)
                return;

            if (from.Backpack == null || !IsChildOf(from.Backpack))
            {
                from.SendMessage("This must be in your backpack to use.");
                return;
            }
            else
            {
                if (from.Hunger < 20)
                {
                    from.Hunger += FillPerServing;
                    int iHunger = from.Hunger;

                    if (Server.Items.BaseRace.BloodDrinker(from.RaceID))
                    {
                        from.Thirst += FillPerServing;
                        if (iHunger < 5)
                            from.SendMessage("You eat the heart, but still need more blood.");
                        else if (iHunger < 10)
                            from.SendMessage("You eat the heart, but still desire more blood.");
                        else if (iHunger < 15)
                            from.SendMessage(
                                "You eat the heart, but could still induldge in blood."
                            );
                        else
                            from.SendMessage(
                                "You eat the heart, but have indulged in enough blood."
                            );
                    }
                    else if (Server.Items.BaseRace.BrainEater(from.RaceID))
                    {
                        from.Thirst += FillPerServing;
                        if (iHunger < 5)
                            from.SendMessage("You eat the heart, but still need brains.");
                        else if (iHunger < 10)
                            from.SendMessage("You eat the heart, but still desire brains.");
                        else if (iHunger < 15)
                            from.SendMessage(
                                "You eat the heart, but could still induldge in some brains."
                            );
                        else
                            from.SendMessage(
                                "You eat the heart, and you no longer hunger for brains."
                            );
                    }
                    else
                    {
                        if (iHunger < 5)
                            from.SendMessage("You eat the heart, but are still extremely hungry.");
                        else if (iHunger < 10)
                            from.SendMessage("You eat the heart, feeling more satiated.");
                        else if (iHunger < 15)
                            from.SendMessage("You eat the heart, feeling much less hungry.");
                        else
                            from.SendMessage("You eat the heart, but now feel quite full.");
                    }

                    this.Consume();

                    // Play a random "eat" sound
                    from.PlaySound(Utility.Random(0x3A, 3));

                    if (from.Body.IsHuman && !from.Mounted)
                        from.Animate(34, 5, 1, true, false, 0);

                    int iHeal = (int)from.Skills[SkillName.Tasting].Value;
                    int iHurt = from.HitsMax - from.Hits;

                    if (iHurt > 0)
                    {
                        if (iHeal > iHurt)
                        {
                            iHeal = iHurt;
                        }

                        from.Hits = from.Hits + iHeal;
                    }

                    Misc.Titles.AwardKarma(from, -50, true);
                }
                else
                {
                    from.SendMessage("You don't feel hungry enough to eat the " + HeartName + ".");
                    from.Hunger = 20;
                }
            }
        }

        public TastyHeart(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0);
            writer.Write(HeartName);
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            HeartName = reader.ReadString();
        }
    }
}
