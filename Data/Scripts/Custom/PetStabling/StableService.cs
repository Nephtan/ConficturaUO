using System;
using System.Collections.Generic;
using Server.Custom.Confictura.Shardfolk;
using Server.Gumps;
using Server.Network;
using Server.Items;
using Server.Misc;
using Server.Mobiles;
using Server.Multis;
using Server.Regions;

namespace Server.Custom.Confictura.Stabling
{
    // Embedded in PlayerMobile version 38; this is not a separately saved world object.
    public sealed class StableAccount
    {
        public BaseCreature Pet { get; private set; }
        public int WeeklyRate { get; private set; }
        public DateTime NextBillUtc { get; private set; }
        public long Outstanding { get; private set; }
        public CityManagementStone City { get; private set; }

        public StableAccount(BaseCreature pet, DateTime now, CityManagementStone city)
        {
            Pet = pet;
            WeeklyRate = StableService.GetWeeklyRate(pet);
            NextBillUtc = now.AddDays(7);
            City = city;
        }

        public StableAccount(GenericReader reader)
        {
            int version = reader.ReadInt();
            if (version != 0)
                throw new InvalidOperationException("Unsupported stable account version.");

            Pet = reader.ReadMobile() as BaseCreature;
            WeeklyRate = reader.ReadInt();
            NextBillUtc = DateTime.SpecifyKind(reader.ReadDateTime(), DateTimeKind.Utc);
            Outstanding = reader.ReadLong();
            City = reader.ReadItem() as CityManagementStone;
            if (WeeklyRate < 30 || Outstanding < 0)
                throw new InvalidOperationException("Invalid stable account values.");
        }

        public void Serialize(GenericWriter writer)
        {
            writer.Write((int)0);
            writer.Write(Pet);
            writer.Write(WeeklyRate);
            writer.Write(NextBillUtc);
            writer.Write(Outstanding);
            writer.Write(City);
        }

        public void Accrue(DateTime now)
        {
            if (now < NextBillUtc)
                return;

            long weeks = (now.Ticks - NextBillUtc.Ticks) / TimeSpan.TicksPerDay / 7 + 1;
            // Calculate both before committing either, so a failed check cannot double bill.
            long balance = checked(Outstanding + weeks * WeeklyRate);
            DateTime next = NextBillUtc.AddTicks(checked(weeks * 7 * TimeSpan.TicksPerDay));
            Outstanding = balance;
            NextBillUtc = next;
        }

        public bool Collect(PlayerMobile owner, bool useBackpack)
        {
            if (Outstanding == 0)
                return true;

            if (City != null && !City.Deleted && Outstanding > (long)Int32.MaxValue - City.CityTreasury)
                return false;

            List<Item> funds = new List<Item>();
            Container bank = owner.FindBankNoCreate();
            if (bank != null)
            {
                funds.AddRange(bank.FindItemsByType(typeof(Gold)));
                funds.AddRange(bank.FindItemsByType(typeof(BankCheck)));
            }
            if (useBackpack && owner.Backpack != null)
                funds.AddRange(owner.Backpack.FindItemsByType(typeof(Gold)));

            long available = 0;
            foreach (Item item in funds)
            {
                BankCheck check = item as BankCheck;
                available += check == null ? item.Amount : Math.Max(0, check.Worth);
            }
            if (available < Outstanding)
                return false;

            long remaining = Outstanding;
            foreach (Item item in funds)
            {
                if (remaining == 0)
                    break;

                BankCheck check = item as BankCheck;
                int value = check == null ? item.Amount : Math.Max(0, check.Worth);
                int take = (int)Math.Min(remaining, value);
                if (take == value)
                    item.Delete();
                else if (check != null)
                    check.Worth -= take;
                else
                    item.Amount -= take;
                remaining -= take;
            }

            if (City != null && !City.Deleted)
                City.CityTreasury = (int)(City.CityTreasury + Outstanding);
            Outstanding = 0;
            return true;
        }
    }

    internal interface IStableRoster : IEntity
    {
        bool Deleted { get; }
        void BeginStable(Mobile from);
    }

    internal sealed class StableClaimGump : Gump
    {
        private const int Rows = 5;
        private const int StableButton = 1;
        private const int PreviousButton = 2;
        private const int NextButton = 3;
        private const int FirstPetButton = 4;

