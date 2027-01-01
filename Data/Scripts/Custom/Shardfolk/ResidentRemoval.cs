using System;
using System.Collections.Generic;
using System.IO;
using Server.Items;
using Server.Mobiles;
using Server.Multis;
using Server.Multis.Deeds;

namespace Server.Custom.Confictura.Shardfolk
{
    public static partial class ResidentRegistry
    {
        private static bool Removing;
        private static ResidentMobile ErasingBody;

        internal static bool Erasing(ResidentMobile body)
        {
            return Removing && body == ErasingBody && IsResident(body) && Bodies[body.Serial].Retired &&
                body.Map == Map.Internal && !World.Saving && !World.Loading;
        }

        private static bool AvailableForRemoval(ResidentMobile body, ResidentRecord r)
        {
            return IsResident(body) && Bodies[body.Serial] == r && body.Alive && body.Combatant == null &&
                body.Aggressors.Count == 0 && body.Aggressed.Count == 0 && !TurnBasedCombatBridge.IsParticipant(body) &&
                body.Mount == null && body.Followers == 0 && body.AllFollowers.Count == 0 && body.Stabled.Count == 0 &&
                body.Party == null && r.Controller == 0 && !CompanionParty.HasSeat(body) && body.Guild == null &&
                body.Spawner == null && body.Spell == null && body.Target == null && BandageContext.GetContext(body) == null &&
                body.Hunt == null && body.Unseen == null && !ResidentPortal.Waiting(body) && !ActorRoutine.OwnsStep(body) &&
                BuilderWork.Title(body, r) && HomeShop.ReturnDue(r) == null && !FieldWork.Busy(body) && !CraftWork.Busy(body) &&
                r.HeldItem == 0 && body.Holding == null && !r.Transactions.Exists(t => t.State != "Settled") &&
                (r.Retired ? body.Map == Map.Internal : WorldActors.Playable(body.Map));
        }

        private static void Withdraw(ResidentMobile body, ResidentRecord r)
        {
            ++r.IntentEpoch;
            ResidentTravel.Cancel(body);
            BuilderWork.Release(body);
            LocalTalk.Interrupt(body);
            body.Fitting = null;
            body.RefitPending = false;
            ResidentWatch.Retire(body);
            body.Internalize();
            r.Retired = true;
            r.Intent = "Custody";
            ++Revision;
        }

        // Compare the actual objects, parents and quantities. A sale or serial reuse invalidates the offer.
        internal sealed class Estate
        {
            private sealed class Holding
            {
                internal Item Asset;
                internal object Parent;
                internal string Name;
                internal int Amount, Worth, Hue, Art;
                internal bool Same(Holding other)
                {
                    return Asset == other.Asset && Parent == other.Parent && Name == other.Name &&
                        Amount == other.Amount && Worth == other.Worth && Hue == other.Hue && Art == other.Art;
                }
            }

            internal readonly ResidentMobile Body;
            internal readonly ResidentRecord Person;
            internal readonly string Name, Key, Life, Request;
            internal readonly bool Held;
            internal readonly int Deed;
            internal readonly SmallOldHouse House;
            internal readonly HouseSign Sign;
            internal readonly BaseHouseDoor Door;
            private readonly Item Display;
            private readonly WoodenBox Storage;
            private readonly CityManagementStone Citizenship;
            internal readonly List<string> Lines = new List<string>();
            internal long Bank, Carried;
            internal string Block;
            private readonly Dictionary<int, Holding> Goods = new Dictionary<int, Holding>();
            internal int Items { get { return Goods.Count; } }

