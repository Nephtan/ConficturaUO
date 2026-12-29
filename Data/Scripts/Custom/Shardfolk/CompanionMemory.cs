using System;
using System.Collections.Generic;
using Server.Custom.Confictura.CloneOfflinePlayerCharacters;
using Server.Items;
using Server.Mobiles;

namespace Server.Custom.Confictura.Shardfolk
{
    // The original's stamp joins only the double's conversations between appearances.
    // Contract memories still require the same deed in the same holder's custody.
    internal static class CompanionMemory
    {
        private const string Kind = "CompanionContact1";
        private const string DoubleKind = "DoubleContact1";
        private const long Lifetime = 12 * TimeSpan.TicksPerHour;
        private static readonly Dictionary<IEntity, ServiceRecord> Contacts = new Dictionary<IEntity, ServiceRecord>();
        private static DateTime m_Sweep;

        internal static string Stamp(Mobile m)
        {
            return ((int)m.Serial).ToString() + "/" + m.CreationTime.Ticks;
        }

        private static Mobile Owner(IEntity anchor)
        {
            PlayerMobile original = anchor as PlayerMobile;
            if (original != null && original.AccessLevel == AccessLevel.Player &&
                ResidentRegistry.AsOriginal(World.FindMobile(original.Serial)) == original)
                return original;
            CharacterClone copy = anchor as CharacterClone;
            HenchmanItem deed = anchor as HenchmanItem;
            if (copy != null && !copy.Deleted && World.FindMobile(copy.Serial) == copy)
                return copy.Original;
            if (deed != null && !deed.Deleted && World.FindItem(deed.Serial) == deed && !CloneThings.IsReplica(deed))
                return deed.RootParent as PlayerMobile;
            return null;
        }

        private static bool Current(IEntity anchor, ServiceRecord record)
        {
            Mobile holder = Owner(anchor);
            if (holder == null || holder.Deleted || !holder.Player || holder.CreationTime == DateTime.MinValue ||
                holder.Serial != record.Original || Stamp(holder) != record.Id)
                return false;
            if (anchor is PlayerMobile)
                return record.Kind == DoubleKind && record.Body == 0 && record.Contract == 0;
            if (record.Kind != Kind)
                return false;
            CharacterClone body = anchor as CharacterClone;
            return body == null ? record.Contract == anchor.Serial && record.Body == 0 :
                record.Body == body.Serial && record.Contract == 0 && record.Status == Stamp(body);
        }

        private static bool Gift(string fact)
        {
            return fact == "bandages" || fact == "potion" || fact == "treasure";
        }

        private static bool Valid(ExperienceRecord entry, long now)
        {
            if (entry == null || (entry.Fact != "spoke" && !Gift(entry.Fact)) || entry.SeenUtc <= 0 || entry.SeenUtc > now ||
                entry.ExpiresUtc <= now || entry.ExpiresUtc - entry.SeenUtc != Lifetime)
                return false;
            PlayerMobile visitor = ResidentRegistry.AsOriginal(World.FindMobile(entry.Subject));
            return visitor != null && !visitor.Deleted && visitor.Player && visitor.AccessLevel == AccessLevel.Player &&
                visitor.CreationTime != DateTime.MinValue && Stamp(visitor) == entry.Key;
        }

        internal static void Forget(CharacterClone body)
        {
            LocalTalk.Interrupt(body);
        }

        internal static void Sweep(DateTime now)
        {
            if (m_Sweep > now)
                return;
            m_Sweep = now.AddMinutes(1);
            List<IEntity> expired = null;
            foreach (KeyValuePair<IEntity, ServiceRecord> pair in Contacts)
            {
                if (pair.Value.ExpiresUtc > now.Ticks && Current(pair.Key, pair.Value))
                    continue;
                if (expired == null)
                    expired = new List<IEntity>();
                expired.Add(pair.Key);
            }
            if (expired != null)
                foreach (IEntity anchor in expired)
                    Contacts.Remove(anchor);
        }

        private static ServiceRecord Find(Mobile actor, Mobile visitor, bool create)
        {
            if (visitor.AccessLevel != AccessLevel.Player || !(visitor is PlayerMobile) ||
                visitor.CreationTime == DateTime.MinValue || !ResidentRegistry.IsHumanOnline(visitor))
                return null;
            CharacterClone copy = actor as CharacterClone;
            if (copy != null && (!copy.Available || copy.Original == visitor))
                return null;
            IEntity anchor = copy != null ? (IEntity)copy.Original : ((BaseCreature)actor).CompanionToken;
            if (anchor == null)
                return null;
            ServiceRecord record;
            if (Contacts.TryGetValue(anchor, out record))
            {
                if (Current(anchor, record))
                    return record;
                Contacts.Remove(anchor);
            }
            Mobile holder = Owner(anchor);
            if (!create || holder == null || holder.Deleted || holder.CreationTime == DateTime.MinValue)
                return null;
            record = new ServiceRecord { Kind = copy == null ? Kind : DoubleKind, Id = Stamp(holder), Original = holder.Serial };
            if (copy == null)
                record.Contract = anchor.Serial;
            Contacts.Add(anchor, record);
            return record;
        }

