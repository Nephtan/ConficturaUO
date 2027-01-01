using System;
using System.Collections.Generic;
using System.IO;
using Server.Custom.Confictura.Shardfolk;
using Server.Items;
using Server.Mobiles;
using Server.Spells;
using Server.Targeting;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    public partial class CharacterClone
    {
        private const string HireKind = "OfflineHire1";
        private const string NoticeKind = "OfflineNotice1";
        private const string LostKind = "OfflineLoss1";
        private static readonly Dictionary<PlayerMobile, bool> Losses = new Dictionary<PlayerMobile, bool>();
        internal CompanionLife Outing;

        // Remember one point on the restored double, independent of its interruptible outing.
        // A new double starts at logout and cannot establish another base by following a party.
        private Mobile m_OpeningOwner;
        private Map m_OpeningMap;
        private Point3D m_OpeningSite;

        internal bool OpeningSite(out Point3D site)
        {
            site = m_OpeningSite;
            return m_OpeningOwner != null && m_OpeningOwner == Original && m_OpeningMap == Map;
        }

        internal void Withdraw()
        {
            CompanionParty.Dismiss(this);
            CompanionMemory.Forget(this);
            Outing = null;
            CancelCare();
        }

        internal void CancelCare()
        {
            BandageContext care = BandageContext.GetContext(this);
            if (care != null)
                care.StopHeal();
            CancelPendingCast();
        }

        internal void FinishIdleCast()
        {
            Target cursor = Target;
            Spell cast = Spell as Spell;
            if (cursor == null || cast == null || cast.Caster != this || cast.State != SpellState.Sequencing
                || Combatant != null || !Available || TurnBasedCombatBridge.IsParticipant(this))
                return;

            // OmniAI directs beneficial magic at itself. An ended fight supplies no
            // destination, corpse or enemy for any other unfinished spell.
            if ((cursor.Flags & TargetFlags.Beneficial) != 0)
                cursor.Invoke(this, this);
            else
                cursor.Cancel(this, TargetCancelType.Canceled);
        }

        private void CancelPendingCast()
        {
            Spell cast = Spell as Spell;
            if (cast == null || cast.Caster != this)
                return;

            if (cast.State == SpellState.Sequencing && Target != null)
                Target.Cancel(this, TargetCancelType.Canceled);
            if (Spell == cast)
                cast.FinishSequence();
        }

        // An expired rescue ends this appearance until the original returns.
        private void Lost()
        {
            PlayerMobile player = ResidentRegistry.AsOriginal(Original);
            if (player != null && player.NetState == null)
                Losses[player] = true;
        }

        internal static bool LostDuringAbsence(PlayerMobile player)
        {
            return Losses.ContainsKey(player);
        }

        internal static void Returned(Mobile mobile)
        {
            if (mobile is PlayerMobile)
                Losses.Remove((PlayerMobile)mobile);
        }

        internal static void Capture(List<ServiceRecord> services)
        {
            foreach (PlayerMobile player in Losses.Keys)
                if (!player.Deleted && player.NetState == null && World.FindMobile(player.Serial) == player)
                    services.Add(new ServiceRecord { Kind = LostKind, Original = player.Serial,
                        Id = CompanionMemory.Stamp(player) });
        }

        // Read the old paid format without restoring a clock, billing a player or
        // inferring any remaining term from a legacy pet link.

        internal static void ReadServices(ResidentState state)
        {
            Dictionary<int, bool> hirers = new Dictionary<int, bool>();
            Dictionary<int, bool> bodies = new Dictionary<int, bool>();
            Dictionary<Guid, bool> ids = new Dictionary<Guid, bool>();
            foreach (ServiceRecord s in state.Services)
            {
                if (s.Kind != NoticeKind && s.Kind != HireKind)
                    continue;

                Guid id;
                PlayerMobile hirer = ResidentRegistry.AsOriginal(World.FindMobile(s.Hirer));
                if (hirer == null || hirer.Deleted || !hirer.Player || !Guid.TryParseExact(s.Id, "N", out id)
                    || id == Guid.Empty || ids.ContainsKey(id))
                    throw new InvalidDataException("Invalid clone hirer or service identity.");
                ids.Add(id, true);

                if (s.Kind == NoticeKind)
                    continue;

                CharacterClone body = World.FindMobile(s.Body) as CharacterClone;
                if (body == null || body.Deleted || body.Original == null || body.Original.Serial != s.Original
                    || body.Original == hirer || body.ControlMaster != hirer || !body.Controlled
                    || hirers.ContainsKey(s.Hirer) || bodies.ContainsKey(s.Body) || body.ControlSlots != 4
                    || (s.Status != "paused" && s.Status != "active") || s.Contract < 1 || s.Earned < s.Contract
                    || s.Earned > 60000 || s.Earned % s.Contract != 0 || s.ResumeUtc != state.SavedUtc
                    || s.ExpiresUtc < s.ResumeUtc || s.ExpiresUtc - s.ResumeUtc > s.Earned / s.Contract * TimeSpan.TicksPerHour)
                    throw new InvalidDataException("Invalid clone agreement.");
                hirers.Add(s.Hirer, true);
                bodies.Add(s.Body, true);
            }

            foreach (ServiceRecord s in state.Services)
            {
                if (s.Kind == HireKind && s.ExpiresUtc > s.ResumeUtc)
                {
                    ResidentRegistry.Quarantine("Unused offline hire " + s.Id + ". Preserve this generation for owner review.");
                    throw new InvalidDataException("Unused offline hire.");
                }
                if (s.Kind != LostKind)
                    continue;

                PlayerMobile player = ResidentRegistry.AsOriginal(World.FindMobile(s.Original));
                if (player == null || player.Deleted || player.CreationTime == DateTime.MinValue ||
                    !player.Player || s.Id != CompanionMemory.Stamp(player) || Losses.ContainsKey(player))
                    throw new InvalidDataException("Invalid offline loss identity.");
                Losses.Add(player, true);
            }
            state.Services.RemoveAll(s => s.Kind == NoticeKind || s.Kind == HireKind || s.Kind == LostKind);
        }

        // Automatic stabling used to clear ControlMaster. Retire just the old double's
        // storage links before the normal startup sweep loses the evidence of its hirer.
        private static void ReleaseStoredHires(PlayerMobile owner)
        {
            if (owner == null || !owner.Player || owner.Deleted || owner.Stabled.Count == 0)
                return;

            for (int i = owner.Stabled.Count - 1; i >= 0; --i)
            {
                CharacterClone body = owner.Stabled[i] as CharacterClone;
                if (body == null || body.Deleted || body.Original == null
                    || !body.Original.Player || body.Original.AccessLevel != AccessLevel.Player
                    || body.Map != Map.Internal || (body.ControlMaster != null && body.ControlMaster != owner))
                    continue;

                owner.Stabled.RemoveAt(i);
                while (owner.AutoStabled.Remove(body)) { }
                for (int j = owner.StableAccounts.Count - 1; j >= 0; --j)
                    if (owner.StableAccounts[j].Pet == body)
                        owner.StableAccounts.RemoveAt(j);

                body.IsStabled = false;
                if (body.StableCustodian == owner)
                    body.StableCustodian = null;
                if (body.ControlMaster == owner || body.Controlled)
                    body.SetControlMaster(null);
                CloneOfflinePlayerCharacters.ReturnFree(body);
            }
        }

        internal static void RestoreDoubles()
        {
            if (ResidentRegistry.Reason != null)
                return;

            if (!DoubleTombstone.Restore())
                return;
            List<Mobile> population = new List<Mobile>(World.Mobiles.Values);
            foreach (Mobile m in population)
                ReleaseStoredHires(ResidentRegistry.AsOriginal(m));

            foreach (Mobile m in population)
            {
                CharacterClone body = m as CharacterClone;
                if (body == null || body.Deleted)
                    continue;

                MountClone copy = body.Mount as MountClone;
                if (copy != null)
                    copy.RestoreAppearance(body);

                if (!body.OfflineDouble)
                    continue;

                // Remove the old follower cost before assigning zero slots.
                if (body.ControlMaster != null || body.Controlled)
                    body.SetControlMaster(null);
                body.ControlSlots = 0;
                CloneThings.Protect(body);
                body.StopDeleteTimer();
                if (body.Friends != null)
                    body.Friends.Clear();
                CloneOfflinePlayerCharacters.ReturnFree(body);
                body.m_OpeningOwner = body.Original;
                body.m_OpeningMap = body.Map;
                body.m_OpeningSite = body.Location;
            }
        }
    }
}