        private readonly Mobile m_Owner;
        private readonly IStableRoster m_Stable;
        private readonly List<BaseCreature> m_Pets;
        private readonly int m_Page;
        private readonly BaseCreature m_Selected;

        private StableClaimGump(Mobile from, IStableRoster stable, List<BaseCreature> pets, int page, BaseCreature selected)
            : base(25, 25)
        {
            m_Owner = from;
            m_Stable = stable;
            m_Pets = pets;
            int pages = Math.Max(1, (pets.Count + Rows - 1) / Rows);
            m_Page = Math.Max(0, Math.Min(page, pages - 1));
            int start = m_Page * Rows;
            int end = Math.Min(start + Rows, pets.Count);
            int selectedIndex = pets.IndexOf(selected);
            if (selectedIndex >= start && selectedIndex < end)
                m_Selected = selected;
            else if (start < end)
                m_Selected = pets[start];

            AddPage(0);
            AddImage(0, 0, 9590, Server.Misc.PlayerSettings.GetGumpHue(from));
            AddHtml(16, 13, 373, 26, "<BASEFONT COLOR=#F5DCA9>PETS IN THE STABLE</BASEFONT>", false, false);
            int capacity = stable is CityStableStone ? CityStableStone.GetMaxStabled(from) : AnimalTrainer.GetMaxStabled(from);
            AddHtml(16, 51, 410, 25, String.Format("<BASEFONT COLOR=#E8D8B7>{0:N0} stabled   /   Normal capacity {1:N0}</BASEFONT>", pets.Count, capacity), false, false);
            AddButton(410, 10, 4017, 4017, 0, GumpButtonType.Reply, 0);
            for (int i = start; i < end; ++i)
            {
                BaseCreature pet = pets[i];
                int y = 98 + (i - start) * 67;
                int claim = FirstPetButton + 2 * i;
                AddButton(20, y - 3, pet == m_Selected ? 4012 : 4011, 4013, claim + 1, GumpButtonType.Reply, 0);
                AddTooltip(1011444); // Statistics
                AddButton(20, y + 20, 4005, 4007, claim, GumpButtonType.Reply, 0);
                AddTooltip(3006128); // Claim
                AddLabelCropped(61, y - 3, 132, 22, pet == m_Selected ? 53 : 1153, pet.Name);
                AddHtml(61, y + 21, 132, 40, "<BASEFONT COLOR=#E8D8B7>" + CheckBondingStatus(pet) + "</BASEFONT>", false, false);
            }
            if (m_Selected != null)
            {
                AddPetDetails(m_Selected);
                AddHtml(20, 428, 400, 24, "<BASEFONT COLOR=#E8D8B7>Scroll shows details. Arrow claims the pet.</BASEFONT>", false, false);
            }
            else
                AddHtml(16, 126, 235, 45, "<BASEFONT COLOR=#E8D8B7>No pets stabled.</BASEFONT>", false, false);

            AddButton(20, 451, 4005, 4007, StableButton, GumpButtonType.Reply, 0);
            AddLabel(60, 449, 1153, "Stable pet");
            if (m_Page > 0)
                AddButton(20, 501, 4014, 4016, PreviousButton, GumpButtonType.Reply, 0);
            if (m_Page + 1 < pages)
                AddButton(404, 501, 4005, 4007, NextButton, GumpButtonType.Reply, 0);
            if (pages > 1)
                AddHtml(145, 501, 160, 24, String.Format("<CENTER><BASEFONT COLOR=#F5DCA9>Page {0} of {1}</BASEFONT></CENTER>", m_Page + 1, pages), false, false);
        }

        private void AddPetDetails(BaseCreature pet)
        {
            AddHtml(214, 78, 218, 24, "<BASEFONT COLOR=#F5DCA9>Pet details</BASEFONT>", false, false);
            AddLabelCropped(214, 105, 218, 24, 53, pet.Name);
            AddLabelCropped(214, 128, 218, 24, 1153, Server.Misc.MorphingItem.AddSpacesToSentence(pet.GetType().Name));

            AddStat(168, "Hits", String.Format("{0} / {1}", pet.Hits, pet.HitsMax));
            AddStat(193, "Stamina", String.Format("{0} / {1}", pet.Stam, pet.StamMax));
            AddStat(218, "Mana", String.Format("{0} / {1}", pet.Mana, pet.ManaMax));
            AddStat(257, "Strength", pet.Str.ToString());
            AddStat(282, "Dexterity", pet.Dex.ToString());
            AddStat(307, "Intelligence", pet.Int.ToString());
            AddStat(346, "Follower slots", pet.ControlSlots.ToString());
        }

