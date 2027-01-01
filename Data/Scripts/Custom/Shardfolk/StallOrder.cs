using System;
using System.Collections.Generic;
using System.Threading;
using Server.Items;
using Server.Mobiles;
using Server.Multis;

namespace Server.Custom.Confictura.Shardfolk
{
    // The confirmation refers to one whole advertised parcel, not whatever
    // happens to occupy that slot by the time the customer answers.
    internal sealed class StallOrder
    {
        internal enum Result { Sold, Unavailable, Owner, Funds, Space }

        private readonly PlayerVendor m_Vendor;
        private readonly Mobile m_Seller;
        private readonly BaseHouse m_House;
        private readonly BaseHouse m_Premises;
        private readonly Mobile m_Landlord;
        private readonly Point3D m_Location;
        private readonly Map m_Map;
        private readonly CityManagementStone m_City;
        private readonly VendorItem m_Offer;
        private readonly Item m_Product;
        private readonly object m_Parent;
        private readonly int m_Units;
        private readonly int m_Price;
        private static StallLedger m_Receipts;
        internal static bool Busy { get; private set; }

        internal static void Bind(ResidentState state)
        {
            if (state.Stalls == null)
                throw new InvalidOperationException("Missing player shop ledger.");
            state.Stalls.Validate();
            m_Receipts = state.Stalls;
        }

        internal StallOrder(PlayerVendor vendor, VendorItem offer)
        {
            m_Vendor = vendor;
            m_Offer = offer;
            m_Seller = vendor.Owner;
            m_House = vendor.House;
            m_Premises = BaseHouse.FindHouseAt(vendor);
            m_Landlord = m_Premises == null ? null : m_Premises.Owner;
            m_Location = vendor.Location;
            m_Map = vendor.Map;
            CityPlayerVendor local = vendor as CityPlayerVendor;
            m_City = local == null ? null : local.City;
            m_Product = offer.Item;
            m_Parent = m_Product.Parent;
            m_Units = m_Product.Amount;
            m_Price = offer.Price;
        }

        internal static bool Mature(VendorItem offer)
        {
            return offer != null && offer.IsForSale && offer.Valid && offer.Price <= 100000000 &&
                offer.Created <= DateTime.Now.AddMinutes(-1);
        }

        private bool Current(Mobile buyer, out int tax)
        {
            tax = 0;
            if (m_Vendor.Deleted || !m_Vendor.Alive || m_Seller == null || m_Seller.Deleted ||
                m_Vendor.Owner != m_Seller || m_Vendor.House != m_House || (m_House != null && m_House.Deleted) ||
                buyer == null || buyer.Deleted || !buyer.Alive || buyer.Map != m_Vendor.Map ||
                buyer.Map == null || buyer.Map == Map.Internal || !m_Vendor.CanInteractWith(buyer, false) ||
                m_Vendor.Location != m_Location || m_Vendor.Map != m_Map ||
                BaseHouse.FindHouseAt(m_Vendor) != m_Premises || (m_House != null && m_Premises != m_House) ||
                (m_Premises != null && (m_Premises.Deleted || m_Premises.Owner != m_Landlord ||
                    (m_Premises.IsBanned(buyer) && !m_Vendor.IsOwner(buyer)))) ||
                !Mature(m_Offer) || m_Product.Deleted || m_Product.Parent != m_Parent ||
                !m_Product.Visible || !m_Product.Movable || m_Product.GetBounce() != null ||
                m_Product.Amount != m_Units || m_Units < 1 || m_Price != m_Offer.Price ||
                m_Vendor.GetVendorItem(m_Product) != m_Offer || m_Vendor.Backpack == null ||
                !m_Product.IsChildOf(m_Vendor.Backpack) || m_Vendor.HoldGold < 0)
                return false;

            CityPlayerVendor local = m_Vendor as CityPlayerVendor;
            return (local == null || local.City == m_City) && Tax(m_Vendor, m_Price, out tax);
        }

        internal static bool Tax(PlayerVendor vendor, int price, out int tax)
        {
            tax = 0;
            CityPlayerVendor local = vendor as CityPlayerVendor;
            if (local != null)
            {
                if (local.City == null || local.City.Deleted || local.City.Vendors == null ||
                    !local.City.Vendors.Contains(local) || local.TaxRate < 0 || local.TaxRate > 100 || local.IncomeTax < 0)
                    return false;
                // Preserve the city's existing double precision and midpoint rounding.
                tax = Convert.ToInt32(price * (local.TaxRate / 100.0));
                if (local.IncomeTax > Int32.MaxValue - tax)
                    return false;
            }
            return vendor.HoldGold <= Int32.MaxValue - (price - tax);
        }

        // Plan the same order as the original gump and Banker.Withdraw. Keep
        // references to pre-sale funds so a parcel can never pay for itself.
        private sealed class Payment
        {
            private readonly List<Item> m_Sources = new List<Item>();
            private readonly List<int> m_Parts = new List<int>();
            private readonly Container m_Pack;
            private readonly BankBox m_Bank;
            private int m_Due;

            internal Payment(Mobile buyer, int price)
            {
                m_Due = price;
                m_Pack = buyer.Backpack;
                m_Bank = buyer.FindBankNoCreate();
                Plan(m_Pack, typeof(Gold));
                if (m_Bank != null && m_Bank.Owner == buyer && m_Bank.Parent == buyer && !m_Bank.Deleted)
                {
                    Plan(m_Bank, typeof(Gold));
                    Plan(m_Bank, typeof(BankCheck));
                }
            }

