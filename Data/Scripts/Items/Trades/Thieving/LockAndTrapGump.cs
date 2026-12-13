using System;
using Server.Custom.Confictura;
using Server.Factions;
using Server.Gumps;
using Server.Mobiles;
using Server.Network;
using Server.Targeting;

namespace Server.Items
{
    public sealed class LockAndTrapGump : ParchmentGump
    {
        private enum ActionButton
        {
            Pick = 1,
            Disarm
        }

        private readonly PlayerMobile m_Player;
        private readonly Item m_Target;
        private readonly object m_TargetOwner;
        private readonly Lockpick m_Tool;
        private readonly object m_ToolOwner;
        private readonly Target m_DisarmTarget;
        private readonly DateTime m_SkillTime;

        // The normal item and skill entry points run synchronously. Supply their target once
        // when the player has already selected it, keeping their region, turn and skill gates.
        private static LockAndTrapGump m_Applying;

        private LockAndTrapGump(PlayerMobile player, Item item, Lockpick tool, Target disarmTarget) : base(110, 100)
        {
            m_Player = player;
            m_Target = item;
            m_TargetOwner = item.RootParent;
            m_Tool = tool;
            m_ToolOwner = tool == null ? null : tool.RootParent;
            m_DisarmTarget = disarmTarget;
            m_SkillTime = player.NextSkillTime;

            bool hasLock = item is Container && item is ILockpickable;
            AddParchment(370, hasLock ? 224 : 190, "LOCKS AND TRAPS");
            if (String.IsNullOrEmpty(item.Name))
                AddHtmlLocalized(40, 72, 285, 24, item.LabelNumber, LocalizedInk, false, false);
            else
                AddInk(40, 72, 285, Ink, item.Name);

            int y = 111;
            if (hasLock)
            {
                AddButton(40, y, 4005, 4007, (int)ActionButton.Pick, GumpButtonType.Reply, 0);
                AddInk(78, y + 1, 235, Sepia, "Pick the lock");
                y += 34;
            }
            AddButton(40, y, 4005, 4007, (int)ActionButton.Disarm, GumpButtonType.Reply, 0);
            AddInk(78, y + 1, 235, Sepia, "Disarm the trap");
        }

        public static bool TryOpen(Mobile from, Item target, Lockpick tool, Target disarmTarget = null)
        {
            PlayerMobile player = from as PlayerMobile;
            if (player == null || player.GetFlag(PlayerFlag.DirectLockAndTrap)
                || (m_Applying != null && m_Applying.m_Player == player)
                || !(target is TrapableContainer || target is HiddenTrap || target is BaseFactionTrap))
                return false;

            // Opening a chooser is only a preview. Reserve the turn action when a button is used.
            TurnBasedCombatBridge.InvalidateTargetIntent(player, target);
            TurnBasedCombatBridge.RefundPendingAction(player, target);
            player.CloseGump(typeof(LockAndTrapGump));
            if (!player.InRange(target.GetWorldLocation(), 2) || target.Map != player.Map)
                player.LocalOverheadMessage(MessageType.Regular, 1150, 500446);
            else if (!player.CanSee(target) || !player.InLOS(target))
                player.LocalOverheadMessage(MessageType.Regular, 1150, 500237);
            else
                player.SendGump(new LockAndTrapGump(player, target, tool,
                    TurnBasedCombatBridge.IsParticipant(player) ? null : disarmTarget));
            return true;
        }

        internal static void BeginTarget(Mobile from, Target cursor, int prompt)
        {
            if (m_Applying != null && m_Applying.m_Player == from)
                cursor.Invoke(from, m_Applying.m_Target);
            else
            {
                from.Target = cursor;
                from.SendLocalizedMessage(prompt);
            }
        }

        private Lockpick FindTool()
        {
            if (m_Tool != null)
            {
                if (!m_Tool.Deleted && m_Tool.RootParent == m_ToolOwner
                    && m_Tool.Map == m_Player.Map && m_Player.InRange(m_Tool.GetWorldLocation(), 2))
                    return m_Tool;
                return null;
            }

            if (m_Player.Backpack != null)
            {
                bool card = Server.Misc.ContainerFunctions.IsSpaceCrate(m_Target.ItemID);
                foreach (Lockpick pick in m_Player.Backpack.FindItemsByType(typeof(Lockpick)))
                {
                    if ((pick.ItemID == 0x3A75) == card && !pick.InSecureTrade && pick.IsAccessibleTo(m_Player))
                        return pick;
                }
            }
            return null;
        }

        public override void OnResponse(NetState state, RelayInfo info)
        {
            PlayerMobile player = state.Mobile as PlayerMobile;
            if (player != m_Player || !player.Alive || player.Deleted || info.ButtonID == 0
                || player.GetFlag(PlayerFlag.DirectLockAndTrap))
                return;

            if (m_Target.Deleted || m_Target.RootParent != m_TargetOwner)
            {
                player.LocalOverheadMessage(MessageType.Regular, 1150, 500447);
                return;
            }
            if (player.Target != null)
            {
                player.LocalOverheadMessage(MessageType.Regular, 1150, false, "Finish choosing your current target first.");
                return;
            }

            LockAndTrapGump previous = m_Applying;
            m_Applying = this;
            try
            {
                switch ((ActionButton)info.ButtonID)
                {
                    case ActionButton.Pick:
                        if (!(m_Target is Container && m_Target is ILockpickable))
                            return;
                        Lockpick pick = FindTool();
                        if (pick == null)
                            player.LocalOverheadMessage(MessageType.Regular, 1150, false,
                                m_Tool != null ? "Your original tool is no longer available."
                                : "You need the appropriate lockpick or key card in your backpack.");
                        else
                            player.Use(pick);
                        break;
                    case ActionButton.Disarm:
                        // The original skill paid its delay before choosing this target. Finish that
                        // same action unless another skill or the turn system has taken over.
                        if (m_DisarmTarget != null && m_SkillTime == player.NextSkillTime
                            && !TurnBasedCombatBridge.IsParticipant(player) && player.Spell == null)
                        {
                            if (player.Region.OnSkillUse(player, (int)SkillName.RemoveTrap)
                                && player.AllowSkillUse(SkillName.RemoveTrap))
                                m_DisarmTarget.Invoke(player, m_Target);
                        }
                        else if (!player.UseSkill(SkillName.RemoveTrap) && player.Alive
                            && player.Map == m_Target.Map && player.InRange(m_Target.GetWorldLocation(), 2)
                            && player.CanSee(m_Target))
                            player.SendGump(new LockAndTrapGump(player, m_Target, m_Tool, null));
                        break;
                }
            }
            finally
            {
                m_Applying = previous;
            }
        }
    }
}