        private void AddStat(int y, string label, string value)
        {
            AddLabel(214, y, 1153, label);
            AddLabelCropped(333, y, 109, 24, 1153, value);
        }

        private static bool CanUse(Mobile from, IStableRoster stable)
        {
            if (from == null || from.Deleted || stable == null || stable.Deleted || !from.CheckAlive()
                || from.Map == Map.Internal || from.Map != stable.Map || !from.InRange(stable, 14))
                return false;
            StableStone post = stable as StableStone;
            if (post != null && (post.Movable || from.Skills[SkillName.Camping].Base < 100))
            {
                from.SendMessage(post.Movable ? "This must be locked down in a house to use!" : "Only grandmasters in camping may stable pets at home!");
                return false;
            }
            return true;
        }

        internal static void Open(Mobile from, IStableRoster stable, bool showAccounts, int page = 0, BaseCreature selected = null)
        {
            if (!CanUse(from, stable))
                return;
            List<BaseCreature> pets = StableService.GetClaimList(from, showAccounts);
            from.CloseGump(typeof(StableClaimGump));
            if (showAccounts)
                from.SendSound(0x0EB);
            from.SendGump(new StableClaimGump(from, stable, pets, page, selected));
        }

        internal static void Claim(Mobile from, IStableRoster stable, BaseCreature pet, int page = 0)
        {
            if (!CanUse(from, stable))
                return;
            if (pet != null && !pet.Deleted && from.Stabled.Contains(pet))
                StableService.TryReturn(from, pet, true);
            Open(from, stable, false, page);
        }

        internal static void AfterBoarding(Mobile from, IStableRoster stable, BaseCreature pet)
        {
            StableClaimGump roster = from.FindGump(typeof(StableClaimGump)) as StableClaimGump;
            if (roster != null && roster.m_Stable == stable)
                Open(from, stable, false, from.Stabled.IndexOf(pet) / Rows, pet);
        }

        private static string CheckBondingStatus(BaseCreature pet)
        {
            if (pet.IsBonded)
                return "Bonded";
            if (pet.BondingBegin == DateTime.MinValue)
                return "Not bonding";
            TimeSpan remaining = pet.BondingBegin + pet.BondingDelay - DateTime.Now;
            if (remaining <= TimeSpan.Zero)
                return "Ready for bonding";
            return String.Format("Bonding time left<BR>{0}d {1}h {2}m", remaining.Days, remaining.Hours, remaining.Minutes);
        }

        public override void OnResponse(NetState sender, RelayInfo info)
        {
            Mobile from = sender.Mobile;
            int button = info.ButtonID;
            if (button <= 0 || from != m_Owner || !CanUse(from, m_Stable))
                return;

            switch (button)
            {
                case StableButton:
                    Open(from, m_Stable, false, m_Page, m_Selected);
                    if (from.InRange(m_Stable, m_Stable is StableStone ? 2 : 12))
                        m_Stable.BeginStable(from);
                    else
                        from.SendMessage("Move closer to stable your pet.");
                    return;
                case PreviousButton:
                    Open(from, m_Stable, false, m_Page - 1);
                    return;
                case NextButton:
                    Open(from, m_Stable, false, m_Page + 1);
                    return;
            }

            int row = (button - FirstPetButton) / 2;
            if (row < m_Page * Rows || row >= m_Pets.Count || row >= (m_Page + 1) * Rows)
                return;
            BaseCreature pet = m_Pets[row];
            if ((button - FirstPetButton) % 2 == 0)
            {
                from.SendSound(0x0F2);
                Claim(from, m_Stable, pet, m_Page);
            }
            else
                Open(from, m_Stable, false, m_Page, pet);
        }
    }

    public static class StableService
    {
        public const string Terms = "The first seven days are free. After that, each pet costs 30 gold per real week, plus its pack cargo weight. Unpaid pets and cargo stay safe until the bill is paid.";

        public static void Initialize()
        {
            Timer.DelayCall(TimeSpan.Zero, new TimerCallback(ProcessAll));
            Timer.DelayCall(TimeSpan.FromMinutes(5), TimeSpan.FromMinutes(5), new TimerCallback(ProcessAll));
        }

