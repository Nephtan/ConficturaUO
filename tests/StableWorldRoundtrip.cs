using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using Server;
using Server.Items;
using Server.Mobiles;
using Server.Misc;
using Server.Custom.Confictura.Stabling;

// Private copied-world serializer verification. Never run in the repository root.
internal static class StableWorldRoundtrip
{
    private static void Require(bool value, string message)
    {
        if (!value) throw new Exception(message);
    }

    private static string Record(PlayerMobile owner, StableAccount bill)
    {
        BaseCreature pet = bill.Pet;
        Require(pet != null && !pet.Deleted && owner.Stabled.Contains(pet) && pet.IsStabled,
            "Each stable bill requires its stored pet");
        return String.Join("/", new object[] {
            owner.Serial.Value, pet.Serial.Value, pet.GetType().FullName, owner.AutoStabled.Contains(pet),
            bill.WeeklyRate, bill.Outstanding, bill.NextBillUtc.Ticks, bill.City == null ? 0 : bill.City.Serial.Value
        });
    }

    // Keep only a digest in the disposable fixture. A total alone can conceal swapped bills.
    private static string Ledger()
    {
        List<string> rows = new List<string>();
        HashSet<BaseCreature> pets = new HashSet<BaseCreature>();
        foreach (Mobile mobile in World.Mobiles.Values)
        {
            PlayerMobile player = mobile as PlayerMobile;
            if (player == null) continue;
            Require(player.Stabled.Count == player.StableAccounts.Count, "One bill per stabled pet");
            HashSet<Mobile> pending = new HashSet<Mobile>();
            foreach (Mobile pet in player.AutoStabled)
                Require(player.Stabled.Contains(pet) && pending.Add(pet), "Pending stable list is unique and owned");
            foreach (StableAccount account in player.StableAccounts)
            {
                Require(pets.Add(account.Pet), "A pet cannot have multiple stable bills");
                rows.Add(Record(player, account));
            }
        }
        rows.Sort(StringComparer.Ordinal);
        using (SHA256 digest = SHA256.Create())
            return Convert.ToBase64String(digest.ComputeHash(Encoding.UTF8.GetBytes(String.Join("\n", rows.ToArray()))));
    }

    public static int Main(string[] args)
    {
        try
        {
            string root = Path.GetFullPath(Environment.CurrentDirectory);
            Require(root.Contains("stabling-verification") && root.Contains("private-world"), "Disposable copied world required");
            Core.Assembly = typeof(Core).Assembly;
            Core.Expansion = Expansion.SA;
            Core.DataDirectories.Add(args[0]);
            ScriptCompiler.Assemblies = new Assembly[] { typeof(PlayerMobile).Assembly };
            MapDefinitions.Configure();
            RaceDefinitions.Configure();
            PoisonImpl.Configure();
            Server.Movement.MovementImpl.Configure();
            World.Load();
            if (args[1] == "write")
            {
                int adopted = 0, existing = 0;
                foreach (Mobile mobile in new List<Mobile>(World.Mobiles.Values))
                {
                    PlayerMobile player = mobile as PlayerMobile;
                    if (player == null) continue;
                    Dictionary<BaseCreature, string> prior = new Dictionary<BaseCreature, string>();
                    foreach (StableAccount account in player.StableAccounts)
                        prior.Add(account.Pet, Record(player, account));
                    int stored = player.Stabled.Count;
                    int pending = player.AutoStabled.Count;
                    StableService.Reconcile(player);
                    Require(player.Stabled.Count == stored && player.AutoStabled.Count == pending,
                        "Reconciliation cannot silently remove a pet");
                    foreach (StableAccount account in player.StableAccounts)
                    {
                        string original;
                        if (prior.TryGetValue(account.Pet, out original))
                        {
                            Require(Record(player, account) == original, "Reconciliation changed an existing bill");
                            prior.Remove(account.Pet);
                            ++existing;
                        }
                        else
                        {
                            Require(account.Outstanding == 0 && account.NextBillUtc > DateTime.UtcNow.AddDays(6),
                                "Legacy adoption must grant grace");
                            ++adopted;
                        }
                    }
                    Require(prior.Count == 0, "Reconciliation lost a bill");
                }
                PlayerMobile owner = new PlayerMobile();
                owner.Player = true;
                owner.Name = "private stable roundtrip fixture";
                owner.Body = 400;
                owner.RawStr = 100;
                owner.Hits = 100;
                owner.MoveToWorld(new Point3D(2824, 1005, 0), Map.Sosaria);
                PackHorse pet = new PackHorse();
                pet.MoveToWorld(owner.Location, owner.Map);
                Require(pet.SetControlMaster(owner), "Fixture master assignment");
                Bag bag = new Bag();
                Gold cargo = new Gold(321);
                bag.DropItem(cargo);
                pet.Backpack.DropItem(bag);
                owner.BedrollLogout = true;
                owner.OnDisconnected();
                StableAccount bill = StableService.FindAccount(owner, pet);
                Require(bill != null && owner.AutoStabled.Contains(pet), "Fixture instant shelter");
                bill.Accrue(bill.NextBillUtc.AddDays(14));
                owner.Internalize();
                File.WriteAllLines("fixture.private.txt", new string[] {
                    owner.Serial.Value.ToString(), pet.Serial.Value.ToString(), cargo.Serial.Value.ToString(),
                    bill.WeeklyRate.ToString(), bill.Outstanding.ToString(), bill.NextBillUtc.Ticks.ToString(),
                    adopted.ToString(), Ledger()
                });
                World.Save(false, false);
                World.WaitForWriteCompletion();
                Console.WriteLine("PASS: adopted {0} retained {1} stable bills with one pending fixture pet.", adopted, existing);
            }
            else
            {
                string[] saved = File.ReadAllLines("fixture.private.txt");
                Require(saved.Length == 8 && Ledger() == saved[7], "Every stable bill and pending association must roundtrip");
                PlayerMobile owner = World.FindMobile((Serial)Int32.Parse(saved[0])) as PlayerMobile;
                BaseCreature pet = World.FindMobile((Serial)Int32.Parse(saved[1])) as BaseCreature;
                Item cargo = World.FindItem((Serial)Int32.Parse(saved[2]));
                Require(owner != null && pet != null && cargo != null, "Fixture identities reload");
                StableAccount bill = StableService.FindAccount(owner, pet);
                Require(bill != null && bill.WeeklyRate == Int32.Parse(saved[3]) && bill.Outstanding == Int64.Parse(saved[4])
                    && bill.NextBillUtc.Ticks == Int64.Parse(saved[5]), "Billing positional roundtrip");
                Require(pet.IsStabled && pet.Map == Map.Internal && pet.ControlMaster == null
                    && owner.Stabled.Contains(pet) && owner.AutoStabled.Contains(pet), "Pending stable ownership roundtrip");
                Require(cargo.Amount == 321 && cargo.IsChildOf(pet.Backpack), "Cargo hierarchy and amount roundtrip");
                long debt = bill.Outstanding;
                StableService.Reconcile(owner);
                bill.Accrue(DateTime.UtcNow);
                Require(bill.Outstanding == debt, "Reload cannot duplicate already accrued billing");
                Require(Ledger() == saved[7], "Claim preparation cannot duplicate bills");
                Console.WriteLine("PASS: independent world reload preserved pet identity, owner stable/pending lists, nested cargo, weekly rate, due date and unpaid balance.");
            }
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }
}
