using System;
using System.Text;
using Server;
using Server.Commands;
using Server.Items;
using Server.Mobiles;
using Server.Network;
using Server.Spells;
using Server.Spells.Jester;

namespace Server.Scripts.Commands
{
    public class CastJesterSpells
    {
        public static void Initialize()
        {
            Properties.Initialize();

            SpellRegistry.RegisterShortcut(
                260,
                "CanOfSnakes",
                AccessLevel.Player,
                new CommandEventHandler(CanOfSnakes_OnCommand)
            );

            SpellRegistry.RegisterShortcut(261, "Clowns", AccessLevel.Player, new CommandEventHandler(Clowns_OnCommand));

            SpellRegistry.RegisterShortcut(
                262,
                "FlowerPower",
                AccessLevel.Player,
                new CommandEventHandler(FlowerPower_OnCommand)
            );

            SpellRegistry.RegisterShortcut(263, "Hilarity", AccessLevel.Player, new CommandEventHandler(Hilarity_OnCommand));

            SpellRegistry.RegisterShortcut(264, "Insult", AccessLevel.Player, new CommandEventHandler(Insult_OnCommand));

            SpellRegistry.RegisterShortcut(
                265,
                "JumpAround",
                AccessLevel.Player,
                new CommandEventHandler(JumpAround_OnCommand)
            );

            SpellRegistry.RegisterShortcut(
                266,
                "PoppingBalloon",
                AccessLevel.Player,
                new CommandEventHandler(PoppingBalloon_OnCommand)
            );

            SpellRegistry.RegisterShortcut(
                267,
                "RabbitInAHat",
                AccessLevel.Player,
                new CommandEventHandler(RabbitInAHat_OnCommand)
            );

            SpellRegistry.RegisterShortcut(
                268,
                "SeltzerBottle",
                AccessLevel.Player,
                new CommandEventHandler(SeltzerBottle_OnCommand)
            );

            SpellRegistry.RegisterShortcut(
                269,
                "SurpriseGift",
                AccessLevel.Player,
                new CommandEventHandler(SurpriseGift_OnCommand)
            );
        }

        public static void Register(string command, AccessLevel access, CommandEventHandler handler)
        {
            CommandSystem.Register(command, access, handler);
        }

        [Usage("CanOfSnakes")]
        [Description("Casts Can Of Nuts")]
        public static void CanOfSnakes_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new CanOfSnakes(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("Clowns")]
        [Description("Casts Clowns")]
        public static void Clowns_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new Clowns(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("FlowerPower")]
        [Description("Casts Flower Power")]
        public static void FlowerPower_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new FlowerPower(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("Hilarity")]
        [Description("Casts Hilarity")]
        public static void Hilarity_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new Hilarity(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("Insult")]
        [Description("Casts Insult")]
        public static void Insult_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new Insult(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("JumpAround")]
        [Description("Casts Jump Around")]
        public static void JumpAround_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new JumpAround(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("PoppingBalloon")]
        [Description("Casts Popping Balloon")]
        public static void PoppingBalloon_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new PoppingBalloon(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("RabbitInAHat")]
        [Description("Casts Rabbit In A Hat")]
        public static void RabbitInAHat_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new RabbitInAHat(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("SeltzerBottle")]
        [Description("Casts Seltzer Bottle")]
        public static void SeltzerBottle_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new SeltzerBottle(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }

        [Usage("SurpriseGift")]
        [Description("Casts Surprise Gift")]
        public static void SurpriseGift_OnCommand(CommandEventArgs e)
        {
            Mobile from = e.Mobile;

            if (!Multis.DesignContext.Check(e.Mobile))
                return; // They are customizing

            if (Server.Misc.GetPlayerInfo.isJester(from))
            {
                new SurpriseGift(e.Mobile, null).Cast();
            }
            else
            {
                from.SendMessage("You are not a jester!");
            }
        }
    }
}
