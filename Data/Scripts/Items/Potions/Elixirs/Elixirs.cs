using System;
using System.Collections;
using System.Text;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Network;

namespace Server.Items
{
    public class ElixirAlchemy : BaseElixir
    {
        [Constructable]
        public ElixirAlchemy()
            : base(PotionEffect.ElixirAlchemy)
        {
            Name = "elixir of alchemy";
        }

        public ElixirAlchemy(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirAlchemy = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirAlchemy[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirAlchemy));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Alchemy, 0, typeof(ElixirAlchemy), TableElixirAlchemy);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirAnatomy : BaseElixir
    {
        [Constructable]
        public ElixirAnatomy()
            : base(PotionEffect.ElixirAnatomy)
        {
            Name = "elixir of anatomy";
        }

        public ElixirAnatomy(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirAnatomy = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirAnatomy[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirAnatomy));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Anatomy, 1, typeof(ElixirAnatomy), TableElixirAnatomy);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirAnimalLore : BaseElixir
    {
        [Constructable]
        public ElixirAnimalLore()
            : base(PotionEffect.ElixirAnimalLore)
        {
            Name = "elixir of druidism";
        }

        public ElixirAnimalLore(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirAnimalLore = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirAnimalLore[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirAnimalLore));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Druidism, 0, typeof(ElixirAnimalLore), TableElixirAnimalLore);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirAnimalTaming : BaseElixir
    {
        [Constructable]
        public ElixirAnimalTaming()
            : base(PotionEffect.ElixirAnimalTaming)
        {
            Name = "elixir of taming";
        }

        public ElixirAnimalTaming(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirAnimalTaming = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirAnimalTaming[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirAnimalTaming));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Taming, 0, typeof(ElixirAnimalTaming), TableElixirAnimalTaming);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirArchery : BaseElixir
    {
        [Constructable]
        public ElixirArchery()
            : base(PotionEffect.ElixirArchery)
        {
            Name = "elixir of marksmanship";
        }

        public ElixirArchery(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirArchery = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirArchery[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirArchery));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Marksmanship, 1, typeof(ElixirArchery), TableElixirArchery);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirArmsLore : BaseElixir
    {
        [Constructable]
        public ElixirArmsLore()
            : base(PotionEffect.ElixirArmsLore)
        {
            Name = "elixir of arms lore";
        }

        public ElixirArmsLore(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirArmsLore = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirArmsLore[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirArmsLore));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.ArmsLore, 0, typeof(ElixirArmsLore), TableElixirArmsLore);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirBegging : BaseElixir
    {
        [Constructable]
        public ElixirBegging()
            : base(PotionEffect.ElixirBegging)
        {
            Name = "elixir of begging";
        }

        public ElixirBegging(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirBegging = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirBegging[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirBegging));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Begging, 0, typeof(ElixirBegging), TableElixirBegging);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirBlacksmith : BaseElixir
    {
        [Constructable]
        public ElixirBlacksmith()
            : base(PotionEffect.ElixirBlacksmith)
        {
            Name = "elixir of blacksmithing";
        }

        public ElixirBlacksmith(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirBlacksmith = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirBlacksmith[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirBlacksmith));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Blacksmith, 0, typeof(ElixirBlacksmith), TableElixirBlacksmith);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirCamping : BaseElixir
    {
        [Constructable]
        public ElixirCamping()
            : base(PotionEffect.ElixirCamping)
        {
            Name = "elixir of camping";
        }

        public ElixirCamping(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirCamping = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirCamping[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirCamping));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Camping, 0, typeof(ElixirCamping), TableElixirCamping);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirCarpentry : BaseElixir
    {
        [Constructable]
        public ElixirCarpentry()
            : base(PotionEffect.ElixirCarpentry)
        {
            Name = "elixir of carpentry";
        }

        public ElixirCarpentry(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirCarpentry = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirCarpentry[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirCarpentry));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Carpentry, 0, typeof(ElixirCarpentry), TableElixirCarpentry);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirCartography : BaseElixir
    {
        [Constructable]
        public ElixirCartography()
            : base(PotionEffect.ElixirCartography)
        {
            Name = "elixir of cartography";
        }

        public ElixirCartography(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirCartography = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirCartography[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirCartography));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Cartography, 0, typeof(ElixirCartography), TableElixirCartography);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirCooking : BaseElixir
    {
        [Constructable]
        public ElixirCooking()
            : base(PotionEffect.ElixirCooking)
        {
            Name = "elixir of cooking";
        }

        public ElixirCooking(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirCooking = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirCooking[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirCooking));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Cooking, 0, typeof(ElixirCooking), TableElixirCooking);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirDetectHidden : BaseElixir
    {
        [Constructable]
        public ElixirDetectHidden()
            : base(PotionEffect.ElixirDetectHidden)
        {
            Name = "elixir of searching";
        }

        public ElixirDetectHidden(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirDetectHidden = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirDetectHidden[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirDetectHidden));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Searching, 0, typeof(ElixirDetectHidden), TableElixirDetectHidden);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirDiscordance : BaseElixir
    {
        [Constructable]
        public ElixirDiscordance()
            : base(PotionEffect.ElixirDiscordance)
        {
            Name = "elixir of discordance";
        }

        public ElixirDiscordance(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirDiscordance = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirDiscordance[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirDiscordance));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Discordance, 0, typeof(ElixirDiscordance), TableElixirDiscordance);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirEvalInt : BaseElixir
    {
        [Constructable]
        public ElixirEvalInt()
            : base(PotionEffect.ElixirEvalInt)
        {
            Name = "elixir of psychology";
        }

        public ElixirEvalInt(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirEvalInt = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirEvalInt[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirEvalInt));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Psychology, 1, typeof(ElixirEvalInt), TableElixirEvalInt);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirFencing : BaseElixir
    {
        [Constructable]
        public ElixirFencing()
            : base(PotionEffect.ElixirFencing)
        {
            Name = "elixir of fencing";
        }

        public ElixirFencing(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirFencing = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirFencing[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirFencing));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Fencing, 1, typeof(ElixirFencing), TableElixirFencing);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirFishing : BaseElixir
    {
        [Constructable]
        public ElixirFishing()
            : base(PotionEffect.ElixirFishing)
        {
            Name = "elixir of seafaring";
        }

        public ElixirFishing(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirFishing = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirFishing[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirFishing));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Seafaring, 1, typeof(ElixirFishing), TableElixirFishing);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirFletching : BaseElixir
    {
        [Constructable]
        public ElixirFletching()
            : base(PotionEffect.ElixirFletching)
        {
            Name = "elixir of bowcrafting";
        }

        public ElixirFletching(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirFletching = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirFletching[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirFletching));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Bowcraft, 0, typeof(ElixirFletching), TableElixirFletching);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirFocus : BaseElixir
    {
        [Constructable]
        public ElixirFocus()
            : base(PotionEffect.ElixirFocus)
        {
            Name = "elixir of focus";
        }

        public ElixirFocus(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirFocus = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirFocus[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirFocus));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Focus, 1, typeof(ElixirFocus), TableElixirFocus);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirForensics : BaseElixir
    {
        [Constructable]
        public ElixirForensics()
            : base(PotionEffect.ElixirForensics)
        {
            Name = "elixir of forensics";
        }

        public ElixirForensics(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirForensics = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirForensics[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirForensics));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Forensics, 1, typeof(ElixirForensics), TableElixirForensics);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirHealing : BaseElixir
    {
        [Constructable]
        public ElixirHealing()
            : base(PotionEffect.ElixirHealing)
        {
            Name = "elixir of the healer";
        }

        public ElixirHealing(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirHealing = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirHealing[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirHealing));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Healing, 1, typeof(ElixirHealing), TableElixirHealing);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirHerding : BaseElixir
    {
        [Constructable]
        public ElixirHerding()
            : base(PotionEffect.ElixirHerding)
        {
            Name = "elixir of herding";
        }

        public ElixirHerding(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirHerding = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirHerding[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirHerding));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Herding, 1, typeof(ElixirHerding), TableElixirHerding);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirHiding : BaseElixir
    {
        [Constructable]
        public ElixirHiding()
            : base(PotionEffect.ElixirHiding)
        {
            Name = "elixir of hiding";
        }

        public ElixirHiding(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirHiding = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirHiding[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirHiding));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Hiding, 1, typeof(ElixirHiding), TableElixirHiding);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirInscribe : BaseElixir
    {
        [Constructable]
        public ElixirInscribe()
            : base(PotionEffect.ElixirInscribe)
        {
            Name = "elixir of inscription";
        }

        public ElixirInscribe(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirInscribe = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirInscribe[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirInscribe));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Inscribe, 0, typeof(ElixirInscribe), TableElixirInscribe);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirItemID : BaseElixir
    {
        [Constructable]
        public ElixirItemID()
            : base(PotionEffect.ElixirItemID)
        {
            Name = "elixir of mercantile";
        }

        public ElixirItemID(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirItemID = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirItemID[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirItemID));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Mercantile, 0, typeof(ElixirItemID), TableElixirItemID);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirLockpicking : BaseElixir
    {
        [Constructable]
        public ElixirLockpicking()
            : base(PotionEffect.ElixirLockpicking)
        {
            Name = "elixir of lockpicking";
        }

        public ElixirLockpicking(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirLockpicking = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirLockpicking[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirLockpicking));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Lockpicking, 0, typeof(ElixirLockpicking), TableElixirLockpicking);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirLumberjacking : BaseElixir
    {
        [Constructable]
        public ElixirLumberjacking()
            : base(PotionEffect.ElixirLumberjacking)
        {
            Name = "elixir of lumberjacking";
        }

        public ElixirLumberjacking(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirLumberjacking = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirLumberjacking[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirLumberjacking));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Lumberjacking, 1, typeof(ElixirLumberjacking), TableElixirLumberjacking);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirMacing : BaseElixir
    {
        [Constructable]
        public ElixirMacing()
            : base(PotionEffect.ElixirMacing)
        {
            Name = "elixir of bludgeoning";
        }

        public ElixirMacing(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
            Name = "elixir of bludgeoning";
        }

        public static Hashtable TableElixirMacing = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirMacing[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirMacing));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Bludgeoning, 1, typeof(ElixirMacing), TableElixirMacing);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirMagicResist : BaseElixir
    {
        [Constructable]
        public ElixirMagicResist()
            : base(PotionEffect.ElixirMagicResist)
        {
            Name = "elixir of magic resistance";
        }

        public ElixirMagicResist(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirMagicResist = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirMagicResist[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirMagicResist));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.MagicResist, 1, typeof(ElixirMagicResist), TableElixirMagicResist);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirMeditation : BaseElixir
    {
        [Constructable]
        public ElixirMeditation()
            : base(PotionEffect.ElixirMeditation)
        {
            Name = "elixir of meditating";
        }

        public ElixirMeditation(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirMeditation = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirMeditation[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirMeditation));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Meditation, 1, typeof(ElixirMeditation), TableElixirMeditation);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirMining : BaseElixir
    {
        [Constructable]
        public ElixirMining()
            : base(PotionEffect.ElixirMining)
        {
            Name = "elixir of mining";
        }

        public ElixirMining(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirMining = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirMining[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirMining));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Mining, 1, typeof(ElixirMining), TableElixirMining);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirMusicianship : BaseElixir
    {
        [Constructable]
        public ElixirMusicianship()
            : base(PotionEffect.ElixirMusicianship)
        {
            Name = "elixir of musicianship";
        }

        public ElixirMusicianship(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirMusicianship = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirMusicianship[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirMusicianship));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Musicianship, 1, typeof(ElixirMusicianship), TableElixirMusicianship);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirParry : BaseElixir
    {
        [Constructable]
        public ElixirParry()
            : base(PotionEffect.ElixirParry)
        {
            Name = "elixir of parrying";
        }

        public ElixirParry(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirParry = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirParry[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirParry));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Parry, 1, typeof(ElixirParry), TableElixirParry);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirPeacemaking : BaseElixir
    {
        [Constructable]
        public ElixirPeacemaking()
            : base(PotionEffect.ElixirPeacemaking)
        {
            Name = "elixir of peacemaking";
        }

        public ElixirPeacemaking(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirPeacemaking = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirPeacemaking[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirPeacemaking));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Peacemaking, 0, typeof(ElixirPeacemaking), TableElixirPeacemaking);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirPoisoning : BaseElixir
    {
        [Constructable]
        public ElixirPoisoning()
            : base(PotionEffect.ElixirPoisoning)
        {
            Name = "elixir of poisoning";
        }

        public ElixirPoisoning(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirPoisoning = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirPoisoning[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirPoisoning));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Poisoning, 0, typeof(ElixirPoisoning), TableElixirPoisoning);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirProvocation : BaseElixir
    {
        [Constructable]
        public ElixirProvocation()
            : base(PotionEffect.ElixirProvocation)
        {
            Name = "elixir of provocation";
        }

        public ElixirProvocation(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirProvocation = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirProvocation[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirProvocation));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Provocation, 0, typeof(ElixirProvocation), TableElixirProvocation);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirRemoveTrap : BaseElixir
    {
        [Constructable]
        public ElixirRemoveTrap()
            : base(PotionEffect.ElixirRemoveTrap)
        {
            Name = "elixir of removing trap";
        }

        public ElixirRemoveTrap(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirRemoveTrap = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirRemoveTrap[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirRemoveTrap));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.RemoveTrap, 0, typeof(ElixirRemoveTrap), TableElixirRemoveTrap);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirSnooping : BaseElixir
    {
        [Constructable]
        public ElixirSnooping()
            : base(PotionEffect.ElixirSnooping)
        {
            Name = "elixir of snooping";
        }

        public ElixirSnooping(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirSnooping = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirSnooping[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirSnooping));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Snooping, 0, typeof(ElixirSnooping), TableElixirSnooping);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirSpiritSpeak : BaseElixir
    {
        [Constructable]
        public ElixirSpiritSpeak()
            : base(PotionEffect.ElixirSpiritSpeak)
        {
            Name = "elixir of spiritualism";
        }

        public ElixirSpiritSpeak(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirSpiritSpeak = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirSpiritSpeak[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirSpiritSpeak));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Spiritualism, 1, typeof(ElixirSpiritSpeak), TableElixirSpiritSpeak);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirStealing : BaseElixir
    {
        [Constructable]
        public ElixirStealing()
            : base(PotionEffect.ElixirStealing)
        {
            Name = "elixir of stealing";
        }

        public ElixirStealing(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirStealing = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirStealing[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirStealing));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Stealing, 0, typeof(ElixirStealing), TableElixirStealing);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirStealth : BaseElixir
    {
        [Constructable]
        public ElixirStealth()
            : base(PotionEffect.ElixirStealth)
        {
            Name = "elixir of stealth";
        }

        public ElixirStealth(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirStealth = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirStealth[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirStealth));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Stealth, 1, typeof(ElixirStealth), TableElixirStealth);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirSwords : BaseElixir
    {
        [Constructable]
        public ElixirSwords()
            : base(PotionEffect.ElixirSwords)
        {
            Name = "elixir of sword fighting";
        }

        public ElixirSwords(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirSwords = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirSwords[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirSwords));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Swords, 1, typeof(ElixirSwords), TableElixirSwords);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirTactics : BaseElixir
    {
        [Constructable]
        public ElixirTactics()
            : base(PotionEffect.ElixirTactics)
        {
            Name = "elixir of tactics";
        }

        public ElixirTactics(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirTactics = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirTactics[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirTactics));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Tactics, 1, typeof(ElixirTactics), TableElixirTactics);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirTailoring : BaseElixir
    {
        [Constructable]
        public ElixirTailoring()
            : base(PotionEffect.ElixirTailoring)
        {
            Name = "elixir of tailoring";
        }

        public ElixirTailoring(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirTailoring = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirTailoring[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirTailoring));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Tailoring, 0, typeof(ElixirTailoring), TableElixirTailoring);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirTasteID : BaseElixir
    {
        [Constructable]
        public ElixirTasteID()
            : base(PotionEffect.ElixirTasteID)
        {
            Name = "elixir of tasting";
        }

        public ElixirTasteID(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirTasteID = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirTasteID[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirTasteID));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Tasting, 0, typeof(ElixirTasteID), TableElixirTasteID);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirTinkering : BaseElixir
    {
        [Constructable]
        public ElixirTinkering()
            : base(PotionEffect.ElixirTinkering)
        {
            Name = "elixir of tinkering";
        }

        public ElixirTinkering(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirTinkering = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirTinkering[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirTinkering));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Tinkering, 0, typeof(ElixirTinkering), TableElixirTinkering);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirTracking : BaseElixir
    {
        [Constructable]
        public ElixirTracking()
            : base(PotionEffect.ElixirTracking)
        {
            Name = "elixir of tracking";
        }

        public ElixirTracking(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirTracking = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirTracking[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirTracking));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Tracking, 0, typeof(ElixirTracking), TableElixirTracking);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirVeterinary : BaseElixir
    {
        [Constructable]
        public ElixirVeterinary()
            : base(PotionEffect.ElixirVeterinary)
        {
            Name = "elixir of veterinary";
        }

        public ElixirVeterinary(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirVeterinary = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirVeterinary[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirVeterinary));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.Veterinary, 1, typeof(ElixirVeterinary), TableElixirVeterinary);
        }
    }

    //// ------------------------------------------------------------------------------------------------

    public class ElixirWrestling : BaseElixir
    {
        [Constructable]
        public ElixirWrestling()
            : base(PotionEffect.ElixirWrestling)
        {
            Name = "elixir of fist fighting";
        }

        public ElixirWrestling(Serial serial)
            : base(serial) { }

        public override void Serialize(GenericWriter writer)
        {
            base.Serialize(writer);
            writer.Write((int)0); // version
        }

        public override void Deserialize(GenericReader reader)
        {
            base.Deserialize(reader);
            int version = reader.ReadInt();
        }

        public static Hashtable TableElixirWrestling = new Hashtable();

        public static bool HasEffect(Mobile m)
        {
            return (TableElixirWrestling[m] != null);
        }

        public static void RemoveEffect(Mobile m)
        {
            EndSkill(m, typeof(ElixirWrestling));
        }

        public override void Drink(Mobile m)
        {
            DrinkSkill(m, SkillName.FistFighting, 1, typeof(ElixirWrestling), TableElixirWrestling);
        }
    }
}