            internal Estate(ResidentMobile body, ResidentRecord person)
            {
                Body = body;
                Person = person;
                Name = body.Name;
                Key = person.Id;
                Life = person.Incarnation;
                Request = person.Request;
                Held = person.Retired;
                Deed = person.PaidDeed;
                Citizenship = body.City;
                if (body.OwesBackTaxes || body.BackTaxesAmount > 0)
                    Block = "Settle city property taxes before full removal.";
                if (Citizenship != null)
                {
                    Lines.Add("City " + Citizenship.CityName);
                    if (Citizenship.Citizens == null || !Citizenship.Citizens.Contains(body) ||
                        Citizenship.Mayor == body || Citizenship.AssistMayor == body)
                        Block = "Review the city roster before full removal.";
                }
                foreach (Item item in body.Items)
                    InspectItem(item, body, item == body.FindBankNoCreate(), 0);

                if (person.House != 0)
                {
                    House = World.FindItem(person.House) as SmallOldHouse;
                    if (House == null || House.GetType() != typeof(SmallOldHouse))
                        throw new InvalidDataException();
                    Sign = House.Sign;
                    Door = House.Doors.Count == 1 ? House.Doors[0] as BaseHouseDoor : null;
                    WorkLot lot = person.Lots.Find(l => l.Source == "Home");
                    Display = lot == null ? null : HomeLife.Display(Body, person, lot);
                    if (Display == null && House.Secures.Count != 0)
                    {
                        Display = HomeLife.ClosedShopFurnishing(Body, person);
                        if (Display != null)
                        {
                            Storage = (WoodenBox)Display.Parent;
                            Goods.Add(Storage.Serial, new Holding { Asset = Storage, Parent = House, Amount = 1,
                                Name = Storage.Name, Art = Storage.ItemID, Hue = Storage.Hue });
                            Lines.Add(String.Format("Owner box  {0}  {1}", Storage.Serial, Storage.GetType().Name));
                        }
                    }
                    if (Display != null)
                    {
                        Goods.Add(Display.Serial, new Holding { Asset = Display, Parent = Storage == null ? (object)House : Storage, Amount = 1,
                            Name = Display.Name, Art = Display.ItemID, Hue = Display.Hue });
                        Lines.Add(String.Format("Cottage  {0}  {1}", Display.Serial, Display.GetType().Name));
                    }
                    if (!ClearHome())
                        Block = "Check house occupants, storage, vendors and title.";
                    Lines.Add(String.Format("Home {0} on {1} {2}", House.Serial, House.Map, House.Location));
                }
                else if (Deed != 0 && !person.DeedMissing && World.FindItem(Deed) is StonePlasterHouseDeed &&
                    !Goods.ContainsKey(Deed))
                    Block = "Locate the outstanding deed before erasing.";
                if (person.OwnerBox != null && Storage == null && Block == null)
                    Block = "Review the recorded owner box before full removal.";
            }

            private void InspectItem(Item item, object parent, bool bank, int depth)
            {
                if (depth > 128 || item == null || item.Deleted || item.Parent != parent ||
                    World.FindItem(item.Serial) != item || Goods.ContainsKey(item.Serial) ||
                    item.HeldBy != null || item.GetBounce() != null || item.InSecureTrade)
                    throw new InvalidDataException();

                BankBox box = item as BankBox;
                if (item.IsLockedDown || item.IsSecure || item.Spawner != null || item is Corpse ||
                    (item.BlessedFor != null && item.BlessedFor != Body) ||
                    (box != null && (box.Owner != Body || box != Body.FindBankNoCreate())))
                    Block = "Resolve other ownership or protected goods first.";
                BankCheck check = item as BankCheck;
                int value = check != null ? check.Worth : item is Gold ? item.Amount : 0;
                if (bank)
                    Bank += value;
                else
                    Carried += value;
                Goods.Add(item.Serial, new Holding { Asset = item, Parent = parent, Amount = item.Amount,
                    Name = item.Name, Art = item.ItemID, Hue = item.Hue, Worth = value });
                Lines.Add(String.Format("{0}  {1}  {2} x{3}{4}", bank ? "Bank" : parent == Body ? "Worn" : "Pack",
                    item.Serial, item.GetType().Name, item.Amount, check == null ? "" : "  " + value + " gp"));
                foreach (Item child in item.Items)
                    InspectItem(child, item, bank, depth + 1);
            }

            private bool ClearHome()
            {
                // A native demolition also deletes vendors and releases stored property.
                // GetHouseEntities is only side-effect free after excluding vendors and moving crates.
                return Sign.OriginalOwner == Body && Sign.Parent == null &&
                    Sign.Location == new Point3D(House.X + 2, House.Y + 4, House.Z + 5) &&
                    Door != null && !Door.Deleted && Door.Parent == null && Door.Map == House.Map &&
                    Door.FindHouse() == House && House.CoOwners.Count == 0 && House.Friends.Count == 0 &&
                    House.Access.Count == 0 && House.PlayerVendors.Count == 0 && House.PlayerBarkeepers.Count == 0 &&
                    House.VendorRentalContracts.Count == 0 && House.VendorInventories.Count == 0 &&
                    House.InternalizedVendors.Count == 0 && House.RelocatedEntities.Count == 0 &&
                    House.MovingCrate == null && House.Addons.Count == 0 &&
                    House.LockDowns.Count == (Display == null || Storage != null ? 0 : 1) &&
                    (Display == null || Storage != null || House.LockDowns.Contains(Display)) &&
                    House.Secures.Count == (Storage == null ? 0 : 1) &&
                    House.GetHouseEntities().TrueForAll(i => i == (Storage == null ? Display : Storage)) &&
                    House.GetItems().Count == 0 && House.GetMobiles().TrueForAll(m => m == Body);
            }