        public static int GetWeeklyRate(BaseCreature pet)
        {
            Container pack = pet.Backpack;
            int cargo = pack is StrongBackpack ? Math.Max(0, pack.TotalWeight) : 0;
            return cargo > Int32.MaxValue - 30 ? Int32.MaxValue : 30 + cargo;
        }

        public static bool IsInstantLogout(PlayerMobile owner)
        {
            if (owner.Map != Map.Internal)
                return owner.GetLogoutDelay() == TimeSpan.Zero;
            if (owner.LogoutMap == null || owner.LogoutMap == Map.Internal)
                return false;

            // Legacy saves have no captured bedroll flag; recover region/home protection at their saved location.
            BaseHouse house = BaseHouse.FindHouseAt(owner.LogoutLocation, owner.LogoutMap, 16);
            if (house != null && house.IsFriend(owner) && house.IsInside(owner.LogoutLocation, 16))
                return true;
            return Region.Find(owner.LogoutLocation, owner.LogoutMap).GetLogoutDelay(owner) == TimeSpan.Zero;
        }

        public static StableAccount FindAccount(PlayerMobile owner, BaseCreature pet)
        {
            foreach (StableAccount account in owner.StableAccounts)
                if (account.Pet == pet)
                    return account;
            return null;
        }

        private static StableAccount EnsureAccount(PlayerMobile owner, BaseCreature pet, CityManagementStone city)
        {
            StableAccount account = FindAccount(owner, pet);
            if (account == null)
            {
                account = new StableAccount(pet, DateTime.UtcNow, city);
                owner.StableAccounts.Add(account);
            }
            // Timed pets can expire between sweeps after control is released.
            pet.StableCustodian = owner;
            return account;
        }

        public static void Reconcile(PlayerMobile owner)
        {
            Dictionary<Mobile, bool> seen = new Dictionary<Mobile, bool>();
            for (int i = owner.Stabled.Count - 1; i >= 0; --i)
            {
                BaseCreature pet = owner.Stabled[i] as BaseCreature;
                if (pet == null || pet.Deleted || seen.ContainsKey(pet)
                    || (pet.ControlMaster != null && pet.ControlMaster != owner))
                {
                    if (pet != null && pet.StableCustodian == owner && !seen.ContainsKey(pet))
                        pet.StableCustodian = null;
                    owner.Stabled.RemoveAt(i);
                    continue;
                }
                seen.Add(pet, true);
                pet.IsStabled = true;
                EnsureAccount(owner, pet, null);
            }
            for (int i = owner.StableAccounts.Count - 1; i >= 0; --i)
                if (owner.StableAccounts[i].Pet == null || !owner.Stabled.Contains(owner.StableAccounts[i].Pet)
                    || FindAccount(owner, owner.StableAccounts[i].Pet) != owner.StableAccounts[i])
                    owner.StableAccounts.RemoveAt(i);
            for (int i = owner.AutoStabled.Count - 1; i >= 0; --i)
                if (!owner.Stabled.Contains(owner.AutoStabled[i]))
                    owner.AutoStabled.RemoveAt(i);
        }

        private static void ProcessAll()
        {
            foreach (Mobile mobile in new List<Mobile>(World.Mobiles.Values))
            {
                PlayerMobile owner = Server.Custom.Confictura.Shardfolk.ResidentRegistry.AsOriginal(mobile);
                if (owner == null || owner.Deleted)
                    continue;
                try
                {
                    Reconcile(owner);
                    foreach (StableAccount account in owner.StableAccounts)
                    {
                        try
                        {
                            account.Accrue(DateTime.UtcNow);
                            account.Collect(owner, false);
                        }
                        catch (Exception exception)
                        {
                            ReportFailure(owner, account.Pet, exception);
                        }
                    }
                }
                catch (Exception exception)
                {
                    ReportFailure(owner, null, exception);
                }
            }
        }

        public static List<BaseCreature> GetClaimList(Mobile from, bool showAccounts)
        {
            List<BaseCreature> pets = new List<BaseCreature>();
            for (int i = 0; i < from.Stabled.Count; ++i)
            {
                BaseCreature pet = from.Stabled[i] as BaseCreature;
                if (pet == null || pet.Deleted)
                {
                    if (pet != null)
                        pet.IsStabled = false;
                    from.Stabled.RemoveAt(i--);
                    continue;
                }
                if (!pet.IsStabled || HenchmanFunctions.IsReturningToContract(pet)
                    || (pet.ControlMaster != null && pet.ControlMaster != from))
                    continue;
                if (showAccounts)
                    ShowAccount(from, pet);
                pets.Add(pet);
            }
            return pets;
        }

