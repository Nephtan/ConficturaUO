/*
BandagePacket.cs
snicker7
08/24/06

Description:
This file adds a packethandler for the new Bandage packet in UO
Client versions 5.0.4+, which supports the BandageSelf and
BandageSelected macros in the client. The new targeting system
must be enabled in the Client for these packets to be sent in
current clients.
*/
using System;
using Server;
using Server.Items;
using Server.Mobiles;

namespace Server.Network
{
    public class BandagePacket
    {
        public static void Initialize()
        {
            PacketHandlers.RegisterExtended(0x2C, true, new OnPacketReceive(BandageRequest));
        }

        public static void BandageRequest(NetState state, PacketReader pvSrc)
        {
            Mobile from = state.Mobile;
            Serial supply = pvSrc.ReadInt32();
            Serial target = pvSrc.ReadInt32();
            ApplyMacro(from, World.FindItem(supply) as Bandage, World.FindMobile(target));
        }

        internal static void ApplyMacro(Mobile from, Bandage bandage, Mobile patient)
        {
            if (from == null || from.Deleted)
                return;
            if (from.AccessLevel < AccessLevel.Counselor && TurnBasedCombatBridge.GetTime(from) < from.NextActionTime)
            {
                DateTime now = DateTime.Now;
                if (now >= from.NextActionMessage)
                {
                    from.NextActionMessage = now + Mobile.ActionMessageDelay;
                    from.LocalOverheadMessage(MessageType.Regular, 1150, 500119); // You must wait to perform another action.
                }
                return;
            }
            if (bandage == null || bandage.Deleted)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, false, "You have no bandages left to use!");
                return;
            }
            if (patient == null || patient.Deleted)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, 500970); // Bandages cannot be used on that.
                return;
            }
            if (bandage.Map != from.Map || !from.InRange(bandage.GetWorldLocation(), Bandage.Range)
                || patient.Map != from.Map || !from.InRange(patient.Location, Bandage.Range))
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, 500295); // You are too far away to do that.
                return;
            }
            if (!from.CanSee(bandage) || !bandage.IsAccessibleTo(from) || !bandage.CheckItemUse(from)
                || !from.CanSee(patient) || !from.InLOS(patient))
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, 500447); // That is not accessible.
                return;
            }
            if (from.Blessed)
            {
                from.LocalOverheadMessage(MessageType.Regular, 1150, false, "You cannot use bandages while in this state.");
                return;
            }
            from.RevealingAction();
            if (Bandage.TryApply(from, patient, bandage))
            {
                bandage.Consume();
                from.NextActionTime = TurnBasedCombatBridge.GetTime(from) + TimeSpan.FromSeconds(0.5);
            }
        }
    }
}
