/*************************************************************
 * File: CloneThings.cs
 * Description: Helper routines that duplicate mobiles, items,
 *              and container hierarchies for clone creation.
 *************************************************************/
using Server.Items;
using Server.Mobiles;
using System;
using System.Collections.Generic;
using System.Reflection;

namespace Server.Custom.Confictura.CloneOfflinePlayerCharacters
{
    /// <summary>
    /// Provides utility methods shared by the clone manager and clone
    /// mobile for copying appearance, inventory, and equipment.
    /// </summary>
    public static class CloneThings
    {
        public static CharacterClone CreateClone(Mobile mobile)
        {
            if (Server.Custom.Confictura.Shardfolk.ResidentRegistry.IsBody(mobile))
                return null;

            return new CharacterClone(mobile);
        }

        public static void CloneMobileProperties(Mobile source, Mobile target)
        {
            CloneMobileProperties(source, target, source.Location, source.Map);
        }

        internal static void CloneMobileProperties(Mobile source, Mobile target, Point3D site, Map map)
        {
            target.Location = site;
            target.Map = map;
            target.Direction = source.Direction;
            target.Hidden = false;

            target.Dex = source.Dex;
            target.Int = source.Int;
            target.Str = source.Str;
            target.Fame = source.Fame;
            target.Karma = source.Karma;
            target.NameHue = source.NameHue;
            target.SpeechHue = source.SpeechHue;
            target.Criminal = source.Criminal;
            target.Name = source.Name;
            target.Title = source.Title;
            target.Female = source.Female;
            target.Body = source.Body;
            target.BodyValue = source.BodyValue;
            target.Hue = source.Hue;

            int sourceHitsMax = Math.Max(1, source.HitsMax);
            int sourceStamMax = Math.Max(1, source.StamMax);
            int sourceManaMax = Math.Max(0, source.ManaMax);

            target.Hits = Math.Min(Math.Max(0, source.Hits), sourceHitsMax);
            target.Stam = Math.Min(Math.Max(0, source.Stam), sourceStamMax);
            target.Mana = Math.Min(Math.Max(0, source.Mana), sourceManaMax);
            target.Hunger = source.Hunger;
            target.Thirst = source.Thirst;

            // BaseCreature.AddFollowers and RemoveFollowers track actual masters through
            // disguise, target changes and return. Copying a body never transfers those followers.
            target.FollowersMax = source.FollowersMax;

            target.HairItemID = source.HairItemID;
            target.FacialHairItemID = source.FacialHairItemID;
            target.HairHue = source.HairHue;
            target.FacialHairHue = source.FacialHairHue;

            for (int i = 0; i < source.Skills.Length; i++)
            {
                target.Skills[i].Base = source.Skills[i].Base;
            }

            CharacterClone clone = target as CharacterClone;

            if (clone != null)
            {
                clone.FinalizeClone();
            }
        }

        public static void CloneMobileItems(Mobile source, Mobile target)
        {
            foreach (Item item in source.Items.ToArray())
            {
                if (item.Parent != source || item == source.Backpack || item.Layer == Layer.Mount)
                    continue;

                Item copy = Snapshot(item, target);
                if (copy != null)
                    target.AddItem(copy);
            }
        }

        public static void AddItem(this Mobile mobile, IEnumerable<Item> items)
        {
            foreach (Item item in items)
            {
                mobile.AddItem(item);
            }
        }

        public static void CloneMobileBackpack(Mobile source, Mobile target)
        {
            Backpack originalBackpack = source.Backpack as Backpack;

            if (originalBackpack != null)
            {
                BackpackClone clonedBackpack = new BackpackClone();
                clonedBackpack.Movable = false;
                target.AddItem(clonedBackpack);
                CopyContents(originalBackpack, clonedBackpack, target);
            }
        }

        private static void CopyContents(Container source, Container target, Mobile body)
        {
            foreach (Item item in source.Items.ToArray())
            {
                if (item.Parent != source)
                    continue;
                Item copy = Snapshot(item, body);
                if (copy != null)
                    target.AddItem(copy);
            }
        }

        // Only equipment and supplies the double can actually use need their native
        // behavior. Never activate a second bank, quest, deed, vendor, reward or timer
        // just because an item was carried. Keep the rest as inert pack contents.
        private static Item Snapshot(Item item, Mobile body)
        {
            if (item.Deleted || item.Amount <= 0 || item is BankBox || IsQuestRecord(item) ||
                IsCompanionRecord(item) || item.QuestItem || item.Layer == Layer.Mount)
                return null;

            bool usable = item is BaseWeapon || item is BaseArmor || item is BaseClothing ||
                item is BaseJewel || item is Spellbook || item is BaseQuiver || item is BaseReagent ||
                item is Bandage || item is Arrow || item is Bolt || item is HarpoonRope ||
                item is ThrowingWeapon || item is MageEye || item is Krystal;
            Item copy = null;
            try
            {
                if (usable)
                {
                    if (item is StaffFiveParts)
                        copy = new StaffFiveParts(body, ((StaffFiveParts)item).Staff_Magic);
                    else
                    {
                        ConstructorInfo constructor = item.GetType().GetConstructor(Type.EmptyTypes);
                        if (constructor != null)
                            copy = (Item)constructor.Invoke(null);
                    }
                    if (copy != null)
                        CopyProperties(copy, item, true);
                }
                if (copy == null)
                    copy = item is Container ? (Item)new Bag() : new Item(item.ItemID);
                copy.ItemID = item.ItemID;
                copy.Hue = item.Hue;
                copy.Name = item.Name;
                copy.Layer = item.Layer;
                copy.Visible = item.Visible;
                copy.Stackable = item.Stackable;
                copy.Amount = item.Amount;
                copy.Location = item.Location;
                copy.Movable = false;

                Container container = copy as Container;
                if (container != null)
                {
                    // Includes worn quivers. Constructor stock is never part of the snapshot.
                    foreach (Item generated in container.Items.ToArray())
                        generated.Delete();
                    CopyContents((Container)item, container, body);
                }
                return copy;
            }
            catch
            {
                if (copy != null)
                    copy.Delete();
                throw;
            }
        }

