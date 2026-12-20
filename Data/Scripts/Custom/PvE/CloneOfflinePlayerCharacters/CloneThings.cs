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
            if (source.Items == null)
            {
                return;
            }

            List<Item> items = new List<Item>(source.Items);
            List<Item> newItems = new List<Item>();

            foreach (Item item in items)
            {
                if (item == null || item.Parent != source || item == source.Backpack || item.Layer == Layer.Mount)
                {
                    continue;
                }

                if (!item.Stackable && item.Amount > 1)
                {
                    for (int i = 0; i < item.Amount; i++)
                    {
                        Item newItem = CloneItem(item);

                        if (newItem == null)
                        {
                            continue;
                        }

                        newItem.Amount = 1;
                        newItems.Add(newItem);
                    }
                }
                else
                {
                    Item newItem = CloneItem(item);

                    if (newItem == null)
                    {
                        continue;
                    }

                    newItems.Add(newItem);
                }
            }

            if (newItems.Count > 0)
            {
                target.AddItem(newItems);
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
                target.AddItem(clonedBackpack);
                CloneContainerContents(originalBackpack, clonedBackpack);
            }
        }

        public static void CloneContainerContents(
            Server.Items.Container sourceContainer,
            Server.Items.Container targetContainer
        )
        {
            Item[] itemsCopy = sourceContainer.Items.ToArray();

            foreach (Item item in itemsCopy)
            {
                if (!item.Stackable && item.Amount > 1)
                {
                    for (int i = 0; i < item.Amount; i++)
                    {
                        Item clonedItem = CloneItem(item);

                        if (clonedItem == null)
                        {
                            continue;
                        }

                        clonedItem.Amount = 1;
                        targetContainer.AddItem(clonedItem);

                        Server.Items.Container sourceNestedContainer = item as Server.Items.Container;
                        Server.Items.Container targetNestedContainer = clonedItem as Server.Items.Container;

                        if (sourceNestedContainer != null && targetNestedContainer != null)
                        {
                            CloneContainerContents(sourceNestedContainer, targetNestedContainer);
                        }
                    }
                }
                else
                {
                    Item clonedItem = CloneItem(item);

                    if (clonedItem != null)
                    {
                        targetContainer.AddItem(clonedItem);

                        Server.Items.Container sourceNestedContainer = item as Server.Items.Container;
                        Server.Items.Container targetNestedContainer = clonedItem as Server.Items.Container;

                        if (sourceNestedContainer != null && targetNestedContainer != null)
                        {
                            CloneContainerContents(sourceNestedContainer, targetNestedContainer);
                        }
                    }
                }
            }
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
            PropertyInfo[] props = src.GetType().GetProperties();

            foreach (PropertyInfo prop in props)
            {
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