            internal bool Same(Estate other)
            {
                if (Citizenship != other.Citizenship ||
                    Body != other.Body || Person != other.Person || Key != other.Key || Life != other.Life ||
                    Name != other.Name || Held != other.Held || Request != other.Request || House != other.House ||
                    Sign != other.Sign || Door != other.Door || Deed != other.Deed || Items != other.Items || Block != other.Block)
                    return false;
                foreach (KeyValuePair<int, Holding> row in Goods)
                {
                    Holding current;
                    if (!other.Goods.TryGetValue(row.Key, out current) || !row.Value.Same(current))
                        return false;
                }
                return true;
            }

            internal void Erase()
            {
                CityHomes.Leave(Body);
                if (House != null)
                {
                    // The fresh review above binds the one recorded decoration to
                    // its actual house and owner. Unknown goods block full removal.
                    if (Storage != null)
                    {
                        if (HomeLife.ClosedShopFurnishing(Body, Person) != Display || Display.Parent != Storage)
                            throw new InvalidDataException();
                        House.ReleaseSecure(Body, Storage);
                        if (Storage.IsSecure || !Storage.Movable || Storage.Items.Count != 1 || Display.Parent != Storage)
                            throw new InvalidDataException();
                        Display.Delete();
                        if (Storage.Items.Count != 0)
                            throw new InvalidDataException();
                        Storage.Delete();
                    }
                    else if (Display != null)
                    {
                        House.Release(Body, Display);
                        if (Display.IsLockedDown || Display.Parent != null || !Display.Movable)
                            throw new InvalidDataException();
                        Display.Delete();
                    }
                    House.Delete();
                    if (!House.Deleted || !Sign.Deleted || !Door.Deleted || BaseHouse.GetHouses(Body).Count != 0)
                        throw new InvalidDataException();
                }
                ErasingBody = Body;
                try { Body.EraseInCustody(); }
                finally { ErasingBody = null; }
                if (!Body.Deleted || World.FindMobile(Person.Serial) != null)
                    throw new InvalidDataException();
                foreach (Holding hold in Goods.Values)
                    if (!hold.Asset.Deleted || World.FindItem(hold.Asset.Serial) != null)
                        throw new InvalidDataException();
            }
        }

        internal sealed class Removal
        {
            internal readonly List<Estate> Entries = new List<Estate>();
            internal readonly Map Facet;
            internal readonly bool IncludeHomes;
            internal readonly FacetChange Change;
            internal bool Applied { get; private set; }
            internal readonly long Version = Revision;
            internal readonly DateTime Expires = DateTime.UtcNow.AddMinutes(2);
            private readonly List<ResidentMobile> Targets;
            internal long Carried, Bank;
            internal int Houses, Items, Active;
            internal string Block;
            private bool Used;

            internal Removal(List<ResidentMobile> targets, Map facet, bool homes, FacetChange change = null)
            {
                Change = change;
                Targets = targets == null ? null : new List<ResidentMobile>(targets);
                Facet = facet;
                IncludeHomes = homes;
            }

            internal string Survey()
            {
                if (Entries.Count != 0 || !CanChange() || ResidentStore.Writing || m_Batch != null)
                    return "Wait for the population or save to finish, then try again.";
                if (Targets == null && !WorldActors.Playable(Facet))
                    return "Choose a playable facet.";
                Dictionary<int, bool> selected = new Dictionary<int, bool>();
                List<ResidentMobile> bodies = Targets ?? DirectoryBodies();
                foreach (ResidentMobile body in bodies)
                {
                    if (!IsResident(body) || selected.ContainsKey(body.Serial))
                        return "Only distinct verified residents can be removed.";
                    ResidentRecord r = Bodies[body.Serial];
                    if (Facet != null && body.Map != Facet && (!IncludeHomes || r.MapIndex != Facet.MapIndex))
                        continue;
                    if (!AvailableForRemoval(body, r))
                        return "Resolve danger, work, dependents or obligations for " + r.Request + " first.";

                    Estate entry;
                    try { entry = new Estate(body, r); }
                    catch (InvalidDataException) { return "Recheck inventory custody for " + r.Request + "."; }
                    selected.Add(body.Serial, true);
                    Entries.Add(entry);
                    Carried += entry.Carried;
                    Bank += entry.Bank;
                    Items += entry.Items;
                    if (!r.Retired)
                        ++Active;
                    if (entry.House != null)
                        ++Houses;
                    if (entry.Block != null && Block == null)
                        Block = r.Request + ". " + entry.Block;
                }
                if (Entries.Count == 0)
                    return "No matching residents.";
                foreach (BaseBoat boat in BaseBoat.Boats)
                    if (!boat.Deleted && boat.Owner != null && selected.ContainsKey(boat.Owner.Serial))
                        return "Resolve boat ownership first.";
                return null;
            }