        internal static void Protect(Mobile body)
        {
            foreach (Item item in body.Items)
                Protect(item);
        }

        private static void Protect(Item item)
        {
            item.Movable = false;
            foreach (Item child in item.Items)
                Protect(child);
        }

        internal static bool IsCompanionRecord(Item item)
        {
            return item is HenchmanItem || item is HenchmanFamiliarItem || item is PackBeastItem
                || item is FrankenPorterItem || item is GolemPorterItem || item is RobotItem;
        }

        internal static bool IsQuestRecord(Item item)
        {
            // Owner lookups search the entire world. A restricted backpack does not stop a
            // duplicate being recovered, credited or used as the one global quest token.
            return item is IXmlQuest || item is XmlQuestBook
                || item is QuestTome || item is SummonPrison || item is SummonItems
                || item is RuneBox || item is VortexCube || item is ObeliskTip
                || item is MuseumBook || item is ThiefNote || item is FrankenJournal
                || item is CourierMail || item is SearchPage || item is SearchBook
                || item is QuestSouvenir || item is BookOfTruth || item is BellOfCourage
                || item is CandleOfLove || item is ScalesOfEthicality || item is OrbOfLogic
                || item is LanternOfDiscipline;
        }

        internal static bool IsReplica(Item item)
        {
            // Old worlds can contain quest items on live replicas and their protected corpses.
            // Call only after the item type check to avoid walking every parent in the world.
            object root = item.RootParent;
            Corpse corpse = root as Corpse;
            return root is CharacterClone || root is BackpackClone
                || (corpse != null && corpse.IsCharacterCopy);
        }

        public static Item CloneItem(Item item)
        {
            if (item == null || item.Deleted || item is BankBox || IsQuestRecord(item) || IsCompanionRecord(item))
                return null;

            Type itemType = item.GetType();

            try
            {
                if (item is StaffFiveParts)
                {
                    StaffFiveParts sourceStaff = (StaffFiveParts)item;

                    StaffFiveParts newStaff = (StaffFiveParts)
                        Activator.CreateInstance(
                            itemType,
                            sourceStaff.Staff_Owner,
                            sourceStaff.Staff_Magic
                        );

                    CopyProperties(newStaff, sourceStaff);
                    newStaff.Parent = null;

                    return newStaff;
                }
                else
                {
                    ConstructorInfo constructor = itemType.GetConstructor(Type.EmptyTypes);

                    if (constructor != null)
                    {
                        object instance = constructor.Invoke(null);

                        if (instance != null && instance is Item)
                        {
                            Item newItem = (Item)instance;
                            CopyProperties(newItem, item);
                            // The Codex is also worn equipment. Preserve its stats without its quest identity.
                            if (newItem is CodexWisdom)
                                ((CodexWisdom)newItem).CodexOwner = null;
                            newItem.Parent = null;

                            return newItem;
                        }
                    }
                }
            }
            catch (Exception)
            {
                // Intentionally swallow exceptions so a bad item does not
                // prevent other equipment from being cloned.
            }

            return null;
        }

        public static void CloneMobileMount(Mobile source, Mobile target)
        {
            if (!source.Mounted)
            {
                return;
            }

            BaseMount baseMount = source.Mount as BaseMount;
            EtherealMount etherealMount = source.Mount as EtherealMount;

            if (baseMount != null)
            {
                MountClone clonedBaseMount = new MountClone(baseMount);
                clonedBaseMount.Rider = target;
            }
            else if (etherealMount != null)
            {
                EtherealMountClone clonedEtherealMount = new EtherealMountClone(etherealMount);
                clonedEtherealMount.Rider = target;
            }
        }

        public static void CopyProperties(Item dest, Item src)
        {
            CopyProperties(dest, src, false);
        }

        private static void CopyProperties(Item dest, Item src, bool snapshot)
        {
            PropertyInfo[] props = snapshot ? src.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance) :
                src.GetType().GetProperties();

            foreach (PropertyInfo prop in props)
            {
                // No aliases to original owners, children, mobiles or mutable attribute objects.
                // Native OnAfterDuped below rebinds the supported attribute sets.
                if (snapshot && (prop.DeclaringType == typeof(Item) || prop.GetSetMethod() == null ||
                    (!prop.PropertyType.IsValueType && prop.PropertyType != typeof(string))))
                    continue;
                try
                {
                    if (prop.CanRead && prop.CanWrite)
                    {
                        if (
                            prop.Name != "Parent"
                            && prop.Name != "TotalWeight"
                            && prop.Name != "TotalItems"
                            && prop.Name != "TotalGold"
                        )
                        {
                            prop.SetValue(dest, prop.GetValue(src, null), null);
                        }
                    }
                }
                catch
                {
                }
            }

            // Gear classes already copy their complete attribute sets, bound to the new item, here.
            src.OnAfterDuped(dest);
        }

        public static void CopyProperties(object dest, object src)
        {
            PropertyInfo[] props = src.GetType().GetProperties();

            foreach (PropertyInfo prop in props)
            {
                try
                {
                    if (prop.CanRead && prop.CanWrite)
                    {
                        prop.SetValue(dest, prop.GetValue(src, null), null);
                    }
                }
                catch
                {
                }
            }
        }
    }
}