        public static void ShowAccount(Mobile from, BaseCreature pet)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || pet == null || pet.Deleted || !owner.Stabled.Contains(pet))
                return;
            StableAccount account = EnsureAccount(owner, pet, null);
            account.Accrue(DateTime.UtcNow);
            from.SendMessage("{0}: {1} gold/week; next bill {2:u}; outstanding {3} gold.",
                pet.Name, account.WeeklyRate, account.NextBillUtc, account.Outstanding);
        }

        public static bool TryStable(Mobile from, BaseCreature pet, bool automatic, bool protect, CityManagementStone city)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || owner.Deleted || pet == null || pet.Deleted || pet.Summoned)
                return false;
            if (pet is Server.Custom.Confictura.CloneOfflinePlayerCharacters.CharacterClone)
                return false;
            if (owner.Stabled.Contains(pet))
                return pet.Map == Map.Internal && pet.IsStabled;
            if (!pet.Controlled || pet.ControlMaster != owner || (pet is IMount && ((IMount)pet).Rider != null))
                return false;
            if (!protect && owner.Stabled.Count >= AnimalTrainer.GetMaxStabled(owner))
                return false;
            if (automatic && !protect && pet.Backpack is StrongBackpack && pet.Backpack.Items.Count > 0)
                return false;

            try
            {
                pet.ControlTarget = null;
                pet.ControlOrder = OrderType.Stay;
                pet.Internalize();
                // Register ownership before callbacks clear ControlMaster, so partial failures remain recoverable.
                owner.Stabled.Add(pet);
                pet.IsStabled = true;
                EnsureAccount(owner, pet, city);
                pet.SetControlMaster(null);
                pet.SummonMaster = null;
                // RemoveFollowers also removes AutoStabled entries; append only after clearing the master.
                if (automatic && !owner.AutoStabled.Contains(pet))
                    owner.AutoStabled.Add(pet);
                pet.Loyalty = BaseCreature.MaxLoyalty;
                pet.Language = null;
                if (!automatic)
                    ShowAccount(owner, pet);
                return true;
            }
            catch (Exception exception)
            {
                if (!pet.Deleted && pet.Map == Map.Internal)
                {
                    if (!owner.Stabled.Contains(pet))
                        owner.Stabled.Add(pet);
                    pet.IsStabled = true;
                    EnsureAccount(owner, pet, city);
                    if (automatic && !owner.AutoStabled.Contains(pet))
                        owner.AutoStabled.Add(pet);
                }
                ReportFailure(owner, pet, exception);
                return false;
            }
        }

        public static bool StableManually(Mobile from, BaseCreature pet, int capacity, CityManagementStone city)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || !owner.CheckAlive() || pet == null || pet.Deleted)
                return false;
            Reconcile(owner);
            if (pet.Body.IsHuman || pet.IsDeadPet || pet.Summoned || !pet.Controlled || pet.ControlMaster != owner)
            {
                owner.SendMessage("You cannot stable that creature.");
                return false;
            }
            if (pet.Map != owner.Map || !owner.InRange(pet, 14)
                || (pet is IMount && ((IMount)pet).Rider != null)
                || (pet.Combatant != null && pet.Map == pet.Combatant.Map && pet.InRange(pet.Combatant, 12)))
            {
                owner.SendMessage("Your pet must be nearby, dismounted, and out of combat.");
                return false;
            }
            if (owner.Stabled.Count >= capacity)
            {
                owner.SendLocalizedMessage(1042565);
                return false;
            }
            return TryStable(owner, pet, false, true, city);
        }

        // On screen Right and Left flank the rider. The next claim sees the previous arrival.
        private static readonly Direction[] ReturnDirections =
        {
            Direction.Right, Direction.Left, Direction.North, Direction.South,
            Direction.East, Direction.West, Direction.Up, Direction.Down
        };

        private static Point3D ReturnLocation(PlayerMobile owner, BaseCreature pet)
        {
            Map map = owner.Map;
            Point3D origin = owner.Location;
            if (!pet.Alive || pet.IsDeadPet || pet.CantWalk || pet.DisallowAllMoves ||
                !RoadGraph.PublicFloor(map, origin) || !owner.Region.AllowSpawn())
                return origin;

            DateTime now = DateTime.UtcNow;
            foreach (Direction direction in ReturnDirections)
            {
                int x = origin.X, y = origin.Y, z;
                Server.Movement.Movement.Offset(direction, ref x, ref y);
                Point3D spot = new Point3D(x, y, origin.Z);
                if (!StandingSpots.Available(map, spot, null, now) || Region.Find(spot, map) != owner.Region ||
                    !owner.InLOS(spot) || !Server.Movement.Movement.CheckMovement(owner, direction, out z) ||
                    z != origin.Z || !Server.Movement.Movement.CheckMovement(pet, map, origin, direction, out z) ||
                    z != origin.Z)
                    continue;

                return spot;
            }

            // A crowded room must never strand a follower in paid custody.
            return origin;
        }

        public static bool TryReturn(Mobile from, BaseCreature pet, bool explicitClaim)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || owner.Deleted || !owner.Alive || owner.Map == null || owner.Map == Map.Internal
                || pet == null || pet.Deleted || !owner.Stabled.Contains(pet) || !pet.IsStabled
                || (pet.ControlMaster != null && pet.ControlMaster != owner))
                return false;

            if (HenchmanFunctions.IsReturningToContract(pet))
            {
                if (explicitClaim)
                    owner.SendMessage("{0} is returning to the contract. Use it again in a moment.", pet.Name);
                return false;
            }

            if (owner.Followers + (pet.ControlMaster == owner ? 0 : pet.ControlSlots) > owner.FollowersMax)
            {
                owner.SendLocalizedMessage(1049612, pet.Name);
                return false;
            }

            if (HenchmanFunctions.IsHenchman(pet) && !HenchmanFunctions.HasRoomForHenchman(owner, pet))
            {
                owner.SendMessage("You already have two henchmen. {0} will stay in the stables until you make room.", pet.Name);
                return false;
            }

            bool pending = owner.AutoStabled.Contains(pet);
            try
            {
                StableAccount account = EnsureAccount(owner, pet, null);
                account.Accrue(DateTime.UtcNow);
                if (!account.Collect(owner, explicitClaim))
                {
                    owner.SendMessage("{0} and its cargo remain safe in the stables. Pay {1} gold to retrieve it.", pet.Name, account.Outstanding);
                    return false;
                }
                if (pet.ControlMaster != owner && !pet.SetControlMaster(owner))
                    return false;
                pet.ControlTarget = owner;
                pet.ControlOrder = OrderType.Follow;
                pet.MoveToWorld(ReturnLocation(owner, pet), owner.Map);
                pet.IsStabled = false;
                pet.Loyalty = BaseCreature.MaxLoyalty;
                pet.Language = null;
                while (owner.Stabled.Remove(pet)) { }
                while (owner.AutoStabled.Remove(pet)) { }
                owner.StableAccounts.Remove(account);
                pet.StableCustodian = null;
                return true;
            }
            catch (Exception exception)
            {
                // A paid bill stays paid if a later movement callback fails.
                try
                {
                    pet.Internalize();
                    pet.IsStabled = true;
                    pet.SetControlMaster(null);
                    if (pending && !owner.AutoStabled.Contains(pet))
                        owner.AutoStabled.Add(pet);
                }
                catch (Exception recoveryException)
                {
                    ReportFailure(owner, pet, recoveryException);
                }
                ReportFailure(owner, pet, exception);
                return false;
            }
        }

        public static void Claim(Mobile from, string name)
        {
            PlayerMobile owner = from as PlayerMobile;
            if (owner == null || !owner.CheckAlive())
                return;
            Reconcile(owner);
            if (owner.Stabled.Count == 0)
            {
                owner.SendMessage("You have no pets in the stables.");
                return;
            }
            foreach (Mobile mobile in new List<Mobile>(owner.Stabled))
            {
                BaseCreature pet = mobile as BaseCreature;
                if (pet != null && (name == null || Insensitive.Equals(pet.Name, name)))
                    TryReturn(owner, pet, true);
            }
        }

        public static void ReportFailure(PlayerMobile owner, BaseCreature pet, Exception exception)
        {
            Console.WriteLine("Stable operation failed: owner={0}, pet={1}, exception={2}",
                owner.Serial, pet == null ? Serial.MinusOne : pet.Serial, exception);
        }
    }
}