        internal static bool Recognizes(Mobile actor, Mobile visitor, DateTime now)
        {
            ServiceRecord record = Find(actor, visitor, false);
            return record != null && record.Memories.Exists(x => x.Subject == visitor.Serial && Valid(x, now.Ticks));
        }

        internal static string LastGift(Mobile actor, Mobile visitor, DateTime now)
        {
            ServiceRecord record = Find(actor, visitor, false);
            if (record == null || record.Contract == 0)
                return null;

            ExperienceRecord gift = record.Memories.FindLast(x => x.Subject == visitor.Serial &&
                Gift(x.Fact) && Valid(x, now.Ticks));
            return gift == null ? null : gift.Fact;
        }

        internal static void Received(BaseCreature actor, Mobile visitor, string gift, DateTime now)
        {
            if (!ResidentRegistry.Paused && Gift(gift) && ResidentRegistry.IsHumanOnline(visitor) &&
                CompanionTalk.Identify(actor) == LocalTalk.Voice.Henchman)
                Remember(actor, visitor, gift, now);
        }

        internal static void Spoke(Mobile actor, Mobile visitor, DateTime now)
        {
            Remember(actor, visitor, "spoke", now);
        }

        private static void Remember(Mobile actor, Mobile visitor, string fact, DateTime now)
        {
            ServiceRecord record = Find(actor, visitor, true);
            if (record == null)
                return;
            // Refresh conversation and gifts independently so talk cannot prolong a gift.
            record.Memories.RemoveAll(x => x.ExpiresUtc <= now.Ticks ||
                (x.Subject == visitor.Serial && Gift(x.Fact) == Gift(fact)));
            if (record.Memories.Count >= 12)
                record.Memories.RemoveAt(0);
            record.ExpiresUtc = now.Ticks + Lifetime;
            record.Memories.Add(new ExperienceRecord { Key = Stamp(visitor), Fact = fact, Subject = visitor.Serial,
                SeenUtc = now.Ticks, ExpiresUtc = record.ExpiresUtc });
        }

        internal static void Capture(List<ServiceRecord> services, long now)
        {
            foreach (KeyValuePair<IEntity, ServiceRecord> pair in Contacts)
            {
                if (pair.Value.ExpiresUtc <= now || !Current(pair.Key, pair.Value))
                    continue;
                ServiceRecord saved = pair.Value.Snapshot();
                saved.Memories.RemoveAll(x => !Valid(x, now));
                if (saved.Memories.Count > 0)
                    services.Add(saved);
            }
        }

        internal static void Restore(ResidentState state)
        {
            // Deeds can be put away or waiting for the native post-load roster.
            // A remembered visitor never grants control or redeploys a body.
            Contacts.Clear();
            Dictionary<IEntity, bool> seen = new Dictionary<IEntity, bool>();
            foreach (ServiceRecord record in state.Services)
            {
                if ((record.Kind != Kind && record.Kind != DoubleKind) || record.Memories == null || record.Memories.Count > 12)
                    continue;
                IEntity anchor = record.Kind == DoubleKind ? (IEntity)ResidentRegistry.AsOriginal(World.FindMobile(record.Original)) :
                    record.Body > 0 ? (IEntity)(World.FindMobile(record.Body) as CharacterClone) :
                    World.FindItem(record.Contract) as HenchmanItem;
                if (anchor == null || !Current(anchor, record))
                    continue;
                if (anchor is CharacterClone)
                {
                    // Upgrade a legacy body-bound memory only after both identities match.
                    anchor = Owner(anchor);
                    record.Kind = DoubleKind;
                    record.Body = 0;
                    record.Status = null;
                    if (!(anchor is PlayerMobile) || !Current(anchor, record))
                        continue;
                }
                if (seen.ContainsKey(anchor))
                {
                    Contacts.Remove(anchor);
                    continue;
                }
                seen.Add(anchor, true);
                record.Memories.RemoveAll(x => !Valid(x, state.SavedUtc) || x.ExpiresUtc <= DateTime.UtcNow.Ticks ||
                    (record.Contract == 0 && Gift(x.Fact)));
                if (record.Memories.Count == 0)
                    continue;
                record.ExpiresUtc = record.Memories[record.Memories.Count - 1].ExpiresUtc;
                Contacts.Add(anchor, record);
            }
            state.Services.RemoveAll(x => x.Kind == Kind || x.Kind == DoubleKind);
        }
    }
}