            private bool Affected(Mobile m, Dictionary<int, ResidentRecord> people)
            {
                return m != null && people.ContainsKey(m.Serial);
            }

            private string Obligations(Dictionary<int, ResidentRecord> people, bool all)
            {
                // One scan per confirmed group, never per resident or routine tick.
                foreach (Mobile m in World.Mobiles.Values)
                {
                    BaseCreature pet = m as BaseCreature;
                    PlayerVendor vendor = m as PlayerVendor;
                    if (Affected(m.Combatant, people) || (vendor != null && Affected(vendor.Owner, people)) ||
                        (pet != null && (Affected(pet.ControlMaster, people) || Affected(pet.SummonMaster, people))))
                        return "Resolve combat, dependents or vendor ownership first.";
                }
                if (all)
                {
                    foreach (Item item in World.Items.Values)
                    {
                        Corpse corpse = item as Corpse;
                        if (corpse != null && Affected(corpse.Owner, people))
                            return "Wait for normal corpse decay to protect loot rights.";
                    }
                }
                return null;
            }

            private string Finish(string report)
            {
                Applied = true;
                return Change == null ? report : report + " " + Change.AfterRetirement(this);
            }

            internal string Apply(bool all, Mobile staff = null)
            {
                if (Change != null && (Targets != null || !IncludeHomes || Change.Land != Facet || !Change.CanRetire(staff)))
                    return "Facet review expired. No changes.";
                if (Used || Version != Revision || DateTime.UtcNow >= Expires || Entries.Count == 0)
                    return "Review expired. No changes.";
                Used = true;
                Removal fresh = new Removal(Targets, Facet, IncludeHomes);
                string reason = fresh.Survey();
                if (reason != null)
                    return reason;
                if (Entries.Count != fresh.Entries.Count)
                    return "Selection changed. Review again.";
                Dictionary<int, ResidentRecord> people = new Dictionary<int, ResidentRecord>();
                for (int i = 0; i < Entries.Count; ++i)
                {
                    if (!Entries[i].Same(fresh.Entries[i]))
                        return "Resident or assets changed. Review again.";
                    people.Add(Entries[i].Person.Serial, Entries[i].Person);
                }
                if (all && Block != null)
                    return Block;
                if (!all && Active == 0)
                    return "Already held.";
                reason = Obligations(people, all);
                if (reason != null)
                    return reason;
                List<SettlementRecord> ledger = null;
                if (all)
                {
                    try { ledger = TradeBook.AfterRemoval(State, ResidentEconomy.Terms, people, DateTime.UtcNow.Ticks); }
                    catch (InvalidDataException) { return "Check the commerce records first."; }
                }

                Removing = true;
                try
                {
                    foreach (Estate entry in Entries)
                        if (!entry.Person.Retired)
                            Withdraw(entry.Body, entry.Person);
                    if (!all)
                        return Finish(String.Format("Retired {0}. Property remains in custody.", Active));
                    foreach (Estate entry in Entries)
                    {
                        entry.Erase();
                        ResidentTiming.Forget(entry.Person.Serial);
                        Bodies.Remove(entry.Person.Serial);
                        Requests.Remove(entry.Request);
                    }
                    State.People.RemoveAll(p => people.ContainsKey(p.Serial));
                    Neighborhood.ForgetResidents(State.People, people);
                    State.Ledger = ledger;
                    ResidentEconomy.Bind(State);
                    ++Revision;
                    return Finish(Entries.Count == 1 ? "Erased 1 resident and their assets." :
                        String.Format("Erased {0} residents and their assets.", Entries.Count));
                }
                catch (Exception e)
                {
                    Quarantine("Removal interrupted. Restore the last complete pair. " + e.GetType().Name);
                    return Reason;
                }
                finally
                {
                    Removing = false;
                }
            }
        }
    }
}