            private void Plan(Container purse, Type kind)
            {
                if (m_Due == 0 || purse == null)
                    return;
                foreach (Item money in purse.FindItemsByType(kind))
                {
                    int part = Math.Min(m_Due, Worth(money));
                    if (part <= 0 || money.Deleted)
                        continue;
                    m_Sources.Add(money);
                    m_Parts.Add(part);
                    m_Due -= part;
                    if (m_Due == 0)
                        break;
                }
            }

            private static int Worth(Item money)
            {
                return money is BankCheck ? ((BankCheck)money).Worth : money.Amount;
            }

            internal bool Ready(Mobile buyer)
            {
                if (m_Due != 0 || m_Pack == null || m_Pack.Deleted || buyer.Backpack != m_Pack ||
                    m_Pack.Parent != buyer || buyer.FindBankNoCreate() != m_Bank)
                    return false;
                for (int i = 0; i < m_Sources.Count; ++i)
                {
                    Item money = m_Sources[i];
                    if (money.Deleted || money.RootParent != buyer || Worth(money) < m_Parts[i] ||
                        (!(money is Gold && money.IsChildOf(m_Pack)) &&
                            (m_Bank == null || m_Bank.Owner != buyer || !money.IsChildOf(m_Bank))))
                        return false;
                }
                return true;
            }

            internal void Take(Mobile buyer)
            {
                if (!Ready(buyer))
                    throw new InvalidOperationException("Player shop funds changed during placement.");
                for (int i = 0; i < m_Sources.Count; ++i)
                {
                    Item money = m_Sources[i];
                    int amount = m_Parts[i];
                    if (Worth(money) == amount)
                        money.Delete();
                    else if (money is BankCheck)
                        ((BankCheck)money).Worth -= amount;
                    else
                        money.Amount -= amount;
                }
            }
        }

        internal Result Purchase(Mobile buyer, ResidentRecord customer, Waypoint site)
        {
            if (Busy || ResidentEconomy.Busy || World.Loading || World.Saving || Thread.CurrentThread != Core.Thread ||
                m_Receipts == null || ResidentRegistry.Reason != null)
                return Result.Unavailable;
            Busy = true;
            try
            {
                int tax;
                if (!Current(buyer, out tax))
                    return Result.Unavailable;
                if (m_Vendor.IsOwner(buyer) || m_Seller == buyer)
                    return Result.Owner;
                ResidentMobile worker = buyer as ResidentMobile;
                if ((worker == null) != (customer == null) || (worker != null &&
                    (!ResidentEconomy.ReadyAtStall(worker, customer, site) || !MerchantWork.Accepts(worker, customer, site, m_Vendor, m_Offer))))
                    return Result.Unavailable;
                Container pack = buyer.Backpack;
                if (pack == null || !pack.CheckHold(buyer, m_Product, false, true) ||
                    (worker != null && !ResidentEconomy.CanCarry(worker, m_Product)))
                    return Result.Space;
                Payment payment = new Payment(buyer, m_Price);
                if (!payment.Ready(buyer))
                    return Result.Funds;

                Result refusal = Result.Unavailable;
                Func<bool> settle = delegate
                {
                    int currentTax;
                    if (!Current(buyer, out currentTax) || currentTax != tax || m_Vendor.IsOwner(buyer) ||
                        !payment.Ready(buyer) || (worker != null &&
                            !MerchantWork.Accepts(worker, customer, site, m_Vendor, m_Offer)))
                        return false;
                    if (worker != null)
                    {
                        // Keep a distinct serial for provenance. Never merge with other goods.
                        if (!ResidentEconomy.CanCarry(worker, m_Product))
                        {
                            refusal = Result.Space;
                            return false;
                        }
                        pack.DropItem(m_Product);
                    }
                    else if (!buyer.PlaceInBackpack(m_Product))
                    {
                        refusal = Result.Space;
                        return false;
                    }
                    if (m_Offer.Valid || (!m_Product.Deleted && m_Product.Parent != pack))
                        throw new InvalidOperationException("Unconfirmed player shop transfer.");

                    payment.Take(buyer);
                    CityPlayerVendor local = m_Vendor as CityPlayerVendor;
                    if (local != null)
                        local.IncomeTax += tax;
                    m_Vendor.HoldGold += m_Price - tax;
                    if (worker != null)
                        WorkLots.Record(worker, customer, m_Product, "Listing", m_Price);
                    return true;
                };

                bool sold;
                if (worker == null)
                {
                    Func<bool> checkout = delegate
                    {
                        return m_Receipts.Append(m_Vendor.Serial, m_Product.Serial, m_Units, m_Price, tax, settle);
                    };
                    ResidentMobile owner = m_Seller as ResidentMobile;
                    sold = owner == null ? checkout() :
                        ResidentEconomy.ShopReceipt(ResidentRegistry.ActiveProfile(owner), m_Vendor,
                            Deal.Sale, m_Product.Serial, m_Units, m_Price - tax, checkout);
                }
                else if (m_Seller is ResidentMobile)
                    sold = ResidentEconomy.ShopReceipt(ResidentRegistry.ActiveProfile((ResidentMobile)m_Seller),
                        m_Vendor, Deal.Sale, m_Product.Serial, m_Units, m_Price - tax, settle, customer, tax);
                else
                    sold = ResidentEconomy.Settle(worker, customer, ResidentEconomy.Next(customer), Deal.Listing,
                        m_Vendor.Serial, m_Product.Serial, m_Units, m_Price, tax, settle, site);
                if (sold && m_Seller is ResidentMobile)
                    HomeShop.Purchased((ResidentMobile)m_Seller, buyer, m_Product, m_Price);
                return sold ? Result.Sold : refusal;
            }
            catch (Exception)
            {
                ResidentRegistry.Quarantine("Interrupted player shop transfer. Inspect the last matched save.");
                throw;
            }
            finally
            {
                Busy = false;
            }
        }
    }
}
